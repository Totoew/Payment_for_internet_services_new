import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    XUI_URL: str = os.getenv("XUI_URL", "")
    XUI_USERNAME: str = os.getenv("XUI_USERNAME", "")
    XUI_PASSWORD: str = os.getenv("XUI_PASSWORD", "")
    XUI_INBOUND_ID: int = int(os.getenv("XUI_INBOUND_ID", "1"))

    XUI_SERVER_HOST: str = os.getenv("XUI_SERVER_HOST", "")
    XUI_SERVER_PORT: int = int(os.getenv("XUI_SERVER_PORT", "57545"))
    XUI_SNI: str = os.getenv("XUI_SNI", "www.apple.com")
    XUI_FINGERPRINT: str = os.getenv("XUI_FINGERPRINT", "chrome")
    XUI_SID: str = os.getenv("XUI_SID", "")
    XUI_PUBLIC_KEY: str = os.getenv("XUI_PUBLIC_KEY", "")

    TG_BOT_TOKEN: str = os.getenv("TG_BOT_TOKEN", "")
    TG_ADMIN_IDS: list[int] = [
        int(x) for x in os.getenv("TG_ADMIN_IDS", "").split(",") if x
    ]
    TG_BOT_LINK: str = os.getenv("TG_BOT_LINK", "")

    PRICE_PER_MONTH: int = int(os.getenv("PRICE_PER_MONTH", "50"))
    PRICE_PER_MONTH_NO_TG: int = int(os.getenv("PRICE_PER_MONTH_NO_TG", "70"))
    CARD_NUMBER: str = os.getenv("CARD_NUMBER", "")
    CARD_PHONE: str = os.getenv("CARD_PHONE", "")

    SERVER_HOST: str = os.getenv("SERVER_HOST", "148.253.210.27")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change_me")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    INSTRUCTIONS = {
        "macbook": (
            "1. Скачайте из App Store приложение <b>V2BOX</b>
"
            "2. Скопируйте ключ подключения ниже
"
            "3. В V2BOX нажмите «+» → «Импортировать из буфера обмена»
"
            "4. Нажмите «Подключиться»"
        ),
        "iphone": (
            "1. Скачайте из App Store приложение <b>V2BOX</b>
"
            "2. Скопируйте ключ подключения ниже
"
            "3. В V2BOX нажмите «+» → «Импортировать из буфера обмена»
"
            "4. Нажмите «Подключиться»"
        ),
        "android": (
            "1. Скачайте из Google Play приложение <b>V2RayTUN</b>
"
            "2. Скопируйте ключ подключения ниже
"
            "3. В V2RayTUN нажмите «+» → «Импортировать из буфера обмена»
"
            "4. Нажмите «Подключиться»"
        ),
        "windows": (
            "1. Скачайте <b>Hiddify</b> с сайта hiddify.com
"
            "2. Установите программу
"
            "3. Скопируйте ключ подключения ниже
"
            "4. В Hiddify нажмите «Добавить из буфера обмена»
"
            "5. Нажмите «Подключиться»"
        ),
    }
