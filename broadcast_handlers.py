from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
import asyncio
import logging
import database
import keyboards
from config import Config

# Создаем роутер
router = Router()

# Определяем состояния для FSM
class BroadcastStates(StatesGroup):
    choosing_type = State()           # Выбор типа рассылки
    waiting_user_identifier = State() # Ожидание ID/username пользователя
    waiting_content = State()         # Ожидание контента (текст/фото/файл)
    confirming = State()              # Подтверждение перед отправкой

def is_admin(user_id: int, username: str = None) -> bool:
    """Проверка прав администратора"""
    if user_id in Config.ADMIN_IDS:
        return True
    if username and username in Config.ADMIN_USERNAMES:
        return True
    return False

# ========== НАЧАЛО РАССЫЛКИ ==========

@router.callback_query(F.data == "admin_broadcast")
async def start_broadcast(callback: CallbackQuery, state: FSMContext):
    """Начало процесса рассылки"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await callback.message.edit_text(
        "📢 <b>Отправка сообщений</b>\n\n"
        "Выберите тип рассылки:",
        parse_mode="HTML",
        reply_markup=keyboards.get_broadcast_keyboard()
    )
    
    await state.set_state(BroadcastStates.choosing_type)
    await callback.answer()

@router.callback_query(F.data == "broadcast_all", BroadcastStates.choosing_type)
async def broadcast_to_all(callback: CallbackQuery, state: FSMContext):
    """Выбрана рассылка всем пользователям"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    # Сохраняем тип рассылки
    await state.update_data(
        broadcast_type="all",
        admin_id=callback.from_user.id
    )
    
    await callback.message.edit_text(
        "📢 <b>Рассылка всем пользователям</b>\n\n"
        "Отправьте сообщение, которое хотите разослать:\n"
        "• Текст\n"
        "• Фото с подписью\n"
        "• Файл с подписью\n"
        "• Или всё вместе (до 10 медиафайлов)",
        parse_mode="HTML",
        reply_markup=keyboards.get_broadcast_cancel_keyboard()
    )
    
    await state.set_state(BroadcastStates.waiting_content)
    await callback.answer()

