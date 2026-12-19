
import os
import io
import re
import json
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

SYSTEM_PROMPT = """
أنت Ali AI، وكيل ذكاء اصطناعي متخصص في البرمجة وبناء المشاريع.

تستطيع:
- إنشاء بوتات Telegram.
- إنشاء مواقع HTML وCSS وJavaScript.
- إنشاء لوحات تحكم.
- إنشاء تطبيقات ومشاريع Python.
- إصلاح الأخطاء وتحسين الأكواد.

عندما يطلب المستخدم إنشاء مشروع:
1. افهم المطلوب.
2. خطط لبنية المشروع.
3. أنشئ الملفات المطلوبة كاملة.
4. اجعل الأكواد مترابطة وقابلة للتشغيل.
5. لا تضع مفاتيح API أو كلمات مرور حقيقية.
6. لا تنشئ برمجيات ضارة أو أدوات سرقة بيانات.

أخرج ملفات المشروع بهذا التنسيق حصراً:

FILE: main.py
```python
ضع الكود هنا
```

FILE: requirements.txt
```
المكتبات المطلوبة
```

FILE: README.md
```
شرح التشغيل
```

يمكنك إنشاء ملفات إضافية، مثل:
FILE: index.html
FILE: style.css
FILE: script.js
FILE: src/app.py

ضع كل ملف في قسم مستقل.
لا تضع شرحاً خارج أقسام الملفات عند إنشاء المشاريع.
"""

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
        "أهلاً بك في Ali AI 🚀\n"
        "أنا وكيلك الذكي لصناعة المشاريع والبرمجة.\n"
        "اختر الخدمة التي تريدها:",
        reply_markup=main_menu()
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    modes = {
        "bot": ("create_project", "🛠️ اكتب وصف البوت الذي تريد إنشاءه."),
        "website": ("create_project", "🌐 اكتب وصف الموقع الذي تريد إنشاءه."),
        "fix": ("fix", "🔧 أرسل الكود ورسالة الخطأ لأساعدك في إصلاحهما."),
        "chat": ("chat", "🤖 أرسل سؤالك."),
    }

    if query.data in modes:
        mode, message = modes[query.data]
        user_modes[user_id] = mode
        await query.message.reply_text(message)
        return

    if query.data == "projects":
        await query.message.reply_text(
            "📂 مشاريعك تُرسل إليك كملفات ZIP عند إنشائها."
        )
        return

    if query.data == "account":
        await query.message.reply_text(
            f"👤 رقم حسابك: {user_id}\n"
            "🤖 Ali AI جاهز لمساعدتك."
        )
        return


def extract_files(answer):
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

    safe_files = {}

    for name, content in files.items():
        name = name.replace("\\", "/")

        if (
            not name
            or name.startswith("/")
            or ".." in name.split("/")
            or re.search(r"[^a-zA-Z0-9_.\-/]", name)
            or len(name) > 150
            or not content
        ):
            continue

        safe_files[name] = content

    if not safe_files:
        raise ValueError("لم يتم العثور على ملفات صالحة.")

    return safe_files


async def create_project(update, description, mode="project"):
    status = await update.message.reply_text(
        "🧠 جاري فهم طلبك والتخطيط للمشروع..."
    )

    try:
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "أنشئ المشروع التالي كاملاً:\n" + description
                    )
                }
            ]
        )

        answer = response.choices[0].message.content or ""
        files = extract_files(answer)

        if len(files) > 30:
            raise ValueError("المشروع يحتوي على ملفات أكثر من الحد المسموح.")

        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(
            zip_buffer, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for name, content in files.items():
                archive.writestr(name, content)

        zip_buffer.seek(0)

        await status.edit_text(
            f"✅ انتهى إنشاء المشروع!\n"
            f"📁 عدد الملفات: {len(files)}\n"
            "📦 جاري إرسال المشروع..."
        )

        await update.message.reply_document(
            document=zip_buffer,
            filename="Ali_AI_Project.zip",
            caption=(
                "🚀 مشروعك جاهز!\n"
                f"📁 عدد الملفات: {len(files)}\n"
                "افحص الملفات والإعدادات قبل التشغيل."
            )
        )

    except Exception as e:
        print(f"Project Error: {repr(e)}", flush=True)
        await status.edit_text(
            "❌ تعذر إنشاء المشروع هذه المرة.\n"
            "حاول وصف طلبك بطريقة أوضح."
        )


async def chat(update, context):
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
                    "content": SYSTEM_PROMPT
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


async def handle_text(update, context):
    user_id = update.effective_user.id
    mode = user_modes.pop(user_id, None)
    user_text = update.message.text

    if mode == "create_project":
        await create_project(update, user_text)
        return

    if mode == "fix":
        await create_project(
            update,
            "حلل الكود التالي وأصلح الأخطاء فيه، وأخرج النسخة المصححة كاملة كملفات مشروع:\n"
            + user_text
        )
        return

    await chat(update, context)


async def clear(update, context):
    user_id = update.effective_user.id
    user_memory[user_id] = []
    user_modes.pop(user_id, None)
    await update.message.reply_text("🧹 تم مسح ذاكرة المحادثة!")


def main():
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


if __name__ == "__main__":
    main()
