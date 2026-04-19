# Pay Check Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Telegram bot that accepts payment screenshot → admin reviews → on approval issues a one-time invite link to a target group; with admin panel for admins/groups/templates/settings/Excel/relay-chat.

**Architecture:** aiogram 3.4 (Python 3.9 compatible) with FSM. PostgreSQL via SQLAlchemy 2.x async + asyncpg. Alembic migrations. APScheduler for weekly Excel cron. All editable runtime config kept in `settings` key/value table; defaults come from `.env` on first run.

**Tech Stack:** Python 3.9, aiogram 3.4, SQLAlchemy 2.x async, asyncpg, PostgreSQL 15, Alembic, APScheduler, openpyxl, python-dotenv, pytz. Tests: pytest + pytest-asyncio.

**Spec:** `docs/superpowers/specs/2026-04-19-pay-check-bot-design.md`

---

## File Structure

```
pay_check_bot/
├── bot/
│   ├── __init__.py
│   ├── main.py                 # entry, dispatcher wiring
│   ├── config.py               # .env loader (Settings dataclass)
│   ├── texts.py                # default templates
│   ├── states.py               # FSM States
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py             # async engine, session_maker, Base
│   │   ├── models.py           # User, Check, Admin, Setting, AdminChatLock
│   │   └── repo.py             # all CRUD
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── user.py             # /start, callbacks, photo handler
│   │   ├── admin.py            # /admin menu, settings, admins CRUD
│   │   ├── admin_chat.py       # relay (start/stop, message forward)
│   │   └── group.py            # approve/reject inline buttons
│   ├── keyboards/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   └── admin.py
│   ├── middlewares/
│   │   ├── __init__.py
│   │   └── admin_check.py
│   └── services/
│       ├── __init__.py
│       ├── settings_cache.py   # in-memory cache for settings table
│       ├── invite.py           # one-time invite link
│       ├── excel.py            # build XLSX bytes
│       └── scheduler.py        # APScheduler wiring
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/0001_initial.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_repo.py
│   ├── test_settings_cache.py
│   └── test_excel.py
├── deploy/
│   └── pay-check-bot.service
├── docker-compose.yml
├── .env.example
├── .gitignore
├── alembic.ini
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## Task 1: Project bootstrap

**Files:**
- Create: `requirements.txt`, `.env.example`, `.gitignore`, `docker-compose.yml`, `pytest.ini`, `alembic.ini`

- [ ] **Step 1: Create `requirements.txt`**

```
aiogram==3.4.1
SQLAlchemy==2.0.29
asyncpg==0.29.0
alembic==1.13.1
APScheduler==3.10.4
openpyxl==3.1.2
python-dotenv==1.0.1
pytz==2024.1
pytest==8.1.1
pytest-asyncio==0.23.6
```

- [ ] **Step 2: Create `.env.example`**

```
BOT_TOKEN=replace_with_token_from_botfather
DATABASE_URL=postgresql+asyncpg://paycheck:paycheck@localhost:5432/paycheck
DEFAULT_ADMIN_IDS=
ADMIN_REVIEW_GROUP_ID=
TARGET_GROUP_ID=
TIMEZONE=Asia/Tashkent
```

- [ ] **Step 3: Create `.gitignore`**

```
__pycache__/
*.pyc
.venv/
venv/
.env
*.sqlite
.pytest_cache/
.DS_Store
```

- [ ] **Step 4: Create `docker-compose.yml`**

```yaml
services:
  db:
    image: postgres:15
    environment:
      POSTGRES_USER: paycheck
      POSTGRES_PASSWORD: paycheck
      POSTGRES_DB: paycheck
    ports:
      - "5432:5432"
    volumes:
      - paycheck_pg:/var/lib/postgresql/data
volumes:
  paycheck_pg:
```

- [ ] **Step 5: Create `pytest.ini`**

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

- [ ] **Step 6: Create `alembic.ini`**

```ini
[alembic]
script_location = alembic
sqlalchemy.url = postgresql+asyncpg://paycheck:paycheck@localhost:5432/paycheck

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] **Step 7: Create empty `__init__.py` in `bot/`, `bot/db/`, `bot/handlers/`, `bot/keyboards/`, `bot/middlewares/`, `bot/services/`, `tests/`**

Run: `mkdir -p bot/db bot/handlers bot/keyboards bot/middlewares bot/services tests deploy alembic/versions && touch bot/__init__.py bot/db/__init__.py bot/handlers/__init__.py bot/keyboards/__init__.py bot/middlewares/__init__.py bot/services/__init__.py tests/__init__.py`

- [ ] **Step 8: Commit**

```bash
git init
git add .
git commit -m "chore: bootstrap project skeleton"
```

---

## Task 2: Config loader

**Files:**
- Create: `bot/config.py`

- [ ] **Step 1: Implement `bot/config.py`**

```python
from __future__ import annotations
import os
from dataclasses import dataclass
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()


def _parse_ids(raw: str) -> List[int]:
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def _opt_int(raw: Optional[str]) -> Optional[int]:
    if raw is None or raw.strip() == "":
        return None
    return int(raw)


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str
    default_admin_ids: List[int]
    admin_review_group_id: Optional[int]
    target_group_id: Optional[int]
    timezone: str

    @staticmethod
    def load() -> "Config":
        return Config(
            bot_token=os.environ["BOT_TOKEN"],
            database_url=os.environ["DATABASE_URL"],
            default_admin_ids=_parse_ids(os.environ.get("DEFAULT_ADMIN_IDS", "")),
            admin_review_group_id=_opt_int(os.environ.get("ADMIN_REVIEW_GROUP_ID")),
            target_group_id=_opt_int(os.environ.get("TARGET_GROUP_ID")),
            timezone=os.environ.get("TIMEZONE", "Asia/Tashkent"),
        )
```

- [ ] **Step 2: Commit**

```bash
git add bot/config.py
git commit -m "feat(config): add env loader"
```

---

## Task 3: Database engine and base

**Files:**
- Create: `bot/db/base.py`

- [ ] **Step 1: Implement `bot/db/base.py`**

```python
from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str):
    return create_async_engine(database_url, echo=False, pool_pre_ping=True)


def make_sessionmaker(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
```

- [ ] **Step 2: Commit**

```bash
git add bot/db/base.py
git commit -m "feat(db): add engine and session factory"
```

---

## Task 4: ORM models

**Files:**
- Create: `bot/db/models.py`

- [ ] **Step 1: Implement `bot/db/models.py`**

```python
from __future__ import annotations
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, String, Text, Boolean, ForeignKey, Enum as SAEnum, TIMESTAMP, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class UserState(str, enum.Enum):
    idle = "idle"
    awaiting_check = "awaiting_check"
    pending_approval = "pending_approval"
    in_chat_with_admin = "in_chat_with_admin"


class CheckStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # telegram_id
    username: Mapped[Optional[str]] = mapped_column(String(64))
    first_name: Mapped[str] = mapped_column(String(128), default="")
    last_name: Mapped[Optional[str]] = mapped_column(String(128))
    state: Mapped[UserState] = mapped_column(
        SAEnum(UserState, name="user_state"), default=UserState.idle, nullable=False
    )
    chatting_with_admin_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    checks: Mapped[list["Check"]] = relationship(back_populates="user")


class Check(Base):
    __tablename__ = "checks"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    photo_file_id: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[CheckStatus] = mapped_column(
        SAEnum(CheckStatus, name="check_status"), default=CheckStatus.pending, nullable=False
    )
    reviewed_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="checks")


class Admin(Base):
    __tablename__ = "admins"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64))
    added_by: Mapped[Optional[int]] = mapped_column(BigInteger)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class AdminChatLock(Base):
    __tablename__ = "admin_chat_locks"
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    started_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), server_default=func.now())
```

