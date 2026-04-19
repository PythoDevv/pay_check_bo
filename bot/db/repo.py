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
    cached = await session.get(User, telegram_id)
    if cached is not None:
        cached.state = state
        cached.chatting_with_admin_id = chatting_with_admin_id
    else:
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
    cached = await session.get(Check, check_id)
    if cached is not None:
        cached.status = status
        cached.reviewed_by = reviewed_by
        cached.reviewed_at = datetime.utcnow()
    else:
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
    res = await session.execute(
        select(func.count()).select_from(Admin).where(Admin.telegram_id == telegram_id)
    )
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
