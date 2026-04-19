from datetime import datetime
from io import BytesIO
from openpyxl import load_workbook
from bot.services.excel import build_users_xlsx


def test_build_users_xlsx_has_header_and_rows():
    rows = [
        {
            "telegram_id": 100,
            "username": "alice",
            "first_name": "Alice",
            "last_name": None,
            "created_at": datetime(2026, 4, 1, 12, 0, 0),
            "approved_count": 2,
            "last_payment": datetime(2026, 4, 15, 10, 0, 0),
        },
        {
            "telegram_id": 101,
            "username": None,
            "first_name": "Bob",
            "last_name": "B",
            "created_at": datetime(2026, 4, 2, 12, 0, 0),
            "approved_count": 0,
            "last_payment": None,
        },
    ]
    blob = build_users_xlsx(rows)
    wb = load_workbook(BytesIO(blob))
    ws = wb.active
    assert ws.cell(1, 1).value == "Telegram ID"
    assert ws.cell(2, 1).value == 100
    assert ws.cell(2, 2).value == "@alice"
    assert ws.cell(3, 2).value == "-"
    assert ws.cell(3, 7).value == "-"
    assert ws.cell(2, 6).value == 2
