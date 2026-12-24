"""Sending the AI's reply: never over a person, never twice, never in a loop."""
import asyncio
import os
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import func, select, update

from loadtest.crash import crash_test
from src.config import settings
from src.db.models import Message, Thread
from src.graph.nodes import human_handoff_node
from src.graph.nodes.human_handoff_node import human_handoff_node as hand_off
from src.services.meta_client import MetaTransientError, MetaUncertainError
from src.workers import redis_consumer
from src.workers.redis_consumer import process_job


class Meta:
    def __init__(self, *failures):
        self.sent, self.failures = [], list(failures)

    async def send_message(self, **kwargs):
        if self.failures:
            raise self.failures.pop(0)
        self.sent.append(kwargs)
        return {"messages": [{"id": f"wamid.{len(self.sent)}"}]}


@pytest_asyncio.fixture
async def redis():
    client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    try:
        await client.ping()
    except Exception:
        pytest.skip("Redis is not reachable")
    yield client
    await client.aclose()


@pytest.fixture
def takeovers(monkeypatch):
    asked = []

    async def record(_thread_id, _contact_id, _channel, reason):
        asked.append(reason)

    monkeypatch.setattr(redis_consumer, "request_takeover", record)
    monkeypatch.setattr(human_handoff_node, "request_takeover", record)
    return asked


@pytest_asyncio.fixture
async def job(db, thread):
    message = Message(id=uuid.uuid4(), thread_id=thread.id, contact_id=thread.contact_id, direction="inbound", channel_type="whatsapp",
                      message_type="audio", raw_payload={}, created_at=datetime.utcnow())
    async with db() as session:
        session.add(message)
        await session.commit()
    return {"thread_id": str(thread.id), "contact_id": str(thread.contact_id), "message_id": str(message.id), "sender_id": "923001112233",
            "channel": "whatsapp", "channel_identity_id": str(thread.channel_identity_id), "access_token": "token"}


def answer_with(monkeypatch, reply="Hello!", decision="reply", before=None, **telemetry):
    runs = []

    async def graph(state):
        runs.append(state)
        if before:
            await before()
        return {**state, "final_response": reply, "decision": decision, "intent": "product_sales",
                "raw_content": "kurta ki price?", "telemetry": {"model": "test", **telemetry}}

    monkeypatch.setattr(redis_consumer.compiled_agent_graph, "ainvoke", graph)
    return runs


async def outbound(db):
    async with db() as session:
        return (await session.scalars(select(Message).where(Message.direction == "outbound"))).all()


async def test_the_reply_is_sent_from_the_channels_number_and_saved(db, job, redis, monkeypatch, takeovers):
    answer_with(monkeypatch, transcribed=True, frustration=0.2)
    meta = Meta()

    await process_job(job, redis, meta)

    assert meta.sent[0]["text"] == "Hello!" and meta.sent[0]["phone_number_id"] == "phone-1"
    [reply] = await outbound(db)
    assert reply.status == "sent" and reply.external_message_id == "wamid.1"
    async with db() as session:
        inbound = await session.get(Message, uuid.UUID(job["message_id"]))
    assert inbound.transcript == "kurta ki price?" and inbound.content is None
    assert inbound.detected_intent == "product_sales" and float(inbound.frustration_score) == 0.2


async def test_a_person_who_takes_over_while_the_ai_is_writing_is_not_talked_over(db, job, redis, monkeypatch, takeovers):
    async def take_over():
        async with db() as session:
            await session.execute(update(Thread).values(bot_active=False))
            await session.commit()

    answer_with(monkeypatch, before=take_over)
    meta = Meta()

    await process_job(job, redis, meta)

    assert meta.sent == [] and await outbound(db) == []


async def test_taking_over_waits_for_a_reply_that_is_already_going_out(db, job, redis, monkeypatch, takeovers):
    answer_with(monkeypatch)
    order = []

    class SlowMeta(Meta):
        async def send_message(self, **kwargs):
            clicking = asyncio.create_task(click())
            await asyncio.sleep(0.2)
            order.append("sent")
            self.clicking = clicking
            return await super().send_message(**kwargs)

    async def click():
        async with db() as session:
            await session.execute(update(Thread).values(bot_active=False))
            await session.commit()
        order.append("taken over")

    meta = SlowMeta()
    await process_job(job, redis, meta)
    await meta.clicking

    assert order == ["sent", "taken over"]


async def test_when_the_database_cannot_be_asked_nothing_is_sent(db, job, redis, monkeypatch, takeovers):
    answer_with(monkeypatch)
    calls = {"n": 0}

    def failing_after_analysis():
        calls["n"] += 1
        if calls["n"] > 2:  # credentials, analysis, then the check
            raise RuntimeError("database down")
        return db()

    monkeypatch.setattr(redis_consumer, "async_session_factory", failing_after_analysis)
    meta = Meta()

    with pytest.raises(RuntimeError):
        await process_job(job, redis, meta)
    assert meta.sent == []


