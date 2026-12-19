
import os
import io
import re
import zipfile
import logging
from datetime import datetime

from groq import Groq
from supabase import create_client
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# =====================================
# الإعدادات والاتصالات
# =====================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

client = Groq(api_key=os.environ["GROQ_API_KEY"])

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_SECRET_KEY"]
)

MODEL = "openai/gpt-oss-120b"

user_memory = {}
user_modes = {}

GIFT_POINTS = 20

PROJECT_COSTS = {
    "telegram_bot": 15,
    "website": 20,
    "code_fix": 15,
}

SYSTEM_PROMPT = """
أنت Ali AI، مساعد ذكي متخصص في البرمجة وإنشاء المشاريع.

تستطيع:
- إنشاء بوتات Telegram.
- إنشاء مواقع HTML وCSS وJavaScript.
- إنشاء لوحات تحكم.
- إنشاء مشاريع Python.
- إصلاح الأخطاء وتحسين الأكواد.

عند إنشاء مشروع:
1. افهم المطلوب جيداً.
2. أنشئ الملفات كاملة ومترابطة.
3. اجعل المشروع منظماً وقابلاً للتشغيل.
4. لا تضع كلمات مرور أو مفاتيح API حقيقية.
5. لا تنشئ برمجيات ضارة أو أدوات سرقة بيانات.

أخرج الملفات بهذا التنسيق:

FILE: main.py
```python
الكود هنا
```

FILE: requirements.txt
```
المكتبات
```

FILE: README.md
```
شرح المشروع
```

يمكنك إنشاء ملفات إضافية حسب الحاجة.
ضع كل ملف في قسم مستقل.
لا تضع شرحاً خارج أقسام الملفات عند إنشاء المشاريع.
"""

# =====================================
# القائمة الرئيسية
# =====================================

def main_menu():
    keyboard = [
        [
            InlineKeyboardButton("🤖 الذكاء الاصطناعي", callback_data="chat"),
            InlineKeyboardButton("🛠️ إنشاء بوت", callback_data="bot"),
        ],
        [
            InlineKeyboardButton("🌐 إنشاء موقع", callback_data="website"),
            InlineKeyboardButton("🔧 إصلاح الأخطاء", callback_data="fix"),
        ],
        [
            InlineKeyboardButton("🎁 الهدية اليومية", callback_data="gift"),
            InlineKeyboardButton("💰 رصيدي", callback_data="balance"),
        ],
        [
            InlineKeyboardButton("📜 سجل النقاط", callback_data="history"),
            InlineKeyboardButton("📂 مشاريعي", callback_data="projects"),
        ],
    ]

    return InlineKeyboardMarkup(keyboard)


# =====================================
# أدوات Supabase
# =====================================

def ensure_user(user_id):
    result = supabase.table("users_points").select(
        "user_id"
    ).eq("user_id", user_id).limit(1).execute()

    if not result.data:
        supabase.table("users_points").insert({
            "user_id": user_id,
            "points": 0
        }).execute()


def get_balance(user_id):
    ensure_user(user_id)

    result = supabase.table("users_points").select(
        "points"
    ).eq("user_id", user_id).single().execute()

    return int(result.data.get("points", 0))


def claim_gift(user_id):
    result = supabase.rpc(
        "claim_daily_gift",
        {"p_user_id": user_id}
    ).execute()

    data = result.data

    if isinstance(data, list) and data:
        data = data[0]

    if not isinstance(data, dict):
        return {"success": False}

    return data


def spend_points(user_id, cost, project_type):
    result = supabase.rpc(
        "spend_project_points",
        {
            "p_user_id": user_id,
            "p_cost": cost,
            "p_project_type": project_type,
        }
    ).execute()

    data = result.data

    if isinstance(data, list) and data:
        data = data[0]

    if not isinstance(data, dict):
        return {"success": False}

    return data


