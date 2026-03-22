from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Float, BigInteger, DateTime, Text, Boolean
from datetime import datetime
from typing import Optional, AsyncGenerator
import enum

from config import Config

engine = create_async_engine(Config.DATABASE_URL, echo=Config.DEBUG)
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class OrderStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    expired = "expired"


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Покупатель
    tg_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    tg_username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Заказ
    device_type: Mapped[str] = mapped_column(String(50))
    months_count: Mapped[int] = mapped_column(Integer)
    amount: Mapped[float] = mapped_column(Float)
    no_tg: Mapped[bool] = mapped_column(Boolean, default=False)

    # Скриншоты
    screenshot_file_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Статус
    status: Mapped[str] = mapped_column(String(20), default=OrderStatus.pending)
    source: Mapped[str] = mapped_column(String(20), default="website")
    admin_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    # VPN
    vpn_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    xui_client_uuid: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    xui_inbound_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Даты
    order_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    expiration_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Уведомления
    notified_3days: Mapped[bool] = mapped_column(Boolean, default=False)
    notified_expired: Mapped[bool] = mapped_column(Boolean, default=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ База данных инициализирована")
