import importlib

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings


@pytest.fixture
def session_module(monkeypatch):
    # Settings require an explicit password; supply test-only values before the
    # session module builds its process-wide engine.
    monkeypatch.setenv("DB_PASSWORD", "unit-test-secret")
    monkeypatch.setenv("DB_HOST", "db.test")
    monkeypatch.setenv("DB_PORT", "5544")
    monkeypatch.setenv("DB_NAME", "unit_test_db")
    monkeypatch.setenv("DB_USER", "unit_test_user")
    get_settings.cache_clear()
    module = importlib.reload(importlib.import_module("backend.app.db.session"))
    yield module
    get_settings.cache_clear()


def test_engine_uses_settings_without_connecting(session_module):
    from sqlalchemy import event

    connection_attempts = []

    def record_connection(*_args, **_kwargs):
        connection_attempts.append(True)

    event.listen(session_module.engine.sync_engine, "connect", record_connection)

    url = session_module.engine.url
    assert url.drivername == "postgresql+asyncpg"
    assert url.username == "unit_test_user"
    assert url.password == "unit-test-secret"
    assert url.host == "db.test"
    assert url.port == 5544
    assert url.database == "unit_test_db"
    assert "unit-test-secret" not in str(url)
    assert connection_attempts == []


@pytest.mark.asyncio
async def test_get_db_creates_and_closes_a_fresh_session(session_module, monkeypatch):
    sessions = []

    class FakeSessionContext:
        def __init__(self):
            self.session = AsyncSession(bind=session_module.engine)
            self.closed = False
            sessions.append(self)

        async def __aenter__(self):
            return self.session

        async def __aexit__(self, *_exc_info):
            await self.session.close()
            self.closed = True

    monkeypatch.setattr(
        session_module,
        "async_session_factory",
        FakeSessionContext,
    )

    first_generator = session_module.get_db()
    first_session = await anext(first_generator)
    second_generator = session_module.get_db()
    second_session = await anext(second_generator)

    assert isinstance(first_session, AsyncSession)
    assert first_session is not second_session
    assert len(sessions) == 2
    assert all(isinstance(session, FakeSessionContext) for session in sessions)

    await first_generator.aclose()
    await second_generator.aclose()

    assert all(session.closed for session in sessions)


def test_session_factory_uses_async_session(session_module):
    assert session_module.async_session_factory.class_ is AsyncSession
    assert session_module.async_session_factory.kw.get("expire_on_commit") is False