def refund_points(user_id, cost, project_type):
    result = supabase.rpc(
        "refund_project_points",
        {
            "p_user_id": user_id,
            "p_cost": cost,
            "p_project_type": project_type,
        }
    ).execute()

    return result.data


# =====================================
# استخراج ملفات المشروع
# =====================================

def extract_files(answer):
    files = {}
    current_file = None
    current_content = []

    for line in answer.splitlines():
        if line.startswith("FILE: "):
            if current_file:
                files[current_file] = "\n".join(
                    current_content
                ).strip()

            current_file = line[6:].strip()
            current_content = []

        elif current_file and not line.strip().startswith("```"):
            current_content.append(line)

    if current_file:
        files[current_file] = "\n".join(
            current_content
        ).strip()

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

    if len(safe_files) > 30:
        raise ValueError("المشروع يحتوي على ملفات أكثر من الحد المسموح.")

    return safe_files


# =====================================
# أوامر البوت
# =====================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_modes.pop(user_id, None)

    try:
        ensure_user(user_id)
    except Exception:
        logger.exception("Supabase user initialization failed")

    await update.message.reply_text(
        "أهلاً بك في Ali AI 🚀\n\n"
        "مساعدك الذكي لإنشاء المشاريع والبرمجة.\n"
        "لديك هدية يومية مجانية بقيمة 20 نقطة.\n\n"
        "اختر الخدمة التي تريدها:",
        reply_markup=main_menu()
    )


async def balance_command(update, context):
    user_id = update.effective_user.id

    try:
        points = get_balance(user_id)
        await update.message.reply_text(
            f"💰 رصيدك الحالي: {points} نقطة"
        )
    except Exception:
        logger.exception("Balance error")
        await update.message.reply_text(
            "تعذر جلب رصيدك حالياً. حاول مرة أخرى."
        )


async def gift_command(update, context):
    user_id = update.effective_user.id

    try:
        result = claim_gift(user_id)

        if result.get("success"):
            points = result.get("points", get_balance(user_id))
            await update.message.reply_text(
                f"🎁 مبروك! حصلت على {GIFT_POINTS} نقطة مجانية.\n"
                f"💰 رصيدك الآن: {points} نقطة"
            )
        else:
            await update.message.reply_text(
                "🎁 لقد حصلت على هديتك اليومية مسبقاً.\n"
                "يمكنك المطالبة بهدية جديدة بعد مرور 24 ساعة."
            )

    except Exception:
        logger.exception("Daily gift error")
        await update.message.reply_text(
            "تعذر استلام الهدية حالياً. حاول مرة أخرى."
        )


async def history_command(update, context):
    user_id = update.effective_user.id

    try:
        result = supabase.table("points_history").select(
            "amount,reason,created_at"
        ).eq(
            "user_id", user_id
        ).order(
            "created_at", desc=True
        ).limit(10).execute()

        if not result.data:
            await update.message.reply_text(
                "📜 لا يوجد سجل نقاط حتى الآن."
            )
            return

        lines = ["📜 آخر عمليات النقاط:\n"]

        for item in result.data:
            amount = item.get("amount", 0)
            reason = item.get("reason", "عملية")
            created = item.get("created_at", "")

            lines.append(
                f"• {reason}: {amount:+} نقطة\n"
                f"  {created}"
            )

        await update.message.reply_text("\n".join(lines))

    except Exception:
        logger.exception("History error")
        await update.message.reply_text(
            "تعذر جلب سجل النقاط حالياً."
        )


