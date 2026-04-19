# Pay Check Bot — Dizayn

**Sana:** 2026-04-19
**Maqsad:** Telegram bot orqali to'lov checklarini qabul qilish, admin tasdig'idan keyin maqsadli guruhga 1 martalik invite link berish.

## 1. Texnologiya stack
- Python **3.9** (server cheklovi)
- aiogram **3.4.x** (3.5+ Python 3.10 talab qiladi)
- SQLAlchemy 2.x (async) + asyncpg
- PostgreSQL 15 (lokalda Docker, serverda native)
- Alembic — migratsiya
- APScheduler — haftalik Excel cron
- openpyxl — Excel generatsiya
- python-dotenv — `.env`
- pytz — Asia/Tashkent

## 2. Loyiha tuzilishi
```
pay_check_bot/
├── bot/
│   ├── main.py
│   ├── config.py
│   ├── db/
│   │   ├── base.py
│   │   ├── models.py
│   │   └── repo.py
│   ├── handlers/
│   │   ├── user.py
│   │   ├── admin.py
│   │   ├── admin_chat.py
│   │   └── group.py
│   ├── keyboards/
│   ├── states.py
│   ├── middlewares/
│   │   └── admin_check.py
│   ├── services/
│   │   ├── invite.py
│   │   ├── excel.py
│   │   └── scheduler.py
│   └── texts.py
├── alembic/
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── README.md
└── deploy/pay-check-bot.service
```

## 3. Database sxema

### users
| ustun | tip | izoh |
|---|---|---|
| id | BIGINT PK | telegram_id |
| username | VARCHAR | nullable |
| first_name | VARCHAR | |
| last_name | VARCHAR | nullable |
| state | ENUM | `idle`, `awaiting_check`, `pending_approval`, `in_chat_with_admin` |
| chatting_with_admin_id | BIGINT | nullable |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |

### checks
| ustun | tip | izoh |
|---|---|---|
| id | SERIAL PK | |
| user_id | BIGINT FK→users.id | |
| photo_file_id | TEXT | |
| status | ENUM | `pending`, `approved`, `rejected` |
| reviewed_by | BIGINT | nullable |
| reviewed_at | TIMESTAMP | nullable |
| created_at | TIMESTAMP | |

### admins
| ustun | tip | izoh |
|---|---|---|
| id | SERIAL PK | |
| telegram_id | BIGINT UNIQUE | |
| username | VARCHAR | nullable |
| added_by | BIGINT | nullable |
| is_default | BOOL | `.env` dan kelganmi |
| created_at | TIMESTAMP | |

### settings
| ustun | tip |
|---|---|
| key | VARCHAR PK |
| value | TEXT |

Saqlanadigan kalitlar: `start_text`, `target_group_id`, `admin_review_group_id`, `approve_text`, `reject_text`, `weekly_excel_day` (0-6), `weekly_excel_time` (HH:MM).

### admin_chat_locks
| ustun | tip |
|---|---|
| user_id | BIGINT PK |
| admin_id | BIGINT |
| started_at | TIMESTAMP |

## 4. Foydalanuvchi oqimi
1. `/start` → `start_text` + `[📸 Check yuborish]` inline tugmasi.
2. Tugma → state `awaiting_check`, "Iltimos checkingizni rasm sifatida yuboring".
3. Rasm yuborilganda:
   - `state == pending_approval` → "Checkingiz ko'rib chiqilmoqda" (rad).
   - Aks holda → check DB ga, state `pending_approval`, **admin tekshiruv guruhiga** rasm + caption (`ID`, `@username`, `ism`) + `[✅ Tasdiqlash] [❌ Bekor qilish]`.
4. Admin tasdiqlasa → bot `target_group_id` da `createChatInviteLink(member_limit=1, expire_date=now+1h)` → user'ga `approve_text` + link → state `idle`.
5. Admin rad etsa → user'ga `reject_text` → state `idle`.
6. Tugagandan keyin yangi check yuborish mumkin.

