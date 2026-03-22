from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
import asyncio
from config import Config
import database
import xui_service

class NotificationScheduler:
    def __init__(self, bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler()
        self.db = database.Database()
        # Словарь для отслеживания отправленных уведомлений админу (заказ_id: дата последнего уведомления)
        self.sent_admin_notifications = {}
    
    async def check_expiring_subscriptions(self):
        """Проверка подписок, истекающих СЕГОДНЯ - уведомления админу @totoevv"""
        try:
            print(f"🔍 [{datetime.now().strftime('%H:%M:%S')}] Запуск проверки подписок для админа...")
            
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # Текущая дата (без времени)
            today = datetime.now().date()
            
            # Получаем подписки, которые истекают сегодня или уже просрочены
            cursor.execute('''
            SELECT o.id, o.tg_user_id, o.device_type, o.months_count, o.expiration_date,
                   o.amount, o.order_date, o.xui_client_uuid, o.xui_inbound_id,
                   u.first_name, u.tg_username
            FROM orders o
            LEFT JOIN users u ON o.tg_user_id = u.tg_user_id
            WHERE o.status = 'approved'
            AND o.expiration_date IS NOT NULL
            ''')
            
            all_orders = cursor.fetchall()
            conn.close()
            
            print(f"📊 Всего подтвержденных заказов: {len(all_orders)}")
            
            orders_expiring_today = []
            expired_orders = []
            
            for order in all_orders:
                order_id, user_id, device_type, months_count, expiration_date, amount, order_date, xui_uuid, xui_inbound_id, first_name, username = order
                
                print(f"\n📦 Заказ #{order_id}:")
                print(f"   👤 Пользователь: {first_name} (@{username})")
                print(f"   📱 Устройство: {device_type}")
                print(f"   📅 Дата истечения в БД: {expiration_date}")
                
                # Парсим дату истечения
                expire_date = self.parse_db_date(expiration_date)
                if not expire_date:
                    continue
                
                print(f"   📅 Дата истечения (парсинг): {expire_date.strftime('%d.%m.%Y %H:%M:%S')}")
                
                # Проверяем, истекает ли сегодня
                expire_date_date = expire_date.date()
                
                if expire_date_date == today:
                    print(f"   🔔 Истекает СЕГОДНЯ!")
                    orders_expiring_today.append({
                        'order_id': order_id,
                        'user_id': user_id,
                        'first_name': first_name,
                        'username': username,
                        'device_type': device_type,
                        'months_count': months_count,
                        'amount': amount,
                        'expire_date': expire_date,
                        'order_date': order_date
                    })
                
                elif expire_date_date < today:
                    print(f"   ⚠️ ПРОСРОЧЕН! ОТКЛЮЧАЕМ и УДАЛЯЕМ...")
                    expired_orders.append({
                        'order_id': order_id,
                        'user_id': user_id,
                        'first_name': first_name,
                        'username': username,
                        'device_type': device_type,
                        'months_count': months_count,
                        'amount': amount,
                        'expire_date': expire_date,
                        'order_date': order_date
                    })

                    # Удаляем все связанные заказы из БД и отключаем XUI клиента
                    success, message, del_xui_uuid, del_xui_inbound_id = self.db.delete_order(order_id)
                    if success:
                        print(f"   ✅ {message}")
                        if del_xui_uuid and del_xui_inbound_id:
                            try:
                                xui_service.set_client_enabled(del_xui_inbound_id, del_xui_uuid, False)
                                print(f"   ✅ XUI клиент отключён: {del_xui_uuid[:8]}...")
                            except Exception as e:
                                print(f"   ❌ Ошибка отключения XUI клиента: {e}")
                    else:
                        print(f"   ❌ Ошибка удаления заказа #{order_id}: {message}")
            
            # Отправляем уведомления админу если есть что отправлять
            await self.send_admin_notifications(orders_expiring_today, expired_orders)
            
            print(f"✅ [{datetime.now().strftime('%H:%M:%S')}] Проверка завершена")
            print(f"   📅 Истекают сегодня: {len(orders_expiring_today)}")
            print(f"   🗑️  Удалено просроченных: {len(expired_orders)}")
            
        except Exception as e:
            print(f"❌ Критическая ошибка в check_expiring_subscriptions: {e}")
            import traceback
            traceback.print_exc()
    
    def parse_db_date(self, date_str):
        """Парсинг даты из SQLite с автоматическим добавлением времени"""
        try:
            if not date_str:
                return None
            
            # Если строка
            if isinstance(date_str, str):
                # Если только дата без времени - добавляем 23:59:59
                if len(date_str) == 10 and date_str.count('-') == 2:  # Формат YYYY-MM-DD
                    date_str = date_str + ' 23:59:59'
                
                # Убираем миллисекунды если есть
                if '.' in date_str:
                    date_str = date_str.split('.')[0]
                
                # Парсим
                try:
                    return datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    # Пробуем другой формат
                    try:
                        return datetime.strptime(date_str, '%Y-%m-%d')
                    except ValueError:
                        print(f"   ❌ Не удалось распарсить дату: {date_str}")
                        return None
            
            # Если уже datetime
            elif isinstance(date_str, datetime):
                return date_str
            
            return None
            
        except Exception as e:
            print(f"   ❌ Ошибка парсинга даты '{date_str}': {e}")
            return None
    
    async def send_admin_notifications(self, expiring_today, expired):
        """Отправка уведомлений администратору"""
        if not expiring_today and not expired:
            return
        
        admin_id = Config.ADMIN_IDS[0] if Config.ADMIN_IDS else None
        if not admin_id:
            print("❌ Не найден ID администратора")
            return
        
        try:
            message_text = "🔔 <b>УВЕДОМЛЕНИЕ О ПОДПИСКАХ</b>\n\n"
            has_content = False
            
            # Часть 1: Истекающие сегодня (отправляем только 1 раз в день)
            if expiring_today:
                # Проверяем, не отправляли ли мы уже уведомления сегодня
                today_str = datetime.now().date().isoformat()
                notification_key = f"expiring_today_{today_str}"
                
                if notification_key not in self.sent_admin_notifications:
                    message_text += f"📅 <b>Истекают сегодня ({len(expiring_today)}):</b>\n"
                    for order in expiring_today:
                        device_names = {
                            "macbook": "MacBook",
                            "phone": "Телефон",
                            "windows": "Windows"
                        }
                        device_display = device_names.get(order['device_type'], order['device_type'])
                        
                        # Форматируем время
                        expire_time = order['expire_date'].strftime('%H:%M')
                        
                        message_text += (
                            f"   🔸 #{order['order_id']} - {order['first_name']} "
                            f"(@{order['username'] or 'нет'})\n"
                            f"      📱 {device_display} | ⏰ {expire_time} | "
                            f"💰 {order['amount']} руб.\n"
                        )
                    message_text += "\n"
                    has_content = True
                    
                    # Сохраняем факт отправки
                    self.sent_admin_notifications[notification_key] = datetime.now()
                    print(f"   📨 Уведомление об истекающих сегодня отправлено")
                else:
                    print(f"   ⏳ Уведомление об истекающих сегодня уже отправлено сегодня")
            
            # Часть 2: Просроченные и удаленные (отправляем ВСЕГДА!)
            if expired:
                message_text += f"🗑️ <b>УДАЛЕНО просроченных ({len(expired)}):</b>\n"
                for order in expired:
                    device_names = {
                        "macbook": "MacBook",
                        "phone": "Телефон",
                        "windows": "Windows"
                    }
                    device_display = device_names.get(order['device_type'], order['device_type'])
                    
                    # Считаем сколько дней просрочено
                    days_overdue = (datetime.now().date() - order['expire_date'].date()).days
                    
                    message_text += (
                        f"   🔸 #{order['order_id']} - {order['first_name']} "
                        f"(@{order['username'] or 'нет'})\n"
                        f"      📱 {device_display} | 📅 {order['expire_date'].strftime('%d.%m.%Y')} | "
                        f"⌛ {days_overdue} дн. | 💰 {order['amount']} руб.\n"
                    )
                has_content = True
                
                # Не сохраняем в sent_notifications - будем отправлять каждый раз!
                print(f"   📨 Уведомление об удаленных отправлено (всегда отправляется)")
            
            if not has_content:
                return
            
            message_text += f"\n📊 <b>Активных подписок:</b> {len(expiring_today)}"
            if expired:
                message_text += f"\n🗑️ <b>Удалено просроченных:</b> {len(expired)}"
            
            await self.bot.send_message(
                chat_id=admin_id,
                text=message_text,
                parse_mode="HTML"
            )
            
            print(f"   ✅ Уведомление отправлено админу {admin_id}")
                
        except Exception as e:
            print(f"   ❌ Ошибка отправки уведомления админу: {e}")
    
    def start(self):
        """Запуск планировщика"""
        # Проверяем каждый час (для продакшена)
        self.scheduler.add_job(
            self.check_expiring_subscriptions,
            IntervalTrigger(hours=2),  # Каждый час
            id='check_subscriptions',
            name='Проверка истекающих подписок',
            replace_existing=True
        )
        
        # Дополнительная проверка в 10:00 утра каждый день
        self.scheduler.add_job(
            self.check_expiring_subscriptions,
            'cron',
            hour=10,
            minute=0,
            id='morning_check',
            name='Утренняя проверка подписок'
        )
        
        self.scheduler.start()
        print(f"✅ [{datetime.now().strftime('%H:%M:%S')}] Планировщик уведомлений для админа запущен")
        print(f"   ⏰ Проверка: каждый час и в 10:00 утра")
        print(f"   🗑️  Автоматическое удаление просроченных подписок: ВКЛЮЧЕНО")
    
    def shutdown(self):
        """Остановка планировщика"""
        self.scheduler.shutdown()
        print("✅ Планировщик уведомлений остановлен")
        