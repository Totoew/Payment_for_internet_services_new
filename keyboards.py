from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_main_keyboard():
    """Главная клавиатура для пользователей"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="🛒 Приобрести подписку ВПН", callback_data="buy_vpn")
    builder.button(text="📋 Приобретенные услуги", callback_data="my_orders")
    builder.button(text="🆘 Помощь", callback_data="help")
    
    builder.adjust(1)
    return builder.as_markup()

def get_admin_keyboard():
    """Клавиатура администратора"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="👥 Все покупатели", callback_data="admin_all_customers")
    # УБРАНА КНОПКА "ОЖИДАЮЩИЕ ОПЛАТЫ" - СТРОКА УДАЛЕНА
    builder.button(text="📊 Статистика по месяцам", callback_data="admin_stats")
    builder.button(text="📦 Управление заказами", callback_data="admin_orders_manage")
    # НОВАЯ КНОПКА ДЛЯ РАССЫЛКИ
    builder.button(text="📢 Отправка сообщений", callback_data="admin_broadcast")
    builder.button(text="↩️ Главное меню", callback_data="main_menu")
    
    builder.adjust(1)
    return builder.as_markup()

def get_device_keyboard():
    """Клавиатура выбора устройства"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="MacBook", callback_data="device_macbook")
    builder.button(text="Телефон", callback_data="device_phone")
    builder.button(text="Windows", callback_data="device_windows")
    builder.button(text="↩️ Назад", callback_data="back_to_main")
    
    builder.adjust(1)
    return builder.as_markup()

def get_months_keyboard():
    """Клавиатура выбора месяцев"""
    builder = InlineKeyboardBuilder()
    
    # Кнопки от 1 до 6 месяцев
    for i in range(1, 7):
        text = f"{i} месяц" if i == 1 else f"{i} месяцев"
        builder.button(text=text, callback_data=f"months_{i}")
    
    builder.button(text="↩️ Назад", callback_data="back_to_devices")
    
    builder.adjust(3, 3, 1)
    return builder.as_markup()

def get_payment_keyboard():
    """Клавиатура после инструкции"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="💳 Оплатить", callback_data="start_payment")
    builder.button(text="↩️ Назад", callback_data="back_to_devices")
    
    builder.adjust(1)
    return builder.as_markup()

def get_after_instruction_keyboard():
    """Клавиатура после показа инструкции"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="💳 Перейти к оплате", callback_data="start_payment")
    builder.button(text="↩️ Назад", callback_data="back_to_devices")
    
    builder.adjust(1)
    return builder.as_markup()

def get_after_months_keyboard():
    """Клавиатура после выбора месяцев (перед оплатой)"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="💰 Показать реквизиты", callback_data="show_payment_details")
    builder.button(text="↩️ Назад", callback_data="back_to_months")
    
    builder.adjust(1)
    return builder.as_markup()

def get_waiting_screenshot_keyboard():
    """Клавиатура при ожидании скриншота"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="↩️ Отмена", callback_data="back_to_main")
    
    builder.adjust(1)
    return builder.as_markup()

def get_admin_month_keyboard(year, month):
    """Клавиатура выбора месяца для статистики"""
    builder = InlineKeyboardBuilder()
    
    # Названия месяцев
    months = {
        1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
        5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
        9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
    }
    
    # Кнопки для всех месяцев
    for m in range(1, 13):
        if m == month:
            text = f"📍 {months[m]} {year}"
        else:
            text = f"{months[m]} {year}"
        
        builder.button(text=text, callback_data=f"month_{year}_{m}")
    
    builder.button(text="🔙 Назад", callback_data="admin_back")
    
    builder.adjust(3)
    return builder.as_markup()

def get_back_keyboard():
    """Просто кнопка Назад к главному меню"""
    builder = InlineKeyboardBuilder()
    builder.button(text="↩️ Главное меню", callback_data="back_to_main")
    return builder.as_markup()

def get_cancel_keyboard():
    """Кнопка отмены"""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="cancel")
    return builder.as_markup()

def get_admin_orders_keyboard():
    """Клавиатура управления заказами"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="❌ Удалить заказ", callback_data="admin_delete_order")
    builder.button(text="➕ Добавить заказ", callback_data="admin_add_order")
    builder.button(text="↩️ Назад", callback_data="admin_back")
    
    builder.adjust(1)
    return builder.as_markup()

def get_admin_cancel_keyboard():
    """Клавиатура отмены для админа"""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить", callback_data="admin_back")
    return builder.as_markup()

def get_device_keyboard_admin():
    """Клавиатура выбора устройства для админа"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="MacBook", callback_data="admin_device_macbook")
    builder.button(text="Телефон", callback_data="admin_device_phone")
    builder.button(text="Windows", callback_data="admin_device_windows")
    builder.button(text="❌ Отменить", callback_data="admin_back")
    
    builder.adjust(1)
    return builder.as_markup()

def get_months_keyboard_admin():
    """Клавиатура выбора месяцев для админа"""
    builder = InlineKeyboardBuilder()
    
    for i in range(1, 13):  # От 1 до 12 месяцев
        text = f"{i} месяц" if i == 1 else f"{i} месяцев"
        builder.button(text=text, callback_data=f"admin_months_{i}")
    
    builder.button(text="❌ Отменить", callback_data="admin_back")
    builder.adjust(3, 3, 3, 3, 1)
    return builder.as_markup()

# ДОБАВЛЯЕМ НОВЫЕ КЛАВИАТУРЫ ДЛЯ РАССЫЛКИ

def get_broadcast_keyboard():
    """Клавиатура для выбора типа рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="📢 Всем пользователям", callback_data="broadcast_all")
    builder.button(text="👤 Конкретному пользователю", callback_data="broadcast_single")
    builder.button(text="↩️ Назад", callback_data="admin_back")
    
    builder.adjust(1)
    return builder.as_markup()

def get_broadcast_cancel_keyboard():
    """Клавиатура отмены рассылки"""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить рассылку", callback_data="broadcast_cancel")
    return builder.as_markup()

def get_broadcast_confirm_keyboard():
    """Клавиатура подтверждения рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.button(text="✅ Отправить", callback_data="broadcast_confirm")
    builder.button(text="❌ Отменить", callback_data="broadcast_cancel")
    
    builder.adjust(2)
    return builder.as_markup()