## 5. Admin oqimi (`/admin`)
Reply keyboard menyusi:
- **📊 Foydalanuvchilar Excel** — darhol Excel.
- **💬 Chat boshlash** — user ID so'raydi → relay rejimi → `[🚪 Chatdan chiqish]`.
- **👥 Adminlar** — ro'yxat + `[➕ Qo'shish]` / `[➖ O'chirish]`. Hamma admin teng huquqli — default adminlarni ham o'chirish mumkin.
- **⚙️ Sozlamalar**:
  - Start matni
  - Tasdiq matni
  - Rad etish matni
  - Maqsadli guruh (admin guruhdan xabar forward → bot ID ni saqlaydi)
  - Admin tekshiruv guruhi
  - Haftalik Excel kun/vaqt

**Talab:** bot maqsadli guruhda admin bo'lishi va "invite users" huquqiga ega bo'lishi kerak. README'da yoziladi.

## 6. Admin chat (relay)
- Admin → "Chat boshlash" → user ID → `admin_chat_locks` ga UNIQUE qator. Lock bo'lsa: "N admin bilan chatlashmoqda".
- User state → `in_chat_with_admin`, `chatting_with_admin_id` to'ldiriladi. User'ga "Admin bilan bog'landingiz".
- Middleware: state `in_chat_with_admin` → user xabarlarini `chatting_with_admin_id` ga `copy_message`.
- Admin state: `in_chat_with_user` + `chatting_with_user_id`. Admin xabarlari user'ga `copy_message`.
- "Chatdan chiqish" → lock o'chiriladi, ikkala state `idle`, ikkalasiga "Chat yakunlandi".

## 7. Haftalik Excel
- APScheduler `cron(day_of_week, hour, minute, timezone='Asia/Tashkent')`.
- Vaqt o'zgarganda scheduler reschedule qilinadi.
- Hamma admin DM ga Excel yuboriladi.
- Ustunlar: Telegram ID, @username, ism, ro'yxatdan o'tgan sana, tasdiqlangan to'lovlar soni, oxirgi to'lov sanasi.
- Admin paneldan ham qo'lda darhol chaqirilishi mumkin.

## 8. `.env`
```
BOT_TOKEN=...
DATABASE_URL=postgresql+asyncpg://paycheck:paycheck@localhost:5432/paycheck
DEFAULT_ADMIN_IDS=123456789,987654321
ADMIN_REVIEW_GROUP_ID=-100...
TARGET_GROUP_ID=-100...
TIMEZONE=Asia/Tashkent
```
Bot startup: `DEFAULT_ADMIN_IDS` DB ga `is_default=true` bilan upsert (faqat qo'shadi, o'chirmaydi).

## 9. Deploy
- Server: Python 3.9 venv + systemd unit (`deploy/pay-check-bot.service`).
- README qadamlar: clone → venv → `pip install -r requirements.txt` → `.env` to'ldirish → `alembic upgrade head` → `systemctl start pay-check-bot`.
- Lokal: `docker-compose up -d` → `alembic upgrade head` → `python -m bot.main`.

## 10. Lokal test bosqichlari
1. `@BotFather` dan test bot tokeni.
2. `docker-compose up -d` (PostgreSQL).
3. `.env` to'ldirish.
4. `alembic upgrade head`.
5. `python -m bot.main`.
6. Real test: /start → check yuborish → admin tasdiq → link kelganini tekshirish; rad etish; chat; Excel; admin CRUD; sozlamalarni o'zgartirish.

## 11. Yagona qarorlar (qisqa)
- Bitta maqsadli guruh (kelajakda kerak bo'lsa multi qo'shiladi — YAGNI).
- Hamma admin teng huquqli.
- Reject — faqat shablon, sabab so'ralmaydi.
- 1 martalik link `member_limit=1` + 1 soat `expire_date`.
- Pending bo'lsa qayta yuborish blok, status o'zgargach yana mumkin.