- [ ] **Step 2: Commit**

```bash
git add bot/db/models.py
git commit -m "feat(db): add ORM models"
```

---

## Task 5: Default texts

**Files:**
- Create: `bot/texts.py`

- [ ] **Step 1: Implement `bot/texts.py`**

```python
DEFAULT_START_TEXT = (
    "Assalomu alaykum! Botga xush kelibsiz.\n"
    "To'lov chekingizni yuborish uchun pastdagi tugmani bosing."
)

DEFAULT_APPROVE_TEXT = (
    "✅ Checkingiz tasdiqlandi!\n"
    "Quyidagi havola orqali guruhga qo'shilishingiz mumkin (1 marttalik, 1 soat amal qiladi):\n{link}"
)

DEFAULT_REJECT_TEXT = (
    "❌ Afsuski, checkingiz qabul qilinmadi.\n"
    "Iltimos to'lov ma'lumotlarini tekshirib, qaytadan urinib ko'ring."
)

# Default weekly schedule: Monday at 09:00
DEFAULT_WEEKLY_DAY = "0"      # 0 = Monday
DEFAULT_WEEKLY_TIME = "09:00"

SETTING_KEYS = {
    "start_text": DEFAULT_START_TEXT,
    "approve_text": DEFAULT_APPROVE_TEXT,
    "reject_text": DEFAULT_REJECT_TEXT,
    "target_group_id": "",
    "admin_review_group_id": "",
    "weekly_excel_day": DEFAULT_WEEKLY_DAY,
    "weekly_excel_time": DEFAULT_WEEKLY_TIME,
}
```

- [ ] **Step 2: Commit**

```bash
git add bot/texts.py
git commit -m "feat: add default texts and setting keys"
```

---

## Task 6: FSM states

**Files:**
- Create: `bot/states.py`

- [ ] **Step 1: Implement `bot/states.py`**

```python
from aiogram.fsm.state import State, StatesGroup


class UserFlow(StatesGroup):
    awaiting_check = State()


class AdminFlow(StatesGroup):
    awaiting_user_id_for_chat = State()
    chatting_with_user = State()
    edit_start_text = State()
    edit_approve_text = State()
    edit_reject_text = State()
    awaiting_target_group = State()
    awaiting_review_group = State()
    edit_weekly_day = State()
    edit_weekly_time = State()
    awaiting_admin_id_to_add = State()
    awaiting_admin_id_to_remove = State()
```

- [ ] **Step 2: Commit**

```bash
git add bot/states.py
git commit -m "feat: add FSM states"
```

---

## Task 7: Repository layer (test-first for the parts that have logic)

**Files:**
- Create: `bot/db/repo.py`, `tests/conftest.py`, `tests/test_repo.py`

- [ ] **Step 1: Write `tests/conftest.py`**

```python
import asyncio
import os
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from bot.db.base import Base


TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://paycheck:paycheck@localhost:5432/paycheck_test",
)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncSession:
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    async with SessionLocal() as s:
        yield s
        await s.rollback()
        # cleanup all tables for isolation
        async with engine.begin() as conn:
            for table in reversed(Base.metadata.sorted_tables):
                await conn.execute(table.delete())
```

- [ ] **Step 2: Write failing test `tests/test_repo.py`**

```python
import pytest
from bot.db import repo
from bot.db.models import UserState, CheckStatus


@pytest.mark.asyncio
async def test_get_or_create_user_creates_then_returns(session):
    u = await repo.get_or_create_user(session, telegram_id=10, username="a", first_name="A", last_name=None)
    await session.commit()
    assert u.id == 10
    assert u.state == UserState.idle

    u2 = await repo.get_or_create_user(session, telegram_id=10, username="a2", first_name="A", last_name=None)
    await session.commit()
    assert u2.username == "a2"  # updated


@pytest.mark.asyncio
async def test_create_check_and_set_status(session):
    await repo.get_or_create_user(session, telegram_id=20, username="b", first_name="B", last_name=None)
    await session.commit()
    c = await repo.create_check(session, user_id=20, photo_file_id="file_xyz")
    await session.commit()
    assert c.status == CheckStatus.pending

    await repo.set_check_status(session, check_id=c.id, status=CheckStatus.approved, reviewed_by=999)
    await session.commit()
    refreshed = await repo.get_check(session, c.id)
    assert refreshed.status == CheckStatus.approved
    assert refreshed.reviewed_by == 999


@pytest.mark.asyncio
async def test_admin_add_remove_list(session):
    await repo.upsert_admin(session, telegram_id=1, username="x", added_by=None, is_default=True)
    await repo.upsert_admin(session, telegram_id=2, username="y", added_by=1, is_default=False)
    await session.commit()
    ids = await repo.list_admin_ids(session)
    assert set(ids) == {1, 2}
    await repo.remove_admin(session, telegram_id=2)
    await session.commit()
    ids = await repo.list_admin_ids(session)
    assert ids == [1]


@pytest.mark.asyncio
async def test_settings_get_set(session):
    await repo.set_setting(session, "k", "v1")
    await session.commit()
    assert await repo.get_setting(session, "k") == "v1"
    await repo.set_setting(session, "k", "v2")
    await session.commit()
    assert await repo.get_setting(session, "k") == "v2"


@pytest.mark.asyncio
async def test_chat_lock_acquire_release(session):
    locked = await repo.acquire_chat_lock(session, user_id=5, admin_id=100)
    await session.commit()
    assert locked is True

    locked2 = await repo.acquire_chat_lock(session, user_id=5, admin_id=200)
    await session.commit()
    assert locked2 is False  # already locked

    holder = await repo.get_chat_lock_admin(session, user_id=5)
    assert holder == 100

    await repo.release_chat_lock(session, user_id=5)
    await session.commit()
    assert await repo.get_chat_lock_admin(session, user_id=5) is None
```

- [ ] **Step 3: Run test to verify failure**

Run: `pytest tests/test_repo.py -v`
Expected: ImportError for `bot.db.repo` (file not yet created).

- [ ] **Step 4: Implement `bot/db/repo.py`**

