import requests
import uuid
import json
from urllib.parse import quote
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

XUI_URL = os.getenv("XUI_URL", "https://148.253.210.27:30370/FcpUbrqP2mcYO8c8ib")
XUI_USERNAME = os.getenv("XUI_USERNAME", "blDJ1gOTlg")
XUI_PASSWORD = os.getenv("XUI_PASSWORD", "TS55C3bxnq")
XUI_SERVER_HOST = os.getenv("XUI_SERVER_HOST", "148.253.210.27")
XUI_SERVER_PORT = int(os.getenv("XUI_SERVER_PORT", "57545"))
XUI_SNI = os.getenv("XUI_SNI", "www.apple.com")
XUI_FINGERPRINT = os.getenv("XUI_FINGERPRINT", "chrome")
XUI_SID = os.getenv("XUI_SID", "27ef478b0c4c")
XUI_PUBLIC_KEY = os.getenv("XUI_PUBLIC_KEY", "OI4KWoviPR08w5Ge-_iCKyWlvlUc4NqoEQxNx5DnWgQ")


def _login(session: requests.Session) -> bool:
    resp = session.post(
        f"{XUI_URL}/login",
        data={"username": XUI_USERNAME, "password": XUI_PASSWORD},
        verify=False, timeout=15
    )
    return resp.json().get("success", False)


def _get_inbound_id(session: requests.Session) -> int:
    resp = session.get(f"{XUI_URL}/panel/api/inbounds/list", verify=False, timeout=15)
    data = resp.json()
    if data.get("success"):
        for inbound in data.get("obj", []):
            if inbound.get("port") == XUI_SERVER_PORT:
                return inbound["id"]
    return 1


def create_client(label: str, months: int) -> dict:
    client_uuid = str(uuid.uuid4())
    expires_ms = int((datetime.utcnow() + timedelta(days=30 * months)).timestamp() * 1000)

    session = requests.Session()
    if not _login(session):
        raise Exception("Не удалось войти в 3x-ui")

    inbound_id = _get_inbound_id(session)

    settings_str = json.dumps({
        "clients": [{
            "id": client_uuid,
            "email": label,
            "limitIp": 1,
            "totalGB": 0,
            "expiryTime": expires_ms,
            "enable": True,
            "tgId": "",
            "subId": "",
        }]
    })

    resp = session.post(
        f"{XUI_URL}/panel/api/inbounds/addClient",
        json={"id": inbound_id, "settings": settings_str},
        verify=False, timeout=15
    )
    data = resp.json()
    if not data.get("success"):
        raise Exception(f"Ошибка создания клиента: {data.get('msg')}")

    vless_key = _build_vless_key(client_uuid, label)
    return {"uuid": client_uuid, "inbound_id": inbound_id, "vless_key": vless_key}


def set_client_enabled(inbound_id: int, client_uuid: str, enabled: bool) -> bool:
    session = requests.Session()
    if not _login(session):
        return False
    settings_str = json.dumps({"clients": [{"id": client_uuid, "enable": enabled}]})
    resp = session.post(
        f"{XUI_URL}/panel/api/inbounds/updateClient/{client_uuid}",
        json={"id": inbound_id, "settings": settings_str},
        verify=False, timeout=15
    )
    return resp.json().get("success", False)


def extend_client_expiry(inbound_id: int, client_uuid: str, add_months: int, current_expiry: datetime) -> tuple:
    """Продлевает срок клиента. Возвращает (success, new_expiry_datetime)"""
    base = max(current_expiry, datetime.now())
    new_expiry = base + timedelta(days=30 * add_months)
    new_expiry_ms = int(new_expiry.timestamp() * 1000)

    session = requests.Session()
    if not _login(session):
        return False, None
    settings_str = json.dumps({"clients": [{"id": client_uuid, "expiryTime": new_expiry_ms, "enable": True}]})
    resp = session.post(
        f"{XUI_URL}/panel/api/inbounds/updateClient/{client_uuid}",
        json={"id": inbound_id, "settings": settings_str},
        verify=False, timeout=15
    )
    if resp.json().get("success"):
        return True, new_expiry
    return False, None


def delete_client(inbound_id: int, client_uuid: str) -> bool:
    session = requests.Session()
    if not _login(session):
        return False
    resp = session.post(
        f"{XUI_URL}/panel/api/inbounds/{inbound_id}/delClient/{client_uuid}",
        verify=False, timeout=15
    )
    return resp.json().get("success", False)


def _build_vless_key(client_uuid: str, label: str) -> str:
    label_encoded = quote(label)
    return (
        f"vless://{client_uuid}@{XUI_SERVER_HOST}:{XUI_SERVER_PORT}"
        f"?type=tcp&security=reality&pbk={XUI_PUBLIC_KEY}&fp={XUI_FINGERPRINT}"
        f"&sni={XUI_SNI}&sid={XUI_SID}&spx=%2F#{label_encoded}"
    )
