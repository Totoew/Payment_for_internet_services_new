from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from datetime import datetime, timedelta
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import Config
import database
import keyboards
import states

# Создаем роутер
router = Router()

# Временное хранилище для ожидающих оплат - ОСТАВЛЯЕМ ЗДЕСЬ
pending_payments = {}

def generate_temp_id(user_id: int) -> str:
    """Генерация временного ID для оплаты"""
    return f"temp_{user_id}_{datetime.now().timestamp()}"

def is_admin(user_id: int, username: str = None) -> bool:
    """Проверка прав администратора"""
    if user_id in Config.ADMIN_IDS:
        return True
    if username and username in Config.ADMIN_USERNAMES:
        return True
    return False

# ========== СТАРТ И НАВИГАЦИЯ ==========

@router.message(Command("start"))
async def cmd_start(message: Message, db: database.Database):
    """Обработчик команды /start"""
    db.add_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )
    
    if is_admin(message.from_user.id, message.from_user.username):
        await message.answer(
            "👨‍💼 Вы администратор!\n\nВыберите действие:",
            reply_markup=keyboards.get_admin_keyboard()
        )
    else:
        await message.answer(
            Config.MESSAGES["welcome"],
            reply_markup=keyboards.get_main_keyboard()
        )

@router.callback_query(F.data == "main_menu")
async def main_menu(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    await state.clear()
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.message.answer(
            "👨‍💼 Вы администратор!\n\nВыберите действие:",
            reply_markup=keyboards.get_admin_keyboard()
        )
    else:
        await callback.message.answer(
            Config.MESSAGES["welcome"],
            reply_markup=keyboards.get_main_keyboard()
        )
    await callback.answer()

@router.callback_query(F.data == "back_to_main")
async def back_to_main(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню из любого места"""
    await state.clear()
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.message.answer(
            "👨‍💼 Вы администратор!\n\nВыберите действие:",
            reply_markup=keyboards.get_admin_keyboard()
        )
    else:
        await callback.message.answer(
            Config.MESSAGES["welcome"],
            reply_markup=keyboards.get_main_keyboard()
        )
    await callback.answer()

@router.callback_query(F.data == "cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext):
    """Отмена действия"""
    await state.clear()
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.message.answer("❌ Действие отменено.", reply_markup=keyboards.get_admin_keyboard())
    else:
        await callback.message.answer("❌ Действие отменено.", reply_markup=keyboards.get_main_keyboard())
    await callback.answer()

# ========== ПОКУПКА УСЛУГ ==========

@router.callback_query(F.data == "buy_vpn")
async def buy_vpn(callback: CallbackQuery):
    """Кнопка покупки — отправляем ссылку на сайт"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    await callback.message.answer(
        "🛒 <b>Для оформления подписки перейдите на наш сайт:</b>\n\n"
        "🔗 http://148.253.210.27:8080\n\n"
        "На сайте выберите устройство, срок подписки и загрузите скриншот оплаты. "
        "После подтверждения вы получите ключ подключения здесь в боте.",
        reply_markup=keyboards.get_back_keyboard()
    )
    await callback.answer()

@router.callback_query(F.data.startswith("device_"), states.UserStates.choosing_device)
async def device_selected(callback: CallbackQuery, state: FSMContext):
    """Пользователь выбрал конкретное устройство"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    device = callback.data.split("_")[1]
    instruction = Config.INSTRUCTIONS.get(device, "Инструкция по настройке")
    await callback.message.answer(instruction)
    await state.update_data(device_type=device)
    await callback.message.answer("Готовы перейти к оплате?", reply_markup=keyboards.get_after_instruction_keyboard())
    await callback.answer()

@router.callback_query(F.data == "back_to_devices")
async def back_to_devices(callback: CallbackQuery, state: FSMContext):
    """Возврат к выбору устройства"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    await callback.message.answer(
        Config.MESSAGES["choose_device"],
        reply_markup=keyboards.get_device_keyboard()
    )
    await state.set_state(states.UserStates.choosing_device)
    await callback.answer()

