import sqlite3
from datetime import datetime, timedelta

class Database:
    def __init__(self, db_name="vpn_bot.db"):
        self.db_name = db_name
        self.init_db()
    
    def get_connection(self):
        return sqlite3.connect(self.db_name)
    
    def init_db(self):
        """Инициализация базы данных"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            username TEXT,
            first_name TEXT,
            registration_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        ''')
        
        # Таблица заказов
        cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            device_type TEXT,
            months_count INTEGER,
            amount REAL,
            screenshot_file_id TEXT,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'approved',
            admin_id INTEGER,
            processed_date TIMESTAMP,
            vpn_data_sent BOOLEAN DEFAULT 0,
            vpn_data TEXT,
            expiration_date TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
        ''')
        
        # УДАЛЯЕМ все pending и rejected заказы (старые данные)
        cursor.execute('DELETE FROM orders WHERE status != ?', ('approved',))
        
        conn.commit()
        conn.close()
    
    def add_user(self, user_id, username, first_name):
        """Добавление пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)',
                (user_id, username, first_name)
            )
            conn.commit()
            print(f"✅ Пользователь {user_id} добавлен/обновлен в БД")
            return True
        except Exception as e:
            print(f"❌ Ошибка добавления пользователя {user_id}: {e}")
            return False
        finally:
            conn.close()
    
    def create_approved_order(self, user_id, device_type, months_count, screenshot_file_id, admin_id=None):
        """Создание ПОДТВЕРЖДЕННОГО заказа в БД"""
        from config import Config
        
        amount = months_count * Config.PRICE_PER_MONTH
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Рассчитываем дату истечения
            expire_date = datetime.now() + timedelta(days=30*months_count)
            
            cursor.execute(
                '''INSERT INTO orders 
                   (user_id, device_type, months_count, amount, screenshot_file_id, 
                    status, admin_id, expiration_date) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                (user_id, device_type, months_count, amount, screenshot_file_id,
                 'approved', admin_id, expire_date)
            )
            
            # Получаем ID нового заказа
            order_id = cursor.lastrowid
            conn.commit()
            
            print(f"✅ Создан заказ #{order_id} для пользователя {user_id}")
            return order_id
            
        except Exception as e:
            print(f"❌ Ошибка создания подтвержденного заказа: {e}")
            return None
        finally:
            conn.close()
    
    def create_order_manual(self, user_id, username, first_name, device_type, months_count, 
                           order_date_str, expire_date_str, admin_id=None):
        """Создание заказа вручную (админом)"""
        from config import Config
        
        amount = months_count * Config.PRICE_PER_MONTH
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Сначала добавляем пользователя если его нет
            cursor.execute(
            'INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)',
            (user_id, username or '', first_name)  # <-- ИСПРАВЛЕНО ЗДЕСЬ
            )
            
            # Преобразуем даты
            try:
                order_date = datetime.strptime(order_date_str, "%d.%m.%Y %H:%M")
            except:
                order_date = datetime.now()
            
            try:
                expire_date = datetime.strptime(expire_date_str, "%d.%m.%Y")
            except:
                # Рассчитываем дату окончания автоматически
                expire_date = order_date.replace(hour=23, minute=59, second=59) + timedelta(days=30*months_count)
            
            cursor.execute(
                '''INSERT INTO orders 
                   (user_id, device_type, months_count, amount, 
                    order_date, expiration_date, status, admin_id) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                (user_id, device_type, months_count, amount,
                 order_date, expire_date, 'approved', admin_id)
            )
            order_id = cursor.lastrowid
            conn.commit()
            
            print(f"✅ Создан ручной заказ #{order_id} для пользователя {user_id}")
            return order_id, "Успешно создан"
            
        except Exception as e:
            print(f"❌ Ошибка создания ручного заказа: {e}")
            return None, f"Ошибка: {str(e)}"
        finally:
            conn.close()
    
    def delete_order(self, order_id):
        """Удаление заказа по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Сначала получаем информацию о заказе (для логов)
            cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
            order = cursor.fetchone()
            
            if not order:
                return False, "Заказ не найден"
            
            # Удаляем заказ
            cursor.execute('DELETE FROM orders WHERE id = ?', (order_id,))
            conn.commit()
            
            # Логируем удаление
            columns = ['id', 'user_id', 'device_type', 'months_count', 'amount', 
                      'screenshot_file_id', 'order_date', 'status', 'admin_id',
                      'processed_date', 'vpn_data_sent', 'vpn_data', 'expiration_date']
            order_info = dict(zip(columns, order))
            
            print(f"🗑️ Удален заказ #{order_id}: {order_info}")
            
            return True, f"Заказ #{order_id} удален"
            
        except Exception as e:
            print(f"❌ Ошибка удаления заказа: {e}")
            return False, f"Ошибка: {str(e)}"
        finally:
            conn.close()
    
    def find_user_by_username_or_id(self, search_term):
        """Поиск пользователя по username или user_id"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Убираем @ из username если есть
            if search_term.startswith('@'):
                search_term = search_term[1:]
            
            # Ищем по username
            cursor.execute(
                'SELECT * FROM users WHERE username = ?',
                (search_term,)
            )
            user = cursor.fetchone()
            
            # Если не нашли по username, пробуем по user_id
            if not user:
                try:
                    user_id = int(search_term)
                    cursor.execute(
                        'SELECT * FROM users WHERE user_id = ?',
                        (user_id,)
                    )
                    user = cursor.fetchone()
                except ValueError:
                    pass
            
            if user:
                columns = ['id', 'user_id', 'username', 'first_name', 'registration_date']
                user_dict = dict(zip(columns, user))
                
                # Получаем количество заказов пользователя
                cursor.execute(
                    'SELECT COUNT(*) FROM orders WHERE user_id = ?',
                    (user_dict['user_id'],)
                )
                order_count = cursor.fetchone()[0]
                user_dict['order_count'] = order_count
                
                return user_dict
            
            return None
            
        except Exception as e:
            print(f"❌ Ошибка поиска пользователя '{search_term}': {e}")
            return None
        finally:
            conn.close()
    
    def get_user_orders(self, user_id):
        """Получение заказов пользователя (только approved)"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'SELECT * FROM orders WHERE user_id = ? AND status = ? ORDER BY order_date DESC',
                (user_id, 'approved')
            )
            orders = cursor.fetchall()
            
            # Преобразуем в список словарей
            columns = ['id', 'user_id', 'device_type', 'months_count', 'amount', 
                      'screenshot_file_id', 'order_date', 'status', 'admin_id',
                      'processed_date', 'vpn_data_sent', 'vpn_data', 'expiration_date']
            result = []
            for order in orders:
                result.append(dict(zip(columns, order)))
            
            return result
        except Exception as e:
            print(f"❌ Ошибка получения заказов пользователя {user_id}: {e}")
            return []
        finally:
            conn.close()
    
    def get_pending_orders(self):
        """Этот метод больше не нужен, но оставляем для совместимости"""
        return []
    
    def get_order(self, order_id):
        """Получение заказа по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM orders WHERE id = ?', (order_id,))
            order = cursor.fetchone()
            
            if order:
                columns = ['id', 'user_id', 'device_type', 'months_count', 'amount', 
                          'screenshot_file_id', 'order_date', 'status', 'admin_id',
                          'processed_date', 'vpn_data_sent', 'vpn_data', 'expiration_date']
                return dict(zip(columns, order))
            return None
        except Exception as e:
            print(f"❌ Ошибка получения заказа #{order_id}: {e}")
            return None
        finally:
            conn.close()
    
    def update_order_status(self, order_id, status, admin_id=None):
        """Обновление статуса заказа"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'UPDATE orders SET status = ?, admin_id = ?, processed_date = CURRENT_TIMESTAMP WHERE id = ?',
                (status, admin_id, order_id)
            )
            conn.commit()
            return True
        except Exception as e:
            print(f"❌ Ошибка обновления статуса заказа #{order_id}: {e}")
            return False
        finally:
            conn.close()
    
    def get_user(self, user_id):
        """Получение пользователя по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
            user = cursor.fetchone()
            
            if user:
                columns = ['id', 'user_id', 'username', 'first_name', 'registration_date']
                return dict(zip(columns, user))
            return None
        except Exception as e:
            print(f"❌ Ошибка получения пользователя {user_id}: {e}")
            return None
        finally:
            conn.close()
    
    # Временная функция для отладки
    def debug_january_orders(self):
        """Отладка заказов за январь 2026"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        print("🔍 ОТЛАДКА: Все заказы за январь 2026:")
        
        # 1. Все заказы
        cursor.execute('SELECT id, order_date FROM orders WHERE status = "approved" ORDER BY id')
        all_orders = cursor.fetchall()
        
        for order_id, order_date in all_orders:
            print(f"   #{order_id}: {order_date}")
        
        # 2. Проверка конкретно января 2026
        cursor.execute('''
        SELECT id, order_date FROM orders 
        WHERE strftime('%Y-%m', order_date) = '2026-01'
        AND status = 'approved'
        ORDER BY id
        ''')
        january_orders = cursor.fetchall()
        
        print(f"📊 Заказов в январе 2026 по запросу: {len(january_orders)}")
        for order_id, order_date in january_orders:
            print(f"   #{order_id}: {order_date}")
        
        conn.close()

    def get_orders_by_month(self, year, month):
        """Получение заказов за определенный месяц (только approved) - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Формируем даты начала и конца месяца
            start_date = f"{year:04d}-{month:02d}-01"
            if month == 12:
                end_date = f"{year+1:04d}-01-01"
            else:
                end_date = f"{year:04d}-{month+1:02d}-01"
            
            print(f"🔍 SQL запрос заказов за {month}.{year}:")
            print(f"   Начало: {start_date}")
            print(f"   Конец: {end_date}")
            
            # ИСПРАВЛЕННЫЙ ЗАПРОС: используем strftime для правильного извлечения месяца
            cursor.execute(
                '''SELECT * FROM orders 
                WHERE strftime('%Y-%m', order_date) = ?
                AND status = ?
                ORDER BY order_date DESC''',
                (f"{year:04d}-{month:02d}", 'approved')
            )
            orders = cursor.fetchall()
            
            print(f"📊 Найдено заказов: {len(orders)}")
            
            columns = ['id', 'user_id', 'device_type', 'months_count', 'amount', 
                    'screenshot_file_id', 'order_date', 'status', 'admin_id',
                    'processed_date', 'vpn_data_sent', 'vpn_data', 'expiration_date']
            
            result = []
            for order in orders:
                result.append(dict(zip(columns, order)))
            
            return result
        except Exception as e:
            print(f"❌ Ошибка получения заказов по месяцу {month}.{year}: {e}")
            return []
        finally:
            conn.close()
    
    def get_all_approved_orders(self, limit=100):
        """Получение всех подтвержденных заказов (для показа покупателей)"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Получаем данные с join пользователей
            cursor.execute('''
            SELECT 
                o.id as order_id,
                o.user_id,
                o.device_type,
                o.months_count,
                o.amount,
                o.order_date,
                o.expiration_date,
                o.status,
                u.first_name,
                u.username
            FROM orders o
            LEFT JOIN users u ON o.user_id = u.user_id
            WHERE o.status = 'approved'
            ORDER BY 
                CASE 
                    WHEN o.order_date IS NOT NULL THEN o.order_date
                    WHEN o.expiration_date IS NOT NULL THEN o.expiration_date
                    ELSE '2000-01-01'
                END DESC
            LIMIT ?
            ''', (limit,))
            
            orders = cursor.fetchall()
            
            # Форматируем результат
            result = []
            for order in orders:
                (order_id, user_id, device_type, months_count, amount, 
                 order_date, expiration_date, status, first_name, username) = order
                
                result.append({
                    'order_id': order_id,
                    'user_id': user_id,
                    'device_type': device_type,
                    'months_count': months_count,
                    'amount': amount,
                    'order_date': order_date,
                    'expiration_date': expiration_date,
                    'status': status,
                    'first_name': first_name,
                    'username': username
                })
            
            return result
        except Exception as e:
            print(f"❌ Ошибка получения всех подтвержденных заказов: {e}")
            return []
        finally:
            conn.close()
            