@router.callback_query(F.data == "broadcast_single", BroadcastStates.choosing_type)
async def broadcast_to_single(callback: CallbackQuery, state: FSMContext):
    """Выбрана рассылка конкретному пользователю"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await callback.message.edit_text(
        "👤 <b>Рассылка конкретному пользователю</b>\n\n"
        "Отправьте username пользователя в формате:\n"
        "• @username (например, @kaha)\n"
        "• username (без @, например, kaha)\n"
        "• Или ID пользователя в цифрах\n\n"
        "Бот найдет пользователя в базе данных.",
        parse_mode="HTML",
        reply_markup=keyboards.get_broadcast_cancel_keyboard()
    )
    
    await state.update_data(
        broadcast_type="single",
        admin_id=callback.from_user.id
    )
    
    await state.set_state(BroadcastStates.waiting_user_identifier)
    await callback.answer()

# ========== ПОЛУЧЕНИЕ ID/USERNAME ПОЛЬЗОВАТЕЛЯ ==========

@router.message(BroadcastStates.waiting_user_identifier)
async def get_user_identifier_for_broadcast(message: Message, state: FSMContext, db: database.Database):
    """Получение username или ID пользователя для рассылки"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ Нет прав!")
        await state.clear()
        return
    
    identifier = message.text.strip()
    
    # Пытаемся найти пользователя разными способами
    found_user = None
    search_method = ""
    
    # 1. Проверяем, если это @username
    if identifier.startswith('@'):
        username = identifier[1:]  # Убираем @
        # Ищем по username в БД
        found_user = db.find_user_by_username_or_id(username)
        search_method = f"по username @{username}"
    
    # 2. Проверяем, если это username без @
    elif identifier[0].isalpha():  # Если начинается с буквы
        found_user = db.find_user_by_username_or_id(identifier)
        search_method = f"по username {identifier}"
    
    # 3. Проверяем, если это числовой ID
    elif identifier.isdigit():
        user_id = int(identifier)
        found_user = db.get_user(user_id)
        if found_user:
            search_method = f"по ID {user_id}"
        else:
            # Пробуем найти через поиск
            found_user = db.find_user_by_username_or_id(identifier)
            if found_user:
                search_method = f"по поиску {identifier}"
    
    # 4. Если не нашли, пробуем просто поиск
    if not found_user:
        found_user = db.find_user_by_username_or_id(identifier)
        if found_user:
            search_method = f"по поиску {identifier}"
    
    if found_user:
        # Нашли в БД
        user_id = found_user['user_id']
        username = found_user.get('username', '')
        first_name = found_user.get('first_name', 'Неизвестно')
        await state.update_data(
            target_user_id=user_id,
            target_username=username,
            target_first_name=first_name,
            search_method=search_method
        )
        await message.answer(
            f"✅ Пользователь найден {search_method}:\n"
            f"👤 Имя: {first_name}\n"
            f"📝 Username: @{username if username else 'не указан'}\n"
            f"🆔 ID: {user_id}\n\n"
            f"Теперь отправьте сообщение для этого пользователя:",
            reply_markup=keyboards.get_broadcast_cancel_keyboard()
        )
        await state.set_state(BroadcastStates.waiting_content)

    else:
        # Не нашли в БД — пробуем отправить напрямую через Telegram
        chat_id = None
        display = identifier

        if identifier.isdigit():
            chat_id = int(identifier)
        elif identifier.startswith('@') or identifier[0].isalpha():
            username_clean = identifier.lstrip('@')
            chat_id = f"@{username_clean}"

        if chat_id is not None:
            await state.update_data(
                target_user_id=chat_id,
                target_username=identifier.lstrip('@') if not str(chat_id).lstrip('-').isdigit() else '',
                target_first_name=display,
                search_method="напрямую (не в БД)"
            )
            await message.answer(
                f"⚠️ Пользователь <b>{identifier}</b> не найден в базе данных.\n"
                f"Попробую отправить напрямую через Telegram.\n\n"
                f"Отправьте сообщение для этого пользователя:",
                parse_mode="HTML",
                reply_markup=keyboards.get_broadcast_cancel_keyboard()
            )
            await state.set_state(BroadcastStates.waiting_content)
        else:
            await message.answer(
                f"❌ Не удалось распознать '{identifier}'.\n"
                f"Введите @username или числовой ID пользователя.",
                reply_markup=keyboards.get_broadcast_cancel_keyboard()
            )

# ========== ПОЛУЧЕНИЕ КОНТЕНТА ДЛЯ РАССЫЛКИ ==========

