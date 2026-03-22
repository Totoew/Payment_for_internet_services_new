from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from datetime import datetime, timedelta

from database import async_session, Order, OrderStatus
from services.xui_service import xui_service
from services import tg_service


scheduler = AsyncIOScheduler(timezone="Europe/Moscow")


async def check_expiring_soon():
    """Уведомляем за 3 дня до истечения"""
    async with async_session() as db:
        threshold = datetime.utcnow() + timedelta(days=3)
        result = await db.execute(
            select(Order).where(
                Order.status == OrderStatus.approved,
                Order.expiration_date <= threshold,
                Order.expiration_date > datetime.utcnow(),
                Order.notified_3days == False,
            )
        )
        orders = result.scalars().all()
        for order in orders:
            days_left = (order.expiration_date - datetime.utcnow()).days + 1
            expires_str = order.expiration_date.strftime("%d.%m.%Y")
            try:
                await tg_service.notify_user_expiring(order.tg_username, days_left, expires_str)
                order.notified_3days = True
            except Exception as e:
                print(f"[Scheduler] Ошибка уведомления @{order.tg_username}: {e}")
        await db.commit()


async def check_expired():
    """Отключаем истёкшие подписки"""
    async with async_session() as db:
        result = await db.execute(
            select(Order).where(
                Order.status == OrderStatus.approved,
                Order.expiration_date <= datetime.utcnow(),
                Order.notified_expired == False,
            )
        )
        orders = result.scalars().all()
        for order in orders:
            try:
                if order.xui_client_uuid and order.xui_inbound_id:
                    await xui_service.set_client_enabled(
                        order.xui_inbound_id, order.xui_client_uuid, False
                    )
                order.status = OrderStatus.expired
                order.notified_expired = True
                await tg_service.notify_user_expired(order.tg_username)
            except Exception as e:
                print(f"[Scheduler] Ошибка отключения @{order.tg_username}: {e}")
        await db.commit()


def start_scheduler():
    scheduler.add_job(check_expiring_soon, "interval", hours=1)
    scheduler.add_job(check_expired, "interval", hours=1)
    scheduler.start()
    print("[Scheduler] Запущен: проверка каждый час")
