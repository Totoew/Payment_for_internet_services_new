from datetime import datetime
import config

def format_order_info(order, user):
    months = {
        "macbook": "MacBook",
        "iphone_android": "iPhone/Android",
        "windows": "Windows"
    }
    
    status_text = {
        "pending": "⏳ Ожидает подтверждения",
        "approved": "✅ Подтверждено",
        "rejected": "❌ Отклонено",
        "active": "✅ Активна",
        "expired": "⌛️ Истекла"
    }
    
    # Исправленная часть - убрана вложенная f-строка
    expiration_info = ""
    if order.expiration_date:
        expiration_date_str = order.expiration_date.strftime('%d.%m.%Y')
        expiration_info = f"⏰ Действует до: {expiration_date_str}"
    
    return (
        f"📱 Устройство: {months.get(order.device_type, order.device_type)}\n"
        f"📅 Месяцев: {order.months_count}\n"
        f"💰 Сумма: {order.amount} руб.\n"
        f"📅 Дата: {order.order_date.strftime('%d.%m.%Y %H:%M')}\n"
        f"📊 Статус: {status_text.get(order.status, order.status)}\n"
        f"{expiration_info}"
    )

def format_admin_order_info(order, user):
    return (
        f"📋 Заказ #{order.id}\n"
        f"👤 Пользователь: {user.first_name} (@{user.username})\n"
        f"📱 Устройство: {order.device_type}\n"
        f"📅 Месяцев: {order.months_count}\n"
        f"💰 Сумма: {order.amount} руб.\n"
        f"📅 Дата заказа: {order.order_date.strftime('%d.%m.%Y %H:%M')}"
    )

def format_month_stats(orders, year, month):
    months = {
        1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
        5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
        9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
    }
    
    total_amount = sum(order.amount for order in orders)
    approved_orders = [o for o in orders if o.status == 'approved']
    
    text = f"📊 Статистика за {months[month]} {year}:\n\n"
    text += f"📈 Всего заказов: {len(orders)}\n"
    text += f"✅ Подтверждено: {len(approved_orders)}\n"
    text += f"💰 Общая сумма: {total_amount} руб.\n"
    
    if orders:
        avg_check = total_amount / len(orders)
        text += f"💰 Средний чек: {avg_check:.2f} руб.\n\n"
    else:
        text += "💰 Средний чек: 0 руб.\n\n"
    
    text += "📋 Детали заказов:\n"
    for i, order in enumerate(orders, 1):
        user = order.user
        text += f"\n{i}. #{order.id} - {user.first_name} (@{user.username})\n"
        text += f"   Устройство: {order.device_type}\n"
        text += f"   Месяцев: {order.months_count}\n"
        text += f"   Сумма: {order.amount} руб.\n"
        text += f"   Статус: {order.status}\n"
        text += f"   Дата: {order.order_date.strftime('%d.%m.%Y')}\n"
    
    return text
