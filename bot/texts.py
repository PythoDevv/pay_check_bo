DEFAULT_START_TEXT = (
    "Assalomu alaykum! Botga xush kelibsiz.\n"
    "To'lov chekingizni yuborish uchun pastdagi tugmani bosing."
)

DEFAULT_APPROVE_TEXT = (
    "✅ Checkingiz tasdiqlandi!\n"
    "Quyidagi havola orqali guruhga qo'shilishingiz mumkin (1 marttalik, 1 soat amal qiladi):\n{link}"
)

DEFAULT_REJECT_TEXT = (
    "❌ Afsuski, checkingiz qabul qilinmadi.\n"
    "Iltimos to'lov ma'lumotlarini tekshirib, qaytadan urinib ko'ring."
)

DEFAULT_WEEKLY_DAY = "0"      # 0 = Monday
DEFAULT_WEEKLY_TIME = "09:00"

SETTING_KEYS = {
    "start_text": DEFAULT_START_TEXT,
    "approve_text": DEFAULT_APPROVE_TEXT,
    "reject_text": DEFAULT_REJECT_TEXT,
    "target_group_id": "",
    "admin_review_group_id": "",
    "weekly_excel_day": DEFAULT_WEEKLY_DAY,
    "weekly_excel_time": DEFAULT_WEEKLY_TIME,
}
