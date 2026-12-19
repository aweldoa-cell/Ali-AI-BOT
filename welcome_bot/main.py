
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

TOKEN = os.getenv("WELCOME_BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")],
        [InlineKeyboardButton("❓ المساعدة", callback_data="help")],
        [InlineKeyboardButton("ℹ️ معلومات البوت", callback_data="info")]
    ]

    await update.message.reply_text(
        "أهلاً بك! 🤖\nنورت بوتنا، اختر ما تريد:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "home":
        text = "🏠 أنت في القائمة الرئيسية."
    elif query.data == "help":
        text = "❓ للمساعدة، أرسل سؤالك أو تواصل مع الدعم."
    elif query.data == "info":
        text = "🤖 بوت ترحيب مصنوع باستخدام Python."

    await query.edit_message_text(text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أرسل /start لعرض القائمة الرئيسية."
    )

def main():
    if not TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN is missing")

    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(buttons))

    print("Welcome Bot is running...", flush=True)
    app.run_polling()

if __name__ == "__main__":
    main()