async def projects_command(update, context):
    user_id = update.effective_user.id

    try:
        result = supabase.table("projects").select(
            "project_type,cost,status,created_at"
        ).eq(
            "user_id", user_id
        ).order(
            "created_at", desc=True
        ).limit(10).execute()

        if not result.data:
            await update.message.reply_text(
                "📂 لم تنشئ أي مشروع حتى الآن."
            )
            return

        lines = ["📂 آخر مشاريعك:\n"]

        for item in result.data:
            lines.append(
                f"• {item.get('project_type', 'مشروع')}\n"
                f"  التكلفة: {item.get('cost', 0)} نقطة\n"
                f"  الحالة: {item.get('status', 'غير معروفة')}"
            )

        await update.message.reply_text("\n\n".join(lines))

    except Exception:
        logger.exception("Projects error")
        await update.message.reply_text(
            "تعذر جلب مشاريعك حالياً."
        )


# =====================================
# إنشاء مشروع
# =====================================

async def create_project(update, description, project_type):
    user_id = update.effective_user.id
    cost = PROJECT_COSTS[project_type]

    status = await update.message.reply_text(
        "🧠 جاري فهم طلبك وإنشاء المشروع..."
    )

    charged = False
    delivered = False

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "أنشئ المشروع التالي كاملاً كملفات:\n"
                        + description
                    )
                }
            ]
        )

        answer = response.choices[0].message.content or ""
        files = extract_files(answer)

        zip_buffer = io.BytesIO()

        with zipfile.ZipFile(
            zip_buffer, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for name, content in files.items():
                archive.writestr(name, content)

        zip_buffer.seek(0)

        await status.edit_text(
            "✅ تم تجهيز ملفات المشروع.\n"
            "💳 جاري التحقق من رصيدك..."
        )

        result = spend_points(user_id, cost, project_type)

        if not result.get("success"):
            points = get_balance(user_id)

            await status.edit_text(
                "❌ رصيدك غير كافٍ لإنشاء هذا المشروع.\n\n"
                f"💰 رصيدك: {points} نقطة\n"
                f"💳 تكلفة المشروع: {cost} نقطة\n"
                "🎁 يمكنك الحصول على 20 نقطة من الهدية اليومية."
            )
            return

        charged = True

        zip_buffer.seek(0)

        await update.message.reply_document(
            document=zip_buffer,
            filename="Ali_AI_Project.zip",
            caption=(
                "🚀 مشروعك جاهز!\n"
                f"📁 عدد الملفات: {len(files)}\n"
                f"💳 التكلفة: {cost} نقطة\n"
                "افحص الملفات والإعدادات قبل التشغيل."
            )
        )

        delivered = True

        points = get_balance(user_id)

        await status.edit_text(
            "✅ تم إنشاء المشروع وإرساله بنجاح!\n"
            f"💰 رصيدك المتبقي: {points} نقطة"
        )

    except Exception as e:
        logger.exception("Project creation error")

        if charged and not delivered:
            try:
                refund_points(user_id, cost, project_type)
                refund_message = "تمت محاولة إعادة النقاط إلى رصيدك."
            except Exception:
                logger.exception("Refund error")
                refund_message = (
                    "تعذر تأكيد إعادة النقاط تلقائياً. "
                    "يرجى مراجعة سجل النقاط."
                )
        else:
            refund_message = ""

        await status.edit_text(
            "❌ تعذر إكمال إنشاء المشروع.\n"
            "حاول مرة أخرى لاحقاً.\n"
            + refund_message
        )


# =====================================
# الذكاء الاصطناعي
# =====================================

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
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                *user_memory[user_id]
            ]
        )

        answer = (
            response.choices[0].message.content
            or "لم أتمكن من الإجابة."
        )

        user_memory[user_id].append({
            "role": "assistant",
            "content": answer
        })

        user_memory[user_id] = user_memory[user_id][-10:]

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(
                answer[i:i + 4000]
            )

    except Exception:
        logger.exception("Groq chat error")
        await update.message.reply_text(
            "حدث خطأ أثناء الرد. حاول مرة أخرى."
        )


# =====================================
# الأزرار
# =====================================

