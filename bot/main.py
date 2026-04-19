from __future__ import annotations
import asyncio
import logging
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import Config
from bot.db.base import make_engine, make_sessionmaker, Base
from bot.db import repo
from bot.handlers import user as user_h, admin as admin_h, admin_chat as chat_h, group as group_h
from bot.middlewares.admin_check import AdminGuard
from bot.services.scheduler import build_scheduler, reschedule_weekly
from bot.services.settings_cache import SettingsCache

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")


async def _init_schema(engine):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _seed_defaults(sessionmaker, cfg: Config):
    async with sessionmaker() as s:
        for tid in cfg.default_admin_ids:
            await repo.upsert_admin(s, telegram_id=tid, username=None, added_by=None, is_default=True)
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

    await _init_schema(engine)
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

    # Order: callback handlers first, then admin commands, user, then chat catch-all.
    dp.include_router(group_h.router)
    dp.include_router(admin_h.router)
    dp.include_router(user_h.router)
    dp.include_router(chat_h.router)

    reschedule_weekly(scheduler, settings_cache, SessionLocal, bot)
    scheduler.start()

    log.info("Bot starting in polling mode...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
