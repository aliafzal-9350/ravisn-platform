"""Laravel's internal API, which owns bookings, orders and follow-ups.

The agent only asks; Laravel checks the tenant, the details and the customer's
yes, and writes the records (apps/core/app/Services/AiActions).
"""
import asyncio
import logging
from typing import Any, Dict

import httpx

from src.config import settings

logger = logging.getLogger(__name__)

# Waits before the second and third try, so a restarting container is survived.
RETRY_DELAYS = (0.5, 2.0)


class CoreUnavailable(Exception):
    """Laravel could not be reached or refused the call; nothing may be assumed."""


async def call_core(path: str, state: Dict[str, Any], **data: Any) -> Dict[str, Any]:
    """POST to /api/internal/ai-actions/<path> for this conversation and message.

    Safe to repeat: Laravel answers a repeated message with its first answer.
    """
    body = {key: state.get(key) for key in ("tenant_id", "thread_id", "message_id")} | data
    headers = {"X-Internal-Token": settings.INTERNAL_API_TOKEN or "", "Accept": "application/json"}

    async with httpx.AsyncClient(base_url=settings.CORE_INTERNAL_URL, timeout=10.0) as client:
        for delay in (*RETRY_DELAYS, None):
            try:
                response = await client.post(f"/api/internal/ai-actions/{path}", json=body, headers=headers)
                if response.status_code == 200:
                    return response.json()
                problem = f"HTTP {response.status_code}"
                if response.status_code < 500:
                    break
            except (httpx.HTTPError, ValueError) as e:
                problem = repr(e)
            if delay is not None:
                await asyncio.sleep(delay)

    logger.error(f"[CoreClient] {path} failed for thread {state.get('thread_id')}: {problem}")
    raise CoreUnavailable(problem)
