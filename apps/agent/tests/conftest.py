"""A real, empty PostgreSQL schema for tests that are about the database."""
import os
import uuid

import pytest_asyncio
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.db.models import Base, ChannelIdentity, Contact, Thread

USES_DATABASE = (
    "src.graph.nodes.action_nodes",
    "src.graph.nodes.human_handoff_node",
    "src.graph.nodes.rag_retriever_node",
    "src.services.conversation_history",
    "src.workers.redis_consumer",
)


@pytest.fixture(autouse=True)
def no_resting_models(monkeypatch):
    """A model that failed in one test must not be asked last in the next."""
    monkeypatch.setattr("src.services.llm_factory._resting", {})


@pytest_asyncio.fixture
async def db(monkeypatch):
    """Session factory for a throwaway schema, also used by the code under test."""
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")

    schema = f"test_{uuid.uuid4().hex}"
    engine = create_async_engine(url, connect_args={"server_settings": {"search_path": f"{schema},public", "timezone": "UTC"}})
    async with engine.begin() as connection:
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public"))
        await connection.execute(text(f"CREATE SCHEMA {schema}"))
        # checkfirst would find Laravel's own tables in "public".
        await connection.run_sync(Base.metadata.create_all, checkfirst=False)

    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    for module in USES_DATABASE:
        monkeypatch.setattr(f"{module}.async_session_factory", factory)
    yield factory

    async with engine.begin() as connection:
        await connection.execute(text(f"DROP SCHEMA {schema} CASCADE"))
    await engine.dispose()


@pytest_asyncio.fixture
async def thread(db):
    """An open conversation the AI is answering."""
    contact = Contact(id=uuid.uuid4(), phone_number="923001112233")
    channel = ChannelIdentity(id=uuid.uuid4(), channel_type="whatsapp", account_name="Shop", external_id="phone-1",
                              access_token="", webhook_verify_token="v")
    row = Thread(id=uuid.uuid4(), contact_id=contact.id, channel_identity_id=channel.id, channel_type="whatsapp", bot_active=True)
    async with db() as session:
        session.add_all([contact, channel])
        await session.flush()
        session.add(row)
        await session.commit()
    return row
