"""The inbound AI worker against a real Redis: durability, ordering, bursts."""
import asyncio
import json
import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from redis.asyncio import Redis

from src.config import settings
from src.workers.redis_consumer import InboundWorker


@pytest_asyncio.fixture
async def redis_client():
    client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    try:
        await client.ping()
    except Exception:
        pytest.skip("Redis is not reachable")
    yield client
    await client.aclose()


@pytest_asyncio.fixture
async def stream(redis_client):
    name = f"test:ai:{uuid.uuid4().hex}"
    yield name
    await redis_client.delete(name, f"{name}:dead", f"{name}:legacy")


def make_worker(redis_client, stream, handler, latest=None, **overrides):
    async def no_newer_message(_thread_id):
        return None

    options = dict(
        stream=stream, group="test-workers", consumer="test-1", legacy_list=f"{stream}:legacy",
        concurrency=4, debounce_seconds=0, max_attempts=3, claim_idle_ms=60_000,
        block_ms=50, backoff_base_seconds=0,
    )
    options.update(overrides)
    return InboundWorker(redis_client, handler, latest or no_newer_message, **options)


def job(thread_id="t-1", message_id=None, message_type="text"):
    return {
        "thread_id": thread_id,
        "message_id": message_id or uuid.uuid4().hex,
        "message_type": message_type,
        "content": "hi",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


async def run_until_idle(worker, rounds=10):
    for _ in range(rounds):
        await worker.run_once()
        await worker.wait_idle()


async def test_a_handled_job_is_removed_from_the_stream(redis_client, stream):
    handled = []

    async def handler(j):
        handled.append(j["message_id"])

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    first = job()
    await worker.enqueue(first)

    await run_until_idle(worker, rounds=2)

    assert handled == [first["message_id"]]
    assert await redis_client.xlen(stream) == 0
    assert (await redis_client.xpending(stream, "test-workers"))["pending"] == 0


async def test_a_failing_job_is_retried_and_then_dead_lettered(redis_client, stream):
    calls = []

    async def handler(j):
        calls.append(j["message_id"])
        raise RuntimeError("LLM provider down")

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    await worker.enqueue(job())

    await run_until_idle(worker)

    assert len(calls) == 3, "tried exactly max_attempts times"
    dead = await redis_client.xrange(f"{stream}:dead")
    assert len(dead) == 1 and "LLM provider down" in dead[0][1]["error"]
    assert await redis_client.xlen(stream) == 0


async def test_a_transient_failure_then_success_is_delivered_once(redis_client, stream):
    calls = []

    async def handler(j):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("Meta 503")

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    await worker.enqueue(job())

    await run_until_idle(worker)

    assert len(calls) == 2
    assert await redis_client.xlen(f"{stream}:dead") == 0


async def test_a_job_abandoned_by_a_crashed_worker_is_taken_over(redis_client, stream):
    handled = []

    async def handler(j):
        handled.append(j["message_id"])

    crashed = make_worker(redis_client, stream, handler, consumer="crashed")
    await crashed.setup()
    abandoned = job()
    await crashed.enqueue(abandoned)
    # The crashed worker read the job but never acknowledged it.
    await redis_client.xreadgroup("test-workers", "crashed", {stream: ">"}, count=1)

    survivor = make_worker(redis_client, stream, handler, consumer="survivor", claim_idle_ms=0)
    await run_until_idle(survivor, rounds=2)

    assert handled == [abandoned["message_id"]]
    assert (await redis_client.xpending(stream, "test-workers"))["pending"] == 0


async def test_a_worker_killed_while_finishing_a_job_leaves_nothing_behind(redis_client, stream, monkeypatch):
    async def handler(_job):
        pass

    dying = make_worker(redis_client, stream, handler, consumer="dying")
    await dying.setup()
    await dying.enqueue(job())
    [(entry_id, fields)] = await dying.fetch(1)
    execute = redis_client.execute_command

    async def killed_after_acknowledging(*args, **options):
        result = await execute(*args, **options)
        if args[0] == "XACK":
            raise asyncio.CancelledError
        return result

    with monkeypatch.context() as patch:
        patch.setattr(redis_client, "execute_command", killed_after_acknowledging)
        await asyncio.gather(dying.handle_entry(entry_id, fields), return_exceptions=True)

    # Acknowledged but not removed, no worker would ever see it again.
    survivor = make_worker(redis_client, stream, handler, consumer="survivor", claim_idle_ms=0)
    await run_until_idle(survivor, rounds=2)
    assert await redis_client.xlen(stream) == 0


async def test_a_burst_of_texts_gets_one_reply_for_the_newest_message(redis_client, stream):
    handled = []
    burst = [job(thread_id="burst") for _ in range(3)]

    async def handler(j):
        handled.append(j["message_id"])

    async def latest(_thread_id):
        return burst[-1]["message_id"]

    worker = make_worker(redis_client, stream, handler, latest=latest)
    await worker.setup()
    for j in burst:
        await worker.enqueue(j)

    await run_until_idle(worker, rounds=2)

    assert handled == [burst[-1]["message_id"]]


async def test_voice_notes_are_never_skipped_by_the_burst_rule(redis_client, stream):
    handled = []
    voice = job(thread_id="burst", message_type="audio")
    text = job(thread_id="burst")

    async def handler(j):
        handled.append(j["message_id"])

    async def latest(_thread_id):
        return text["message_id"]

    worker = make_worker(redis_client, stream, handler, latest=latest)
    await worker.setup()
    await worker.enqueue(voice)
    await worker.enqueue(text)

    await run_until_idle(worker, rounds=2)

    assert sorted(handled) == sorted([voice["message_id"], text["message_id"]])


async def test_one_conversation_is_handled_one_job_at_a_time(redis_client, stream):
    active = {"now": 0, "max": 0}

    async def handler(j):
        active["now"] += 1
        active["max"] = max(active["max"], active["now"])
        await asyncio.sleep(0.05)
        active["now"] -= 1

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    for _ in range(3):
        await worker.enqueue(job(thread_id="same-thread", message_type="audio"))

    await run_until_idle(worker, rounds=2)

    assert active["max"] == 1


async def test_different_conversations_are_handled_in_parallel(redis_client, stream):
    active = {"now": 0, "max": 0}

    async def handler(j):
        active["now"] += 1
        active["max"] = max(active["max"], active["now"])
        await asyncio.sleep(0.1)
        active["now"] -= 1

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    for n in range(3):
        await worker.enqueue(job(thread_id=f"thread-{n}"))

    await run_until_idle(worker, rounds=2)

    assert active["max"] == 3


async def test_jobs_left_on_the_old_list_are_moved_into_the_stream(redis_client, stream):
    handled = []

    async def handler(j):
        handled.append(j["message_id"])

    worker = make_worker(redis_client, stream, handler)
    await worker.setup()
    legacy = job()
    await redis_client.rpush(f"{stream}:legacy", json.dumps(legacy))

    assert await worker.drain_legacy_list() == 1
    await run_until_idle(worker, rounds=2)

    assert handled == [legacy["message_id"]]