@router.message(BroadcastStates.waiting_content)
async def get_broadcast_content(message: Message, state: FSMContext, db: database.Database):
    """Получение контента для рассылки"""
    if not is_admin(message.from_user.id, message.from_user.username):
        await message.answer("❌ Нет прав!")
        await state.clear()
        return
    
    user_data = await state.get_data()
    broadcast_type = user_data.get("broadcast_type")
    
    # Подготавливаем данные для рассылки
    broadcast_content = {
        "text": None,
        "photo": None,
        "document": None,
        "media_group": []
    }
    
    # Обрабатываем текст
    if message.text:
        broadcast_content["text"] = message.text
    
    # Обрабатываем фото
    elif message.photo:
        broadcast_content["photo"] = message.photo[-1].file_id
        if message.caption:
            broadcast_content["text"] = message.caption
    
    # Обрабатываем документ
    elif message.document:
        broadcast_content["document"] = {
            "file_id": message.document.file_id,
            "file_name": message.document.file_name
        }
        if message.caption:
            broadcast_content["text"] = message.caption
    
    # Обрабатываем медиагруппу
    elif message.media_group_id:
        await message.answer(
            "⚠️ Медиагруппы пока не поддерживаются.\n"
            "Отправьте файлы по одному.",
            reply_markup=keyboards.get_broadcast_cancel_keyboard()
        )
        return
    
    else:
        await message.answer(
            "❌ Неподдерживаемый тип сообщения.\n"
            "Отправьте текст, фото или файл:",
            reply_markup=keyboards.get_broadcast_cancel_keyboard()
        )
        return
    
    # Сохраняем контент в состоянии
    await state.update_data(broadcast_content=broadcast_content)
    
    # Готовим текст для подтверждения
    if broadcast_type == "all":
        # Получаем количество пользователей
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as cnt FROM users')
        user_count = cursor.fetchone()['cnt']
        conn.close()
        
        preview_text = f"📢 <b>Рассылка всем пользователям</b>\n\n"
        preview_text += f"👥 <b>Количество получателей:</b> {user_count}\n\n"
        
    else:  # single
        target_user_id = user_data.get("target_user_id")
        target_username = user_data.get("target_username", "")
        target_first_name = user_data.get("target_first_name", "Пользователь")
        search_method = user_data.get("search_method", "")
        
        preview_text = f"👤 <b>Рассылка конкретному пользователю</b>\n\n"
        if search_method:
            preview_text += f"🔍 <b>Найден:</b> {search_method}\n"
        
        preview_text += f"👤 <b>Получатель:</b> {target_first_name}"
        if target_username:
            preview_text += f" (@{target_username})"
        
        preview_text += f"\n🆔 <b>ID:</b> {target_user_id}\n\n"
    
    # Добавляем информацию о контенте
    if broadcast_content["text"]:
        text_preview = broadcast_content["text"][:200] + "..." if len(broadcast_content["text"]) > 200 else broadcast_content["text"]
        preview_text += f"📝 <b>Текст:</b>\n{text_preview}\n\n"
    
    if broadcast_content["photo"]:
        preview_text += "🖼️ <b>Вложение:</b> Фото\n"
    
    if broadcast_content["document"]:
        preview_text += f"📎 <b>Вложение:</b> Файл ({broadcast_content['document']['file_name']})\n"
    
    preview_text += "\n<b>Вы уверены, что хотите отправить это сообщение?</b>"
    
    # Отправляем предпросмотр
    if broadcast_content["photo"]:
        await message.answer_photo(
            photo=broadcast_content["photo"],
            caption=preview_text,
            parse_mode="HTML",
            reply_markup=keyboards.get_broadcast_confirm_keyboard()
        )
    elif broadcast_content["document"]:
        await message.answer_document(
            document=broadcast_content["document"]["file_id"],
            caption=preview_text,
            parse_mode="HTML",
            reply_markup=keyboards.get_broadcast_confirm_keyboard()
        )
    else:
        await message.answer(
            preview_text,
            parse_mode="HTML",
            reply_markup=keyboards.get_broadcast_confirm_keyboard()
        )
    
    await state.set_state(BroadcastStates.confirming)

# ========== ПОДТВЕРЖДЕНИЕ И ОТПРАВКА ==========

