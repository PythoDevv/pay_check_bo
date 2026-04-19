from __future__ import annotations
from aiogram import Router, F, Bot
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.db import repo
from bot.db.models import UserState
from bot.keyboards.admin import admin_main_kb, chat_active_kb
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
    await message.answer(
        f"Chat boshlandi: {user_id}. Yozayotgan har bir xabar yuboriladi.",
        reply_markup=chat_active_kb(),
    )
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


# Catch-all relay: user → admin (only when user state is in_chat_with_admin).
@router.message(F.chat.type == "private")
async def maybe_user_to_admin(message: Message, sessionmaker, bot: Bot):
    async with sessionmaker() as s:
        user = await repo.get_user(s, message.from_user.id)
        if user is None or user.state != UserState.in_chat_with_admin:
            return
        admin_id = user.chatting_with_admin_id
    if not admin_id:
        return
    try:
        await bot.copy_message(chat_id=admin_id, from_chat_id=message.chat.id, message_id=message.message_id)
    except Exception:
        pass
