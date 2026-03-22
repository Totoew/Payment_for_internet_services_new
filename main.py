import asyncio
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
import logging
#from vpn_payment_handlers import router as vpn_router  # <- новый роутер


# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Импорты конфига и других модулей
try:
    from config import Config
    import database
    from user_handlers import router as user_router
    from admin_handlers import router as admin_router
    from broadcast_handlers import router as broadcast_router
    from website_handlers import router as website_router  
    from scheduler import NotificationScheduler  
    
    print("✅ Все модули импортированы успешно")
    
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    exit(1)

async def main():
    try:
        # Проверяем токен
        print(f"Токен из Config: {Config.BOT_TOKEN[:15]}...")
        
        # Создаем бота с правильным синтаксисом для aiogram 3.7+
        bot = Bot(
            token=Config.BOT_TOKEN,
            default=DefaultBotProperties(parse_mode="HTML")
        )
        storage = MemoryStorage()
        dp = Dispatcher(storage=storage)
        
        # Инициализация базы данных
        db = database.Database()
        
        # Инициализация планировщика уведомлений
        notification_scheduler = NotificationScheduler(bot)
        notification_scheduler.start()  # Запускаем планировщик
        
        # Регистрация роутеров
        dp.include_router(user_router)
        dp.include_router(admin_router)
        dp.include_router(broadcast_router)
        dp.include_router(website_router)
        #dp.include_router(vpn_router)  

        
        # Добавляем зависимость базы данных
        dp['db'] = db
        
        # Получаем информацию о боте
        bot_info = await bot.get_me()
        
        print("=" * 50)
        print(f"✅ Бот запущен!")
        print(f"👤 Имя: @{bot_info.username}")
        print(f"🆔 ID бота: {bot_info.id}")
        print(f"💳 Цена за месяц: {Config.PRICE_PER_MONTH} руб.")
        print(f"👑 Админы по ID: {Config.ADMIN_IDS}")
        print(f"👑 Админы по username: {Config.ADMIN_USERNAMES}")
        print(f"⏰ Режим теста: Уведомления за 1 минуту до окончания")
        print("=" * 50)
        print("✅ Ожидание сообщений...")
        print("📱 Пользователь: /start")
        print("👑 Админ: /admin")
        print("=" * 50)
        
        # Запуск бота с обработкой завершения
        try:
            await dp.start_polling(bot)
        finally:
            # При завершении работы останавливаем планировщик
            notification_scheduler.shutdown()
        
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
    