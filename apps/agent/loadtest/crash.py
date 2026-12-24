"""Does every message get exactly one reply when workers are killed at random? (QA-1)

    TEST_DATABASE_URL=postgresql+asyncpg://... python -m loadtest.crash --messages 1000

Uses the real worker, Redis and PostgreSQL (its own schema and stream, removed
afterwards). Only the AI and Meta are stand-ins, so nothing is sent to anyone.
Workers are killed with SIGKILL, so they get no chance to clean up.
"""
import argparse
import asyncio
import json
import os
import random
import signal
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from src.config import settings
from src.db.models import Base, ChannelIdentity, Contact, Message, Thread
from src.workers import redis_consumer
from src.workers.redis_consumer import InboundWorker, process_job


def engine_for(schema: str) -> AsyncEngine:
    return create_async_engine(os.environ["TEST_DATABASE_URL"], connect_args={"server_settings": {"search_path": f"{schema},public", "timezone": "UTC"}})


async def worker(run: str) -> None:
    """One worker process, until it is killed."""
    redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    redis_consumer.async_session_factory = async_sessionmaker(engine_for(run), expire_on_commit=False, autoflush=False)

    class Graph:
        async def ainvoke(self, state: Dict[str, Any]) -> Dict[str, Any]:
            await asyncio.sleep(random.uniform(0.01, 0.05))
            return {**state, "final_response": state["message_id"], "decision": "reply", "intent": "faq_inquiry", "telemetry": {"model": "stand-in"}}

    class Meta:
        async def send_message(self, text: str, **_kwargs: Any) -> Dict[str, Any]:
            await asyncio.sleep(random.uniform(0, 0.02))
            await redis.rpush(f"{run}:sent", text)
            # The answer needs time as well: being killed here is the difficult case.
            await asyncio.sleep(random.uniform(0, 0.02))
            return {"messages": [{"id": f"wamid.{text}"}]}

    async def ask_a_person(thread_id: Any, *_args: Any) -> None:
        await redis.sadd(f"{run}:person", str(thread_id))

    setattr(redis_consumer, "compiled_agent_graph", Graph())
    setattr(redis_consumer, "request_takeover", ask_a_person)
    await InboundWorker(
        redis, lambda job: process_job(job, redis, Meta()), stream=f"{run}:stream", group="crash", legacy_list="", debounce_seconds=0,
        # Short, so that the work of a killed worker is taken over within the test.
        claim_idle_ms=1500, lock_ttl_ms=1000, block_ms=100, max_attempts=20,
    ).run_forever()


async def crash_test(messages: int, workers: int = 3, kill_every: float = 0.4) -> Dict[str, Any]:
    run = f"crash_{uuid.uuid4().hex[:12]}"
    redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    engine = engine_for(run)
    processes = []
    kills = 0
    start = time.monotonic()

    async def spawn():
        # Its database pool and everything else in it dies with it.
        return await asyncio.create_subprocess_exec(sys.executable, "-m", "loadtest.crash", "--worker", run, stderr=asyncio.subprocess.DEVNULL)

    try:
        async with engine.begin() as connection:
            await connection.execute(text(f"CREATE SCHEMA {run}"))
            await connection.run_sync(Base.metadata.create_all, checkfirst=False)
        threads = {str(uuid.uuid4()): str(uuid.uuid4()) for _ in range(messages)}
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            channel = ChannelIdentity(id=uuid.uuid4(), channel_type="whatsapp", account_name="Test", external_id="1", access_token="", webhook_verify_token="v")
            contacts = {thread: uuid.uuid4() for thread in threads}
            session.add(channel)
            session.add_all([Contact(id=contact, phone_number=f"92300{number:07}") for number, contact in enumerate(contacts.values())])
            await session.flush()
            session.add_all([Thread(id=uuid.UUID(thread), contact_id=contacts[thread], channel_identity_id=channel.id, channel_type="whatsapp", bot_active=True) for thread in threads])
            await session.flush()
            session.add_all([Message(id=uuid.UUID(message), thread_id=uuid.UUID(thread), contact_id=contacts[thread], direction="inbound",
                                     channel_type="whatsapp", content="hi", raw_payload={}) for thread, message in threads.items()])
            await session.commit()
        for thread, message in threads.items():
            await redis.xadd(f"{run}:stream", {"attempt": "1", "payload": json.dumps({
                "thread_id": thread, "message_id": message, "contact_id": str(contacts[thread]), "channel_identity_id": str(channel.id), "sender_id": "1",
                "channel": "whatsapp", "content": "hi", "access_token": "stand-in", "timestamp": datetime.now(timezone.utc).isoformat()})})

        processes = [await spawn() for _ in range(workers)]
        deadline = start + 60 + messages / 5
        while await redis.xlen(f"{run}:stream") and time.monotonic() < deadline:
            await asyncio.sleep(random.uniform(0.5, 1.5) * kill_every)
            # Only while there is work, and never one that is still starting.
            if kills < messages / 20 and await redis.llen(f"{run}:sent") > kills * 10:
                victim = random.randrange(workers)
                processes[victim].send_signal(signal.SIGKILL)
                await processes[victim].wait()
                processes[victim] = await spawn()
                kills += 1

        sent = await redis.lrange(f"{run}:sent", 0, -1)
        person = await redis.smembers(f"{run}:person")
        return {
            "messages": messages, "workers_killed": kills, "seconds": round(time.monotonic() - start, 1),
            "replied": len(set(sent)), "replied_twice": len(sent) - len(set(sent)), "handed_to_a_person": len(person),
            # Neither answered nor given to a person.
            "lost": sum(message not in set(sent) and thread not in person for thread, message in threads.items()),
            "unfinished": await redis.xlen(f"{run}:stream"), "dead_letters": await redis.xlen(f"{run}:stream:dead"),
        }
    finally:
        for process in processes:
            if process.returncode is None:
                process.kill()
                await process.wait()
        async with engine.begin() as connection:
            await connection.execute(text(f"DROP SCHEMA IF EXISTS {run} CASCADE"))
        await engine.dispose()
        await redis.delete(*[f"{run}:{name}" for name in ("stream", "stream:dead", "sent", "person")],
                           *[f"ai:{kind}:{message}" for message in (threads.values() if "threads" in locals() else []) for kind in ("replied", "outcome")])
        await redis.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--messages", type=int, default=1000)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.worker:
        asyncio.run(worker(options.worker))
    else:
        result = asyncio.run(crash_test(options.messages))
        print(json.dumps(result, indent=2))
        sys.exit(bool(result["lost"] or result["replied_twice"] or result["unfinished"]))
