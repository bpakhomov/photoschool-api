from __future__ import annotations

import logging
import ssl

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


class MaxClient:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.max_api_base_url
        self._bot_token = settings.max_bot_token
        self._ca_bundle = settings.max_api_ca_bundle
        self._client: httpx.AsyncClient | None = None

    async def start(self) -> None:
        verify: bool | ssl.SSLContext = True
        if self._ca_bundle:
            verify = ssl.create_default_context(cafile=self._ca_bundle)
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(10.0),
            verify=verify,
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def send_message(
        self,
        *,
        chat_id: int,
        text: str,
        text_format: str = "markdown",
        attachments: list[dict[str, object]] | None = None,
    ) -> bool:
        if not self._bot_token:
            logger.warning("MAX_BOT_TOKEN is not configured; skipping MAX message delivery")
            return False
        if self._client is None:
            raise RuntimeError("MaxClient has not been started")

        payload: dict[str, object] = {
            "text": text,
            "format": text_format,
        }
        if attachments:
            payload["attachments"] = attachments

        response = await self._client.post(
            "/messages",
            params={"chat_id": chat_id},
            headers={"Authorization": self._bot_token},
            json=payload,
        )
        response.raise_for_status()
        return True
