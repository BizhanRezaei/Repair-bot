import os
import json
import logging
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, ContextTypes
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytz

TOKEN = "8492634801:AAEdf96-RbCjXnFgkbzLen5NHTeEBo1OyKg"
ALLOWED_USERS = [815160349]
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

async def check_access(update):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما دسترسی ندارید.")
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

async def start(update, context):
    if not await check_access(update):
        return
    await update.message.reply_text("سلام! به سیستم مدیریت تعمیرگاه موبایل خوش اومدی 🔧\n\nیه گزینه انتخاب کن:", reply_markup=main_menu())

async def new_phone_start(update, context):
    if not await check_access(update):
        return ConversationHandler.END
    await update.message.reply_text("پذیرش گوشی جدید\n\nنام مشتری:")
    return NAME

async def get_name(update, context):
    context.user_data["name"] = update.message.text
    await update.message.reply_text("شماره تلفن مشتری:")
    return PHONE

async def get_phone(update, context):
    context.user_data["phone"] = update.message.text
    await update.message.reply_text("مدل گوشی:")
    return MODEL

async def get_model(update, context):
    context.user_data["model"] = update.message.text
    await update.message.reply_text("مشکل / علت تعمیر:")
    return PROBLEM

async def get_problem(update, context):
    context.user_data["problem"] = update.message.text
    await update.message.reply_text("قیمت تخمینی تعمیر (تومان):")
    return PRICE

async def get_price(update, context):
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
    await update.message.reply_text(
        f"گوشی ثبت شد!\n\nشماره پذیرش: #{phone_id}\nمشتری: {entry['name']} | {entry['phone']}\nمدل: {entry['model']}\nمشکل: {entry['problem']}\nقیمت: {entry['price']} تومان\nتاریخ: {entry['date_in']}",
        reply_markup=main_menu()
    )
    return ConversationHandler.END

async def cancel(update, context):
    await update.message.reply_text("لغو شد.", reply_markup=main_menu())
    return ConversationHandler.END

async def list_phones(update, context):
    if not await check_access(update):
        return
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]
    if not active:
        await update.message.reply_text("هیچ گوشی‌ای در انبار نیست.")
        return
    msg = f"گوشی‌های در انبار: {len(active)} دستگاه\n\n"
    for p in active:
        msg += f"#{p['id']} | {p['model']} | {p['name']} | {p['phone']}\nمشکل: {p['problem']} | قیمت: {p['price']} تومان\nتاریخ: {p['date_in']}\n\n"
    await update.message.reply_text(msg, reply_markup=main_menu())

async def deliver_phone(update, context):
    if not await check_access(update):
        return
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]
    if not active:
        await update.message.reply_text("هیچ گوشی‌ای در انبار نیست.")
        return
    buttons = [[InlineKeyboardButton(f"#{p['id']} | {p['model']} | {p['name']}", callback_data=f"deliver_{p['id']}")] for p in active]
    buttons.append([InlineKeyboardButton("انصراف", callback_data="cancel_deliver")])
    await update.message.reply_text("کدوم گوشی تحویل داده شد؟", reply_markup=InlineKeyboardMarkup(buttons))

async def deliver_callback(update, context):
    query = update.callback_query
    await query.answer()
    if query.data == "cancel_deliver":
        await query.edit_message_text("لغو شد.")
        return
    phone_id = int(query.data.split("_")[1])
    db = load_db()
    for p in db["phones"]:
        if p["id"] == phone_id:
            p["status"] = "تحویل داده شد"
            p["date_out"] = datetime.now().strftime("%Y/%m/%d %H:%M")
            save_db(db)
            await query.edit_message_text(f"گوشی #{phone_id} ({p['model']}) تحویل داده شد.\nتحویل به: {p['name']}\nتاریخ: {p['date_out']}")
            return

async def search_menu(update, context):
    if not await check_access(update):
        return
    buttons = [
        [InlineKeyboardButton("جستجو با نام مشتری", callback_data="filter_name")],
        [InlineKeyboardButton("جستجو با مدل گوشی", callback_data="filter_model")],
        [InlineKeyboardButton("گوشی‌های امروز", callback_data="filter_today")],
        [InlineKeyboardButton("تاریخچه تحویل‌ها", callback_data="filter_delivered")],
    ]
    await update.message.reply_text("نوع فیلتر را انتخاب کن:", reply_markup=InlineKeyboardMarkup(buttons))

async def filter_callback(update, context):
    query = update.callback_query
    await query.answer()
    db = load_db()
    if query.data == "filter_today":
        today = datetime.now().strftime("%Y/%m/%d")
        phones = [p for p in db["phones"] if p["date_in"].startswith(today)]
        msg = f"پذیرش‌های امروز ({len(phones)} دستگاه):\n\n" if phones else "امروز هیچ گوشی‌ای پذیرش نشده."
        if phones:
            for p in phones:
                msg += f"#{p['id']} | {p['model']} | {p['name']} | {p['status']}\n"
        await query.edit_message_text(msg)
    elif query.data == "filter_delivered":
        phones = [p for p in db["phones"] if p["status"] == "تحویل داده شد"]
        msg = f"تاریخچه تحویل‌ها ({len(phones)} دستگاه):\n\n" if phones else "هنوز هیچ گوشی‌ای تحویل داده نشده."
        if phones:
            for p in phones[-20:]:
                msg += f"#{p['id']} | {p['model']} | {p['name']} | {p.get('date_out','')}\n"
        await query.edit_message_text(msg)
    elif query.data == "filter_name":
        context.user_data["filter_type"] = "name"
        await query.edit_message_text("نام مشتری را بنویس:")
    elif query.data == "filter_model":
        context.user_data["filter_type"] = "model"
        await query.edit_message_text("مدل گوشی را بنویس:")

async def handle_filter_input(update, context):
    if not is_allowed(update.effective_user.id):
        return
    if "filter_type" not in context.user_data:
        return
    db = load_db()
    query_text = update.message.text.lower()
    filter_type = context.user_data.pop("filter_type")
    phones = [p for p in db["phones"] if query_text in p["name"].lower()] if filter_type == "name" else [p for p in db["phones"] if query_text in p["model"].lower()]
    if not phones:
        await update.message.reply_text("موردی یافت نشد.", reply_markup=main_menu())
    else:
        msg = f"نتایج جستجو ({len(phones)} مورد):\n\n"
        for p in phones:
            msg += f"#{p['id']} | {p['model']} | {p['name']} | {p['status']}\n"
        await update.message.reply_text(msg, reply_markup=main_menu())

async def daily_reminder(app):
    db = load_db()
    active = [p for p in db["phones"] if p["status"] == "در انبار"]
    msg = f"یادآوری روزانه\n\nگوشی‌های در انبار: {len(active)} دستگاه\n\n" if active else "یادآوری روزانه\n\nانبار خالی است!"
    if active:
        for p in active:
            msg += f"#{p['id']} | {p['model']} | {p['name']} ({p['date_in'][:10]})\n"
    for user_id in ALLOWED_USERS:
        try:
            await app.bot.send_message(chat_id=user_id, text=msg)
        except Exception as e:
            logger.error(f"خطا: {e}")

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
    scheduler.add_job(daily_reminder, trigger="cron", hour=REMINDER_HOUR, minute=REMINDER_MINUTE, args=[app])
    scheduler.start()
    logger.info("ربات شروع به کار کرد...")
    app.run_polling()

if __name__ == "__main__":
    main()
