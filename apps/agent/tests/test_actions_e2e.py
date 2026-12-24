"""One whole test conversation: the real graph and worker against a real
Laravel and database. Only the model's choices and Meta are scripted.

Skipped unless both servers are given (see TESTING.md):
    CORE_E2E=1 CORE_INTERNAL_URL=http://127.0.0.1:8099 INTERNAL_API_TOKEN=... \
    DATABASE_ASYNC_URL=postgresql+asyncpg://... pytest tests/test_actions_e2e.py -s
"""
import json
import os
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from redis.asyncio import Redis
from sqlalchemy import text

from src.config import settings
from src.db.session import async_engine, async_session_factory
from src.services.llm_factory import LLMFactory
from src.workers.redis_consumer import process_job

pytestmark = pytest.mark.skipif(os.getenv("CORE_E2E") != "1", reason="needs a running Laravel and a disposable database")

ACTIONS = {
    "enabled": True, "timezone": "Asia/Karachi", "order_approval_limit": 20000,
    "products": [{"name": "Blue Kurta", "price": 2500}],
    "booking": {"days": [1, 2, 3, 4, 5, 6, 7], "open": "10:00", "close": "18:00", "slot_minutes": 60},
}


async def sql(statement, **params):
    async with async_session_factory() as session:
        result = await session.execute(text(statement), params)
        rows = result.mappings().all() if result.returns_rows else []
        await session.commit()
        return rows


class FakeMeta:
    def __init__(self):
        self.sent = []

    async def send_message(self, **kwargs):
        self.sent.append(kwargs["text"])
        return {"messages": [{"id": f"wamid.{uuid.uuid4().hex}"}]}


async def test_a_conversation_creates_a_booking_an_order_and_a_follow_up(monkeypatch):
    contact, channel, thread = (str(uuid.uuid4()) for _ in range(3))
    name = f"E2E {thread[:8]}"
    tenant = (await sql(
        "INSERT INTO tenants (name, email, status, webhook_token, settings, created_at, updated_at) "
        "VALUES (:n, :e, 'active', :w, :s, now(), now()) RETURNING id",
        n=name, e=f"{thread}@example.com", w=thread, s=json.dumps({"ai_actions": ACTIONS}),
    ))[0]["id"]
    await sql("INSERT INTO contacts (id, tenant_id, name, phone_number, phone, last_inbound_at, created_at, updated_at) "
              "VALUES (CAST(:c AS uuid), :t, 'Test Customer', '920000000000', '920000000000', now(), now(), now())", c=contact, t=tenant)
    await sql("INSERT INTO channel_identities (id, tenant_id, channel_type, account_name, external_id, access_token, webhook_verify_token, created_at, updated_at) "
              "VALUES (CAST(:c AS uuid), :t, 'whatsapp', 'E2E', :c2, '', 'v', now(), now())", c=channel, c2=channel, t=str(tenant))
    await sql("INSERT INTO threads (id, contact_id, channel_identity_id, channel_type, status, bot_active, created_at, updated_at) "
              "VALUES (CAST(:i AS uuid), CAST(:c AS uuid), CAST(:h AS uuid), 'whatsapp', 'open', true, now(), now())", i=thread, c=contact, h=channel)

    tomorrow = (datetime.now(ZoneInfo("Asia/Karachi")) + timedelta(days=1)).date().isoformat()
    script = []

    async def scripted_model(messages, tools, temperature=0.2):
        step = script.pop(0)
        call = None if isinstance(step, str) else {"id": "call_1", "name": step[0], "arguments": json.dumps(step[1])}
        return {"content": step if call is None else "", "tool_call": call, "model": "scripted", "prompt_tokens": 1, "completion_tokens": 1}

    monkeypatch.setattr(LLMFactory, "chat_with_tools", staticmethod(scripted_model))
    # The whole conversation takes seconds here, so it would look like two bots talking.
    monkeypatch.setattr(settings, "MAX_REPLIES_PER_MINUTE", 100)
    redis, meta = Redis.from_url(settings.REDIS_URL, decode_responses=True), FakeMeta()

    async def customer(message, model=()):
        """The customer writes; returns what they get back."""
        script.extend(model)
        message_id = str(uuid.uuid4())
        await sql("INSERT INTO messages (id, thread_id, contact_id, direction, channel_type, message_type, content, status, created_at, updated_at) "
                  "VALUES (CAST(:i AS uuid), CAST(:t AS uuid), CAST(:c AS uuid), 'inbound', 'whatsapp', 'text', :m, 'received', now(), now())",
                  i=message_id, t=thread, c=contact, m=message)
        await process_job({
            "tenant_id": str(tenant), "thread_id": thread, "contact_id": contact, "message_id": message_id, "channel": "whatsapp",
            "channel_identity_id": channel, "sender_id": "920000000000", "message_type": "text", "content": message,
            "access_token": "test-only", "ai_config": {"ai_actions": ACTIONS},
        }, redis, meta)
        print(f"\nCUSTOMER: {message}\nAI: {meta.sent[-1]}")
        return meta.sent[-1]

    async def count(table):
        return (await sql(f"SELECT count(*) AS n FROM {table} WHERE tenant_id = :t", t=str(tenant)))[0]["n"]

    # Booking
    assert "3:00 PM" in await customer("kal 3 baje haircut ki booking, naam Sana", [
        ("book_consultation_slot", {"language": "roman_urdu", "service": "Haircut", "customer_name": "Sana", "starts_at": f"{tomorrow}T15:00"})])
    assert await count("bookings") == 0
    assert "confirm ho gayi" in await customer("haan ji")
    assert await count("bookings") == 1

    # Order, with a missing address and a change of mind before the yes
    order = {"language": "roman_urdu", "items": [{"product": "blue kurta", "quantity": 2}], "customer_name": "Sana", "address": "", "city": "Islamabad"}
    assert await customer("2 blue kurta bhi chahiye", [("propose_order", order), "Address bata dein?"]) == "Address bata dein?"
    assert "Rs 5,000" in await customer("House 12, G-10", [("propose_order", {**order, "address": "House 12, G-10"})])
    assert "Rs 7,500" in await customer("haan lekin 3 kar do", [
        ("propose_order", {**order, "address": "House 12, G-10", "items": [{"product": "Blue Kurta", "quantity": 3}]})])
    assert await count("orders") == 0
    assert "Rs 7,500" in await customer("Haan")

    # Follow-up
    assert "winter sale" in await customer("winter sale ka kal 12 baje yaad dilana", [
        ("propose_follow_up", {"language": "roman_urdu", "topic": "winter sale", "due_at": f"{tomorrow}T12:00"})])
    await customer("ok")

    orders = await sql("SELECT total, status, city FROM orders WHERE tenant_id = :t", t=str(tenant))
    assert [(float(o["total"]), o["status"], o["city"]) for o in orders] == [(7500.0, "confirmed", "Islamabad")]
    assert await count("follow_ups") == 1
    events = [e["event"] for e in await sql("SELECT event FROM ai_action_events WHERE tenant_id = :t ORDER BY id", t=str(tenant))]
    assert events == ["proposed", "confirmed", "proposed", "replaced", "proposed", "confirmed", "proposed", "confirmed"]

    # A complaint goes to staff, and the bot stops.
    await customer("purana order kharab aya hai", [("escalate_to_human_staff", {"reason": "Problem with an earlier order"})])
    assert (await sql("SELECT bot_active FROM threads WHERE id = CAST(:i AS uuid)", i=thread))[0]["bot_active"] is False

    await redis.aclose()
    await async_engine.dispose()
