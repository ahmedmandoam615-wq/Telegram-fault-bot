"""
بوت مرجع الأعطال - أحمد
يحفظ الأعطال اليومية بطريقة أحمد، ويخليها مرجع قابل للبحث.

الحقول (بالترتيب اللي طلبه أحمد):
1. موديل الجهاز
2. العطل
3. طريقة فحصه
4. عملت إيه وجربت إيه
5. شكيت في خطوط إيه في دوائر إيه
6. وصلت للعطل وحليته إزاي
7. كان فيه طريقة تانية للحل ولا لا

التشغيل:
  pip install -r requirements.txt
  BOT_TOKEN=... python bot.py
التوكن بيتجاب من BotFather في تليجرام: /newbot
"""
import os
import sqlite3
from datetime import datetime

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from telegram.request import HTTPXRequest

DB_PATH = os.environ.get(
    "FAULTS_DB_PATH", os.path.join(os.path.dirname(__file__), "faults.db")
)

MODEL, FAULT, EXAM, TRIED, SUSPECT, SOLUTION, ALT = range(7)

FIELDS = [
    ("model", "موديل الجهاز"),
    ("fault", "العطل"),
    ("exam", "طريقة فحصه"),
    ("tried", "عملت إيه وجربت إيه"),
    ("suspect", "شكيت في خطوط إيه في دوائر إيه"),
    ("solution", "وصلت للعطل وحليته إزاي"),
    ("alt", "كان فيه طريقة تانية للحل ولا لا"),
]


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS faults (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            model TEXT NOT NULL,
            fault TEXT NOT NULL,
            exam TEXT,
            tried TEXT,
            suspect TEXT,
            solution TEXT,
            alt TEXT
        )
        """
    )
    conn.commit()
    # Seed from seed_faults.json (bundled with the repo) only when the
    # live database is empty, so faults saved locally reach Railway
    # on redeploy without duplicating faults already added via /add.
    try:
        count = conn.execute("SELECT COUNT(*) FROM faults").fetchone()[0]
        if count == 0:
            import json as _json

            seed_path = os.path.join(os.path.dirname(__file__), "seed_faults.json")
            if os.path.exists(seed_path):
                with open(seed_path, encoding="utf-8") as _f:
                    seed = _json.load(_f)
                for _row in seed:
                    conn.execute(
                        "INSERT INTO faults (created_at, model, fault, exam, tried, suspect, solution, alt)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            _row.get("created_at", ""),
                            _row.get("model", ""),
                            _row.get("fault", ""),
                            _row.get("exam", ""),
                            _row.get("tried", ""),
                            _row.get("suspect", ""),
                            _row.get("solution", ""),
                            _row.get("alt", ""),
                        ),
                    )
                conn.commit()
    except Exception:
        pass
    conn.close()


def save_fault(data):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO faults (created_at, model, fault, exam, tried, suspect, solution, alt)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            data.get("model", ""),
            data.get("fault", ""),
            data.get("exam", ""),
            data.get("tried", ""),
            data.get("suspect", ""),
            data.get("solution", ""),
            data.get("alt", ""),
        ),
    )
    conn.commit()
    fault_id = cur.lastrowid
    conn.close()
    return fault_id


def format_fault(row):
    _id, created_at, model, fault, exam, tried, suspect, solution, alt = row
    return (
        f"#{_id} — {created_at}\n"
        f"📱 الموديل: {model}\n"
        f"⚠️ العطل: {fault}\n"
        f"🔍 طريقة الفحص: {exam}\n"
        f"🛠️ عملت إيه وجربت إيه: {tried}\n"
        f"📐 شكيت في خطوط إيه في دوائر إيه: {suspect}\n"
        f"✅ وصلت للعطل وحليته إزاي: {solution}\n"
        f"🔁 كان فيه طريقة تانية للحل ولا لا: {alt}"
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً يا أحمد، ده بوت مرجع الأعطال بتاعك.\n\n"
        "الأوامر:\n"
        "/add — إضافة عطل جديد\n"
        "/search كلمة — بحث بالموديل أو العطل\n"
        "مثال: /search A34\n"
        "/list — آخر 10 أعطال\n"
        "/last — آخر عطل اتسجل\n"
        "/cancel — إلغاء الإضافة"
    )


async def add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["fault"] = {}
    await update.message.reply_text("تمام، نبدأ عطل جديد.\n\n📱 موديل الجهاز؟")
    return MODEL


async def _next(update: Update, context: ContextTypes.DEFAULT_TYPE, state, key, next_prompt, next_state):
    context.user_data["fault"][key] = update.message.text.strip()
    await update.message.reply_text(next_prompt)
    return next_state


async def got_model(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, MODEL, "model", "⚠️ العطل إيه؟", FAULT)


async def got_fault(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, FAULT, "fault", "🔍 طريقة فحصه كانت إزاي؟", EXAM)


async def got_exam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, EXAM, "exam", "🛠️ عملت إيه وجربت إيه؟", TRIED)


async def got_tried(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, TRIED, "tried", "📐 شكيت في خطوط إيه في دوائر إيه؟", SUSPECT)


async def got_suspect(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, SUSPECT, "suspect", "✅ وصلت للعطل وحليته إزاي؟", SOLUTION)


async def got_solution(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await _next(update, context, SOLUTION, "solution", "🔁 كان فيه طريقة تانية للحل ولا لا؟", ALT)


async def got_alt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["fault"]["alt"] = update.message.text.strip()
    fault_id = save_fault(context.user_data["fault"])
    context.user_data.pop("fault", None)
    await update.message.reply_text(f"اتحفظ ✅\nالعطل رقم #{fault_id} بقى في المرجع.")
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("fault", None)
    await update.message.reply_text("اتلغت الإضافة.")
    return ConversationHandler.END


async def search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("اكتب كلمة البحث بعد الأمر.\nمثال: /search A34")
        return
    q = "%" + " ".join(context.args) + "%"
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT * FROM faults WHERE model LIKE ? OR fault LIKE ? ORDER BY id DESC LIMIT 10",
        (q, q),
    ).fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("مفيش نتيجة مطابقة في المرجع.")
        return
    for row in rows:
        await update.message.reply_text(format_fault(row))


async def list_faults(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT * FROM faults ORDER BY id DESC LIMIT 10").fetchall()
    conn.close()
    if not rows:
        await update.message.reply_text("المرجع لسه فاضي. ابدأ بـ /add")
        return
    for row in rows:
        await update.message.reply_text(format_fault(row))


async def last_fault(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT * FROM faults ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    if not row:
        await update.message.reply_text("المرجع لسه فاضي. ابدأ بـ /add")
        return
    await update.message.reply_text(format_fault(row))


def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit("حط التوكن في متغير BOT_TOKEN الأول. شوف README.md")
    init_db()
    request = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=30.0,
    )
    app = Application.builder().token(token).request(request).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("add", add_start)],
        states={
            MODEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_model)],
            FAULT: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_fault)],
            EXAM: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_exam)],
            TRIED: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_tried)],
            SUSPECT: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_suspect)],
            SOLUTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_solution)],
            ALT: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_alt)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv)
    app.add_handler(CommandHandler("search", search))
    app.add_handler(CommandHandler("list", list_faults))
    app.add_handler(CommandHandler("last", last_fault))

    print("البوت شغال... مرجع الأعطال جاهز.")
    app.run_polling()


if __name__ == "__main__":
    main()