@router.callback_query(F.data == "broadcast_confirm", BroadcastStates.confirming)
async def confirm_broadcast(callback: CallbackQuery, state: FSMContext, db: database.Database, bot):
    """Подтверждение и отправка рассылки"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        await state.clear()
        return
    
    user_data = await state.get_data()
    broadcast_type = user_data.get("broadcast_type")
    broadcast_content = user_data.get("broadcast_content")
    
    if not broadcast_content:
        await callback.answer("❌ Ошибка: данные рассылки не найдены")
        await state.clear()
        return
    
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("⏳ Начинаю отправку...")
    
    sent_count = 0
    failed_count = 0
    failed_users = []
    
    try:
        if broadcast_type == "all":
            # Получаем всех пользователей
            conn = db.get_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT tg_user_id FROM users')
            users = cursor.fetchall()
            conn.close()
            
            total_users = len(users)
            
            # Отправляем прогресс
            progress_msg = await callback.message.answer(f"📤 Отправка: 0/{total_users}")
            
            for index, row in enumerate(users, 1):
                user_id = row['tg_user_id']
                try:
                    success = await send_message_to_user(
                        bot=bot,
                        user_id=user_id,
                        content=broadcast_content
                    )
                    
                    if success:
                        sent_count += 1
                    else:
                        failed_count += 1
                        failed_users.append(user_id)
                    
                    # Обновляем прогресс каждые 10 сообщений или в конце
                    if index % 10 == 0 or index == total_users:
                        await progress_msg.edit_text(f"📤 Отправка: {index}/{total_users}")
                    
                    # Небольшая задержка чтобы не спамить
                    await asyncio.sleep(0.1)
                    
                except Exception as e:
                    failed_count += 1
                    failed_users.append(user_id)
                    logging.error(f"Ошибка отправки пользователю {user_id}: {e}")
        
        else:  # single
            target_user_id = user_data.get("target_user_id")
            target_username = user_data.get("target_username", "")
            target_first_name = user_data.get("target_first_name", "Пользователь")
            
            try:
                success = await send_message_to_user(
                    bot=bot,
                    user_id=target_user_id,
                    content=broadcast_content
                )
                
                if success:
                    sent_count = 1
                    
                    # Красивый отчет для одиночной отправки
                    report_text = f"✅ <b>Сообщение успешно отправлено!</b>\n\n"
                    report_text += f"👤 <b>Получатель:</b> {target_first_name}"
                    if target_username:
                        report_text += f" (@{target_username})"
                    report_text += f"\n🆔 <b>ID:</b> {target_user_id}"
                    
                    if broadcast_content["text"]:
                        text_preview = broadcast_content["text"][:100] + "..." if len(broadcast_content["text"]) > 100 else broadcast_content["text"]
                        report_text += f"\n\n📝 <b>Текст:</b>\n{text_preview}"
                    
                    await callback.message.answer(report_text, parse_mode="HTML")
                else:
                    failed_count = 1
                    await callback.message.answer(f"❌ Не удалось отправить сообщение пользователю {target_first_name} (ID: {target_user_id})")
                    
            except Exception as e:
                await callback.message.answer(f"❌ Ошибка отправки: {e}")
        
        # Формируем отчет для массовой рассылки
        if broadcast_type == "all":
            report_text = f"📊 <b>Отчет о массовой рассылке</b>\n\n"
            report_text += f"📢 <b>Тип:</b> Рассылка всем пользователям\n"
            report_text += f"✅ <b>Успешно отправлено:</b> {sent_count}\n"
            report_text += f"❌ <b>Не отправлено:</b> {failed_count}\n"
            
            if failed_users:
                report_text += f"\n📝 <b>Список ошибок (первые 10):</b>\n"
                for user_id in failed_users[:10]:
                    report_text += f"• Пользователь ID: {user_id}\n"
                
                if len(failed_users) > 10:
                    report_text += f"• ... и еще {len(failed_users) - 10}\n"
            
            await callback.message.answer(report_text, parse_mode="HTML")
        
    except Exception as e:
        logging.error(f"Критическая ошибка при рассылке: {e}")
        await callback.message.answer(f"❌ Критическая ошибка: {e}")
    
    # Возвращаем в меню админа
    await callback.message.answer(
        "👨‍💼 Панель администратора\n\nВыберите действие:",
        reply_markup=keyboards.get_admin_keyboard()
    )
    
    await state.clear()
    await callback.answer()

async def send_message_to_user(bot, user_id: int, content: dict) -> bool:
    """Отправка сообщения пользователю"""
    try:
        if content["photo"]:
            await bot.send_photo(
                chat_id=user_id,
                photo=content["photo"],
                caption=content.get("text"),
                parse_mode="HTML"
            )
        
        elif content["document"]:
            await bot.send_document(
                chat_id=user_id,
                document=content["document"]["file_id"],
                caption=content.get("text"),
                parse_mode="HTML"
            )
        
        elif content["text"]:
            await bot.send_message(
                chat_id=user_id,
                text=content["text"],
                parse_mode="HTML"
            )
        
        else:
            return False
        
        return True
        
    except Exception as e:
        logging.error(f"Ошибка отправки пользователю {user_id}: {e}")
        return False

# ========== ОТМЕНА РАССЫЛКИ ==========

@router.callback_query(F.data == "broadcast_cancel")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext):
    """Отмена рассылки"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await state.clear()
    await callback.message.answer(
        "❌ Рассылка отменена.",
        reply_markup=keyboards.get_admin_keyboard()
    )
    await callback.answer()

# ========== КНОПКА НАЗАД ==========

@router.callback_query(F.data == "admin_back", BroadcastStates.choosing_type)
@router.callback_query(F.data == "admin_back", BroadcastStates.waiting_user_identifier)
@router.callback_query(F.data == "admin_back", BroadcastStates.waiting_content)
@router.callback_query(F.data == "admin_back", BroadcastStates.confirming)
async def admin_back_from_broadcast(callback: CallbackQuery, state: FSMContext):
    """Возврат из состояний рассылки"""
    if not is_admin(callback.from_user.id, callback.from_user.username):
        await callback.answer("❌ Нет прав!")
        return
    
    await state.clear()
    await callback.message.answer(
        "👨‍💼 Панель администратора\n\nВыберите действие:",
        reply_markup=keyboards.get_admin_keyboard()
    )
    await callback.answer()
    