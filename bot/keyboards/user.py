from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def start_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="📸 Check yuborish", callback_data="send_check")]]
    )
