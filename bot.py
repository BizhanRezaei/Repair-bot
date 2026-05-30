import os
import json
import logging
from datetime import datetime, time
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, ContextTypes
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytz

# ─── تنظیمات ───────────────────────────────────────────────────────────────
TOKEN = "8492634801:AAEdf96-RbCjXnFgkbzLen5NHTeEBo1OyKg"

ALLOWED_USERS = [815160349]  # Rezaei_Bizhan

REMINDER_HOUR = 9
REMINDER_MINUTE = 0
TIMEZONE = "Asia/Tehran"

DB_FILE = "phones.json"

NAME, PHONE, MODEL, PROBLEM, PRICE = range(5)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def load_db():
    if not os.path.exists(DB_FILE):
        return {"phones": [], "next_id": 1}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def is_allowed(user_id):
    return user_id in ALLOWED_USERS

async def check_access(update: Update) -> bool:
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ شما دسترسی به این ربات ندارید.")
        return False
    return True

def main_menu():
    keyboard = [
        ["📱 پذیرش گوشی جدید"],
        ["📋 لیست گوشی‌های در انبار"],
        ["✅ تحویل گوشی (خروج از انبار)"],
        ["🔍 جستجو / فیلتر"],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update):
        return
    await update.message.reply_text(
        "سلام! به سیستم مدیریت تعمیرگاه موبایل خوش اومدی 🔧\n\nیه گزینه انتخاب کن:",
        reply_markup=main_menu()
    )

async def new_phone_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update):
        return ConversationHandler.END
    await update.message.reply_text("📝 پذیرش گوشی جدید\n\n👤 نام مشتری:")
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text
    await update.message.reply_text("📞 شماره تلفن مشتری:")
    return PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone"] = update.message.text
    await update.message.reply_text("📱 مدل گوشی (مثلاً: Samsung A54):")
    return MODEL

async def get_model(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["model"] = update.message.text
    await update.message.reply_text("🔧 مشکل / علت تعمیر:")
    return PROBLEM

async def get_problem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["problem"] = update.message.text
    await update.message.reply_text("💰 قیمت تخمینی تعمیر (تومان):")
    return PRICE

async def get_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db = load_db()
    phone_id = db["next_id"]

    entry = {
        "id": phone_id,
        "name": context.user_data["name"],
        "phone": context.user_data["phone"],
        "model": context.user_data["model"],
        "problem": context.user_data["problem"],
        "price": update.message.text,
        "date_in": datetime.now().strftime("%Y/%m/%d %H:%M"),
        "status": "در انبار"
    }

    db["phones"].append(entry)
    db["next_id"] += 1
    save_db(db)

    summary = (
        f"✅ گوشی با موفقیت ثبت شد!\n\n"
        f"🔢 شماره پذیرش: #{phone_id}\n"
        f"👤 مشتری: {entry['name']} | {entry['phone']}\n"
        f"📱 مدل: {entry['model']}\n"
        f"🔧 مشکل: {entry['problem']}\n"
        f"💰 قیمت تخمینی: {entry['price']} تومان\n"
        f"📅 تاریخ پذیرش: {entry['date_in']}"
    )
    await update.message.reply_text(summary, reply_markup=main_menu())
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ عملیات لغو شد.", reply_markup=main_menu())
    return ConversationHandler.END

async def list_phones(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update):
        return
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]

    if not active:
        await update.message.reply_text("📭 در حال حاضر هیچ گوشی‌ای در انبار نیست.")
        return

    msg = f"📦 گوشی‌های موجود در انبار: {len(active)} دستگاه\n{'─'*30}\n"
    for p in active:
        msg += (
            f"\n🔢 #{p['id']} | 📱 {p['model']}\n"
            f"👤 {p['name']} | 📞 {p['phone']}\n"
            f"🔧 {p['problem']} | 💰 {p['price']} تومان\n"
            f"📅 {p['date_in']}\n"
            f"{'─'*30}\n"
        )
    await update.message.reply_text(msg, reply_markup=main_menu())