@router.callback_query(F.data == "start_payment")
async def start_payment(callback: CallbackQuery, state: FSMContext):
    """Начало процесса оплаты"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    await callback.message.answer(
        Config.MESSAGES["choose_months"],
        reply_markup=keyboards.get_months_keyboard()
    )
    await state.set_state(states.UserStates.choosing_months)
    await callback.answer()

@router.callback_query(F.data.startswith("months_"), states.UserStates.choosing_months)
async def months_selected(callback: CallbackQuery, state: FSMContext):
    """Пользователь выбрал количество месяцев"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    months_count = int(callback.data.split("_")[1])
    await state.update_data(months_count=months_count)
    amount = months_count * Config.PRICE_PER_MONTH
    await callback.message.answer(
        f"📅 Вы выбрали: {months_count} месяц(ев)\n"
        f"💰 Сумма к оплате: {amount} руб.\n\n"
        "Перейдите к реквизитам для оплаты:",
        reply_markup=keyboards.get_after_months_keyboard()
    )
    await state.set_state(states.UserStates.showing_payment)
    await callback.answer()

@router.callback_query(F.data == "show_payment_details", states.UserStates.showing_payment)
async def show_payment_details(callback: CallbackQuery, state: FSMContext):
    """Показ реквизитов для оплаты"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    
    user_data = await state.get_data()
    device_type = user_data.get("device_type")
    months_count = user_data.get("months_count")
    
    if not device_type or not months_count:
        await callback.message.answer(
            "❌ Ошибка: данные не найдены. Начните заново.",
            reply_markup=keyboards.get_main_keyboard()
        )
        await state.clear()
        await callback.answer()
        return
    
    amount = months_count * Config.PRICE_PER_MONTH
    payment_text = Config.MESSAGES["payment_info"].format(amount, Config.CARD_NUMBER)
    
    await callback.message.answer(payment_text)
    await callback.message.answer(
        "📎 Отправьте скриншот чека/перевода (фото или файл):",
        reply_markup=keyboards.get_waiting_screenshot_keyboard()
    )
    
    await state.update_data(
        temp_device_type=device_type,
        temp_months_count=months_count
    )
    
    await state.set_state(states.UserStates.waiting_screenshot)
    await callback.answer()

@router.callback_query(F.data == "back_to_months")
async def back_to_months(callback: CallbackQuery, state: FSMContext):
    """Возврат к выбору месяцев"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    await callback.message.answer(
        Config.MESSAGES["choose_months"],
        reply_markup=keyboards.get_months_keyboard()
    )
    await state.set_state(states.UserStates.choosing_months)
    await callback.answer()

# ========== КРИТИЧНО ВАЖНО: ОБРАБОТКА СКРИНШОТА ==========

async def process_screenshot(message: Message, state: FSMContext, db: database.Database, bot, is_photo=True):
    """Обработка скриншота - ВАЖНО: СОЗДАЁМ КНОПКИ ПРАВИЛЬНО"""
    if is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ Администраторам недоступно", reply_markup=keyboards.get_admin_keyboard())
        await state.clear()
        return
    
    user_data = await state.get_data()
    
    # Получаем данные из состояния
    device_type = user_data.get("temp_device_type")
    months_count = user_data.get("temp_months_count")
    
    if not device_type or not months_count:
        device_type = user_data.get("device_type")
        months_count = user_data.get("months_count")
    
    if not device_type or not months_count:
        await message.answer(
            "❌ Не удалось обработать скриншот. Данные не найдены. Начните заново.",
            reply_markup=keyboards.get_main_keyboard()
        )
        await state.clear()
        return
    
    # Получаем file_id
    if is_photo:
        file_id = message.photo[-1].file_id
    else:
        file_id = message.document.file_id
    
    # Получаем информацию о пользователе (ЗАЩИТА ОТ ОШИБОК)
    user_id = message.from_user.id
    username = message.from_user.username or "без username"
    first_name = message.from_user.first_name or "Неизвестный"

    # Проверяем, есть ли пользователь в БД, если нет - добавляем
    user_in_db = db.get_user(user_id)
    if not user_in_db:
        print(f"⚠️ Пользователь {user_id} не найден в БД, добавляем...")
        db.add_user(user_id, username, first_name)

    # Сохраняем заказ в БД сразу (не теряется при перезапуске)
    temp_id = db.create_pending_order(
        user_id=user_id,
        username=username,
        first_name=first_name,
        device_type=device_type,
        months_count=months_count,
        screenshot_file_id=file_id,
    )

    if not temp_id:
        await message.answer("❌ Ошибка при сохранении заказа. Попробуйте ещё раз.", reply_markup=keyboards.get_main_keyboard())
        await state.clear()
        return

    print(f"✅ Pending-заказ #{temp_id} сохранён в БД для пользователя {user_id}")

    amount = months_count * Config.PRICE_PER_MONTH

    # Отправляем уведомление всем админам
    admin_ids = Config.ADMIN_IDS.copy()

    for admin_id in admin_ids:
        try:
            keyboard = InlineKeyboardBuilder()

            # Используем db_ prefix — заказ уже в БД, не теряется при перезапуске
            keyboard.add(InlineKeyboardButton(
                text="📝 Отправить VPN данные",
                callback_data=f"send_vpn_db_{temp_id}"
            ))
            keyboard.add(InlineKeyboardButton(
                text="❌ Отклонить",
                callback_data=f"reject_db_{temp_id}"
            ))
            keyboard.adjust(1)
            
            caption_text = Config.MESSAGES["admin_notification"].format(
                first_name,
                username,
                device_type,
                months_count,
                amount,
                temp_id
            )
            
            if is_photo:
                await bot.send_photo(
                    chat_id=admin_id,
                    photo=file_id,
                    caption=caption_text,
                    reply_markup=keyboard.as_markup()
                )
            else:
                await bot.send_document(
                    chat_id=admin_id,
                    document=file_id,
                    caption=caption_text,
                    reply_markup=keyboard.as_markup()
                )
            
            print(f"✅ Уведомление об оплате отправлено админу {admin_id}")
            
        except Exception as e:
            print(f"❌ Ошибка отправки админу {admin_id}: {e}")
            import traceback
            traceback.print_exc()
    
    # Уведомляем пользователя
    await message.answer(
        Config.MESSAGES["screenshot_received"],
        reply_markup=keyboards.get_main_keyboard()
    )
    
    # Очищаем состояние
    await state.clear()

