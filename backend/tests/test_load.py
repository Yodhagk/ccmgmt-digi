"""More concurrent requests than database connections must queue, not deadlock the thread pool."""
import anyio
import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import db
from app.core.security import create_token
from app.main import app
from app.models import Organization, User

REQUESTS, CONNECTIONS = 120, 3


def test_burst_larger_than_the_connection_pool(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'load.db').as_posix()}", connect_args={"check_same_thread": False},
                           pool_size=CONNECTIONS, max_overflow=0, pool_timeout=3)
    db.Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker(engine, expire_on_commit=False))
    monkeypatch.setattr(db, "request_slots", anyio.Semaphore(CONNECTIONS), raising=False)
    with db.SessionLocal() as session:
        org = Organization(name="burst")
        session.add(org)
        session.flush()
        user = User(org_id=org.id, email="burst@example.com", full_name="Burst", password_hash="x", role="org_admin")
        if hasattr(user, "email_verified"):
            user.email_verified = True
        session.add(user)
        session.commit()
        headers = {"Authorization": f"Bearer {create_token(user)}"}

    async def burst():
        statuses = []
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as client:
            async def hit():
                statuses.append((await client.get("/api/v1/customers")).status_code)

            async with anyio.create_task_group() as group:
                for _ in range(REQUESTS):
                    group.start_soon(hit)
        return statuses

    assert anyio.run(burst) == [200] * REQUESTS
    engine.dispose()
