import httpx
from config import Config

TG_API = f"https://api.telegram.org/bot{Config.TG_BOT_TOKEN}"
WEBSITE_URL = f"http://{Config.SERVER_HOST}:8080"


async def notify_admin_new_order(order_id: int, tg_username: str, device: str, months: int, amount: float, screenshot_url: str):
    """Уведомление админу с кнопками одобрить/отклонить"""
    text = (
        f"🆕 <b>Новый заказ с сайта #{order_id}</b>

"
        f"👤 TG: @{tg_username}
"
        f"📱 Устройство: {device}
"
        f"📅 Месяцев: {months}
"
        f"💰 Сумма: {amount} руб.

"
        f"Проверьте скриншот оплаты ниже 👇"
    )

    inline_keyboard = {
        "inline_keyboard": [[
            {"text": "✅ Одобрить", "callback_data": f"web_approve_{order_id}"},
            {"text": "❌ Отклонить", "callback_data": f"web_reject_{order_id}"},
        ]]
    }

    async with httpx.AsyncClient(timeout=15) as client:
        for admin_id in Config.TG_ADMIN_IDS:
            # Сначала шлём скриншот с кнопками
            full_screenshot_url = f"{WEBSITE_URL}{screenshot_url}"
            resp = await client.post(f"{TG_API}/sendPhoto", json={
                "chat_id": admin_id,
                "photo": full_screenshot_url,
                "caption": text,
                "parse_mode": "HTML",
                "reply_markup": inline_keyboard,
            })
            # Если фото не отправилось — шлём текстом
            if not resp.json().get("ok"):
                await client.post(f"{TG_API}/sendMessage", json={
                    "chat_id": admin_id,
                    "text": text + f"

🖼 Скриншот: {full_screenshot_url}",
                    "parse_mode": "HTML",
                    "reply_markup": inline_keyboard,
                })


async def notify_user_approved(tg_username: str, vpn_key: str, expires_at: str, device: str, order_id: int):
    """Уведомление пользователю в ТГ об одобрении (дублируем из бота)"""
    from config import Config as C
    instructions = C.INSTRUCTIONS.get(device, "")
    text = (
        f"✅ <b>Ваша оплата по заказу #{order_id} подтверждена!</b>

"
        f"📅 Подписка до: <b>{expires_at}</b>

"
        f"🔑 <b>Ключ подключения:</b>
<code>{vpn_key}</code>

"
        f"📋 <b>Инструкция:</b>
{instructions}

"
        f"🔔 Уведомления об окончании подписки будут приходить сюда."
    )
    await _send_to_username(tg_username, text)


async def notify_user_expiring(tg_username: str, days_left: int, expires_at: str):
    text = (
        f"⏰ <b>Подписка заканчивается через {days_left} дн.!</b>

"
        f"📅 Дата окончания: <b>{expires_at}</b>

"
        f"Продлите подписку на сайте чтобы не потерять доступ."
    )
    await _send_to_username(tg_username, text)


async def notify_user_expired(tg_username: str):
    text = "❌ <b>Ваша подписка истекла.</b>

Доступ к VPN отключён. Для продления перейдите на сайт."
    await _send_to_username(tg_username, text)


async def _send_to_username(tg_username: str, text: str):
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(f"{TG_API}/getChat", params={"chat_id": f"@{tg_username}"})
        data = resp.json()
        if not data.get("ok"):
            print(f"[TG] Не удалось найти @{tg_username}: {data}")
            return
        chat_id = data["result"]["id"]
        await client.post(f"{TG_API}/sendMessage", json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
        })