```python
from __future__ import annotations
from datetime import datetime
from typing import List, Optional, Sequence
from sqlalchemy import select, delete, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from .models import User, Check, Admin, Setting, AdminChatLock, UserState, CheckStatus


# ---------- users ----------
async def get_or_create_user(
    session: AsyncSession,
    *,
    telegram_id: int,
    username: Optional[str],
    first_name: str,
    last_name: Optional[str],
) -> User:
    user = await session.get(User, telegram_id)
    if user is None:
        user = User(
            id=telegram_id,
            username=username,
            first_name=first_name or "",
            last_name=last_name,
        )
        session.add(user)
        await session.flush()
        return user
    user.username = username
    user.first_name = first_name or user.first_name
    user.last_name = last_name
    return user


async def get_user(session: AsyncSession, telegram_id: int) -> Optional[User]:
    return await session.get(User, telegram_id)


async def set_user_state(
    session: AsyncSession,
    telegram_id: int,
    state: UserState,
    chatting_with_admin_id: Optional[int] = None,
) -> None:
    await session.execute(
        update(User)
        .where(User.id == telegram_id)
        .values(state=state, chatting_with_admin_id=chatting_with_admin_id)
    )


# ---------- checks ----------
async def create_check(session: AsyncSession, *, user_id: int, photo_file_id: str) -> Check:
    c = Check(user_id=user_id, photo_file_id=photo_file_id, status=CheckStatus.pending)
    session.add(c)
    await session.flush()
    return c


async def get_check(session: AsyncSession, check_id: int) -> Optional[Check]:
    return await session.get(Check, check_id)


async def set_check_status(
    session: AsyncSession,
    *,
    check_id: int,
    status: CheckStatus,
    reviewed_by: int,
) -> None:
    await session.execute(
        update(Check)
        .where(Check.id == check_id)
        .values(status=status, reviewed_by=reviewed_by, reviewed_at=datetime.utcnow())
    )


# ---------- admins ----------
async def upsert_admin(
    session: AsyncSession,
    *,
    telegram_id: int,
    username: Optional[str],
    added_by: Optional[int],
    is_default: bool,
) -> None:
    stmt = pg_insert(Admin).values(
        telegram_id=telegram_id,
        username=username,
        added_by=added_by,
        is_default=is_default,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Admin.telegram_id],
        set_={"username": stmt.excluded.username},
    )
    await session.execute(stmt)


async def remove_admin(session: AsyncSession, telegram_id: int) -> None:
    await session.execute(delete(Admin).where(Admin.telegram_id == telegram_id))


async def list_admin_ids(session: AsyncSession) -> List[int]:
    res = await session.execute(select(Admin.telegram_id).order_by(Admin.telegram_id))
    return [row[0] for row in res.all()]


async def list_admins(session: AsyncSession) -> Sequence[Admin]:
    res = await session.execute(select(Admin).order_by(Admin.telegram_id))
    return res.scalars().all()


async def is_admin(session: AsyncSession, telegram_id: int) -> bool:
    res = await session.execute(select(func.count()).select_from(Admin).where(Admin.telegram_id == telegram_id))
    return (res.scalar() or 0) > 0


# ---------- settings ----------
async def get_setting(session: AsyncSession, key: str) -> Optional[str]:
    s = await session.get(Setting, key)
    return s.value if s else None


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    s = await session.get(Setting, key)
    if s is None:
        session.add(Setting(key=key, value=value))
    else:
        s.value = value


async def all_settings(session: AsyncSession) -> dict:
    res = await session.execute(select(Setting))
    return {s.key: s.value for s in res.scalars().all()}


# ---------- chat locks ----------
async def acquire_chat_lock(session: AsyncSession, *, user_id: int, admin_id: int) -> bool:
    existing = await session.get(AdminChatLock, user_id)
    if existing is not None:
        return False
    session.add(AdminChatLock(user_id=user_id, admin_id=admin_id))
    return True


async def release_chat_lock(session: AsyncSession, user_id: int) -> None:
    await session.execute(delete(AdminChatLock).where(AdminChatLock.user_id == user_id))


async def get_chat_lock_admin(session: AsyncSession, user_id: int) -> Optional[int]:
    lock = await session.get(AdminChatLock, user_id)
    return lock.admin_id if lock else None


async def get_user_for_admin_chat(session: AsyncSession, admin_id: int) -> Optional[int]:
    res = await session.execute(select(AdminChatLock.user_id).where(AdminChatLock.admin_id == admin_id))
    row = res.first()
    return row[0] if row else None


# ---------- excel data ----------
async def list_users_with_stats(session: AsyncSession) -> list[dict]:
    res = await session.execute(
        select(
            User.id,
            User.username,
            User.first_name,
            User.last_name,
            User.created_at,
            func.count(Check.id).filter(Check.status == CheckStatus.approved).label("approved_count"),
            func.max(Check.reviewed_at).filter(Check.status == CheckStatus.approved).label("last_payment"),
        )
        .outerjoin(Check, Check.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at)
    )
    return [
        {
            "telegram_id": r.id,
            "username": r.username,
            "first_name": r.first_name,
            "last_name": r.last_name,
            "created_at": r.created_at,
            "approved_count": int(r.approved_count or 0),
            "last_payment": r.last_payment,
        }
        for r in res.all()
    ]
```

- [ ] **Step 5: Run tests**

Prereq: `docker-compose up -d` and create test DB:
```bash
docker exec -it $(docker ps -qf "ancestor=postgres:15") psql -U paycheck -c "CREATE DATABASE paycheck_test;"
```
Run: `pytest tests/test_repo.py -v`
Expected: all 5 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add bot/db/repo.py tests/conftest.py tests/test_repo.py
git commit -m "feat(db): add repo with tests"
```

---

## Task 8: Alembic initial migration

**Files:**
- Create: `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/0001_initial.py`

- [ ] **Step 1: Write `alembic/script.py.mako`**

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 2: Write `alembic/env.py`**

```python
import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

from bot.db.base import Base
from bot.db import models  # noqa: F401  ensure models imported

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

- [ ] **Step 3: Generate the initial migration**

Run: `alembic revision --autogenerate -m "initial"`
This creates `alembic/versions/<hash>_initial.py`. Rename it to `0001_initial.py` and verify it contains create_table for `users`, `checks`, `admins`, `settings`, `admin_chat_locks` plus the two ENUMs.

- [ ] **Step 4: Apply migration**

```bash
alembic upgrade head
```
Expected: tables created. Verify with `docker exec -it <pg_container> psql -U paycheck -d paycheck -c "\dt"`.

- [ ] **Step 5: Commit**

```bash
git add alembic/
git commit -m "feat(db): initial migration"
```

---

## Task 9: Settings cache service

**Files:**
- Create: `bot/services/settings_cache.py`, `tests/test_settings_cache.py`

- [ ] **Step 1: Write failing test `tests/test_settings_cache.py`**

```python
import pytest
from bot.services.settings_cache import SettingsCache
from bot.texts import SETTING_KEYS, DEFAULT_START_TEXT


@pytest.mark.asyncio
async def test_cache_returns_default_when_missing(session):
    cache = SettingsCache(lambda: _maker(session))
    await cache.load()
    assert cache.get("start_text") == DEFAULT_START_TEXT


@pytest.mark.asyncio
async def test_cache_set_persists_and_updates(session):
    cache = SettingsCache(lambda: _maker(session))
    await cache.load()
    await cache.set("start_text", "hello")
    assert cache.get("start_text") == "hello"
    # reload from DB
    cache2 = SettingsCache(lambda: _maker(session))
    await cache2.load()
    assert cache2.get("start_text") == "hello"


def _maker(session):
    """Return a context manager that yields the test session without closing."""
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def cm():
        yield session
        await session.commit()

    return cm()
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_settings_cache.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement `bot/services/settings_cache.py`**

```python
from __future__ import annotations
from typing import Awaitable, Callable, Dict, Optional
from contextlib import AbstractAsyncContextManager

from bot.db import repo
from bot.texts import SETTING_KEYS

SessionCM = Callable[[], AbstractAsyncContextManager]


class SettingsCache:
    def __init__(self, session_cm_factory: SessionCM):
        self._cm = session_cm_factory
        self._values: Dict[str, str] = {}

    async def load(self) -> None:
        async with self._cm() as s:
            stored = await repo.all_settings(s)
        merged = dict(SETTING_KEYS)
        merged.update(stored)
        self._values = merged

    def get(self, key: str) -> str:
        return self._values.get(key, SETTING_KEYS.get(key, ""))

    def get_int(self, key: str) -> Optional[int]:
        v = self.get(key)
        if not v:
            return None
        try:
            return int(v)
        except ValueError:
            return None

    async def set(self, key: str, value: str) -> None:
        async with self._cm() as s:
            await repo.set_setting(s, key, value)
        self._values[key] = value
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_settings_cache.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add bot/services/settings_cache.py tests/test_settings_cache.py
git commit -m "feat(services): add settings cache"
```

---

## Task 10: Excel service

**Files:**
- Create: `bot/services/excel.py`, `tests/test_excel.py`

- [ ] **Step 1: Write failing test `tests/test_excel.py`**

```python
from datetime import datetime
from io import BytesIO
from openpyxl import load_workbook
from bot.services.excel import build_users_xlsx


