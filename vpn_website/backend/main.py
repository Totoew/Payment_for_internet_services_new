from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import asyncio

from database import init_db
from routers import orders
from services.scheduler import start_scheduler
from config import Config

app = FastAPI(title="VPN Service", docs_url="/api/docs" if Config.DEBUG else None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Статика и шаблоны
static_path = Path(__file__).parent.parent / "frontend" / "static"
templates_path = Path(__file__).parent.parent / "frontend" / "templates"

app.mount("/static", StaticFiles(directory=static_path), name="static")
app.mount("/uploads", StaticFiles(directory="/app/uploads"), name="uploads")
templates = Jinja2Templates(directory=templates_path)

# Роутеры
app.include_router(orders.router)


@app.on_event("startup")
async def startup():
    await init_db()
    start_scheduler()
    print(f"🚀 VPN сайт запущен | Цена: {Config.PRICE_PER_MONTH} руб/мес | Без TG: {Config.PRICE_PER_MONTH_NO_TG} руб/мес")


# Страницы
@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "price": Config.PRICE_PER_MONTH,
    })


@app.get("/order")
async def order_page(request: Request):
    return templates.TemplateResponse("order.html", {
        "request": request,
        "price": Config.PRICE_PER_MONTH,
        "price_no_tg": Config.PRICE_PER_MONTH_NO_TG,
        "card_number": Config.CARD_NUMBER,
        "card_phone": Config.CARD_PHONE,
    })


@app.get("/status/{order_id}")
async def status_page(request: Request, order_id: int):
    return templates.TemplateResponse("status.html", {
        "request": request,
        "order_id": order_id,
        "tg_bot_link": Config.TG_BOT_LINK,
    })


@app.get("/my-orders")
async def my_orders_page(request: Request):
    return templates.TemplateResponse("my_orders.html", {
        "request": request,
    })
