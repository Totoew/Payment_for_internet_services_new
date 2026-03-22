"""
Обработчик одобрения/отклонения заказов с сайта
"""
from aiogram import Router, F
from aiogram.types import CallbackQuery
from datetime import datetime, timedelta
import database
import xui_service
from config import Config

router = Router()


@router.callback_query(F.data.startswith("web_approve_"))
async def web_approve(callback: CallbackQuery, db: database.Database):
    order_id = int(callback.data.split("_")[2])
    await callback.answer("⏳ Создаю подключение...")

    order = db.get_order(order_id)
    if not order:
        await callback.message.answer(f"❌ Заказ #{order_id} не найден")
        return
    if order.get("status") != "pending":
        await callback.message.answer(f"❌ Заказ #{order_id} уже обработан (статус: {order['status']})")
        return

    try:
        tg_username = order.get("tg_username")
        tg_user_id = order.get("tg_user_id")
        months = order["months_count"]
        device_type = order["device_type"]

        # Ищем числовой tg_user_id если не заполнен
        if not tg_user_id and tg_username:
            user_row = db.find_user_by_username_or_id(tg_username)
            tg_user_id = user_row.get("tg_user_id") if user_row else None

        # Проверяем, есть ли уже активная подписка на это устройство
        existing = db.get_active_order_for_device(tg_user_id, tg_username, device_type)
        is_renewal = existing is not None

        if is_renewal:
            # Продлеваем существующий XUI клиент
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
            # Обновляем срок у существующего заказа
            conn = db.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET expiration_date = %s WHERE id = %s",
                (expire_date, existing["id"])
            )
            conn.commit()
            conn.close()
        else:
            # Создаём нового клиента
            label = f"{tg_username or order_id}-{device_type}-{order_id}"
            xui_data = xui_service.create_client(label, months)
            expire_date = datetime.now() + timedelta(days=30 * months)
            vpn_key = xui_data["vless_key"]
            xui_uuid = xui_data["uuid"]
            xui_inbound_id = xui_data["inbound_id"]

        # Одобряем текущий заказ
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE orders SET
               status = 'approved',
               vpn_key = %s,
               xui_client_uuid = %s,
               xui_inbound_id = %s,
               admin_id = %s,
               approved_at = NOW(),
               expiration_date = %s
               WHERE id = %s""",
            (vpn_key, xui_uuid, xui_inbound_id, callback.from_user.id, expire_date, order_id)
        )
        conn.commit()
        conn.close()

        expires_str = expire_date.strftime("%d.%m.%Y")
        instructions_map = {
            "iphone": "1. Скачайте V2BOX из App Store\n2. Скопируйте ключ ниже → в V2BOX нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "macbook": "1. Скачайте V2BOX из App Store\n2. Скопируйте ключ ниже → в V2BOX нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "android": "1. Скачайте V2RayTUN из Google Play\n2. Скопируйте ключ ниже → в V2RayTUN нажмите «+» → «Импортировать из буфера обмена»\n3. Нажмите «Подключиться»",
            "windows": "1. Скачайте Hiddify с hiddify.com\n2. Скопируйте ключ → в Hiddify «Добавить из буфера обмена»\n3. Нажмите «Подключиться»",
        }
        instructions = instructions_map.get(device_type, "")
        renewal_note = "🔄 <b>Подписка продлена</b> — ключ подключения остался прежним.\n\n" if is_renewal else ""

        user_text = (
            f"✅ <b>Ваш заказ #{order_id} одобрен!</b>\n\n"
            f"{renewal_note}"
            f"📅 Подписка до: <b>{expires_str}</b>\n\n"
            f"🔑 <b>Ключ подключения:</b>\n<code>{vpn_key}</code>\n\n"
            f"📋 <b>Инструкция:</b>\n{instructions}\n\n"
            f"🔔 За 3 дня до окончания придёт напоминание сюда."
        )

        sent = False
        if tg_user_id:
            try:
                await callback.bot.send_message(chat_id=tg_user_id, text=user_text, parse_mode="HTML")
                sent = True
                print(f"[TG notify] Ключ отправлен пользователю id={tg_user_id} (@{tg_username})")
            except Exception as e:
                print(f"[TG notify] Не удалось отправить id={tg_user_id}: {e}")
        if not sent:
            print(f"[TG notify] Пользователь @{tg_username} не найден в users — ключ доступен только на сайте")

        action = "продлён" if is_renewal else "создан"
        notify_status = "и отправлен пользователю в ТГ" if sent else "⚠️ (пользователь не найден в боте — ключ доступен на сайте)"
        await callback.message.answer(
            f"✅ <b>Заказ #{order_id} одобрен!</b>\n\n"
            f"👤 @{tg_username or '—'}\n"
            f"📅 Подписка до: <b>{expires_str}</b>\n"
            f"🔑 Ключ {action} в 3x-ui {notify_status}.",
            parse_mode="HTML"
        )

    except Exception as e:
        await callback.message.answer(f"❌ Ошибка создания подключения: {e}")


@router.callback_query(F.data.startswith("web_reject_"))
async def web_reject(callback: CallbackQuery, db: database.Database):
    order_id = int(callback.data.split("_")[2])

    order = db.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE orders SET status = 'rejected', admin_id = %s WHERE id = %s",
        (callback.from_user.id, order_id)
    )
    conn.commit()
    conn.close()

    await callback.answer("❌ Отклонено")
    await callback.message.answer(f"❌ Заказ #{order_id} отклонён.")