async def deliver_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update):
        return
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]

    if not active:
        await update.message.reply_text("📭 هیچ گوشی‌ای در انبار نیست.")
        return

    buttons = []
    for p in active:
        buttons.append([InlineKeyboardButton(
            f"#{p['id']} | {p['model']} | {p['name']}",
            callback_data=f"deliver_{p['id']}"
        )])
    buttons.append([InlineKeyboardButton("❌ انصراف", callback_data="cancel_deliver")])

    await update.message.reply_text(
        "کدوم گوشی تحویل داده شد؟",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

async def deliver_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "cancel_deliver":
        await query.edit_message_text("❌ لغو شد.")
        return

    phone_id = int(query.data.split("_")[1])
    db = load_db()

    for p in db["phones"]:
        if p["id"] == phone_id:
            p["status"] = "تحویل داده شد"
            p["date_out"] = datetime.now().strftime("%Y/%m/%d %H:%M")
            save_db(db)
            await query.edit_message_text(
                f"✅ گوشی #{phone_id} ({p['model']}) با موفقیت از انبار خارج شد.\n"
                f"👤 تحویل به: {p['name']}\n"
                f"📅 تاریخ خروج: {p['date_out']}"
            )
            return

    await query.edit_message_text("❌ گوشی یافت نشد.")

async def search_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_access(update):
        return
    buttons = [
        [InlineKeyboardButton("🔍 جستجو با نام مشتری", callback_data="filter_name")],
        [InlineKeyboardButton("📱 جستجو با مدل گوشی", callback_data="filter_model")],
        [InlineKeyboardButton("📅 گوشی‌های امروز", callback_data="filter_today")],
        [InlineKeyboardButton("✅ تاریخچه تحویل‌ها", callback_data="filter_delivered")],
    ]
    await update.message.reply_text(
        "🔍 نوع فیلتر را انتخاب کن:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

async def filter_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    db = load_db()

    if query.data == "filter_today":
        today = datetime.now().strftime("%Y/%m/%d")
        phones = [p for p in db["phones"] if p["date_in"].startswith(today)]
        if not phones:
            await query.edit_message_text("📭 امروز هیچ گوشی‌ای پذیرش نشده.")
        else:
            msg = f"📅 پذیرش‌های امروز ({len(phones)} دستگاه):\n{'─'*25}\n"
            for p in phones:
                msg += f"#{p['id']} | {p['model']} | {p['name']} | {p['status']}\n"
            await query.edit_message_text(msg)

    elif query.data == "filter_delivered":
        phones = [p for p in db["phones"] if p["status"] == "تحویل داده شد"]
        if not phones:
            await query.edit_message_text("📭 هنوز هیچ گوشی‌ای تحویل داده نشده.")
        else:
            msg = f"✅ تاریخچه تحویل‌ها ({len(phones)} دستگاه):\n{'─'*25}\n"
            for p in phones[-20:]:
                msg += f"#{p['id']} | {p['model']} | {p['name']} | خروج: {p.get('date_out','')}\n"
            await query.edit_message_text(msg)

    elif query.data == "filter_name":
        context.user_data["filter_type"] = "name"
        await query.edit_message_text("نام مشتری را بنویس:")

    elif query.data == "filter_model":
        context.user_data["filter_type"] = "model"
        await query.edit_message_text("مدل گوشی را بنویس:")

async def handle_filter_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        return
    if "filter_type" not in context.user_data:
        return

    db = load_db()
    query_text = update.message.text.lower()
    filter_type = context.user_data.pop("filter_type")

    if filter_type == "name":
        phones = [p for p in db["phones"] if query_text in p["name"].lower()]
    else:
        phones = [p for p in db["phones"] if query_text in p["model"].lower()]

    if not phones:
        await update.message.reply_text("❌ موردی یافت نشد.", reply_markup=main_menu())
    else:
        msg = f"🔍 نتایج جستجو ({len(phones)} مورد):\n{'─'*25}\n"
        for p in phones:
            msg += (
                f"#{p['id']} | {p['model']} | {p['name']}\n"
                f"وضعیت: {p['status']} | {p['date_in']}\n{'─'*25}\n"
            )
        await update.message.reply_text(msg, reply_markup=main_menu())

async def daily_reminder(app):
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]
    count = len(active)

    if count == 0:
        msg = "☀️ یادآوری روزانه\n\n✅ در حال حاضر انبار خالی است!"
    else:
        msg = f"☀️ یادآوری روزانه\n\n📦 تعداد گوشی‌های در انبار: {count} دستگاه\n{'─'*25}\n"
        for p in active:
            msg += f"• #{p['id']} | {p['model']} | {p['name']} ({p['date_in'][:10]})\n"

    for user_id in ALLOWED_USERS:
        try:
            await app.bot.send_message(chat_id=user_id, text=msg)
        except Exception as e:
            logger.error(f"خطا در ارسال به {user_id}: {e}")

def main():
    app = Application.builder().token(TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("📱 پذیرش گوشی جدید"), new_phone_start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            MODEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_model)],
            PROBLEM: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_problem)],
            PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_price)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_handler)
    app.add_handler(MessageHandler(filters.Regex("📋 لیست گوشی‌های در انبار"), list_phones))
    app.add_handler(MessageHandler(filters.Regex("✅ تحویل گوشی"), deliver_phone))
    app.add_handler(MessageHandler(filters.Regex("🔍 جستجو / فیلتر"), search_menu))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_filter_input))
    app.add_handler(CallbackQueryHandler(deliver_callback, pattern="^deliver_|^cancel_deliver"))
    app.add_handler(CallbackQueryHandler(filter_callback, pattern="^filter_"))

    scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    scheduler.add_job(
        daily_reminder,
        trigger="cron",
        hour=REMINDER_HOUR,
        minute=REMINDER_MINUTE,
        args=[app]
    )
    scheduler.start()

    logger.info("ربات شروع به کار کرد...")
    app.run_polling()

if __name__ == "__main__":
    main()