def test_build_users_xlsx_has_header_and_rows():
    rows = [
        {
            "telegram_id": 100,
            "username": "alice",
            "first_name": "Alice",
            "last_name": None,
            "created_at": datetime(2026, 4, 1, 12, 0, 0),
            "approved_count": 2,
            "last_payment": datetime(2026, 4, 15, 10, 0, 0),
        },
        {
            "telegram_id": 101,
            "username": None,
            "first_name": "Bob",
            "last_name": "B",
            "created_at": datetime(2026, 4, 2, 12, 0, 0),
            "approved_count": 0,
            "last_payment": None,
        },
    ]
    blob = build_users_xlsx(rows)
    wb = load_workbook(BytesIO(blob))
    ws = wb.active
    assert ws.cell(1, 1).value == "Telegram ID"
    assert ws.cell(2, 1).value == 100
    assert ws.cell(2, 2).value == "@alice"
    assert ws.cell(3, 2).value == "-"
    assert ws.cell(3, 7).value == "-"  # last_payment None
    assert ws.cell(2, 6).value == 2
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_excel.py -v`
Expected: ImportError.

- [ ] **Step 3: Implement `bot/services/excel.py`**

```python
from __future__ import annotations
from io import BytesIO
from typing import Iterable
from openpyxl import Workbook


HEADERS = [
    "Telegram ID",
    "Username",
    "Ism",
    "Familiya",
    "Ro'yxatdan o'tgan",
    "Tasdiqlangan to'lovlar",
    "Oxirgi to'lov",
]


def build_users_xlsx(rows: Iterable[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Users"
    ws.append(HEADERS)
    for r in rows:
        ws.append(
            [
                r["telegram_id"],
                f"@{r['username']}" if r.get("username") else "-",
                r.get("first_name") or "-",
                r.get("last_name") or "-",
                r["created_at"].strftime("%Y-%m-%d %H:%M") if r.get("created_at") else "-",
                int(r.get("approved_count") or 0),
                r["last_payment"].strftime("%Y-%m-%d %H:%M") if r.get("last_payment") else "-",
            ]
        )
    for col_idx, _ in enumerate(HEADERS, start=1):
        ws.column_dimensions[ws.cell(1, col_idx).column_letter].width = 22
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_excel.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add bot/services/excel.py tests/test_excel.py
git commit -m "feat(services): add excel exporter"
```

---

## Task 11: Invite link service

**Files:**
- Create: `bot/services/invite.py`

- [ ] **Step 1: Implement `bot/services/invite.py`**

```python
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from aiogram import Bot


async def create_one_time_invite(bot: Bot, chat_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=1)
    link = await bot.create_chat_invite_link(
        chat_id=chat_id,
        expire_date=expire,
        member_limit=1,
    )
    return link.invite_link
```

- [ ] **Step 2: Commit**

```bash
git add bot/services/invite.py
git commit -m "feat(services): add one-time invite link"
```

---

## Task 12: Admin check middleware

**Files:**
- Create: `bot/middlewares/admin_check.py`

- [ ] **Step 1: Implement `bot/middlewares/admin_check.py`**

```python
from __future__ import annotations
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot.db import repo


class AdminGuard(BaseMiddleware):
    """Attach is_admin flag and block non-admin in admin handlers via filter elsewhere."""

    def __init__(self, sessionmaker):
        self._sm = sessionmaker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None:
            async with self._sm() as session:
                data["is_admin"] = await repo.is_admin(session, user.id)
        else:
            data["is_admin"] = False
        return await handler(event, data)
```

- [ ] **Step 2: Commit**

```bash
git add bot/middlewares/admin_check.py
git commit -m "feat(middleware): add admin guard"
```

---

## Task 13: User keyboards

**Files:**
- Create: `bot/keyboards/user.py`

- [ ] **Step 1: Implement `bot/keyboards/user.py`**

```python
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def start_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="📸 Check yuborish", callback_data="send_check")]]
    )
```

- [ ] **Step 2: Commit**

```bash
git add bot/keyboards/user.py
git commit -m "feat(kb): user keyboard"
```

---

## Task 14: Admin keyboards

**Files:**
- Create: `bot/keyboards/admin.py`

- [ ] **Step 1: Implement `bot/keyboards/admin.py`**

```python
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)


def admin_main_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Foydalanuvchilar Excel"), KeyboardButton(text="💬 Chat boshlash")],
            [KeyboardButton(text="👥 Adminlar"), KeyboardButton(text="⚙️ Sozlamalar")],
            [KeyboardButton(text="❌ Yopish")],
        ],
        resize_keyboard=True,
    )


def settings_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✏️ Start matni"), KeyboardButton(text="✏️ Tasdiq matni")],
            [KeyboardButton(text="✏️ Rad matni"), KeyboardButton(text="🎯 Maqsadli guruh")],
            [KeyboardButton(text="🛡 Tekshiruv guruhi"), KeyboardButton(text="🗓 Excel kuni")],
            [KeyboardButton(text="🕘 Excel vaqti"), KeyboardButton(text="⬅️ Orqaga")],
        ],
        resize_keyboard=True,
    )


def admins_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Admin qo'shish"), KeyboardButton(text="➖ Admin o'chirish")],
            [KeyboardButton(text="📋 Adminlar ro'yxati"), KeyboardButton(text="⬅️ Orqaga")],
        ],
        resize_keyboard=True,
    )


def chat_active_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚪 Chatdan chiqish")]],
        resize_keyboard=True,
    )


def review_kb(check_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"approve:{check_id}"),
                InlineKeyboardButton(text="❌ Bekor qilish", callback_data=f"reject:{check_id}"),
            ]
        ]
    )


REMOVE = ReplyKeyboardRemove()
```

- [ ] **Step 2: Commit**

```bash
git add bot/keyboards/admin.py
git commit -m "feat(kb): admin keyboards"
```

---

## Task 15: User handlers (/start and check submission)

**Files:**
- Create: `bot/handlers/user.py`

- [ ] **Step 1: Implement `bot/handlers/user.py`**

```python
from __future__ import annotations
from aiogram import Router, F, Bot
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery

from bot.db import repo
from bot.db.models import UserState
from bot.keyboards.user import start_kb
from bot.keyboards.admin import review_kb
from bot.services.settings_cache import SettingsCache

router = Router(name="user")


@router.message(CommandStart())
async def cmd_start(message: Message, sessionmaker, settings: SettingsCache):
    async with sessionmaker() as s:
        await repo.get_or_create_user(
            s,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name or "",
            last_name=message.from_user.last_name,
        )
        await repo.set_user_state(s, message.from_user.id, UserState.idle, None)
        await s.commit()
    await message.answer(settings.get("start_text"), reply_markup=start_kb())


@router.callback_query(F.data == "send_check")
async def cb_send_check(call: CallbackQuery, sessionmaker):
    async with sessionmaker() as s:
        user = await repo.get_user(s, call.from_user.id)
        if user and user.state == UserState.pending_approval:
            await call.answer("Avvalgi checkingiz ko'rib chiqilmoqda.", show_alert=True)
            return
        await repo.set_user_state(s, call.from_user.id, UserState.awaiting_check, None)
        await s.commit()
    await call.message.answer("Iltimos checkingizni rasm sifatida yuboring.")
    await call.answer()


