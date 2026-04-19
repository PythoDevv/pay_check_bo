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
        user_id = check.user_id
        await repo.set_check_status(
            s, check_id=check_id, status=CheckStatus.approved, reviewed_by=call.from_user.id
        )
        await repo.set_user_state(s, user_id, UserState.idle, None)
        await s.commit()

    text = settings.get("approve_text").format(link=link)
    try:
        await bot.send_message(chat_id=user_id, text=text)
    except Exception:
        pass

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
        user_id = check.user_id
        await repo.set_check_status(
            s, check_id=check_id, status=CheckStatus.rejected, reviewed_by=call.from_user.id
        )
        await repo.set_user_state(s, user_id, UserState.idle, None)
        await s.commit()

    try:
        await bot.send_message(chat_id=user_id, text=settings.get("reject_text"))
    except Exception:
        pass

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
