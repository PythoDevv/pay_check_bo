from __future__ import annotations
from io import BytesIO
from typing import Iterable
from openpyxl import Workbook


HEADERS = [
    "Telegram ID",
    "Username",
    "Ism",
    "Familiya",
    "Ro'yxatdan o'tgan",
    "Tasdiqlangan to'lovlar",
    "Oxirgi to'lov",
]


def build_users_xlsx(rows: Iterable[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Users"
    ws.append(HEADERS)
    for r in rows:
        ws.append(
            [
                r["telegram_id"],
                f"@{r['username']}" if r.get("username") else "-",
                r.get("first_name") or "-",
                r.get("last_name") or "-",
                r["created_at"].strftime("%Y-%m-%d %H:%M") if r.get("created_at") else "-",
                int(r.get("approved_count") or 0),
                r["last_payment"].strftime("%Y-%m-%d %H:%M") if r.get("last_payment") else "-",
            ]
        )
    for col_idx, _ in enumerate(HEADERS, start=1):
        ws.column_dimensions[ws.cell(1, col_idx).column_letter].width = 22
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