@router.message(F.photo)
async def on_photo(message: Message, bot: Bot, sessionmaker, settings: SettingsCache):
    async with sessionmaker() as s:
        user = await repo.get_or_create_user(
            s,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name or "",
            last_name=message.from_user.last_name,
        )
        # If user is in chat with admin, photo is forwarded by admin_chat handler — skip here.
        if user.state == UserState.in_chat_with_admin:
            return
        if user.state == UserState.pending_approval:
            await message.answer("Checkingiz ko'rib chiqilmoqda. Iltimos kuting.")
            return
        photo = message.photo[-1]
        check = await repo.create_check(s, user_id=user.id, photo_file_id=photo.file_id)
        await repo.set_user_state(s, user.id, UserState.pending_approval, None)
        await s.commit()

    review_group_id = settings.get_int("admin_review_group_id")
    if review_group_id is None:
        await message.answer("Sozlamalar to'liq emas. Adminga murojaat qiling.")
        return

    uname = f"@{message.from_user.username}" if message.from_user.username else "-"
    full_name = " ".join(filter(None, [message.from_user.first_name, message.from_user.last_name])) or "-"
    caption = (
        f"🆕 Yangi to'lov checki\n"
        f"ID: <code>{message.from_user.id}</code>\n"
        f"Username: {uname}\n"
        f"Ism: {full_name}"
    )
    await bot.send_photo(
        chat_id=review_group_id,
        photo=photo.file_id,
        caption=caption,
        parse_mode="HTML",
        reply_markup=review_kb(check.id),
    )
    await message.answer("Checkingiz qabul qilindi. Tasdiqdan o'tishini kuting.")
```

- [ ] **Step 2: Commit**

```bash
git add bot/handlers/user.py
git commit -m "feat(handlers): user start and check submission"
```

---

## Task 16: Group handlers (approve/reject inline buttons)

**Files:**
- Create: `bot/handlers/group.py`

- [ ] **Step 1: Implement `bot/handlers/group.py`**

```python
from __future__ import annotations
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery

from bot.db import repo
from bot.db.models import CheckStatus, UserState
from bot.services.invite import create_one_time_invite
from bot.services.settings_cache import SettingsCache

router = Router(name="group")


@router.callback_query(F.data.startswith("approve:"))
async def cb_approve(call: CallbackQuery, bot: Bot, sessionmaker, settings: SettingsCache):
    async with sessionmaker() as s:
        if not await repo.is_admin(s, call.from_user.id):
            await call.answer("Faqat admin uchun.", show_alert=True)
            return
        check_id = int(call.data.split(":", 1)[1])
        check = await repo.get_check(s, check_id)
        if check is None or check.status != CheckStatus.pending:
            await call.answer("Bu check allaqachon ko'rilgan.", show_alert=True)
            return
        target_id = settings.get_int("target_group_id")
        if target_id is None:
            await call.answer("Maqsadli guruh sozlanmagan.", show_alert=True)
            return
        try:
            link = await create_one_time_invite(bot, target_id)
        except Exception as e:
            await call.answer(f"Link yaratib bo'lmadi: {e}", show_alert=True)
            return
        await repo.set_check_status(
            s, check_id=check_id, status=CheckStatus.approved, reviewed_by=call.from_user.id
        )
        await repo.set_user_state(s, check.user_id, UserState.idle, None)
        await s.commit()

    text = settings.get("approve_text").format(link=link)
    await bot.send_message(chat_id=check.user_id, text=text)

    if call.message:
        try:
            old = call.message.caption or call.message.text or ""
            await call.message.edit_caption(
                caption=old + f"\n\n✅ Tasdiqlandi: {call.from_user.full_name}",
                reply_markup=None,
            )
        except Exception:
            pass
    await call.answer("Tasdiqlandi.")


@router.callback_query(F.data.startswith("reject:"))
async def cb_reject(call: CallbackQuery, bot: Bot, sessionmaker, settings: SettingsCache):
    async with sessionmaker() as s:
        if not await repo.is_admin(s, call.from_user.id):
            await call.answer("Faqat admin uchun.", show_alert=True)
            return
        check_id = int(call.data.split(":", 1)[1])
        check = await repo.get_check(s, check_id)
        if check is None or check.status != CheckStatus.pending:
            await call.answer("Bu check allaqachon ko'rilgan.", show_alert=True)
            return
        await repo.set_check_status(
            s, check_id=check_id, status=CheckStatus.rejected, reviewed_by=call.from_user.id
        )
        await repo.set_user_state(s, check.user_id, UserState.idle, None)
        await s.commit()

    await bot.send_message(chat_id=check.user_id, text=settings.get("reject_text"))

    if call.message:
        try:
            old = call.message.caption or call.message.text or ""
            await call.message.edit_caption(
                caption=old + f"\n\n❌ Bekor qilindi: {call.from_user.full_name}",
                reply_markup=None,
            )
        except Exception:
            pass
    await call.answer("Bekor qilindi.")
```

- [ ] **Step 2: Commit**

```bash
git add bot/handlers/group.py
git commit -m "feat(handlers): approve/reject in admin review group"
```

---

## Task 17: Admin handler — entry, menu, Excel, settings text edits

**Files:**
- Create: `bot/handlers/admin.py`

- [ ] **Step 1: Implement `bot/handlers/admin.py`**

```python
from __future__ import annotations
from aiogram import Router, F, Bot
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, Message

from bot.db import repo
from bot.keyboards.admin import admin_main_kb, admins_kb, settings_kb, REMOVE
from bot.services.excel import build_users_xlsx
from bot.services.settings_cache import SettingsCache
from bot.services.scheduler import reschedule_weekly
from bot.states import AdminFlow

router = Router(name="admin")


def _admin_only(is_admin: bool, message: Message) -> bool:
    if not is_admin:
        return False
    return True


@router.message(Command("admin"))
async def cmd_admin(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.clear()
    await message.answer("Admin panel:", reply_markup=admin_main_kb())


@router.message(F.text == "❌ Yopish")
async def close_panel(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.clear()
    await message.answer("Panel yopildi.", reply_markup=REMOVE)


@router.message(F.text == "⚙️ Sozlamalar")
async def open_settings(message: Message, is_admin: bool):
    if not is_admin:
        return
    await message.answer("Sozlamalar:", reply_markup=settings_kb())


@router.message(F.text == "👥 Adminlar")
async def open_admins(message: Message, is_admin: bool):
    if not is_admin:
        return
    await message.answer("Adminlar:", reply_markup=admins_kb())


@router.message(F.text == "⬅️ Orqaga")
async def back_main(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.clear()
    await message.answer("Asosiy menyu:", reply_markup=admin_main_kb())


# ---------- Excel ----------
@router.message(F.text == "📊 Foydalanuvchilar Excel")
async def excel_now(message: Message, is_admin: bool, sessionmaker):
    if not is_admin:
        return
    async with sessionmaker() as s:
        rows = await repo.list_users_with_stats(s)
    blob = build_users_xlsx(rows)
    await message.answer_document(BufferedInputFile(blob, filename="users.xlsx"))


# ---------- Admins CRUD ----------
@router.message(F.text == "📋 Adminlar ro'yxati")
async def list_admins_msg(message: Message, is_admin: bool, sessionmaker):
    if not is_admin:
        return
    async with sessionmaker() as s:
        admins = await repo.list_admins(s)
    if not admins:
        await message.answer("Adminlar yo'q.")
        return
    text = "\n".join(
        f"• {a.telegram_id}" + (f" (@{a.username})" if a.username else "") + (" [default]" if a.is_default else "")
        for a in admins
    )
    await message.answer(text)


@router.message(F.text == "➕ Admin qo'shish")
async def add_admin_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.awaiting_admin_id_to_add)
    await message.answer("Yangi admin Telegram ID sini yuboring (raqam).")


@router.message(StateFilter(AdminFlow.awaiting_admin_id_to_add))
async def add_admin_receive(message: Message, is_admin: bool, state: FSMContext, sessionmaker):
    if not is_admin:
        return
    raw = (message.text or "").strip()
    try:
        new_id = int(raw)
    except ValueError:
        await message.answer("Iltimos raqam yuboring.")
        return
    async with sessionmaker() as s:
        await repo.upsert_admin(s, telegram_id=new_id, username=None, added_by=message.from_user.id, is_default=False)
        await s.commit()
    await state.clear()
    await message.answer(f"Admin {new_id} qo'shildi.", reply_markup=admins_kb())


@router.message(F.text == "➖ Admin o'chirish")
async def remove_admin_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.awaiting_admin_id_to_remove)
    await message.answer("O'chiriladigan admin Telegram ID sini yuboring.")


@router.message(StateFilter(AdminFlow.awaiting_admin_id_to_remove))
async def remove_admin_receive(message: Message, is_admin: bool, state: FSMContext, sessionmaker):
    if not is_admin:
        return
    raw = (message.text or "").strip()
    try:
        rid = int(raw)
    except ValueError:
        await message.answer("Iltimos raqam yuboring.")
        return
    async with sessionmaker() as s:
        await repo.remove_admin(s, telegram_id=rid)
        await s.commit()
    await state.clear()
    await message.answer(f"Admin {rid} o'chirildi.", reply_markup=admins_kb())


# ---------- Settings: text editors ----------
def _make_text_editor(button_text: str, state_obj, key: str, prompt: str):
    @router.message(F.text == button_text)
    async def _enter(message: Message, is_admin: bool, state: FSMContext):
        if not is_admin:
            return
        await state.set_state(state_obj)
        await message.answer(prompt)

    @router.message(StateFilter(state_obj))
    async def _save(message: Message, is_admin: bool, state: FSMContext, settings: SettingsCache):
        if not is_admin:
            return
        await settings.set(key, message.text or "")
        await state.clear()
        await message.answer("Saqlandi.", reply_markup=settings_kb())


_make_text_editor("✏️ Start matni", AdminFlow.edit_start_text, "start_text", "Yangi start matnini yuboring:")
_make_text_editor("✏️ Tasdiq matni", AdminFlow.edit_approve_text, "approve_text",
                  "Yangi tasdiq matnini yuboring. {link} o'rnida link bo'ladi:")
_make_text_editor("✏️ Rad matni", AdminFlow.edit_reject_text, "reject_text", "Yangi rad matnini yuboring:")


# ---------- Settings: groups (forward a message from the group) ----------
@router.message(F.text == "🎯 Maqsadli guruh")
async def set_target_group_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.awaiting_target_group)
    await message.answer(
        "Maqsadli guruhdan istalgan xabarni shu yerga forward qiling.\n"
        "Yoki guruh ID sini yuboring (masalan -1001234567890)."
    )


