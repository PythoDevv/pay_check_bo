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
    assert u2.username == "a2"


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
    assert locked2 is False

    holder = await repo.get_chat_lock_admin(session, user_id=5)
    assert holder == 100

    await repo.release_chat_lock(session, user_id=5)
    await session.commit()
    assert await repo.get_chat_lock_admin(session, user_id=5) is None
