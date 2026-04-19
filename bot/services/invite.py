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
