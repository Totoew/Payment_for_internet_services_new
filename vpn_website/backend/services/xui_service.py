import httpx
import uuid
from urllib.parse import quote
from config import Config


class XUIService:
    def __init__(self):
        self.base_url = Config.XUI_URL
        self.session_cookie = None

    async def _login(self, client: httpx.AsyncClient) -> bool:
        resp = await client.post(
            f"{self.base_url}/login",
            data={"username": Config.XUI_USERNAME, "password": Config.XUI_PASSWORD},
        )
        data = resp.json()
        return data.get("success", False)

    async def _get_inbound_id(self, client: httpx.AsyncClient) -> int:
        """Получаем реальный числовой ID inbound по порту"""
        resp = await client.get(f"{self.base_url}/panel/api/inbounds/list")
        data = resp.json()
        if data.get("success"):
            for inbound in data.get("obj", []):
                if inbound.get("port") == Config.XUI_SERVER_PORT:
                    return inbound["id"]
        return Config.XUI_INBOUND_ID

    async def create_client(self, label: str, months: int) -> dict | None:
        """Создаёт клиента в 3x-ui и возвращает uuid + vless-ключ"""
        from datetime import datetime, timedelta

        client_uuid = str(uuid.uuid4())
        expires_ms = int((datetime.utcnow() + timedelta(days=30 * months)).timestamp() * 1000)

        async with httpx.AsyncClient(verify=False, timeout=15) as client:
            if not await self._login(client):
                raise Exception("Не удалось войти в 3x-ui")

            inbound_id = await self._get_inbound_id(client)

            payload = {
                "id": inbound_id,
                "settings": {
                    "clients": [
                        {
                            "id": client_uuid,
                            "email": label,
                            "limitIp": 1,
                            "totalGB": 0,
                            "expiryTime": expires_ms,
                            "enable": True,
                            "tgId": "",
                            "subId": "",
                        }
                    ]
                },
            }

            resp = await client.post(
                f"{self.base_url}/panel/api/inbounds/addClient",
                json=payload,
            )
            data = resp.json()
            if not data.get("success"):
                raise Exception(f"Ошибка создания клиента: {data.get('msg')}")

            vless_key = self._build_vless_key(client_uuid, label)
            return {
                "uuid": client_uuid,
                "inbound_id": inbound_id,
                "vless_key": vless_key,
            }

    async def set_client_enabled(self, inbound_id: int, client_uuid: str, enabled: bool) -> bool:
        """Включает или отключает клиента"""
        async with httpx.AsyncClient(verify=False, timeout=15) as client:
            if not await self._login(client):
                return False

            payload = {
                "id": inbound_id,
                "settings": {
                    "clients": [
                        {
                            "id": client_uuid,
                            "enable": enabled,
                        }
                    ]
                },
            }
            resp = await client.post(
                f"{self.base_url}/panel/api/inbounds/updateClient/{client_uuid}",
                json=payload,
            )
            return resp.json().get("success", False)

    async def delete_client(self, inbound_id: int, client_uuid: str) -> bool:
        async with httpx.AsyncClient(verify=False, timeout=15) as client:
            if not await self._login(client):
                return False
            resp = await client.post(
                f"{self.base_url}/panel/api/inbounds/{inbound_id}/delClient/{client_uuid}"
            )
            return resp.json().get("success", False)

    def _build_vless_key(self, client_uuid: str, label: str) -> str:
        label_encoded = quote(label)
        return (
            f"vless://{client_uuid}@{Config.XUI_SERVER_HOST}:{Config.XUI_SERVER_PORT}"
            f"?type=tcp&security=reality&pbk={Config.XUI_PUBLIC_KEY}&fp={Config.XUI_FINGERPRINT}"
            f"&sni={Config.XUI_SNI}&sid={Config.XUI_SID}&spx=%2F#{label_encoded}"
        )


xui_service = XUIService()