@router.message(F.photo, states.UserStates.waiting_screenshot)
async def receive_screenshot_photo(message: Message, state: FSMContext, db: database.Database, bot):
    """Пользователь отправил скриншот как фото"""
    await process_screenshot(message, state, db, bot, is_photo=True)

@router.message(F.document, states.UserStates.waiting_screenshot)
async def receive_screenshot_file(message: Message, state: FSMContext, db: database.Database, bot):
    """Пользователь отправил скриншот как файл"""
    await process_screenshot(message, state, db, bot, is_photo=False)

# ========== ДРУГИЕ ФУНКЦИИ ==========

@router.callback_query(F.data == "my_orders")
async def show_my_orders(callback: CallbackQuery, db: database.Database):
    """Показ заказов пользователя"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    
    orders = db.get_user_orders(callback.from_user.id, callback.from_user.username)

    if not orders:
        await callback.message.answer(
            "У вас пока нет заказов.\n"
            "После оплаты и подтверждения администратором ключ появится здесь.",
            reply_markup=keyboards.get_back_keyboard()
        )
        await callback.answer()
        return

    device_names = {
        "macbook": "MacBook",
        "iphone": "iPhone",
        "phone": "Телефон",
        "android": "Android",
        "windows": "Windows",
    }

    text = "📋 Ваши заказы:\n\n"

    for i, order in enumerate(orders, 1):
        device = device_names.get(order['device_type'], order['device_type'])
        status = order.get('status', 'approved')

        if status == 'pending':
            text += (
                f"{i}. ⏳ <b>Ожидает подтверждения</b>\n"
                f"   📱 {device} — {order['months_count']} мес.\n"
                f"   💰 {order['amount']} руб.\n"
                f"   Оплата получена, администратор проверяет и скоро выдаст ключ.\n\n"
            )
            continue

        # Дата покупки
        purchase_date_str = ""
        if order['order_date'] and order['order_date'] != "None":
            try:
                order_date_str = order['order_date']
                if isinstance(order_date_str, str):
                    order_date_str = order_date_str.replace('Z', '+00:00')
                    try:
                        order_date = datetime.fromisoformat(order_date_str)
                        purchase_date_str = order_date.strftime("%d.%m.%Y %H:%M")
                    except:
                        try:
                            order_date = datetime.strptime(order_date_str[:19], "%Y-%m-%d %H:%M:%S")
                            purchase_date_str = order_date.strftime("%d.%m.%Y %H:%M")
                        except:
                            purchase_date_str = order_date_str[:16]
                else:
                    purchase_date_str = order_date_str.strftime("%d.%m.%Y %H:%M")
            except Exception as e:
                print(f"Ошибка форматирования даты покупки: {e}")

        if not purchase_date_str and order['expiration_date']:
            try:
                expire_date_str = order['expiration_date']
                if isinstance(expire_date_str, str):
                    expire_date_str = expire_date_str.replace('Z', '+00:00')
                    expire_date = datetime.fromisoformat(expire_date_str)
                else:
                    expire_date = expire_date_str
                purchase_date = expire_date - timedelta(days=30 * order['months_count'])
                purchase_date_str = purchase_date.strftime("%d.%m.%Y %H:%M")
            except Exception as e:
                print(f"Ошибка расчета даты покупки: {e}")

        if not purchase_date_str:
            purchase_date_str = "Дата не указана"

        expire_info = ""
        if order['expiration_date']:
            try:
                expire_date_str = order['expiration_date']
                if isinstance(expire_date_str, str):
                    expire_date_str = expire_date_str.replace('Z', '+00:00')
                    expire_date = datetime.fromisoformat(expire_date_str)
                else:
                    expire_date = expire_date_str
                expire_info = f"\n   ⏰ Действует до: {expire_date.strftime('%d.%m.%Y')}"
            except Exception as e:
                print(f"Ошибка форматирования даты окончания: {e}")

        text += f"{i}. ✅ {device} — {order['months_count']} мес.\n"
        text += f"   💰 {order['amount']} руб.\n"
        text += f"   📅 Приобретено: {purchase_date_str}{expire_info}\n\n"

    await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboards.get_back_keyboard())
    await callback.answer()

@router.callback_query(F.data == "help")
async def show_help(callback: CallbackQuery):
    """Показ помощи"""
    if is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Администраторам недоступно")
        return
    
    help_text = (
        "🆘 Помощь\n\n"
        "Как пользоваться ботом:\n"
        "1. Выберите ваше устройство\n"
        "2. Прочитайте инструкции по настройке\n"
        "3. Выберите количество месяцев\n"
        "4. Оплатите по указанным реквизитам\n"
        "5. Отправьте скриншот оплаты (фото или файл)\n"
        "6. Дождитесь данных VPN от администратора\n\n"
        "Для связи с поддержкой: @totoevv"
    )
    
    await callback.message.answer(help_text, reply_markup=keyboards.get_back_keyboard())
    await callback.answer()

# Тестовые команды оставляем
@router.message(Command("check_subs"))
async def check_subscriptions_status(message: Message, db: database.Database):
    """Проверка состояния подписок"""
    from datetime import datetime
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute('''
    SELECT o.id, o.user_id, o.device_type, o.expiration_date, o.status, 
           u.first_name, u.username
    FROM orders o
    LEFT JOIN users u ON o.user_id = u.user_id
    WHERE o.status = 'approved'
    ORDER BY o.expiration_date
    ''')
    orders = cursor.fetchall()
    conn.close()
    now = datetime.now()
    text = f"📊 Состояние подписок ({now.strftime('%d.%m.%Y %H:%M:%S')}):\n\n"
    if not orders:
        text += "Нет подтвержденных подписок."
    else:
        for order in orders:
            order_id, user_id, device_type, expiration_date, status, first_name, username = order
            text += f"🆔 #{order_id} - {first_name or 'Без имени'}\n"
            text += f"   📱 {device_type}\n"
            text += f"   📅 Истекает: {expiration_date}\n"
            if expiration_date:
                try:
                    if isinstance(expiration_date, str):
                        expire_date = datetime.fromisoformat(expiration_date.replace('Z', '+00:00'))
                    else:
                        expire_date = expiration_date
                    seconds_left = (expire_date - now).total_seconds()
                    if seconds_left > 0:
                        text += f"   ⏰ Осталось: {seconds_left:.0f} сек.\n"
                    else:
                        text += f"   ⏰ Просрочено: {-seconds_left:.0f} сек. назад\n"
                except:
                    text += f"   ⏰ Не удалось распарсить дату\n"
            text += "\n"
    await message.answer(text)

@router.message(Command("test_notify"))
async def test_notification_now(message: Message, bot):
    """Мгновенный тест уведомления"""
    from datetime import datetime, timedelta
    device_names = {"macbook": "MacBook", "phone": "Телефон", "windows": "Windows"}
    device_type = "phone"
    device_display = device_names.get(device_type, device_type)
    try:
        await bot.send_message(
            chat_id=message.from_user.id,
            text=f"🔔 ТЕСТ: Уведомление о подписке\n\n"
                 f"📱 Устройство: {device_display}\n"
                 f"📅 Срок: 1 месяц\n"
                 f"⏰ Статус: истекает через 60 секунд\n"
                 f"📅 Дата окончания: {(datetime.now() + timedelta(minutes=1)).strftime('%d.%m.%Y %H:%M:%S')}\n\n"
                 f"Это тестовое уведомление."
        )
        await message.answer("✅ Тестовое уведомление отправлено с полной информацией!")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")
        