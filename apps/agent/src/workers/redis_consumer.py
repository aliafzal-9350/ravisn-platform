"""Inbound AI worker: turns queued customer messages into AI replies.

Jobs arrive on a Redis Stream (settings.INBOUND_AI_STREAM) written by Laravel's
PushInboundToAiJob and are read through a consumer group, so:

- a job is only removed once it has been handled; if the worker crashes, the
  job stays pending and is taken over (XAUTOCLAIM) instead of being lost;
- up to AGENT_WORKER_CONCURRENCY jobs run at once, but only one per
  conversation, so replies never overtake each other;
- a text message waits AI_DEBOUNCE_SECONDS; when the customer has sent more in
  the meantime, it steps aside and the newest message answers the whole burst;
- failures are retried with backoff and, after AI_MAX_ATTEMPTS, moved to the
  dead-letter stream (<stream>:dead) where they can be inspected.
"""
import asyncio
import json
import logging
import os
import socket
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from redis.asyncio import Redis
from redis.exceptions import ResponseError
from sqlalchemy import func, select, update

from src.config import settings
from src.db.models import ChannelIdentity, Message, Thread
from src.db.session import async_session_factory
from src.graph.graph import compiled_agent_graph
from src.graph.nodes.human_handoff_node import request_takeover
from src.services.laravel_crypt import decrypt_or_none
from src.observability import init_error_tracking
from src.services import reranker, usage
from src.services.meta_client import MetaGraphClient, MetaTransientError

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("redis_consumer")

# Release a lock only if we still own it.
_RELEASE_LOCK = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"


# How long a finished answer is kept for a retry of its delivery.
OUTCOME_TTL = 3600


def _age_ms(timestamp: Any) -> Optional[int]:
    """Milliseconds since a job was queued; None when it does not say."""
    try:
        queued = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        return max(0, int((datetime.now(timezone.utc) - queued).total_seconds() * 1000))
    except (TypeError, ValueError):
        return None


async def _channel_credentials(channel_identity_id) -> Tuple[str, Optional[str]]:
    """The channel's decrypted Meta access token and its external id.

    For WhatsApp the external id is the phone number id replies are sent from.
    Laravel stores tokens with its `encrypted` cast and never puts them in the
    queue, so a Redis read never exposes a usable credential.
    """
    if not channel_identity_id:
        return "", None
    try:
        async with async_session_factory() as session:
            row = (await session.execute(
                select(ChannelIdentity.access_token, ChannelIdentity.external_id).where(
                    ChannelIdentity.id == uuid.UUID(str(channel_identity_id))
                )
            )).first()
    except Exception as e:
        logger.error(f"[RedisConsumer] Could not load channel {channel_identity_id}: {e}")
        return "", None

    if row is None:
        return "", None

    token = decrypt_or_none(row.access_token, settings.APP_KEY)
    if row.access_token and not token:
        logger.error(
            f"[RedisConsumer] Channel {channel_identity_id} token could not be decrypted; "
            "check that the agent's APP_KEY matches Laravel's."
        )
    return token or "", row.external_id


async def _latest_inbound_message_id(thread_id) -> Optional[str]:
    """Id of the customer's most recent message in the thread, if any."""
    try:
        async with async_session_factory() as session:
            latest = await session.scalar(
                select(Message.id)
                .where(Message.thread_id == uuid.UUID(str(thread_id)), Message.direction == "inbound")
                .order_by(Message.created_at.desc())
                .limit(1)
            )
            return str(latest) if latest is not None else None
    except Exception as e:
        logger.warning(f"[RedisConsumer] Latest-message lookup failed, not debouncing: {e}")
        return None