@router.message(StateFilter(AdminFlow.awaiting_target_group))
async def set_target_group_receive(message: Message, is_admin: bool, state: FSMContext, settings: SettingsCache):
    if not is_admin:
        return
    chat_id = _extract_chat_id(message)
    if chat_id is None:
        await message.answer("Forward qilingan xabar yoki guruh ID kerak.")
        return
    await settings.set("target_group_id", str(chat_id))
    await state.clear()
    await message.answer(f"Maqsadli guruh saqlandi: {chat_id}", reply_markup=settings_kb())


@router.message(F.text == "🛡 Tekshiruv guruhi")
async def set_review_group_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.awaiting_review_group)
    await message.answer(
        "Tekshiruv guruhidan istalgan xabarni forward qiling, yoki ID yuboring."
    )


@router.message(StateFilter(AdminFlow.awaiting_review_group))
async def set_review_group_receive(message: Message, is_admin: bool, state: FSMContext, settings: SettingsCache):
    if not is_admin:
        return
    chat_id = _extract_chat_id(message)
    if chat_id is None:
        await message.answer("Forward qilingan xabar yoki guruh ID kerak.")
        return
    await settings.set("admin_review_group_id", str(chat_id))
    await state.clear()
    await message.answer(f"Tekshiruv guruhi saqlandi: {chat_id}", reply_markup=settings_kb())


def _extract_chat_id(message: Message):
    if message.forward_from_chat:
        return message.forward_from_chat.id
    raw = (message.text or "").strip()
    try:
        return int(raw)
    except ValueError:
        return None


# ---------- Settings: weekly schedule ----------
@router.message(F.text == "🗓 Excel kuni")
async def set_weekly_day_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.edit_weekly_day)
    await message.answer("Hafta kunini yuboring (0=Du, 1=Se, 2=Ch, 3=Pa, 4=Ju, 5=Sh, 6=Ya).")


@router.message(StateFilter(AdminFlow.edit_weekly_day))
async def set_weekly_day_receive(
    message: Message, is_admin: bool, state: FSMContext, settings: SettingsCache, scheduler, sessionmaker, bot: Bot
):
    if not is_admin:
        return
    raw = (message.text or "").strip()
    if raw not in {"0", "1", "2", "3", "4", "5", "6"}:
        await message.answer("0..6 oralig'idagi raqam yuboring.")
        return
    await settings.set("weekly_excel_day", raw)
    reschedule_weekly(scheduler, settings, sessionmaker, bot)
    await state.clear()
    await message.answer("Saqlandi.", reply_markup=settings_kb())


@router.message(F.text == "🕘 Excel vaqti")
async def set_weekly_time_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.edit_weekly_time)
    await message.answer("Vaqtni HH:MM formatda yuboring (masalan 09:00).")


@router.message(StateFilter(AdminFlow.edit_weekly_time))
async def set_weekly_time_receive(
    message: Message, is_admin: bool, state: FSMContext, settings: SettingsCache, scheduler, sessionmaker, bot: Bot
):
    if not is_admin:
        return
    raw = (message.text or "").strip()
    parts = raw.split(":")
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        await message.answer("HH:MM formatda yuboring.")
        return
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 23 and 0 <= m <= 59):
        await message.answer("Noto'g'ri vaqt.")
        return
    await settings.set("weekly_excel_time", f"{h:02d}:{m:02d}")
    reschedule_weekly(scheduler, settings, sessionmaker, bot)
    await state.clear()
    await message.answer("Saqlandi.", reply_markup=settings_kb())
```

- [ ] **Step 2: Commit**

```bash
git add bot/handlers/admin.py
git commit -m "feat(handlers): admin panel — menu, excel, admins, settings"
```

---

## Task 18: Admin chat (relay)

**Files:**
- Create: `bot/handlers/admin_chat.py`

- [ ] **Step 1: Implement `bot/handlers/admin_chat.py`**

```python
from __future__ import annotations
from aiogram import Router, F, Bot
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.db import repo
from bot.db.models import UserState
from bot.keyboards.admin import admin_main_kb, chat_active_kb, REMOVE
from bot.states import AdminFlow

router = Router(name="admin_chat")


@router.message(F.text == "💬 Chat boshlash")
async def start_chat_prompt(message: Message, is_admin: bool, state: FSMContext):
    if not is_admin:
        return
    await state.set_state(AdminFlow.awaiting_user_id_for_chat)
    await message.answer("Chatlashmoqchi bo'lgan foydalanuvchi Telegram ID sini yuboring.")


@router.message(StateFilter(AdminFlow.awaiting_user_id_for_chat))
async def start_chat_receive(message: Message, is_admin: bool, state: FSMContext, sessionmaker, bot: Bot):
    if not is_admin:
        return
    raw = (message.text or "").strip()
    try:
        user_id = int(raw)
    except ValueError:
        await message.answer("Iltimos foydalanuvchi ID sini raqam ko'rinishida yuboring.")
        return
    async with sessionmaker() as s:
        user = await repo.get_user(s, user_id)
        if user is None:
            await message.answer("Bunday foydalanuvchi topilmadi.")
            await state.clear()
            return
        ok = await repo.acquire_chat_lock(s, user_id=user_id, admin_id=message.from_user.id)
        if not ok:
            holder = await repo.get_chat_lock_admin(s, user_id)
            await s.rollback()
            await message.answer(f"Bu foydalanuvchi {holder} admin bilan chatlashmoqda.")
            await state.clear()
            return
        await repo.set_user_state(s, user_id, UserState.in_chat_with_admin, message.from_user.id)
        await s.commit()
    await state.set_state(AdminFlow.chatting_with_user)
    await state.update_data(chatting_with_user_id=user_id)
    await message.answer(f"Chat boshlandi: {user_id}. Yozayotgan har bir xabar yuboriladi.", reply_markup=chat_active_kb())
    try:
        await bot.send_message(user_id, "👨‍💼 Admin siz bilan bog'landi. Yozishingiz mumkin.")
    except Exception:
        await message.answer("Foydalanuvchiga xabar yuborib bo'lmadi (ehtimol botni bloklagan).")


