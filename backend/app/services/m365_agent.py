"""Generic Microsoft 365 Copilot Studio / Direct Line client (v2 – more robust)."""
import asyncio
import httpx
import time
import logging
from typing import Optional, Tuple
from tenacity import retry, stop_after_attempt, wait_exponential
from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class M365AgentClient:
    def __init__(self, secret: Optional[str] = None, endpoint: Optional[str] = None):
        self.secret = secret or settings.m365_direct_line_secret
        self.endpoint = (endpoint or settings.m365_direct_line_endpoint).rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.secret and self.secret not in ("", "YOUR_DIRECT_LINE_SECRET_HERE"))

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=90.0,
                headers={
                    "Authorization": f"Bearer {self.secret}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def start_conversation(self) -> str:
        if not self.is_configured:
            raise RuntimeError(
                "M365 Agent not configured. Set M365_DIRECT_LINE_SECRET in .env"
            )
        client = await self._get_client()
        resp = await client.post(f"{self.endpoint}/conversations")
        resp.raise_for_status()
        data = resp.json()
        cid = data.get("conversationId")
        if not cid:
            raise RuntimeError(f"No conversationId: {data}")
        return cid

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def send_activity(self, conversation_id: str, text: str, user_id: str = "user"):
        client = await self._get_client()
        payload = {"type": "message", "from": {"id": user_id}, "text": text}
        resp = await client.post(
            f"{self.endpoint}/conversations/{conversation_id}/activities",
            json=payload,
        )
        resp.raise_for_status()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def get_activities(self, conversation_id: str, watermark: Optional[str] = None):
        client = await self._get_client()
        url = f"{self.endpoint}/conversations/{conversation_id}/activities"
        if watermark:
            url += f"?watermark={watermark}"
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()
        return data.get("activities", []), data.get("watermark")

    async def ask(
        self,
        question: str,
        conversation_id: Optional[str] = None,
        user_id: str = "user",
        max_wait_seconds: int = 50,
        poll_interval: float = 1.0,
        settle_polls: int = 2,
    ) -> Tuple[str, str, int]:
        """Send a question and collect the agent's reply.

        Copilot Studio may send a greeting and/or several messages. We (1) take a
        watermark BEFORE sending so older messages are ignored, and (2) keep
        collecting bot messages until `settle_polls` quiet polls pass.
        """
        start = time.time()
        if not conversation_id:
            conversation_id = await self.start_conversation()

        _, watermark = await self.get_activities(conversation_id)
        await self.send_activity(conversation_id, question, user_id=user_id)

        replies: list[str] = []
        quiet = 0
        deadline = time.time() + max_wait_seconds
        while time.time() < deadline:
            await asyncio.sleep(poll_interval)
            activities, watermark = await self.get_activities(conversation_id, watermark)
            fresh = [
                a["text"]
                for a in activities
                if a.get("type") == "message"
                and a.get("text")
                and (a.get("from") or {}).get("id")
                and (a.get("from") or {}).get("id") != user_id
            ]
            if fresh:
                replies.extend(fresh)
                quiet = 0
            elif replies:
                quiet += 1
                if quiet >= settle_polls:
                    break

        latency = int((time.time() - start) * 1000)
        if replies:
            return "\n\n".join(replies), conversation_id, latency
        return (
            "The agent did not return a response in time. Please try again.",
            conversation_id,
            latency,
        )


_client: Optional[M365AgentClient] = None


def get_agent_client() -> M365AgentClient:
    global _client
    if _client is None:
        _client = M365AgentClient()
    return _client