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