@router.message(StateFilter(AdminFlow.chatting_with_user), F.text == "🚪 Chatdan chiqish")
async def end_chat(message: Message, is_admin: bool, state: FSMContext, sessionmaker, bot: Bot):
    if not is_admin:
        return
    data = await state.get_data()
    user_id = data.get("chatting_with_user_id")
    async with sessionmaker() as s:
        if user_id is not None:
            await repo.release_chat_lock(s, user_id=user_id)
            await repo.set_user_state(s, user_id, UserState.idle, None)
        await s.commit()
    await state.clear()
    await message.answer("Chat yakunlandi.", reply_markup=admin_main_kb())
    if user_id:
        try:
            await bot.send_message(user_id, "Admin chatni yakunladi.")
        except Exception:
            pass


@router.message(StateFilter(AdminFlow.chatting_with_user))
async def admin_to_user(message: Message, is_admin: bool, state: FSMContext, bot: Bot):
    if not is_admin:
        return
    data = await state.get_data()
    user_id = data.get("chatting_with_user_id")
    if user_id is None:
        return
    try:
        await bot.copy_message(chat_id=user_id, from_chat_id=message.chat.id, message_id=message.message_id)
    except Exception as e:
        await message.answer(f"Yuborib bo'lmadi: {e}")


# Forward user → admin when user is in_chat_with_admin (registered AFTER user routers,
# but uses a distinct check on user state).
@router.message(F.chat.type == "private")
async def maybe_user_to_admin(message: Message, sessionmaker, bot: Bot):
    async with sessionmaker() as s:
        user = await repo.get_user(s, message.from_user.id)
        if user is None or user.state != UserState.in_chat_with_admin:
            return  # not in relay; fall through to other handlers? No — router.message returns None
        admin_id = user.chatting_with_admin_id
    if not admin_id:
        return
    try:
        await bot.copy_message(chat_id=admin_id, from_chat_id=message.chat.id, message_id=message.message_id)
    except Exception:
        pass
```

**Note:** the order of router registration matters — `admin_chat.router` must be registered AFTER `user.router` so that the in-chat user's messages bypass the photo handler (which already short-circuits when `state == in_chat_with_admin`). The final `maybe_user_to_admin` is the catch-all relay.

- [ ] **Step 2: Commit**

```bash
git add bot/handlers/admin_chat.py
git commit -m "feat(handlers): admin↔user relay chat"
```

---

## Task 19: Scheduler

**Files:**
- Create: `bot/services/scheduler.py`

- [ ] **Step 1: Implement `bot/services/scheduler.py`**

```python
from __future__ import annotations
from typing import Callable
import pytz
from aiogram import Bot
from aiogram.types import BufferedInputFile
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot.db import repo
from bot.services.excel import build_users_xlsx
from bot.services.settings_cache import SettingsCache

JOB_ID = "weekly_excel"


def build_scheduler(timezone: str) -> AsyncIOScheduler:
    return AsyncIOScheduler(timezone=pytz.timezone(timezone))


async def _send_weekly_excel(sessionmaker, bot: Bot):
    async with sessionmaker() as s:
        rows = await repo.list_users_with_stats(s)
        admin_ids = await repo.list_admin_ids(s)
    if not admin_ids:
        return
    blob = build_users_xlsx(rows)
    for aid in admin_ids:
        try:
            await bot.send_document(
                chat_id=aid,
                document=BufferedInputFile(blob, filename="users_weekly.xlsx"),
                caption="Haftalik foydalanuvchilar bazasi",
            )
        except Exception:
            continue


def reschedule_weekly(scheduler: AsyncIOScheduler, settings: SettingsCache, sessionmaker, bot: Bot) -> None:
    day = settings.get("weekly_excel_day") or "0"
    time = settings.get("weekly_excel_time") or "09:00"
    h, m = time.split(":")
    trigger = CronTrigger(day_of_week=int(day), hour=int(h), minute=int(m), timezone=scheduler.timezone)
    if scheduler.get_job(JOB_ID):
        scheduler.remove_job(JOB_ID)
    scheduler.add_job(
        _send_weekly_excel,
        trigger=trigger,
        id=JOB_ID,
        kwargs={"sessionmaker": sessionmaker, "bot": bot},
    )
```

- [ ] **Step 2: Commit**

```bash
git add bot/services/scheduler.py
git commit -m "feat(services): weekly excel scheduler"
```

---

## Task 20: Main entry point

**Files:**
- Create: `bot/main.py`

- [ ] **Step 1: Implement `bot/main.py`**

```python
from __future__ import annotations
import asyncio
import logging
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import Config
from bot.db.base import make_engine, make_sessionmaker
from bot.db import repo
from bot.handlers import user as user_h, admin as admin_h, admin_chat as chat_h, group as group_h
from bot.middlewares.admin_check import AdminGuard
from bot.services.scheduler import build_scheduler, reschedule_weekly
from bot.services.settings_cache import SettingsCache

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")


async def _seed_defaults(sessionmaker, cfg: Config):
    async with sessionmaker() as s:
        for tid in cfg.default_admin_ids:
            await repo.upsert_admin(s, telegram_id=tid, username=None, added_by=None, is_default=True)
        # seed settings if missing
        if cfg.target_group_id is not None and (await repo.get_setting(s, "target_group_id")) in (None, ""):
            await repo.set_setting(s, "target_group_id", str(cfg.target_group_id))
        if cfg.admin_review_group_id is not None and (await repo.get_setting(s, "admin_review_group_id")) in (None, ""):
            await repo.set_setting(s, "admin_review_group_id", str(cfg.admin_review_group_id))
        await s.commit()


async def main():
    cfg = Config.load()
    engine = make_engine(cfg.database_url)
    SessionLocal = make_sessionmaker(engine)

    @asynccontextmanager
    async def session_cm():
        async with SessionLocal() as s:
            yield s

    await _seed_defaults(SessionLocal, cfg)

    settings_cache = SettingsCache(session_cm)
    await settings_cache.load()

    bot = Bot(token=cfg.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())

    # Inject deps via middleware data
    @dp.update.outer_middleware()
    async def deps(handler, event, data):
        data["sessionmaker"] = SessionLocal
        data["settings"] = settings_cache
        data["scheduler"] = scheduler
        return await handler(event, data)

    dp.update.outer_middleware(AdminGuard(SessionLocal))

    # ORDER: group handlers first (callback-only), then user, then admin, then admin_chat catch-all.
    dp.include_router(group_h.router)
    dp.include_router(admin_h.router)
    dp.include_router(user_h.router)
    dp.include_router(chat_h.router)

    scheduler = build_scheduler(cfg.timezone)
    reschedule_weekly(scheduler, settings_cache, SessionLocal, bot)
    scheduler.start()

    log.info("Bot starting...")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
