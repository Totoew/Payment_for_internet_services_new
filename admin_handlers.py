from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from datetime import datetime, timedelta  # ← ВАЖНО: импорт должен быть здесь
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import Config
import database
import xui_service
from keyboards import get_admin_keyboard, get_back_keyboard
import states
from user_handlers import pending_payments  # Импортируем временные платежи

# Создаем роутер
router = Router()

# Временное хранилище для ожидающих оплат (теперь импортируется из user_handlers)

class AdminStates(StatesGroup):
    sending_vpn_data = State()
    deleting_order = State()
    deleting_order_confirm = State()
    adding_order_username = State()
    adding_order_device = State()
    adding_order_months = State()
    adding_order_date = State()
    adding_order_expire = State()
    adding_order_confirm = State()

# Проверка, является ли пользователь админом
def is_admin(user_id: int, username: str = None) -> bool:
    if user_id in Config.ADMIN_IDS:
        return True
    if username and username in Config.ADMIN_USERNAMES:
        return True
    return False

def format_date_for_display(date_str, months_count=None, expiration_date_str=None):
    """Форматирует дату для отображения"""
    if date_str and date_str != "None":
        try:
            date_str_clean = date_str.replace('Z', '+00:00')
            for fmt in ["%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]:
                try:
                    date_obj = datetime.strptime(date_str_clean[:19], fmt)
                    return date_obj.strftime("%d.%m.%Y %H:%M")
                except:
                    continue
            return str(date_str)[:16]
        except:
            pass
    
    if expiration_date_str and months_count:
        try:
            expire_str_clean = expiration_date_str.replace('Z', '+00:00')
            expire_date = None
            for fmt in ["%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]:
                try:
                    expire_date = datetime.strptime(expire_str_clean[:19], fmt)
                    break
                except:
                    continue
            if expire_date:
                purchase_date = expire_date - timedelta(days=30 * months_count)
                return purchase_date.strftime("%d.%m.%Y %H:%M")
        except Exception as e:
            print(f"Ошибка расчета даты покупки: {e}")
    
    return "Дата не указана"

def format_expiration_date(expiration_date_str):
    """Форматирует дату окончания"""
    if not expiration_date_str:
        return ""
    try:
        expire_str_clean = expiration_date_str.replace('Z', '+00:00')
        for fmt in ["%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]:
            try:
                expire_date = datetime.strptime(expire_str_clean[:19], fmt)
                return expire_date.strftime("%d.%m.%Y")
            except:
                continue
        return str(expiration_date_str)[:10]
    except:
        return str(expiration_date_str)[:10]

# ========== СЛУЖЕБНЫЕ ФУНКЦИИ ==========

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
    for i in range(1, 13):
        text = f"{i} месяц" if i == 1 else f"{i} месяцев"
        builder.button(text=text, callback_data=f"admin_months_{i}")
    builder.button(text="❌ Отменить", callback_data="admin_back")
    builder.adjust(3, 3, 3, 3, 1)
    return builder.as_markup()

# ========== ОСНОВНЫЕ ОБРАБОТЧИКИ ==========

@router.message(Command("admin"))
async def admin_panel(message: Message):
    """Панель администратора"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        return
    await message.answer("👨‍💼 Панель администратора\n\nВыберите действие:", reply_markup=get_admin_keyboard())

@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery, db: database.Database):
    """Статистика за текущий месяц"""
    print(f"🔄 admin_stats вызван пользователем {callback.from_user.id}")
    
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await callback.answer("⏳ Формирую статистику...")
    
    try:
        from datetime import datetime
        current_year = 2026
        current_month = datetime.now().month
        
        print(f"📅 Запрашиваю заказы за {current_month}.{current_year}")
        
        # Получаем заказы за текущий месяц
        orders = db.get_orders_by_month(current_year, current_month)
        
        print(f"📊 Найдено заказов: {len(orders)}")
        
        if not orders:
            await callback.message.answer(
                f"📭 Заказов в текущем месяце нет.",
                reply_markup=get_back_keyboard()
            )
            return
        
        # Считаем статистику
        total_amount = sum(order['amount'] for order in orders)
        total_orders = len(orders)
        
        # Формируем текст
        months = {
            1: "Январь", 2: "Февраль", 3: "Март", 4: "Апрель",
            5: "Май", 6: "Июнь", 7: "Июль", 8: "Август",
            9: "Сентябрь", 10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
        }
        
        text = f"📊 <b>Статистика за {months[current_month]} {current_year}:</b>\n\n"
        text += f"📈 <b>Всего заказов:</b> {total_orders}\n"
        text += f"💰 <b>Общая сумма:</b> {total_amount} руб.\n"
        
        if total_orders > 0:
            avg_check = total_amount / total_orders
            text += f"💰 <b>Средний чек:</b> {avg_check:.2f} руб.\n\n"
        else:
            text += f"💰 <b>Средний чек:</b> 0 руб.\n\n"
        
        # Детали заказов (первые 10)
        text += "<b>📋 Детали заказов (первые 10):</b>\n"
        
        for i, order in enumerate(orders[:10], 1):
            # Получаем информацию о пользователе
            user = db.get_user(order['user_id'])
            username = user['username'] if user and user.get('username') else "без username"
            first_name = user['first_name'] if user else "Неизвестно"
            
            # Определяем устройство
            device_names = {
                "macbook": "MacBook",
                "phone": "Телефон",
                "windows": "Windows"
            }
            device = device_names.get(order['device_type'], order['device_type'])
            
            # Форматируем дату
            order_date = order['order_date']
            formatted_date = "дата не указана"
            
            if order_date:
                try:
                    if isinstance(order_date, str):
                        # Убираем миллисекунды если есть
                        if '.' in order_date:
                            order_date = order_date.split('.')[0]
                        # Заменяем T на пробел
                        order_date = order_date.replace('T', ' ')
                    
                    # Парсим и форматируем
                    if isinstance(order_date, str):
                        try:
                            dt = datetime.strptime(order_date[:19], '%Y-%m-%d %H:%M:%S')
                            formatted_date = dt.strftime('%d.%m.%Y %H:%M')
                        except:
                            formatted_date = order_date[:16]
                    else:
                        formatted_date = order_date.strftime('%d.%m.%Y %H:%M')
                except Exception as e:
                    print(f"Ошибка форматирования даты {order_date}: {e}")
                    formatted_date = str(order_date)[:16]
            
            text += f"\n{i}. <b>#{order['id']}</b> - {first_name} @{username}\n"
            text += f"   📱 {device} - {order['months_count']} мес.\n"
            text += f"   💰 {order['amount']} руб.\n"
            text += f"   📅 {formatted_date}\n"
        
        if len(orders) > 10:
            text += f"\n... и еще {len(orders) - 10} заказов"
        
        await callback.message.answer(text, parse_mode="HTML")
        print(f"✅ Статистика отправлена, символов: {len(text)}")
        
    except Exception as e:
        print(f"❌ Ошибка в admin_stats: {e}")
        import traceback
        traceback.print_exc()
        
        await callback.message.answer(
            f"❌ Ошибка при формировании статистики: {str(e)}",
            reply_markup=get_back_keyboard()
        )

@router.callback_query(F.data == "admin_all_customers")
async def show_all_customers(callback: CallbackQuery, db: database.Database):
    """Показать всех покупателей"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    await callback.message.answer("⏳ Формирую список покупателей...")
    try:
        orders = db.get_all_approved_orders(limit=100)
        if not orders:
            await callback.message.answer("📭 Нет подтвержденных заказов.", reply_markup=get_back_keyboard())
            await callback.answer()
            return
        text = "👥 Все покупатели (последние 100):\n\n"
        for i, order in enumerate(orders, 1):
            device_names = {
                "macbook": "MacBook",
                "phone": "Телефон",
                "windows": "Windows"
            }
            device = device_names.get(order['device_type'], order['device_type'])
            purchase_date_str = format_date_for_display(
                order['order_date'],
                order['months_count'],
                order['expiration_date']
            )
            expire_info = ""
            if order['expiration_date']:
                formatted_expire = format_expiration_date(order['expiration_date'])
                if formatted_expire:
                    expire_info = f"\n   ⏰ Истекает: {formatted_expire}"
            username_display = f"@{order['username']}" if order['username'] else "без username"
            first_name_display = order['first_name'] if order['first_name'] else username_display
            id_display = order['user_id'] if order['user_id'] else order['username']
            text += f"{i}. {first_name_display} {username_display}\n"
            text += f"   🆔 TG: {id_display}\n"
            text += f"   📱 Устройство: {device}\n"
            text += f"   📅 Месяцев: {order['months_count']}\n"
            text += f"   💰 Сумма: {order['amount']} руб.\n"
            text += f"   📅 Дата оплаты: {purchase_date_str}{expire_info}\n"
            text += f"   🆔 Заказ: #{order['order_id']}\n\n"
            if len(text) > 3000:
                await callback.message.answer(text)
                text = ""
        if text:
            await callback.message.answer(text, reply_markup=get_back_keyboard())
        await callback.answer("✅ Список покупателей отправлен")
    except Exception as e:
        print(f"❌ Ошибка в show_all_customers: {e}")
        await callback.message.answer(f"❌ Ошибка: {str(e)}", reply_markup=get_back_keyboard())
        await callback.answer()

@router.callback_query(F.data == "admin_orders_manage")
async def admin_orders_manage(callback: CallbackQuery):
    """Меню управления заказами"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    await callback.message.answer("📦 Управление заказами\n\nВыберите действие:", reply_markup=get_admin_orders_keyboard())
    await callback.answer()

# ========== УДАЛЕНИЕ ЗАКАЗА (существующая логика) ==========

@router.callback_query(F.data == "admin_delete_order")
async def delete_order_start(callback: CallbackQuery, state: FSMContext):
    """Начало удаления заказа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    await callback.message.answer(
        "❌ Удаление заказа\n\nВведите ID заказа для удаления:",
        reply_markup=get_admin_cancel_keyboard()
    )
    await state.set_state(AdminStates.deleting_order)
    await callback.answer()

@router.message(AdminStates.deleting_order)
async def delete_order_process(message: Message, state: FSMContext, db: database.Database):
    """Обработка ID заказа для удаления"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    try:
        order_id = int(message.text.strip())
    except ValueError:
        await message.answer(
            "❌ Неверный формат ID. Введите числовой ID заказа:",
            reply_markup=get_admin_cancel_keyboard()
        )
        return
    order = db.get_order(order_id)
    if not order:
        await message.answer(
            f"❌ Заказ #{order_id} не найден.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    user = db.get_user(order['user_id'])
    username = f"@{user['username']}" if user and user['username'] else "без username"
    first_name = user['first_name'] if user else "Неизвестный"
    device_names = {
        "macbook": "MacBook",
        "phone": "Телефон",
        "windows": "Windows"
    }
    device = device_names.get(order['device_type'], order['device_type'])
    purchase_date = format_date_for_display(
        order['order_date'],
        order['months_count'],
        order['expiration_date']
    )
    expire_info = ""
    if order['expiration_date']:
        formatted_expire = format_expiration_date(order['expiration_date'])
        if formatted_expire:
            expire_info = f"\n   ⏰ Истекает: {formatted_expire}"
    confirm_text = (
        f"⚠️ **Подтвердите удаление заказа:**\n\n"
        f"{first_name} {username}\n"
        f"   🆔 ID: {order['user_id']}\n"
        f"   📱 Устройство: {device}\n"
        f"   📅 Месяцев: {order['months_count']}\n"
        f"   💰 Сумма: {order['amount']} руб.\n"
        f"   📅 Дата оплаты: {purchase_date}{expire_info}\n"
        f"   🆔 Заказ: #{order_id}\n\n"
        f"Для подтверждения отправьте: `ДА, УДАЛИТЬ #{order_id}`"
    )
    await message.answer(confirm_text, parse_mode="Markdown", reply_markup=get_admin_cancel_keyboard())
    await state.update_data(order_id_to_delete=order_id)
    await state.set_state(AdminStates.deleting_order_confirm)

@router.message(AdminStates.deleting_order_confirm)
async def delete_order_confirm(message: Message, state: FSMContext, db: database.Database):
    """Подтверждение удаления заказа"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    user_data = await state.get_data()
    order_id = user_data.get('order_id_to_delete')
    if not order_id:
        await message.answer("❌ Ошибка: ID заказа не найден.", reply_markup=get_admin_orders_keyboard())
        await state.clear()
        return
    confirmation_text = message.text.strip().upper()
    expected_text = f"ДА, УДАЛИТЬ #{order_id}"
    if confirmation_text == expected_text.upper():
        # Удаляем все связанные заказы из БД (по xui_client_uuid) + XUI клиента
        success, result_message, xui_uuid, xui_inbound_id = db.delete_order(order_id)
        if success:
            xui_deleted = False
            if xui_uuid and xui_inbound_id:
                try:
                    xui_deleted = xui_service.delete_client(xui_inbound_id, xui_uuid)
                    print(f"{'✅' if xui_deleted else '⚠️'} XUI delete_client: {xui_uuid[:8]}...")
                except Exception as e:
                    print(f"⚠️ Ошибка удаления клиента из XUI: {e}")
            xui_note = "" if xui_deleted else "\n⚠️ Не удалось удалить из 3x-ui (возможно уже удалён)"
            await message.answer(f"✅ {result_message}{xui_note}", reply_markup=get_admin_orders_keyboard())
        else:
            await message.answer(f"❌ {result_message}", reply_markup=get_admin_orders_keyboard())
    else:
        await message.answer("❌ Удаление отменено. Неверное подтверждение.", reply_markup=get_admin_orders_keyboard())
    await state.clear()

# ========== ДОБАВЛЕНИЕ ЗАКАЗА ==========

@router.callback_query(F.data == "admin_add_order")
async def add_order_start(callback: CallbackQuery, state: FSMContext):
    """Начало добавления заказа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await callback.message.answer(
        "➕ Добавление заказа\n\n"
        "Введите username пользователя (с @ или без) или его user_id:",
        reply_markup=get_admin_cancel_keyboard()
    )
    
    await state.set_state(AdminStates.adding_order_username)
    await callback.answer()

@router.message(AdminStates.adding_order_username)
async def add_order_username(message: Message, state: FSMContext, db: database.Database):
    """Обработка username для добавления заказа"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    
    search_term = message.text.strip()
    
    # Ищем пользователя
    user = db.find_user_by_username_or_id(search_term)
    
    if not user:
        # Если пользователь не найден, предлагаем создать нового
        await state.update_data(new_user_search=search_term)
        
        # Пробуем определить, это username или ID
        if search_term.startswith('@'):
            suggested_username = search_term[1:]
            suggested_user_id = None
        else:
            try:
                suggested_user_id = int(search_term)
                suggested_username = search_term
            except ValueError:
                suggested_user_id = None
                suggested_username = search_term
        
        await message.answer(
            f"👤 Пользователь не найден.\n\n"
            f"Создать нового пользователя?\n"
            f"Username: @{suggested_username if suggested_username else 'unknown'}\n"
            f"User ID: {suggested_user_id if suggested_user_id else 'не определен'}\n\n"
            f"Введите имя пользователя (например, 'Андрей'):",
            reply_markup=get_admin_cancel_keyboard()
        )
        
        await state.update_data(
            suggested_username=suggested_username,
            suggested_user_id=suggested_user_id
        )
        # Оставляем в том же состоянии для ввода имени
        return
    
    # Пользователь найден - ВАЖНО: сохраняем ВСЕ данные
    await state.update_data(
        user_id=user['user_id'],
        username=user['username'],
        first_name=user['first_name'],
        existing_user=True
    )
    
    print(f"✅ Найден пользователь: ID={user['user_id']}, username={user['username']}, name={user['first_name']}")
    
    await message.answer(
        f"✅ Найден пользователь:\n"
        f"👤 {user['first_name']} @{user['username']}\n"
        f"🆔 ID: {user['user_id']}\n"
        f"📦 Заказов: {user.get('order_count', 0)}\n\n"
        f"Выберите устройство:",
        reply_markup=get_device_keyboard_admin()
    )
    
    await state.set_state(AdminStates.adding_order_device)

@router.callback_query(F.data.startswith("admin_device_"), AdminStates.adding_order_device)
async def add_order_device(callback: CallbackQuery, state: FSMContext):
    """Выбор устройства для нового заказа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    device = callback.data.split("_")[2]  # macbook, phone, windows
    
    device_names = {
        "macbook": "MacBook",
        "phone": "Телефон",
        "windows": "Windows"
    }
    
    await state.update_data(device_type=device)
    
    await callback.message.answer(
        f"📱 Устройство: {device_names.get(device, device)}\n\n"
        f"Выберите количество месяцев:",
        reply_markup=get_months_keyboard_admin()
    )
    
    await state.set_state(AdminStates.adding_order_months)
    await callback.answer()

@router.callback_query(F.data.startswith("admin_months_"), AdminStates.adding_order_months)
async def add_order_months(callback: CallbackQuery, state: FSMContext):
    """Выбор месяцев для нового заказа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    months_count = int(callback.data.split("_")[2])
    
    from config import Config
    amount = months_count * Config.PRICE_PER_MONTH
    
    await state.update_data(months_count=months_count)
    
    await callback.message.answer(
        f"📅 Месяцев: {months_count}\n"
        f"💰 Сумма: {amount} руб.\n\n"
        f"Введите дату оплаты (формат: ДД.ММ.ГГГГ ЧЧ:ММ)\n"
        f"Например: 10.01.2026 14:02\n"
        f"Или отправьте 'сейчас' для текущей даты:",
        reply_markup=get_admin_cancel_keyboard()
    )
    
    await state.set_state(AdminStates.adding_order_date)
    await callback.answer()

@router.message(AdminStates.adding_order_date)
async def add_order_date(message: Message, state: FSMContext):
    """Ввод даты оплаты"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    
    date_input = message.text.strip().lower()
    
    if date_input == 'сейчас':
        order_date = datetime.now().strftime("%d.%m.%Y %H:%M")
    else:
        # Проверяем формат даты
        try:
            datetime.strptime(date_input, "%d.%m.%Y %H:%M")
            order_date = date_input
        except ValueError:
            await message.answer(
                "❌ Неверный формат даты. Используйте: ДД.ММ.ГГГГ ЧЧ:ММ\n"
                "Например: 10.01.2026 14:02\n"
                "Или отправьте 'сейчас' для текущей даты:",
                reply_markup=get_admin_cancel_keyboard()
            )
            return
    
    # ВАЖНО: Сохраняем order_date
    await state.update_data(order_date=order_date)
    
    user_data = await state.get_data()
    months_count = user_data.get('months_count', 1)
    
    # Рассчитываем дату окончания по умолчанию
    try:
        order_date_obj = datetime.strptime(order_date, "%d.%m.%Y %H:%M")
        default_expire = (order_date_obj + timedelta(days=30*months_count)).strftime("%d.%m.%Y")
    except:
        default_expire = datetime.now().strftime("%d.%m.%Y")
    
    await message.answer(
        f"📅 Дата оплаты: {order_date}\n\n"
        f"Введите дату окончания (формат: ДД.ММ.ГГГГ)\n"
        f"Например: 09.02.2026\n"
        f"Или отправьте 'авто' для автоматического расчета ({default_expire}):",
        reply_markup=get_admin_cancel_keyboard()
    )
    
    await state.set_state(AdminStates.adding_order_expire)
    await state.update_data(default_expire=default_expire)
    print(f"✅ Сохранена дата оплаты: {order_date}, default_expire: {default_expire}")

@router.message(AdminStates.adding_order_confirm)
async def add_order_confirm(message: Message, state: FSMContext, db: database.Database):
    """Подтверждение и создание заказа"""
    print(f"🔄 Получено подтверждение: '{message.text}'")
    
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    
    # Получаем ВСЕ данные состояния для отладки
    user_data = await state.get_data()
    print(f"📊 Все данные состояния перед созданием: {user_data}")
    
    # Убираем верхний регистр для сравнения
    if message.text.strip().upper() != "ДА, СОЗДАТЬ":
        await message.answer(
            "❌ Создание отменено.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    
    confirm_data = user_data.get('confirm_data')
    
    if not confirm_data:
        print(f"❌ Ошибка: confirm_data не найден в состоянии!")
        print(f"❌ Все ключи в состоянии: {list(user_data.keys())}")
        await message.answer(
            "❌ Ошибка: данные не найдены. Начните заново.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    
    print(f"✅ Данные для создания заказа: {confirm_data}")
    
    # Создаем заказ
    order_id, result_message = db.create_order_manual(
        user_id=confirm_data['user_id'],
        username=confirm_data['username'],
        first_name=confirm_data['first_name'],
        device_type=confirm_data['device_type'],
        months_count=confirm_data['months_count'],
        order_date_str=confirm_data['order_date'],
        expire_date_str=confirm_data['expire_date'],
        admin_id=confirm_data['admin_id']
    )
    
    if order_id:
        device_names = {
            "macbook": "MacBook",
            "phone": "Телефон",
            "windows": "Windows"
        }
        device = device_names.get(confirm_data['device_type'], confirm_data['device_type'])
        
        username_display = f"@{confirm_data['username']}" if confirm_data['username'] else "(без username)"
        success_text = (
            f"✅ Заказ успешно создан!\n\n"
            f"{confirm_data['first_name']} {username_display}\n"
            f"   🆔 ID: {confirm_data['user_id']}\n"
            f"   📱 Устройство: {device}\n"
            f"   📅 Месяцев: {confirm_data['months_count']}\n"
            f"   💰 Сумма: {confirm_data['months_count'] * 50} руб.\n"
            f"   📅 Дата оплаты: {confirm_data['order_date']}\n"
            f"   ⏰ Истекает: {confirm_data['expire_date']}\n"
            f"   🆔 Заказ: #{order_id}"
        )
        
        await message.answer(
            success_text,
            parse_mode=None,
            reply_markup=get_admin_orders_keyboard()
        )
    else:
        await message.answer(
            f"❌ {result_message}",
            reply_markup=get_admin_orders_keyboard()
        )
    
    await state.clear()

@router.message(AdminStates.adding_order_expire)
async def add_order_expire(message: Message, state: FSMContext, db: database.Database):
    """Ввод даты окончания - ПОЛНАЯ РАБОЧАЯ ВЕРСИЯ"""
    print(f"🔄 Обработка даты окончания: '{message.text}'")
    
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    
    expire_input = message.text.strip().lower()
    user_data = await state.get_data()
    
    print(f"📝 Ввод: '{expire_input}', Данные состояния: {user_data}")
    
    if expire_input == 'авто':
        expire_date = user_data.get('default_expire')
        print(f"✅ Автоматическая дата: {expire_date}")
    else:
        try:
            # Проверяем дату
            datetime.strptime(expire_input, "%d.%m.%Y")
            expire_date = expire_input
            print(f"✅ Ручная дата: {expire_date}")
        except ValueError:
            print(f"❌ Неверный формат даты: {expire_input}")
            await message.answer(
                "❌ Неверный формат даты. Используйте: ДД.ММ.ГГГГ\n"
                "Например: 09.02.2026\n"
                "Или отправьте 'авто' для автоматического расчета:",
                reply_markup=get_admin_cancel_keyboard()
            )
            return
    
    if not expire_date:
        print(f"❌ Ошибка: expire_date пустая!")
        await message.answer(
            "❌ Ошибка: не удалось определить дату окончания.",
            reply_markup=get_admin_cancel_keyboard()
        )
        return
    
    # Получаем ВСЕ данные из состояния
    user_id = user_data.get('user_id')
    username = user_data.get('username')
    first_name = user_data.get('first_name')
    device_type = user_data.get('device_type')
    months_count = user_data.get('months_count')
    order_date = user_data.get('order_date')
    
    print(f"📊 Собранные данные для заказа:")
    print(f"  👤 user_id: {user_id}")
    print(f"  👤 username: {username}")
    print(f"  👤 first_name: {first_name}")
    print(f"  📱 device_type: {device_type}")
    print(f"  📅 months_count: {months_count}")
    print(f"  📅 order_date: {order_date}")
    print(f"  ⏰ expire_date: {expire_date}")
    
    # Проверяем, что все обязательные поля есть
    required_fields = ['user_id', 'first_name', 'device_type', 'months_count', 'order_date']
    optional_fields = ['username']
    missing_fields = []
    
    for field in required_fields:
        if not user_data.get(field):
            missing_fields.append(field)
    
    if missing_fields:
        print(f"❌ Отсутствуют обязательные поля: {missing_fields}")
        await message.answer(
            f"❌ Ошибка: отсутствуют данные: {', '.join(missing_fields)}\n"
            f"Начните процесс добавления заказа заново.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    
    username = user_data.get('username') or ''
    
    # Сохраняем ВСЕ данные для подтверждения
    await state.update_data(
        expire_date=expire_date,
        confirm_data={
            'user_id': user_id,
            'username': username,
            'first_name': first_name,
            'device_type': device_type,
            'months_count': months_count,
            'order_date': order_date,
            'expire_date': expire_date,
            'admin_id': message.from_user.id
        }
    )
    
    device_names = {
        "macbook": "MacBook",
        "phone": "Телефон",
        "windows": "Windows"
    }
    
    from config import Config
    amount = months_count * Config.PRICE_PER_MONTH
    
    # Показываем подтверждение с ВСЕМИ данными
    username_display = f"@{username}" if username else "(без username)"
    confirm_text = (
        f"⚠️ Подтвердите создание заказа:\n\n"
        f"{first_name} {username_display}\n"
        f"   🆔 ID: {user_id}\n"
        f"   📱 Устройство: {device_names.get(device_type, device_type)}\n"
        f"   📅 Месяцев: {months_count}\n"
        f"   💰 Сумма: {amount} руб.\n"
        f"   📅 Дата оплаты: {order_date}\n"
        f"   ⏰ Истекает: {expire_date}\n\n"
        f"Для подтверждения отправьте: ДА, СОЗДАТЬ"
    )
    
    await message.answer(
        confirm_text,
        parse_mode=None,
        reply_markup=get_admin_cancel_keyboard()
    )
    
    # Переходим в состояние подтверждения
    await state.set_state(AdminStates.adding_order_confirm)
    print(f"✅ Состояние обновлено, переход в adding_order_confirm с полными данными")

@router.message(AdminStates.adding_order_confirm)
async def add_order_confirm(message: Message, state: FSMContext, db: database.Database):
    """Подтверждение и создание заказа"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ У вас нет прав администратора.")
        await state.clear()
        return
    
    if message.text.strip().upper() != "ДА, СОЗДАТЬ":
        await message.answer(
            "❌ Создание отменено.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    
    user_data = await state.get_data()
    confirm_data = user_data.get('confirm_data')
    
    if not confirm_data:
        await message.answer(
            "❌ Ошибка: данные не найдены.",
            reply_markup=get_admin_orders_keyboard()
        )
        await state.clear()
        return
    
    # Создаем заказ
    order_id, result_message = db.create_order_manual(
        user_id=confirm_data['user_id'],
        username=confirm_data['username'],
        first_name=confirm_data['first_name'],
        device_type=confirm_data['device_type'],
        months_count=confirm_data['months_count'],
        order_date_str=confirm_data['order_date'],
        expire_date_str=confirm_data['expire_date'],
        admin_id=confirm_data['admin_id']
    )
    
    if order_id:
        device_names = {
            "macbook": "MacBook",
            "phone": "Телефон",
            "windows": "Windows"
        }
        device = device_names.get(confirm_data['device_type'], confirm_data['device_type'])
        
        username_display = f"@{confirm_data['username']}" if confirm_data['username'] else "(без username)"
        success_text = (
            f"✅ Заказ успешно создан!\n\n"
            f"{confirm_data['first_name']} {username_display}\n"
            f"   🆔 ID: {confirm_data['user_id']}\n"
            f"   📱 Устройство: {device}\n"
            f"   📅 Месяцев: {confirm_data['months_count']}\n"
            f"   💰 Сумма: {confirm_data['months_count'] * 50} руб.\n"
            f"   📅 Дата оплаты: {confirm_data['order_date']}\n"
            f"   ⏰ Истекает: {confirm_data['expire_date']}\n"
            f"   🆔 Заказ: #{order_id}"
        )
                
        await message.answer(
            success_text,
            reply_markup=get_admin_orders_keyboard()
        )
    else:
        await message.answer(
            f"❌ {result_message}",
            reply_markup=get_admin_orders_keyboard()
        )
    
    await state.clear()

# ========== КРИТИЧНО ВАЖНО: ОБРАБОТКА ВРЕМЕННЫХ ПЛАТЕЖЕЙ ==========

@router.callback_query(F.data.startswith("reject_temp_"))
async def reject_temp_payment(callback: CallbackQuery, db: database.Database, bot):
    """Отклонение временного платежа - НОВЫЙ ОБРАБОТЧИК"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    try:
        # Получаем temp_id из callback_data: reject_temp_123
        temp_id = int(callback.data.split("_")[2])
        
        print(f"🔄 Обработка отклонения временного платежа #{temp_id}")
        
        if temp_id not in pending_payments:
            await callback.answer("❌ Платеж уже обработан или не найден")
            return
        
        payment_data = pending_payments[temp_id]
        print(f"📦 Данные платежа: {payment_data}")
        
        # Получаем пользователя
        user = db.get_user(payment_data['user_id'])
        
        # Удаляем из временного хранилища (НЕ СОЗДАЕМ В БД!)
        del pending_payments[temp_id]
        
        if user:
            # Уведомляем пользователя об отклонении
            await bot.send_message(
                chat_id=user['user_id'],
                text=Config.MESSAGES["order_rejected"]
            )
            print(f"✅ Пользователь {user['user_id']} уведомлен об отклонении")
        
        # Обновляем сообщение админу
        try:
            await callback.message.edit_caption(
                caption=f"{callback.message.caption}\n\n❌ Отклонено администратором"
            )
        except:
            try:
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n❌ Отклонено администратором"
                )
            except:
                pass
        
        await callback.answer("❌ Платеж отклонен")
        
    except Exception as e:
        print(f"❌ Ошибка в reject_temp_payment: {e}")
        import traceback
        traceback.print_exc()
        await callback.answer("❌ Ошибка обработки")

@router.callback_query(F.data.startswith("send_vpn_temp_"))
async def send_vpn_data_from_temp(callback: CallbackQuery, state: FSMContext, db: database.Database, bot):
    """Начало отправки VPN данных для временного платежа - НОВЫЙ ОБРАБОТЧИК"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    try:
        # Получаем temp_id из callback_data: send_vpn_temp_123
        temp_id = int(callback.data.split("_")[3])
        
        print(f"🔄 Обработка подтверждения временного платежа #{temp_id}")
        
        if temp_id not in pending_payments:
            await callback.answer("❌ Платеж уже обработан или не найден")
            return
        
        payment_data = pending_payments[temp_id]
        print(f"📦 Данные платежа для создания заказа: {payment_data}")
        
        # 1. СОЗДАЕМ ЗАКАЗ В БД СРАЗУ при нажатии кнопки
        order_id = db.create_approved_order(
            user_id=payment_data['user_id'],
            device_type=payment_data['device_type'],
            months_count=payment_data['months_count'],
            screenshot_file_id=payment_data['screenshot_file_id'],
            admin_id=callback.from_user.id
        )
        
        if not order_id:
            await callback.answer("❌ Ошибка при создании заказа в БД")
            return
        
        print(f"✅ Создан заказ #{order_id} в БД")
        
        # 2. Удаляем из временного хранилища
        del pending_payments[temp_id]
        
        # 3. Сохраняем данные для отправки VPN
        await state.update_data(
            order_id=order_id,
            user_id=payment_data['user_id']
        )
        
        # 4. Обновляем сообщение админу
        try:
            await callback.message.edit_caption(
                caption=f"{callback.message.caption}\n\n✅ Заказ создан (#{order_id})\n📝 Отправьте VPN данные:"
            )
        except:
            try:
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n✅ Заказ создан (#{order_id})\n📝 Отправьте VPN данные:"
                )
            except:
                pass
        
        # 5. Просим админа отправить VPN данные
        await callback.message.answer(
            f"📝 Отправьте данные VPN для заказа #{order_id}:\n"
            f"(текст, фото или файл - пользователь получит то же самое)",
            reply_markup=get_back_keyboard()
        )
        
        # 6. Переводим админа в состояние отправки VPN данных
        await state.set_state(AdminStates.sending_vpn_data)
        await callback.answer("✅ Заказ создан! Отправьте VPN данные")
        
    except Exception as e:
        print(f"❌ Ошибка в send_vpn_data_from_temp: {e}")
        import traceback
        traceback.print_exc()
        await callback.answer("❌ Ошибка обработки")

@router.message(AdminStates.sending_vpn_data)
async def receive_vpn_data(message: Message, state: FSMContext, db: database.Database, bot):
    """Получение VPN данных от админа и отправка пользователю"""
    user_data = await state.get_data()
    order_id = user_data.get("order_id")
    user_id = user_data.get("user_id")
    
    print(f"🔄 Получение VPN данных для заказа #{order_id}, пользователь {user_id}")
    
    if not order_id or not user_id:
        await message.answer(
            "❌ Ошибка: не найден ID заказа или пользователя",
            reply_markup=get_admin_keyboard()
        )
        await state.clear()
        return
    
    # Получаем информацию о пользователе
    user = db.get_user(user_id)
    if not user:
        await message.answer(
            "❌ Ошибка: пользователь не найден",
            reply_markup=get_admin_keyboard()
        )
        await state.clear()
        return
    
    print(f"👤 Найден пользователь: {user['first_name']} @{user['username']}")
    
    # Отправляем данные пользователю (ТАК ЖЕ, как получили от админа)
    try:
        if message.text:
            # 1. Текстовые данные
            await bot.send_message(
                chat_id=user['user_id'],
                text=f"✅ Ваш заказ #{order_id} подтвержден!\n\n🔐 Данные для подключения к VPN:\n\n{message.text}"
            )
            print(f"✅ Текстовые VPN данные отправлены пользователю {user['user_id']}")
            
        elif message.photo:
            # 2. Фото с данными
            await bot.send_photo(
                chat_id=user['user_id'],
                photo=message.photo[-1].file_id,
                caption=f"✅ Ваш заказ #{order_id} подтвержден!\n\n🔐 Данные для подключения к VPN"
            )
            print(f"✅ Фото с VPN данными отправлено пользователю {user['user_id']}")
            
        elif message.document:
            # 3. Файл с конфигурацией
            await bot.send_document(
                chat_id=user['user_id'],
                document=message.document.file_id,
                caption=f"✅ Ваш заказ #{order_id} подтвержден!\n\n🔐 Файл конфигурации VPN"
            )
            print(f"✅ Файл с VPN данными отправлен пользователю {user['user_id']}")
        else:
            await message.answer(
                "❌ Неподдерживаемый тип данных. Отправьте текст, фото или файл.",
                reply_markup=get_back_keyboard()
            )
            return
        
        # Уведомляем админа об успехе
        await message.answer(
            f"✅ Данные VPN отправлены пользователю @{user['username'] or user['first_name']}.\n"
            f"Статус заказа #{order_id} обновлен на 'подтвержден'.",
            reply_markup=get_admin_keyboard()
        )
        
        # Дополнительная информация о заказе
        order = db.get_order(order_id)
        if order:
            device_names = {
                "macbook": "MacBook",
                "phone": "Телефон",
                "windows": "Windows"
            }
            device = device_names.get(order['device_type'], order['device_type'])
            
            await message.answer(
                f"📋 Информация о заказе #{order_id}:\n"
                f"👤 Пользователь: {user['first_name']} @{user['username']}\n"
                f"📱 Устройство: {device}\n"
                f"📅 Месяцев: {order['months_count']}\n"
                f"💰 Сумма: {order['amount']} руб.\n"
                f"✅ Статус: подтвержден",
                reply_markup=get_admin_keyboard()
            )
        
    except Exception as e:
        print(f"❌ Ошибка при отправке данных: {e}")
        await message.answer(
            f"❌ Ошибка при отправке данных: {e}",
            reply_markup=get_admin_keyboard()
        )
    
    await state.clear()

# ========== ОБРАБОТКА DB-ПЛАТЕЖЕЙ (заказы сохранены в БД) ==========

@router.callback_query(F.data.startswith("reject_db_"))
async def reject_db_payment(callback: CallbackQuery, db: database.Database, bot):
    """Отклонение платежа из БД"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return

    try:
        order_id = int(callback.data.split("_")[2])
        order = db.get_pending_order(order_id)

        if not order:
            await callback.answer("❌ Заказ уже обработан или не найден")
            return

        db.reject_pending_order(order_id)

        user = db.get_user(order['tg_user_id'])
        if user:
            await bot.send_message(
                chat_id=user['user_id'],
                text=Config.MESSAGES["order_rejected"]
            )

        try:
            await callback.message.edit_caption(
                caption=f"{callback.message.caption}\n\n❌ Отклонено администратором"
            )
        except:
            try:
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n❌ Отклонено администратором"
                )
            except:
                pass

        await callback.answer("❌ Платеж отклонен")

    except Exception as e:
        print(f"❌ Ошибка в reject_db_payment: {e}")
        import traceback
        traceback.print_exc()
        await callback.answer("❌ Ошибка обработки")


@router.callback_query(F.data.startswith("send_vpn_db_"))
async def send_vpn_data_from_db(callback: CallbackQuery, db: database.Database, bot):
    """Автоматическое создание VPN-ключа через 3x-ui и отправка пользователю"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return

    try:
        order_id = int(callback.data.split("_")[3])
        order = db.get_pending_order(order_id)

        if not order:
            await callback.answer("❌ Заказ уже обработан или не найден")
            return

        await callback.answer("⏳ Создаю подключение...")

        tg_user_id = order.get("tg_user_id")
        tg_username = order.get("tg_username")
        months = order["months_count"]
        device_type = order["device_type"]

        # Проверяем, есть ли уже активная подписка на это устройство
        existing = db.get_active_order_for_device(tg_user_id, tg_username, device_type)
        is_renewal = existing is not None

        if is_renewal:
            current_expiry = existing["expiration_date"]
            if isinstance(current_expiry, str):
                current_expiry = datetime.fromisoformat(current_expiry.replace("Z", "+00:00").split("+")[0])
            ok, expire_date = xui_service.extend_client_expiry(
                existing["xui_inbound_id"], existing["xui_client_uuid"], months, current_expiry
            )
            if not ok:
                raise Exception("Не удалось продлить клиента в 3x-ui")
            vpn_key = existing["vpn_key"]
            xui_uuid = existing["xui_client_uuid"]
            xui_inbound_id = existing["xui_inbound_id"]
            conn = db.get_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE orders SET expiration_date = %s WHERE id = %s", (expire_date, existing["id"]))
            conn.commit()
            conn.close()
            print(f"✅ Заказ #{order_id} — продление подписки, ключ прежний")
        else:
            label = f"{tg_username or order_id}-{device_type}-{order_id}"
            xui_data = xui_service.create_client(label, months)
            expire_date = datetime.now() + timedelta(days=30 * months)
            vpn_key = xui_data["vless_key"]
            xui_uuid = xui_data["uuid"]
            xui_inbound_id = xui_data["inbound_id"]
            print(f"✅ Заказ #{order_id} одобрен, новый VPN-ключ создан")

        # Сохраняем в БД
        success = db.approve_pending_order(
            order_id,
            admin_id=callback.from_user.id,
            vpn_key=vpn_key,
            xui_client_uuid=xui_uuid,
            xui_inbound_id=xui_inbound_id,
            expire_date=expire_date,
        )
        if not success:
            await callback.message.answer("❌ Ошибка при обновлении заказа в БД")
            return

        instructions_map = {
            "macbook": "1. Скачайте V2BOX из App Store\n2. Скопируйте ключ ниже → в V2BOX нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "iphone":  "1. Скачайте V2BOX из App Store\n2. Скачайте V2BOX из App Store\n2. Скопируйте ключ ниже → в V2BOX нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "phone":   "1. Скачайте V2RayTUN из App Store / Google Play\n2. Скопируйте ключ ниже → в V2RayTUN нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "android": "1. Скачайте V2RayTUN из Google Play\n2. Скопируйте ключ ниже → в V2RayTUN нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "windows": "1. Скачайте Hiddify с hiddify.com\n2. Скопируйте ключ → в Hiddify «Добавить из буфера обмена»\n3. Нажмите «Подключиться»",
        }
        instructions = instructions_map.get(device_type, "")
        expires_str = expire_date.strftime("%d.%m.%Y")
        renewal_note = "🔄 <b>Подписка продлена</b> — ключ подключения остался прежним.\n\n" if is_renewal else ""

        user_text = (
            f"✅ <b>Ваш заказ #{order_id} одобрен!</b>\n\n"
            f"{renewal_note}"
            f"📅 Подписка до: <b>{expires_str}</b>\n\n"
            f"🔑 <b>Ключ подключения:</b>\n<code>{vpn_key}</code>\n\n"
            f"📋 <b>Инструкция:</b>\n{instructions}\n\n"
            f"🔔 За 3 дня до окончания придёт напоминание."
        )

        user_tg_id = tg_user_id
        sent = False
        if user_tg_id:
            try:
                await bot.send_message(chat_id=user_tg_id, text=user_text, parse_mode="HTML")
                sent = True
            except Exception as e:
                print(f"[TG notify by id] {e}")
        if not sent and tg_username:
            try:
                await bot.send_message(chat_id=f"@{tg_username}", text=user_text, parse_mode="HTML")
                sent = True
            except Exception as e:
                print(f"[TG notify by username] {e}")

        # Обновляем сообщение со скриншотом у админа
        try:
            await callback.message.edit_caption(
                caption=f"{callback.message.caption}\n\n✅ Одобрено — ключ отправлен пользователю"
            )
        except:
            try:
                await callback.message.edit_text(
                    text=f"{callback.message.text}\n\n✅ Одобрено — ключ отправлен пользователю"
                )
            except:
                pass

        notify_status = "отправлен пользователю" if sent else "⚠️ не удалось отправить (проверьте username)"
        await callback.message.answer(
            f"✅ <b>Заказ #{order_id} одобрен!</b>\n\n"
            f"👤 @{tg_username or '—'}\n"
            f"📅 Подписка до: <b>{expires_str}</b>\n"
            f"🔑 Ключ соз��ан в 3x-ui и {notify_status}.",
            parse_mode="HTML",
            reply_markup=get_admin_keyboard()
        )

    except Exception as e:
        print(f"❌ Ошибка в send_vpn_data_from_db: {e}")
        import traceback
        traceback.print_exc()
        await callback.message.answer(f"❌ Ошибка создания подключения: {e}", reply_markup=get_admin_keyboard())


# ========== ОБРАБОТКА КНОПКИ НАЗАД ==========

@router.callback_query(F.data == "admin_back", AdminStates.deleting_order)
@router.callback_query(F.data == "admin_back", AdminStates.deleting_order_confirm)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_username)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_device)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_months)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_date)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_expire)
@router.callback_query(F.data == "admin_back", AdminStates.adding_order_confirm)
@router.callback_query(F.data == "admin_back", AdminStates.sending_vpn_data)
async def admin_back_from_states(callback: CallbackQuery, state: FSMContext):
    """Возврат из состояний админа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await state.clear()
    await callback.message.answer(
        "👨‍💼 Панель администратора\n\nВыберите действие:",
        reply_markup=get_admin_keyboard()
    )
    await callback.answer()

@router.callback_query(F.data == "admin_back")
async def admin_back(callback: CallbackQuery):
    """Возврат в главное меню админа"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await callback.message.answer(
        "👨‍💼 Панель администратора\n\nВыберите действие:",
        reply_markup=get_admin_keyboard()
    )
    await callback.answer()
    
