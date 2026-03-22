import psycopg2
import psycopg2.extras
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

DB_URL = os.getenv("DATABASE_URL", "host=museum_postgres dbname=vpn_db user=museum password=museum_pass")

class Database:
    def __init__(self, db_name=None):
        self._ensure_tables()

    def get_connection(self):
        return psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor)

    def _ensure_tables(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                tg_user_id BIGINT UNIQUE,
                tg_username VARCHAR(100),
                first_name VARCHAR(200),
                registration_date TIMESTAMP DEFAULT NOW()
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                tg_user_id BIGINT,
                tg_username VARCHAR(100),
                first_name VARCHAR(200),
                device_type VARCHAR(50) NOT NULL,
                months_count INTEGER NOT NULL,
                amount REAL NOT NULL,
                screenshot_file_id TEXT,
                screenshot_url TEXT,
                status VARCHAR(20) DEFAULT 'pending',
                source VARCHAR(20) DEFAULT 'tg',
                admin_id BIGINT,
                vpn_key TEXT,
                xui_client_uuid VARCHAR(100),
                xui_inbound_id INTEGER,
                order_date TIMESTAMP DEFAULT NOW(),
                approved_at TIMESTAMP,
                expiration_date TIMESTAMP,
                notified_3days BOOLEAN DEFAULT FALSE,
                notified_expired BOOLEAN DEFAULT FALSE
            )
        ''')
        conn.commit()
        conn.close()
        print("✅ База данных (PostgreSQL) инициализирована")

    def add_user(self, user_id, username, first_name):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                '''INSERT INTO users (tg_user_id, tg_username, first_name)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (tg_user_id) DO UPDATE SET tg_username=EXCLUDED.tg_username, first_name=EXCLUDED.first_name''',
                (user_id, username, first_name)
            )
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ add_user error: {e}")
            return False
        finally:
            conn.close()

    def create_approved_order(self, user_id, device_type, months_count, screenshot_file_id, admin_id=None):
        from config import Config
        amount = months_count * Config.PRICE_PER_MONTH
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            expire_date = datetime.now() + timedelta(days=30 * months_count)
            # Получаем username и first_name пользователя
            cursor.execute('SELECT tg_username, first_name FROM users WHERE tg_user_id = %s', (user_id,))
            user = cursor.fetchone()
            tg_username = user['tg_username'] if user else None
            first_name = user['first_name'] if user else None

            cursor.execute(
                '''INSERT INTO orders
                   (tg_user_id, tg_username, first_name, device_type, months_count, amount,
                    screenshot_file_id, status, source, admin_id, approved_at, expiration_date)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'approved', 'tg', %s, NOW(), %s)
                   RETURNING id''',
                (user_id, tg_username, first_name, device_type, months_count, amount,
                 screenshot_file_id, admin_id, expire_date)
            )
            order_id = cursor.fetchone()['id']
            conn.commit()
            return order_id
        except Exception as e:
            print(f"❌ create_approved_order error: {e}")
            return None
        finally:
            conn.close()

    def create_order_manual(self, user_id, username, first_name, device_type, months_count,
                            order_date_str, expire_date_str, admin_id=None):
        from config import Config
        amount = months_count * Config.PRICE_PER_MONTH
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                'INSERT INTO users (tg_user_id, tg_username, first_name) VALUES (%s, %s, %s) ON CONFLICT (tg_user_id) DO NOTHING',
                (user_id, username or '', first_name)
            )
            try:
                order_date = datetime.strptime(order_date_str, "%d.%m.%Y %H:%M")
            except:
                order_date = datetime.now()
            try:
                expire_date = datetime.strptime(expire_date_str, "%d.%m.%Y")
            except:
                expire_date = order_date + timedelta(days=30 * months_count)

            cursor.execute(
                '''INSERT INTO orders
                   (tg_user_id, tg_username, first_name, device_type, months_count, amount,
                    order_date, expiration_date, status, source, admin_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'approved', 'tg', %s)
                   RETURNING id''',
                (user_id, username, first_name, device_type, months_count, amount,
                 order_date, expire_date, admin_id)
            )
            order_id = cursor.fetchone()['id']
            conn.commit()
            return order_id, "Успешно создан"
        except Exception as e:
            print(f"❌ create_order_manual error: {e}")
            return None, f"Ошибка: {str(e)}"
        finally:
            conn.close()

    def delete_order(self, order_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT id, xui_client_uuid, xui_inbound_id FROM orders WHERE id = %s', (order_id,))
            row = cursor.fetchone()
            if not row:
                return False, "Заказ не найден", None, None
            xui_uuid = row['xui_client_uuid']
            xui_inbound_id = row['xui_inbound_id']
            if xui_uuid:
                # Удаляем все заказы с этим xui_client_uuid
                cursor.execute('SELECT id FROM orders WHERE xui_client_uuid = %s', (xui_uuid,))
                linked_ids = [r['id'] for r in cursor.fetchall()]
                cursor.execute('DELETE FROM orders WHERE xui_client_uuid = %s', (xui_uuid,))
            else:
                linked_ids = [order_id]
                cursor.execute('DELETE FROM orders WHERE id = %s', (order_id,))
            conn.commit()
            return True, f"Удалено заказов: {len(linked_ids)}", xui_uuid, xui_inbound_id
        except Exception as e:
            print(f"❌ delete_order error: {e}")
            return False, f"Ошибка: {str(e)}", None, None
        finally:
            conn.close()

    def find_user_by_username_or_id(self, search_term):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            if search_term.startswith('@'):
                search_term = search_term[1:]
            cursor.execute('SELECT * FROM users WHERE tg_username = %s', (search_term,))
            user = cursor.fetchone()
            if not user:
                try:
                    cursor.execute('SELECT * FROM users WHERE tg_user_id = %s', (int(search_term),))
                    user = cursor.fetchone()
                except ValueError:
                    pass
            if user:
                user = dict(user)
                # Совместимость с прежним кодом
                user['user_id'] = user.get('tg_user_id')
                user['username'] = user.get('tg_username')
                cursor.execute('SELECT COUNT(*) as cnt FROM orders WHERE tg_user_id = %s', (user['tg_user_id'],))
                user['order_count'] = cursor.fetchone()['cnt']
                return user
            return None
        except Exception as e:
            print(f"❌ find_user error: {e}")
            return None
        finally:
            conn.close()

    def get_user_orders(self, user_id, tg_username=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            # Если username не передан — берём из таблицы users
            if not tg_username:
                cursor.execute("SELECT tg_username FROM users WHERE tg_user_id = %s", (user_id,))
                urow = cursor.fetchone()
                tg_username = urow["tg_username"] if urow else None
            cursor.execute(
                """SELECT * FROM orders
                   WHERE (tg_user_id = %s OR (tg_username = %s AND %s IS NOT NULL))
                   AND status IN ('approved', 'pending')
                   ORDER BY order_date DESC""",
                (user_id, tg_username, tg_username)
            )
            rows = cursor.fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["user_id"] = d.get("tg_user_id")
                result.append(d)
            return result
        except Exception as e:
            print(f"get_user_orders error: {e}")
            return []
        finally:
            conn.close()

    
    def get_pending_orders(self):
        return []

    def get_order(self, order_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT * FROM orders WHERE id = %s', (order_id,))
            row = cursor.fetchone()
            if row:
                d = dict(row)
                d['user_id'] = d.get('tg_user_id')
                return d
            return None
        except Exception as e:
            print(f"❌ get_order error: {e}")
            return None
        finally:
            conn.close()

    def get_orders_by_month(self, year, month):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """SELECT * FROM orders
                   WHERE EXTRACT(YEAR FROM order_date) = %s
                   AND EXTRACT(MONTH FROM order_date) = %s
                   AND status = 'approved'
                   ORDER BY order_date DESC""",
                (year, month)
            )
            rows = cursor.fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d['user_id'] = d.get('tg_user_id')
                result.append(d)
            return result
        except Exception as e:
            print(f"❌ get_orders_by_month error: {e}")
            return []
        finally:
            conn.close()

    def get_all_approved_orders(self, limit=100):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """SELECT o.id as order_id, o.tg_user_id as user_id, o.device_type,
                          o.months_count, o.amount, o.order_date, o.expiration_date,
                          o.status, o.first_name, o.tg_username as username
                   FROM orders o
                   WHERE o.status = 'approved'
                   ORDER BY o.order_date DESC NULLS LAST
                   LIMIT %s""",
                (limit,)
            )
            return [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            print(f"❌ get_all_approved_orders error: {e}")
            return []
        finally:
            conn.close()

    def get_user(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT * FROM users WHERE tg_user_id = %s', (user_id,))
            row = cursor.fetchone()
            if row:
                d = dict(row)
                d['user_id'] = d.get('tg_user_id')
                d['username'] = d.get('tg_username')
                return d
            return None
        except Exception as e:
            print(f"❌ get_user error: {e}")
            return None
        finally:
            conn.close()

    def create_pending_order(self, user_id, username, first_name, device_type, months_count, screenshot_file_id):
        """Создаёт pending-заказ из бота в БД (замена pending_payments dict)"""
        from config import Config
        amount = months_count * Config.PRICE_PER_MONTH
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                '''INSERT INTO orders
                   (tg_user_id, tg_username, first_name, device_type, months_count, amount,
                    screenshot_file_id, status, source)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                   RETURNING id''',
                (user_id, username, first_name, device_type, months_count, amount,
                 screenshot_file_id, 'pending', 'tg')
            )
            order_id = cursor.fetchone()['id']
            conn.commit()
            return order_id
        except Exception as e:
            print(f"❌ create_pending_order error: {e}")
            return None
        finally:
            conn.close()

    def get_pending_order(self, order_id):
        """Получает pending-заказ по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "SELECT * FROM orders WHERE id = %s AND status = 'pending'",
                (order_id,)
            )
            row = cursor.fetchone()
            if row:
                d = dict(row)
                d['user_id'] = d.get('tg_user_id')
                return d
            return None
        except Exception as e:
            print(f"❌ get_pending_order error: {e}")
            return None
        finally:
            conn.close()

    def approve_pending_order(self, order_id, admin_id, vpn_key=None, xui_client_uuid=None, xui_inbound_id=None, expire_date=None):
        """Переводит pending-заказ в approved, выставляет expiration_date"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM orders WHERE id = %s AND status = 'pending'", (order_id,))
            order = cursor.fetchone()
            if not order:
                return False
            if expire_date is None:
                expire_date = datetime.now() + timedelta(days=30 * order['months_count'])
            cursor.execute(
                '''UPDATE orders SET
                   status = %s, admin_id = %s, approved_at = NOW(),
                   expiration_date = %s, vpn_key = %s,
                   xui_client_uuid = %s, xui_inbound_id = %s
                   WHERE id = %s''',
                ('approved', admin_id, expire_date, vpn_key, xui_client_uuid, xui_inbound_id, order_id)
            )
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ approve_pending_order error: {e}")
            return False
        finally:
            conn.close()

    def reject_pending_order(self, order_id):
        """Переводит pending-заказ в rejected"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE orders SET status = %s WHERE id = %s AND status = 'pending'",
                ('rejected', order_id)
            )
            conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            print(f"❌ reject_pending_order error: {e}")
            return False
        finally:
            conn.close()

    def get_active_order_for_device(self, tg_user_id, tg_username, device_type):
        """Найти активный одобренный заказ пользователя для данного типа устройства"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """SELECT * FROM orders
                   WHERE (tg_user_id = %s OR (tg_username = %s AND %s IS NOT NULL))
                   AND device_type = %s
                   AND status = 'approved'
                   AND xui_client_uuid IS NOT NULL
                   ORDER BY expiration_date DESC
                   LIMIT 1""",
                (tg_user_id, tg_username, tg_username, device_type)
            )
            row = cursor.fetchone()
            if row:
                d = dict(row)
                d['user_id'] = d.get('tg_user_id')
                return d
            return None
        except Exception as e:
            print(f"❌ get_active_order_for_device error: {e}")
            return None
        finally:
            conn.close()