async def test_a_retry_sends_the_same_answer_without_asking_the_ai_again(db, job, redis, monkeypatch, takeovers):
    runs = answer_with(monkeypatch)
    meta = Meta(MetaTransientError("503"))

    with pytest.raises(MetaTransientError):
        await process_job(job, redis, meta)
    await process_job(job, redis, meta)
    await process_job(job, redis, meta)

    assert len(runs) == 1 and len(meta.sent) == 1 and len(await outbound(db)) == 1


async def test_a_loop_with_another_bot_is_stopped(db, thread, job, redis, monkeypatch, takeovers):
    answer_with(monkeypatch)
    async with db() as session:
        session.add_all([Message(thread_id=thread.id, contact_id=thread.contact_id, direction="outbound", channel_type="whatsapp",
                                 is_ai_generated=True, raw_payload={}) for _ in range(settings.MAX_REPLIES_PER_MINUTE)])
        await session.commit()
    meta = Meta()

    await process_job(job, redis, meta)

    assert meta.sent == [] and "paused" in takeovers[0]
    async with db() as session:
        assert await session.scalar(select(Thread.bot_active)) is False


async def test_a_channel_without_a_token_shows_the_reply_as_failed(db, job, redis, monkeypatch, takeovers):
    answer_with(monkeypatch)
    meta = Meta()

    await process_job({**job, "access_token": ""}, redis, meta)

    [reply] = await outbound(db)
    assert reply.status == "failed" and "Reconnect" in reply.raw_payload["send_error"]["error"]


def handoff_state(thread, **telemetry):
    return {"thread_id": str(thread.id), "contact_id": str(thread.contact_id), "channel": "whatsapp", "raw_content": "insan se baat karni hai",
            "ai_config": {}, "telemetry": telemetry, "final_response": "", "decision": "reply"}


async def test_handing_over_pauses_the_ai_once_and_answers_in_the_customers_language(db, thread, takeovers):
    state = await hand_off(handoff_state(thread))
    assert state["decision"] == "handoff" and "hamari team" in state["final_response"]

    # A person already has it: neither they nor the customer hear it again.
    again = await hand_off(handoff_state(thread))
    assert again["decision"] == "ignore" and again["final_response"] == ""
    assert len(takeovers) == 1


async def test_a_handover_laravel_already_made_still_tells_the_customer(db, thread, takeovers):
    async with db() as session:
        await session.execute(update(Thread).values(bot_active=False))
        await session.commit()

    state = await hand_off(handoff_state(thread, action="handoff"))

    assert state["decision"] == "handoff" and state["final_response"] and takeovers == []


async def test_no_reply_is_sent_after_a_takeover_however_often_it_is_clicked(db, job, redis, monkeypatch, takeovers):
    """Takeover storm (SR-1): the buttons are clicked all the time while 60 or more replies go out."""
    answer_with(monkeypatch)
    monkeypatch.setattr(settings, "MAX_REPLIES_PER_MINUTE", 1000)
    active, wrong, clicks = True, [], 0

    class WatchingMeta(Meta):
        async def send_message(self, **kwargs):
            before = active
            await asyncio.sleep(0.005)  # a click that lands here must wait
            if not (before and active):
                wrong.append(kwargs)
            return await super().send_message(**kwargs)

    async def storm():
        nonlocal active, clicks
        while True:
            async with db() as session:
                await session.execute(update(Thread).values(bot_active=not active))
                # The row is ours now: nobody else can be sending.
                active = not active
                await session.commit()
            clicks += 1
            await asyncio.sleep(0.01)

    meta = WatchingMeta()
    clicking = asyncio.create_task(storm())
    replies = 0
    # On a slow machine 60 replies can be over before there were enough clicks.
    while replies < 60 or (clicks <= 20 and replies < 600):
        await process_job({**job, "message_id": str(uuid.uuid4())}, redis, meta)
        replies += 1
    clicking.cancel()

    assert wrong == []
    assert clicks > 20 and 0 < len(meta.sent) < replies, "the storm must hit some replies and miss others"


@pytest.mark.parametrize("error", [MetaUncertainError("no answer"), asyncio.CancelledError()])
async def test_a_reply_that_may_have_arrived_is_checked_by_a_person(db, job, redis, monkeypatch, takeovers, error):
    answer_with(monkeypatch)
    meta = Meta(error)
    with pytest.raises(type(error)):
        await process_job(job, redis, meta)

    await process_job(job, redis, meta)
    await process_job(job, redis, meta)

    assert meta.sent == [] and len(takeovers) == 1 and "Hello!" in takeovers[0]


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")
async def test_killed_workers_lose_nothing_and_answer_nothing_twice(redis):
    result = await crash_test(messages=100)
    assert (result["lost"], result["replied_twice"], result["unfinished"]) == (0, 0, 0) and result["workers_killed"] > 0, result
