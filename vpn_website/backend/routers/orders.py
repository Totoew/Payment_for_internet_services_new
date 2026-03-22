import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db, Order, OrderStatus
from config import Config
from services import tg_service

router = APIRouter(prefix="/api/orders", tags=["orders"])

UPLOAD_DIR = Path("/app/uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/create")
async def create_order(
    tg_username: str = Form(""),
    device_type: str = Form(...),
    months_count: int = Form(...),
    no_tg: bool = Form(False),
    screenshot: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    identifier = tg_username.lstrip("@").strip()

    if not identifier:
        raise HTTPException(400, "Укажите Telegram username или придумайте ник")
    if device_type not in Config.INSTRUCTIONS:
        raise HTTPException(400, "Неверный тип устройства")
    if months_count not in [1, 3, 6, 12]:
        raise HTTPException(400, "Неверное количество месяцев")

    price_per_month = Config.PRICE_PER_MONTH_NO_TG if no_tg else Config.PRICE_PER_MONTH

    # Сохраняем скриншот
    ext = Path(screenshot.filename).suffix or ".jpg"
    filename = f"{uuid.uuid4()}{ext}"
    filepath = UPLOAD_DIR / filename
    content = await screenshot.read()
    with open(filepath, "wb") as f:
        f.write(content)

    screenshot_url = f"/uploads/{filename}"
    amount = price_per_month * months_count

    order = Order(
        tg_username=identifier,
        device_type=device_type,
        months_count=months_count,
        amount=amount,
        no_tg=no_tg,
        screenshot_url=screenshot_url,
        status=OrderStatus.pending,
        source="website",
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)

    # Уведомляем админа в ТГ с кнопками и скриншотом
    try:
        await tg_service.notify_admin_new_order(
            order.id, identifier, device_type, months_count, amount, screenshot_url
        )
    except Exception as e:
        print(f"[TG notify] {e}")

    return {"order_id": order.id, "status": "pending"}


@router.get("/my/{tg_username}")
async def get_my_orders(tg_username: str, db: AsyncSession = Depends(get_db)):
    username = tg_username.lstrip("@").strip()
    result = await db.execute(
        select(Order).where(
            Order.tg_username == username,
            Order.status == OrderStatus.approved,
        ).order_by(Order.order_date.desc())
    )
    orders = result.scalars().all()
    return [
        {
            "order_id": o.id,
            "device_type": o.device_type,
            "months_count": o.months_count,
            "amount": o.amount,
            "expires_at": o.expiration_date.strftime("%d.%m.%Y") if o.expiration_date else "—",
            "vpn_key": o.vpn_key,
            "instructions": Config.INSTRUCTIONS.get(o.device_type, ""),
        }
        for o in orders
    ]


@router.get("/status/{order_id}")
async def get_order_status(order_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Order).where(Order.id == order_id))
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(404, "Заказ не найден")

    response = {
        "order_id": order.id,
        "status": order.status,
        "device_type": order.device_type,
        "months_count": order.months_count,
        "amount": order.amount,
    }

    if order.status == OrderStatus.approved:
        expires = order.expiration_date.strftime("%d.%m.%Y") if order.expiration_date else "—"
        response["vpn_key"] = order.vpn_key
        response["expires_at"] = expires
        response["tg_bot_link"] = Config.TG_BOT_LINK
        response["instructions"] = Config.INSTRUCTIONS.get(order.device_type, "")
        response["device_type"] = order.device_type

    return response
