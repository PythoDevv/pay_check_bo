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
        if user.state == UserState.in_chat_with_admin:
            return
        if user.state == UserState.pending_approval:
            await message.answer("Checkingiz ko'rib chiqilmoqda. Iltimos kuting.")
            return
        photo = message.photo[-1]
        check = await repo.create_check(s, user_id=user.id, photo_file_id=photo.file_id)
        await repo.set_user_state(s, user.id, UserState.pending_approval, None)
        await s.commit()
        check_id = check.id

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
        reply_markup=review_kb(check_id),
    )
    await message.answer("Checkingiz qabul qilindi. Tasdiqdan o'tishini kuting.")