async def _answer(job: Dict[str, Any], access_token: str, redis_client: Redis) -> Dict[str, Any]:
    """Run the agent for one message, once: a retry of a failed delivery reuses its answer.

    Running it again could contradict what it already did (it may have paused
    the AI, or settled an order) and would cost a second model call.
    """
    message_id = job.get("message_id")
    key = f"ai:outcome:{message_id}"
    if message_id and (saved := await redis_client.get(key)):
        return json.loads(saved)

    usage.start()
    final = await compiled_agent_graph.ainvoke({
        "tenant_id": job.get("tenant_id"),
        "thread_id": str(job.get("thread_id")),
        "message_id": str(message_id) if message_id else None,
        "contact_id": str(job.get("contact_id")),
        "channel": job.get("channel", "whatsapp"),
        "channel_identity_id": str(job.get("channel_identity_id", "")),
        "sender_id": str(job.get("sender_id")),
        "message_type": job.get("message_type", "text"),
        "raw_content": job.get("content"),
        "media_id": job.get("media_id"),
        "mime_type": job.get("mime_type"),
        "access_token": access_token,
        "messages": [],
        "rag_context": "",
        "intent": "",
        "final_response": "",
        "decision": "reply",
        "telemetry": {},
        "ai_config": job.get("ai_config") or {},
    })
    telemetry = final.get("telemetry", {})
    telemetry.update(usage.summary())
    outcome = {
        "reply": final.get("final_response") or "",
        "decision": final.get("decision", "reply"),
        "intent": final.get("intent") or None,
        "telemetry": telemetry,
        "transcript": final.get("raw_content") if telemetry.get("transcribed") else None,
    }
    if message_id:
        await redis_client.set(key, json.dumps(outcome, default=str), ex=OUTCOME_TTL)
    return outcome


async def _save_analysis(job: Dict[str, Any], outcome: Dict[str, Any]) -> None:
    """Store what the customer said (voice notes), wanted and felt on their own message."""
    telemetry = outcome["telemetry"]
    values = {
        "transcript": outcome["transcript"],
        # Before escalation: "wants a refund, furious" says more than "escalated".
        "detected_intent": telemetry.get("intent_before_escalation") or outcome["intent"],
        "frustration_score": telemetry.get("frustration"),
    }
    values = {key: value for key, value in values.items() if value is not None}
    if not job.get("message_id") or not values:
        return
    async with async_session_factory() as session:
        await session.execute(update(Message).where(Message.id == uuid.UUID(str(job["message_id"]))).values(**values))
        await session.commit()


