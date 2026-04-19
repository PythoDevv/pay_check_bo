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


# ---------- Settings: groups ----------
def _extract_chat_id(message: Message):
    if message.forward_from_chat:
        return message.forward_from_chat.id
    raw = (message.text or "").strip()
    try:
        return int(raw)
    except ValueError:
        return None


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
    await message.answer("Tekshiruv guruhidan xabarni forward qiling, yoki ID yuboring.")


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
