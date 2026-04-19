from __future__ import annotations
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
