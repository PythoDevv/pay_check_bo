from aiogram.fsm.state import State, StatesGroup


class UserFlow(StatesGroup):
    awaiting_check = State()


class AdminFlow(StatesGroup):
    awaiting_user_id_for_chat = State()
    chatting_with_user = State()
    edit_start_text = State()
    edit_approve_text = State()
    edit_reject_text = State()
    awaiting_target_group = State()
    awaiting_review_group = State()
    edit_weekly_day = State()
    edit_weekly_time = State()
    awaiting_admin_id_to_add = State()
    awaiting_admin_id_to_remove = State()
