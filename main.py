
import os
from groq import Groq
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

client = Groq(api_key=os.environ["GROQ_API_KEY"])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في Ali AI 🤖\nأنا مساعدك الذكي!"
    )


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "user", "content": update.message.text}
            ]
        )

        answer = response.choices[0].message.content

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i + 4000])

    except Exception as e:
        print(f"Groq Error: {repr(e)}", flush=True)

        try:
            await update.message.reply_text(
                f"خطأ Groq: {str(e)[:500]}"
            )
        except Exception as telegram_error:
            print(
                f"Telegram Error: {repr(telegram_error)}",
                flush=True
            )


app = ApplicationBuilder().token(
    os.environ["TELEGRAM_BOT_TOKEN"]
).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(
    MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
)

print("Ali AI is running...", flush=True)
app.run_polling()
