# Pay Check Bot

Telegram bot: foydalanuvchi to'lov chekini yuboradi → admin tasdiqlaydi → maqsadli guruhga 1 marttalik invite link yuboriladi.

## Talablar
- Python 3.9+ (server: 3.9)
- PostgreSQL 13+
- Bot maqsadli guruhda **admin** va "invite users" huquqiga ega bo'lishi shart.
- Bot tekshiruv guruhida ham a'zo bo'lishi kerak.

## Lokalda ishga tushirish

```bash
# 1. Virtual environment (faqat birinchi marta)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. .env faylini to'ldiring (BOT_TOKEN, DATABASE_URL, DEFAULT_ADMIN_IDS)
cp .env.example .env

# 3. PostgreSQL'da user va db yarating (bir martalik):
sudo -u postgres psql -c "CREATE USER postgresql WITH PASSWORD 'postgresql' SUPERUSER;"
sudo -u postgres psql -c "CREATE DATABASE paycheck_db OWNER postgresql;"

# 4. Botni ishga tushiring:
python app.py
```

Schema avtomatik yaratiladi (Base.metadata.create_all).
`.venv` papkasi nuqta bilan boshlangani uchun yashirin — `ls -la` bilan ko'rinadi.

## Testlar

```bash
# bir martalik test bazasi:
sudo -u postgres psql -c "CREATE DATABASE paycheck_test_db OWNER postgresql;"
pytest -v
```

## Serverga deploy

```bash
sudo mkdir -p /opt/pay_check_bot
sudo chown $USER:$USER /opt/pay_check_bot
git clone <repo> /opt/pay_check_bot
cd /opt/pay_check_bot

python3.9 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env
nano .env  # BOT_TOKEN, DATABASE_URL, DEFAULT_ADMIN_IDS to'ldiring

# PostgreSQL bazasi (allaqachon o'rnatilgan deb hisoblanadi):
sudo -u postgres psql -c "CREATE USER paycheck WITH PASSWORD 'CHANGE_ME';"
sudo -u postgres psql -c "CREATE DATABASE paycheck OWNER paycheck;"
# va .env dagi DATABASE_URL ni mos qiling

sudo cp deploy/pay-check-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pay-check-bot
sudo systemctl status pay-check-bot
journalctl -u pay-check-bot -f
```

## Admin panel

1. Default admin sifatida `.env` ga o'z Telegram ID ingizni qo'shing (DEFAULT_ADMIN_IDS).
2. Botga `/admin` yuboring.
3. **Birinchi marta majburiy** — Sozlamalar:
   - "🛡 Tekshiruv guruhi" — admin checklarni ko'radigan guruh (xabarni shu yerga forward qiling yoki ID yuboring).
   - "🎯 Maqsadli guruh" — to'lov qilgan odam qo'shiladigan guruh (bot bu yerda admin + invite users huquqi bo'lishi shart).
   - "✏️ Start matni" / "✏️ Tasdiq matni" / "✏️ Rad matni" — shablonlar.
   - "🗓 Excel kuni" / "🕘 Excel vaqti" — haftalik avtomatik Excel jo'natish vaqti.
4. "👥 Adminlar" → "➕ Admin qo'shish" — yangi admin Telegram ID si.
5. "📊 Foydalanuvchilar Excel" — darhol Excel olish.
6. "💬 Chat boshlash" → user ID → relay rejimi (admin↔user xabar uzatish). "🚪 Chatdan chiqish".

## Polling

Bot `dp.start_polling(bot)` orqali ishlaydi. Webhook talab qilinmaydi.