```

**Note:** `scheduler` is referenced in `deps` middleware but defined below it — fix by moving `scheduler = build_scheduler(...)` ABOVE the `deps` middleware definition.

- [ ] **Step 2: Fix the ordering issue mentioned above**

Replace the body of `main()` with the corrected order:

```python
async def main():
    cfg = Config.load()
    engine = make_engine(cfg.database_url)
    SessionLocal = make_sessionmaker(engine)

    @asynccontextmanager
    async def session_cm():
        async with SessionLocal() as s:
            yield s

    await _seed_defaults(SessionLocal, cfg)

    settings_cache = SettingsCache(session_cm)
    await settings_cache.load()

    bot = Bot(token=cfg.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    scheduler = build_scheduler(cfg.timezone)

    @dp.update.outer_middleware()
    async def deps(handler, event, data):
        data["sessionmaker"] = SessionLocal
        data["settings"] = settings_cache
        data["scheduler"] = scheduler
        return await handler(event, data)

    dp.update.outer_middleware(AdminGuard(SessionLocal))

    dp.include_router(group_h.router)
    dp.include_router(admin_h.router)
    dp.include_router(user_h.router)
    dp.include_router(chat_h.router)

    reschedule_weekly(scheduler, settings_cache, SessionLocal, bot)
    scheduler.start()

    log.info("Bot starting...")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()
```

- [ ] **Step 3: Commit**

```bash
git add bot/main.py
git commit -m "feat: main entrypoint wiring everything"
```

---

## Task 21: systemd unit and README

**Files:**
- Create: `deploy/pay-check-bot.service`, `README.md`

- [ ] **Step 1: Create `deploy/pay-check-bot.service`**

```ini
[Unit]
Description=Pay Check Bot
After=network.target postgresql.service

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt/pay_check_bot
EnvironmentFile=/opt/pay_check_bot/.env
ExecStart=/opt/pay_check_bot/.venv/bin/python -m bot.main
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

- [ ] **Step 2: Create `README.md`**

````markdown
# Pay Check Bot

Telegram bot: foydalanuvchi to'lov chekini yuboradi → admin tasdiqlaydi → maqsadli guruhga 1 marttalik invite link yuboriladi. Admin paneli, chat-relay, haftalik Excel.

## Talablar
- Python 3.9
- PostgreSQL 15
- Bot maqsadli guruhda **admin** va "invite users" huquqiga ega bo'lishi shart.
- Bot tekshiruv guruhida ham a'zo va xabar yubora oladigan bo'lishi kerak.

## Lokalda ishga tushirish

```bash
git clone <repo>
cd pay_check_bot
python3.9 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# .env ni to'ldiring (BOT_TOKEN, DEFAULT_ADMIN_IDS, va h.k.)

docker-compose up -d
# test bazasi (faqat birinchi marta):
docker exec -i $(docker ps -qf "ancestor=postgres:15") psql -U paycheck -c "CREATE DATABASE paycheck_test;"

alembic upgrade head
python -m bot.main
```

## Testlar

```bash
pytest -v
```

## Serverga deploy

```bash
# server tomonida
sudo mkdir -p /opt/pay_check_bot
sudo chown $USER:$USER /opt/pay_check_bot
git clone <repo> /opt/pay_check_bot
cd /opt/pay_check_bot
python3.9 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env  # va to'ldiring

# baza yaratish (PostgreSQL allaqachon o'rnatilgan deb hisoblanadi)
sudo -u postgres psql -c "CREATE USER paycheck WITH PASSWORD 'paycheck';"
sudo -u postgres psql -c "CREATE DATABASE paycheck OWNER paycheck;"

.venv/bin/alembic upgrade head

sudo cp deploy/pay-check-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pay-check-bot
sudo systemctl status pay-check-bot
journalctl -u pay-check-bot -f
```

## Admin panel ishlatish

1. Default admin sifatida `.env` ga o'z Telegram ID ingizni qo'shing.
2. Botga `/admin` yuboring.
3. **Birinchi marta sozlash:** "⚙️ Sozlamalar" → "🛡 Tekshiruv guruhi" — guruhdan xabar forward qiling. So'ng "🎯 Maqsadli guruh" — xuddi shunday.
4. Boshqa adminlarni "👥 Adminlar" → "➕ Admin qo'shish" orqali kiriting.
5. Excel: "📊 Foydalanuvchilar Excel" — darhol; haftalik avtomatik DM "🗓 Excel kuni" / "🕘 Excel vaqti" sozlamalariga ko'ra.
6. Chat: "💬 Chat boshlash" → user ID → relay rejimi. "🚪 Chatdan chiqish" yakunlaydi.
````

- [ ] **Step 3: Commit**

```bash
git add deploy/ README.md
git commit -m "docs: README and systemd unit"
```

---

## Task 22: Manual local test run

This task verifies the whole flow end-to-end. There is no automation — execute each step in a real Telegram client.

- [ ] **Step 1: Prepare**
  - Get a test bot token from `@BotFather`.
  - Create a private test channel/group (target) and a private admin review group.
  - Add the bot to BOTH groups; in the **target** group make it admin with "invite users" permission.
  - Edit `.env`: `BOT_TOKEN`, `DEFAULT_ADMIN_IDS=<your tg id>`, `ADMIN_REVIEW_GROUP_ID`, `TARGET_GROUP_ID`.
  - `docker-compose up -d && alembic upgrade head && python -m bot.main`.

- [ ] **Step 2: /start flow**
  - Open the bot in Telegram. Send `/start`. Expect default start text + 📸 button.
  - Tap the button → "Iltimos checkingizni rasm sifatida yuboring".
  - Send any photo. Expect "Checkingiz qabul qilindi...". Verify the review group received the photo with caption + Tasdiqlash/Bekor qilish buttons.

- [ ] **Step 3: Approve**
  - In the review group, tap ✅ Tasdiqlash. Verify the bot DMs you the approve text with a link. Open the link → it should add you to the target group; opening it a second time should fail (member_limit=1).

- [ ] **Step 4: Reject**
  - Send another photo. In the review group tap ❌. Verify the user receives the reject text.

- [ ] **Step 5: Pending block**
  - Send a photo, then immediately send another. Second send must respond with "Checkingiz ko'rib chiqilmoqda...".

- [ ] **Step 6: Admin panel**
  - Send `/admin` in DM. Verify menu appears.
  - Tap "📊 Foydalanuvchilar Excel" → file arrives. Open in Excel/LibreOffice — verify columns.
  - "👥 Adminlar" → "📋 ro'yxat" → see yourself. "➕ Qo'shish" → enter a friend's tg id. Have the friend send `/admin` — they should see the panel.
  - "⚙️ Sozlamalar" → "✏️ Start matni" → send custom text. Send `/start` from a fresh user account — verify new text.
  - "🗓 Excel kuni" → 0 (Monday). "🕘 Excel vaqti" → set to "now+2 minutes". Wait — the scheduled DM should arrive.

- [ ] **Step 7: Chat relay**
  - From admin: "💬 Chat boshlash" → enter a user's tg id. The user should get "Admin siz bilan bog'landi". Send messages each way — both should be relayed via copy_message (text, photo, voice).
  - "🚪 Chatdan chiqish" → both sides see "Chat yakunlandi". User can `/start` again normally.

- [ ] **Step 8: Final commit**

If anything broke, fix and commit. Then:
```bash
git tag v0.1.0
```

---

## Self-Review Notes

- Spec sections 1-11 are all covered in tasks 1-22. ✅
- Default admins from `.env` upserted in `_seed_defaults` (Task 20). ✅
- Group/review group settings: `.env` defaults seeded in Task 20, runtime override in Task 17. ✅
- Pending re-submit block: enforced in Task 15 photo handler. ✅
- 1-time link with expiry: Task 11. ✅
- Single chat lock: Task 7 (`acquire_chat_lock` returns False if exists) + Task 18. ✅
- Excel auto + manual: Tasks 19 + 17. ✅
- Hamma admin teng huquqli: no role split anywhere — any admin can add/remove others. ✅
- Reject = template only: Task 16 (no extra reason flow). ✅