async def process_job(job_data: Dict[str, Any], redis_client: Redis, meta_client: MetaGraphClient) -> None:
    """Run the agent for one inbound message and deliver the reply.

    Raises on failures worth retrying (the graph, the database or Meta being
    unreachable). A reply Meta refuses for good (invalid token, closed 24h
    window) is stored as failed instead, because retrying cannot fix it.
    """
    thread_id = job_data.get("thread_id")
    contact_id = job_data.get("contact_id")
    channel = job_data.get("channel", "whatsapp")
    message_id = job_data.get("message_id")

    access_token, external_id = await _channel_credentials(job_data.get("channel_identity_id"))
    # Jobs queued before the token moved out of Redis still carry it.
    access_token = access_token or job_data.get("access_token", "")

    logger.info(f"📥 Processing AI Task for Thread: {thread_id} | Type: {job_data.get('message_type', 'text')}")
    outcome = await _answer(job_data, access_token, redis_client)
    await _save_analysis(job_data, outcome)

    reply, telemetry = outcome["reply"], outcome["telemetry"]
    telemetry["steps"] = {**(job_data.get("_waits") or {}), **telemetry.get("steps", {})}
    if not reply or outcome["decision"] == "ignore":
        return

    async with async_session_factory() as session:
        # Held until the reply is sent and saved. A member of staff who clicks
        # "Take over" meanwhile waits a moment and then sees the reply; one who
        # clicked before this line is never talked over. If the database cannot
        # tell us, the error sends nothing and the job is retried.
        thread = (await session.execute(
            select(Thread.id, Thread.bot_active).where(Thread.id == uuid.UUID(str(thread_id))).with_for_update(key_share=True)
        )).first()
        if thread is None:
            logger.info(f"[RedisConsumer] Thread {thread_id} no longer exists; nothing sent.")
            return
        if outcome["decision"] == "reply" and not thread.bot_active:
            logger.info(f"⏸️  AI reply for thread {thread_id} not sent: a person has taken over")
            return

        # Two bots answering each other would go on forever.
        recent = await session.scalar(select(func.count()).select_from(Message).where(
            Message.contact_id == uuid.UUID(str(contact_id)), Message.is_ai_generated.is_(True),
            Message.direction == "outbound", Message.created_at > datetime.utcnow() - timedelta(minutes=1),
        ))
        if outcome["decision"] == "reply" and recent >= settings.MAX_REPLIES_PER_MINUTE:
            await session.execute(update(Thread).where(Thread.id == thread.id).values(bot_active=False, status="human_takeover"))
            await session.commit()
            logger.warning(f"[RedisConsumer] {recent} AI replies to one contact in a minute; thread {thread_id} paused")
            await request_takeover(thread_id, contact_id, channel, f"The AI was paused after {recent} replies in one minute. This may be another bot.")
            return

        # A retried job must never send the same reply twice.
        replied_key = f"ai:replied:{message_id}" if message_id else None
        if replied_key and not await redis_client.set(replied_key, "sending", nx=True, ex=86400):
            if await redis_client.get(replied_key) != "sending":
                logger.info(f"[RedisConsumer] Reply for message {message_id} was already sent; skipping duplicate.")
                return
            # The last attempt stopped between asking Meta and hearing back. Meta cannot be asked
            # whether the customer got it, so a person looks instead of a second or no reply.
            await session.execute(update(Thread).where(Thread.id == thread.id).values(bot_active=False, status="human_takeover"))
            await session.commit()
            await redis_client.set(replied_key, "unknown", ex=86400)
            logger.warning(f"[RedisConsumer] It is unclear whether message {message_id} was answered; thread {thread_id} paused")
            await request_takeover(thread_id, contact_id, channel, f"It is unclear whether the customer got this reply: {reply[:300]}")
            return

        external_msg_id, send_error = None, None
        if access_token:
            sending = time.perf_counter()
            try:
                result = await meta_client.send_message(
                    channel=channel,
                    recipient_id=job_data.get("sender_id"),
                    text=reply,
                    access_token=access_token,
                    phone_number_id=external_id if channel == "whatsapp" else None,
                )
            except MetaTransientError:
                # Not sent: the retry must be allowed to try.
                if replied_key:
                    await redis_client.delete(replied_key)
                raise
            if replied_key:
                await redis_client.set(replied_key, "sent", ex=86400)
            telemetry["steps"]["send"] = int((time.perf_counter() - sending) * 1000)
            if result.get("error"):
                send_error = {"status_code": result.get("status_code"), "error": str(result["error"])[:1000]}
            else:
                external_msg_id = (result.get("messages") or [{}])[0].get("id") or result.get("message_id")
        else:
            send_error = {"error": "This channel has no usable access token. Reconnect it on the Channels page."}

        now = datetime.utcnow()
        message = Message(
            id=uuid.uuid4(),
            thread_id=thread.id,
            contact_id=uuid.UUID(str(contact_id)),
            direction="outbound",
            channel_type=channel,
            external_message_id=external_msg_id,
            message_type="text",
            content=reply,
            status="failed" if send_error else "sent",
            is_ai_generated=True,
            ai_model=telemetry.get("model"),
            detected_intent=outcome["intent"],
            prompt_tokens=telemetry.get("prompt_tokens"),
            completion_tokens=telemetry.get("completion_tokens"),
            latency_ms=telemetry.get("latency_ms"),
            raw_payload={"telemetry": telemetry, **({"send_error": send_error} if send_error else {})},
            created_at=now,
        )
        try:
            session.add(message)
            await session.execute(update(Thread).where(Thread.id == thread.id).values(last_message_at=now))
            await session.commit()
        except Exception as e:
            # The customer has it, so a retry would not help.
            logger.error(f"[RedisConsumer] The reply to {thread_id} was sent but could not be saved: {e}")

    await _announce(redis_client, message)


async def _announce(redis_client: Redis, message: Message) -> None:
    """Show the reply in open inboxes right away."""
    telemetry = message.raw_payload["telemetry"]
    try:
        await redis_client.publish(settings.CRM_BROADCAST_CHANNEL, json.dumps({
            "event": "MessageCreated",
            "thread_id": str(message.thread_id),
            "message": {
                "id": str(message.id),
                "thread_id": str(message.thread_id),
                "contact_id": str(message.contact_id),
                "direction": message.direction,
                "channel_type": message.channel_type,
                "message_type": message.message_type,
                "content": message.content,
                "status": message.status,
                "is_ai_generated": True,
                "ai_model": message.ai_model,
                "detected_intent": message.detected_intent,
                "latency_ms": message.latency_ms,
                "prompt_tokens": message.prompt_tokens,
                "completion_tokens": message.completion_tokens,
                "telemetry": telemetry,
                "rag_chunk": telemetry.get("cited_chunk"),
                "created_at": f"{message.created_at.isoformat()}Z",
            },
        }))
    except Exception as e:
        logger.warning(f"[RedisConsumer] Pub/Sub broadcast skipped: {e}")