async def buttons(update, context):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data

    if data == "gift":
        await gift_command(
            type("MessageUpdate", (), {
                "effective_user": query.from_user,
                "message": query.message
            })(),
            context
        )
        return

    if data == "balance":
        await query.message.reply_text(
            f"💰 رصيدك الحالي: {get_balance(user_id)} نقطة"
        )
        return

    if data == "history":
        result = supabase.table("points_history").select(
            "amount,reason,created_at"
        ).eq(
            "user_id", user_id
        ).order(
            "created_at", desc=True
        ).limit(10).execute()

        if not result.data:
            await query.message.reply_text(
                "📜 لا يوجد سجل نقاط حتى الآن."
            )
            return

        lines = ["📜 سجل نقاطك:\n"]

        for item in result.data:
            lines.append(
                f"• {item.get('reason', 'عملية')}: "
                f"{item.get('amount', 0):+} نقطة"
            )

        await query.message.reply_text("\n".join(lines))
        return

    if data == "projects":
        result = supabase.table("projects").select(
            "project_type,cost,status,created_at"
        ).eq(
            "user_id", user_id
        ).order(
            "created_at", desc=True
        ).limit(10).execute()

        if not result.data:
            await query.message.reply_text(
                "📂 لم تنشئ أي مشروع حتى الآن."
            )
            return

        lines = ["📂 مشاريعك:\n"]

        for item in result.data:
            lines.append(
                f"• {item.get('project_type')}\n"
                f"التكلفة: {item.get('cost')} نقطة\n"
                f"الحالة: {item.get('status')}"
            )

        await query.message.reply_text("\n\n".join(lines))
        return

    modes = {
        "bot": (
            "telegram_bot",
            "🛠️ اكتب وصف البوت الذي تريد إنشاءه. التكلفة 15 نقطة."
        ),
        "website": (
            "website",
            "🌐 اكتب وصف الموقع الذي تريد إنشاءه. التكلفة 20 نقطة."
        ),
        "fix": (
            "code_fix",
            "🔧 أرسل الكود ورسالة الخطأ. التكلفة 15 نقطة."
        ),
        "chat": (
            "chat",
            "🤖 أرسل سؤالك."
        ),
    }

    if data in modes:
        mode, message = modes[data]
        user_modes[user_id] = mode
        await query.message.reply_text(message)


# =====================================
# استقبال الرسائل
# =====================================

async def handle_text(update, context):
    user_id = update.effective_user.id
    mode = user_modes.pop(user_id, None)
    user_text = update.message.text

    if mode == "telegram_bot":
        await create_project(
            update,
            "أنشئ بوت Telegram بالمواصفات التالية:\n" + user_text,
            "telegram_bot"
        )
        return

    if mode == "website":
        await create_project(
            update,
            "أنشئ موقعاً كاملاً بالمواصفات التالية:\n" + user_text,
            "website"
        )
        return

    if mode == "code_fix":
        await create_project(
            update,
            "حلل الكود التالي وأصلح أخطاءه، "
            "وأخرج الملفات المصححة كاملة:\n" + user_text,
            "code_fix"
        )
        return

    await chat(update, context)


# =====================================
# مسح الذاكرة
# =====================================

async def clear(update, context):
    user_id = update.effective_user.id
    user_memory[user_id] = []
    user_modes.pop(user_id, None)

    await update.message.reply_text(
        "🧹 تم مسح ذاكرة المحادثة."
    )


# =====================================
# تشغيل البوت
# =====================================

def main():
    app = ApplicationBuilder().token(
        os.environ["TELEGRAM_BOT_TOKEN"]
    ).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance_command))
    app.add_handler(CommandHandler("gift", gift_command))
    app.add_handler(CommandHandler("history", history_command))
    app.add_handler(CommandHandler("projects", projects_command))
    app.add_handler(CommandHandler("clear", clear))

    app.add_handler(CallbackQueryHandler(buttons))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text
        )
    )

    print("Ali AI is running...", flush=True)

    app.run_polling()


if __name__ == "__main__":
    main()
