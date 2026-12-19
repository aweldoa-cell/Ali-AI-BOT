
import os
import io
import re
import zipfile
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

user_memory = {}
user_modes = {}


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
    user_modes.pop(update.effective_user.id, None)
    await update.message.reply_text(
        "أهلاً بك في Ali AI 🚀\nاختر الخدمة التي تريدها:",
        reply_markup=main_menu()
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "bot":
        user_modes[user_id] = "create_bot"
        await query.message.reply_text(
            "🛠️ اكتب وصف البوت الذي تريد إنشاءه."
        )
        return

    if query.data == "chat":
        user_modes[user_id] = "chat"
        await query.message.reply_text("🤖 أرسل سؤالك.")
        return

    if query.data == "fix":
        user_modes[user_id] = "fix"
        await query.message.reply_text("🔧 أرسل رسالة الخطأ.")
        return

    messages = {
        "website": "🌐 إنشاء المواقع قيد التطوير.",
        "projects": "📂 إدارة المشاريع قيد التطوير.",
        "account": "👤 حسابك في Ali AI."
    }
    user_modes.pop(user_id, None)
    await query.message.reply_text(messages.get(query.data, "اختر خدمة."))


async def generate_bot(update: Update, description: str):
    await update.message.reply_text("⏳ جاري تجهيز ملفات البوت...")

    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Generate a safe Python Telegram bot project. "
                        "Return exactly two files using this format:\n"
                        "FILE: main.py\n"
                        "```python\n"
                        "code\n"
                        "```\n"
                        "FILE: requirements.txt\n"
                        "```\n"
                        "python-telegram-bot\n"
                        "```\n"
                        "Do not include explanations outside the files. "
                        "Do not include shell commands, secrets, or code "
                        "that accesses files outside the project folder."
                    )
                },
                {"role": "user", "content": description}
            ]
        )

        answer = response.choices[0].message.content or ""

        files = {}
        current_file = None
        current_content = []

        for line in answer.splitlines():
            if line.startswith("FILE: "):
                if current_file:
                    files[current_file] = "\n".join(current_content).strip()
                current_file = line[6:].strip()
                current_content = []
            elif current_file and not line.strip().startswith("```"):
                current_content.append(line)

        if current_file:
            files[current_file] = "\n".join(current_content).strip()

        allowed = {"main.py", "requirements.txt"}

        files = {
            name: content
            for name, content in files.items()
            if name in allowed and content
        }

        if "main.py" not in files:
            raise ValueError("لم يتم إنشاء ملف main.py بشكل صحيح.")

        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(
            zip_buffer, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for name, content in files.items():
                archive.writestr(name, content)

        zip_buffer.seek(0)

        await update.message.reply_document(
            document=zip_buffer,
            filename="Ali_AI_Bot_Project.zip",
            caption=(
                "✅ تم تجهيز ملفات مشروع البوت!\n"
                "📦 فك الضغط وافحص الملفات قبل التشغيل."
            )
        )

    except Exception as e:
        print(f"Bot Generation Error: {repr(e)}", flush=True)
        await update.message.reply_text(
            "❌ حدث خطأ أثناء تجهيز الملفات. حاول مرة أخرى."
        )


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
                    "content": "أنت Ali AI. أجب باللغة العربية بوضوح."
                },
                *user_memory[user_id]
            ]
        )

        answer = response.choices[0].message.content or "لم أتمكن من الإجابة."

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


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    mode = user_modes.get(user_id)

    if mode == "create_bot":
        user_modes.pop(user_id, None)
        await generate_bot(update, update.message.text)
        return

    await chat(update, context)


async def clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_memory[user_id] = []
    user_modes.pop(user_id, None)
    await update.message.reply_text("🧹 تم مسح ذاكرة المحادثة!")


app = ApplicationBuilder().token(
    os.environ["TELEGRAM_BOT_TOKEN"]
).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("clear", clear))
app.add_handler(CallbackQueryHandler(buttons))
app.add_handler(
    MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
)

print("Ali AI is running...", flush=True)
app.run_polling()