class InboundWorker:
    """Consumes the AI job stream: concurrent, ordered per conversation, crash-safe."""

    def __init__(
        self,
        redis_client: Redis,
        handler: Callable[[Dict[str, Any]], Awaitable[None]],
        latest_inbound_id: Callable[[Any], Awaitable[Optional[str]]] = _latest_inbound_message_id,
        *,
        stream: Optional[str] = None,
        group: Optional[str] = None,
        consumer: Optional[str] = None,
        legacy_list: Optional[str] = None,
        concurrency: Optional[int] = None,
        debounce_seconds: Optional[float] = None,
        max_attempts: Optional[int] = None,
        claim_idle_ms: Optional[int] = None,
        block_ms: int = 2000,
        lock_ttl_ms: int = 180_000,
        lock_wait_seconds: float = 120.0,
        backoff_base_seconds: float = 2.0,
    ):
        self.redis = redis_client
        self.handler = handler
        self.latest_inbound_id = latest_inbound_id
        self.stream = stream or settings.INBOUND_AI_STREAM
        self.dead_letter = f"{self.stream}:dead"
        self.group = group or settings.AI_WORKER_GROUP
        self.consumer = consumer or f"{socket.gethostname()}-{os.getpid()}"
        self.legacy_list = legacy_list if legacy_list is not None else settings.INBOUND_AI_STREAM_KEY
        self.concurrency = concurrency or settings.AGENT_WORKER_CONCURRENCY
        self.debounce_seconds = settings.AI_DEBOUNCE_SECONDS if debounce_seconds is None else debounce_seconds
        self.max_attempts = max_attempts or settings.AI_MAX_ATTEMPTS
        self.claim_idle_ms = claim_idle_ms if claim_idle_ms is not None else settings.AI_CLAIM_IDLE_MS
        self.block_ms = block_ms
        self.lock_ttl_ms = lock_ttl_ms
        self.lock_wait_seconds = lock_wait_seconds
        self.backoff_base_seconds = backoff_base_seconds
        self._running: set = set()

    async def setup(self) -> None:
        try:
            await self.redis.xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def enqueue(self, job: Dict[str, Any], attempt: int = 1) -> str:
        return await self.redis.xadd(
            self.stream, {"payload": json.dumps(job), "attempt": str(attempt)}, maxlen=10_000, approximate=True
        )

    async def drain_legacy_list(self) -> int:
        """Move jobs queued on the old Redis list into the stream."""
        if not self.legacy_list:
            return 0
        moved = 0
        while (raw := await self.redis.lpop(self.legacy_list)) is not None:
            try:
                await self.enqueue(json.loads(raw))
                moved += 1
            except ValueError:
                await self.redis.xadd(self.dead_letter, {"payload": str(raw), "error": "unreadable legacy job"})
        if moved:
            logger.info(f"[RedisConsumer] Moved {moved} job(s) from legacy list {self.legacy_list} into {self.stream}")
        return moved

    async def fetch(self, count: int) -> List[Tuple[str, Dict[str, Any]]]:
        """Jobs abandoned by a crashed worker first, then new ones."""
        entries: List[Tuple[str, Dict[str, Any]]] = []

        claimed = await self.redis.xautoclaim(
            self.stream, self.group, self.consumer, min_idle_time=self.claim_idle_ms, start_id="0-0", count=count
        )
        for entry_id, fields in (claimed[1] if claimed else []):
            if fields is None:
                continue
            pending = await self.redis.xpending_range(self.stream, self.group, min=entry_id, max=entry_id, count=1)
            deliveries = pending[0]["times_delivered"] if pending else 1
            entries.append((entry_id, {**fields, "_deliveries": deliveries}))

        remaining = count - len(entries)
        if remaining > 0:
            response = await self.redis.xreadgroup(
                self.group, self.consumer, {self.stream: ">"}, count=remaining, block=self.block_ms
            )
            for _stream, items in response or []:
                entries.extend(items)

        return entries

    async def handle_entry(self, entry_id: str, fields: Dict[str, Any]) -> None:
        attempt = int(fields.get("attempt", 1))
        try:
            try:
                job = json.loads(fields["payload"])
            except (KeyError, TypeError, ValueError):
                await self._dead_letter(fields, "unreadable payload")
                return

            # Taken over after a crash more often than allowed: it probably
            # crashes the worker itself, so stop retrying it.
            if int(fields.get("_deliveries", 1)) > self.max_attempts:
                await self._dead_letter(fields, "worker crashed while handling this job")
                return

            try:
                queued, started = _age_ms(job.get("timestamp")), time.perf_counter()
                if await self._superseded(job):
                    logger.info(f"[RedisConsumer] Message {job.get('message_id')} superseded by a newer one; answering that instead.")
                    return
                burst = int((time.perf_counter() - started) * 1000)
                async with self._thread_lock(job.get("thread_id")):
                    waits = {"queue_wait": queued, "burst_wait": burst} if queued is not None else {"burst_wait": burst}
                    await self.handler({**job, "_waits": waits})
            except Exception as e:
                if attempt < self.max_attempts:
                    logger.warning(f"[RedisConsumer] Job {entry_id} failed (attempt {attempt}/{self.max_attempts}), retrying: {e}")
                    await asyncio.sleep(self.backoff_base_seconds * attempt)
                    await self.enqueue(job, attempt + 1)
                else:
                    logger.error(f"[RedisConsumer] Job {entry_id} failed {attempt} times; moved to {self.dead_letter}: {e}", exc_info=True)
                    await self._dead_letter(fields, repr(e))
        finally:
            # Both or neither: an entry that is acknowledged but not removed would
            # stay in the stream, and no worker would ever be given it again.
            async with self.redis.pipeline(transaction=True) as finish:
                await finish.xack(self.stream, self.group, entry_id).xdel(self.stream, entry_id).execute()

    async def _dead_letter(self, fields: Dict[str, Any], reason: str) -> None:
        clean = {k: str(v) for k, v in fields.items() if not k.startswith("_")}
        await self.redis.xadd(
            self.dead_letter,
            {**clean, "error": reason[:1000], "failed_at": datetime.now(timezone.utc).isoformat()},
            maxlen=10_000,
            approximate=True,
        )

    async def _superseded(self, job: Dict[str, Any]) -> bool:
        """After the quiet period, is there a newer customer message in this thread?

        Only text steps aside: a voice note or image still gets its own
        processing so its content is not lost.
        """
        if job.get("message_type", "text") != "text" or not job.get("thread_id") or not job.get("message_id"):
            return False

        wait = self.debounce_seconds
        queued_at = job.get("timestamp")
        if queued_at:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(str(queued_at).replace("Z", "+00:00"))).total_seconds()
                wait = min(self.debounce_seconds, max(0.0, self.debounce_seconds - age))
            except ValueError:
                pass
        if wait > 0:
            await asyncio.sleep(wait)

        latest = await self.latest_inbound_id(job["thread_id"])
        return latest is not None and str(latest) != str(job["message_id"])

    @asynccontextmanager
    async def _thread_lock(self, thread_id):
        """One job per conversation at a time, across all worker processes."""
        if not thread_id:
            yield
            return

        key = f"ai:lock:thread:{thread_id}"
        token = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.lock_wait_seconds
        while not await self.redis.set(key, token, nx=True, px=self.lock_ttl_ms):
            if loop.time() > deadline:
                raise TimeoutError(f"conversation {thread_id} stayed busy for {self.lock_wait_seconds}s")
            await asyncio.sleep(0.2)
        try:
            yield
        finally:
            await self.redis.eval(_RELEASE_LOCK, 1, key, token)

    async def run_once(self) -> int:
        """Start as many jobs as there are free slots; returns how many started."""
        self._running = {task for task in self._running if not task.done()}
        free = self.concurrency - len(self._running)
        if free <= 0:
            await asyncio.wait(self._running, return_when=asyncio.FIRST_COMPLETED)
            return 0

        entries = await self.fetch(free)
        for entry_id, fields in entries:
            self._running.add(asyncio.create_task(self.handle_entry(entry_id, fields)))
        return len(entries)

    async def wait_idle(self) -> None:
        """Wait for every started job to finish."""
        if self._running:
            await asyncio.gather(*self._running, return_exceptions=True)
        self._running = set()

    async def run_forever(self) -> None:
        await self.setup()
        logger.info(
            f"⚡ [FastAPI Agent Worker] Consuming {self.stream} as {self.group}/{self.consumer} "
            f"(concurrency {self.concurrency}, debounce {self.debounce_seconds}s)"
        )
        while True:
            try:
                await self.drain_legacy_list()
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"❌ [RedisConsumer] Worker loop error: {e}", exc_info=True)
                await asyncio.sleep(1)


async def run_inbound_worker():
    init_error_tracking("agent-worker")
    reranker.start_loading()
    redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    meta_client = MetaGraphClient()
    worker = InboundWorker(redis_client, lambda job: process_job(job, redis_client, meta_client))
    await worker.run_forever()


if __name__ == "__main__":
    asyncio.run(run_inbound_worker())
