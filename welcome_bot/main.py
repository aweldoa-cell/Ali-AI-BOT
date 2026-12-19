import os
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك! 🤖\nنورت بوت الترحيب!"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أنا بوت ترحيب بسيط. أرسل /start للترحيب."
    )

token = os.environ["WELCOME_BOT_TOKEN"]

app = ApplicationBuilder().token(token).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_command))

print("Welcome Bot is running...", flush=True)
app.run_polling()
