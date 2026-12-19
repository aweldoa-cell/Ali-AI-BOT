
import os
from groq import Groq
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

client = Groq(api_key=os.environ["GROQ_API_KEY"])

# ذاكرة المحادثات
user_memory = {}


def main_menu():
    keyboard = [
        [
            InlineKeyboardButton("🤖 الذكاء الاصطناعي", callback_data="chat"),
            InlineKeyboardButton("🛠️ إنشاء بوت", callback_data="bot")
        ],
        [
            InlineKeyboardButton("🌐 إنشاء موقع", callback_data="website"),
            InlineKeyboardButton("📂 مشاريعي", callback_data="projects")
        ],
        [
            InlineKeyboardButton("🔧 إصلاح الأخطاء", callback_data="fix"),
            InlineKeyboardButton("👤 حسابي", callback_data="account")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في Ali AI 🚀\n\n"
        "مساعدك الذكي لإنشاء المشاريع والبرمجة.\n"
        "اختر الخدمة التي تريدها:",
        reply_markup=main_menu()
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    messages = {
        "chat": "🤖 أرسل سؤالك وسأساعدك بالذكاء الاصطناعي.",
"bot": "🛠️ اكتب وصف البوت الذي تريد إنشاءه، مثلاً: بوت ترحيب بالأعضاء وإدارة المجموعة.",
        "website": "🌐 إنشاء المواقع قريباً.",
        "projects": "📂 إدارة المشاريع قريباً.",
        "fix": "🔧 أرسل رسالة الخطأ التي تريد إصلاحها.",
        "account": "👤 حسابك في Ali AI\nمرحباً بك!"
    }

    await query.message.reply_text(messages.get(query.data, "اختر خدمة."))


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_memory[user_id] = []
    await update.message.reply_text("🧹 تم مسح ذاكرة المحادثة!")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_text = update.message.text

    if user_id not in user_memory:
        user_memory[user_id] = []

    user_memory[user_id].append({
        "role": "user",
        "content": user_text
    })

    user_memory[user_id] = user_memory[user_id][-10:]

    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": "أنت Ali AI، مساعد ذكي متخصص في البرمجة وإنشاء المشاريع. أجب باللغة العربية بوضوح."
                },
                *user_memory[user_id]
            ]
        )

        answer = response.choices[0].message.content

        user_memory[user_id].append({
            "role": "assistant",
            "content": answer
        })

        user_memory[user_id] = user_memory[user_id][-10:]

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i + 4000])

    except Exception as e:
        print(f"Groq Error: {repr(e)}", flush=True)
        await update.message.reply_text("حدث خطأ، حاول مرة أخرى.")


app = ApplicationBuilder().token(
    os.environ["TELEGRAM_BOT_TOKEN"]
).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("clear", clear))
app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(
    MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
)

print("Ali AI is running...", flush=True)
app.run_polling()
