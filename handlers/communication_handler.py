# handlers/communication_handler.py
import re
import logging
import pytz
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes
from config import ADMIN_IDS

logger = logging.getLogger(__name__)


async def send_message_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return
    if len(context.args) < 2:
        await update.message.reply_text("الاستخدام: /sendmsg user_id النص")
        return
    target = int(context.args[0])
    msg = " ".join(context.args[1:])
    try:
        await context.bot.send_message(target, msg)
        await update.message.reply_text(f"✅ تم الإرسال إلى {target}")
    except Exception as e:
        await update.message.reply_text(f"❌ فشل: {e}")


async def reply_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ غير مصرح.")
        return
    if len(context.args) < 2:
        await update.message.reply_text("الاستخدام: /reply user_id النص")
        return
    target = int(context.args[0])
    msg = " ".join(context.args[1:])
    try:
        await context.bot.send_message(target, msg)
        await update.message.reply_text(f"✅ تم الرد على {target}")
    except Exception as e:
        await update.message.reply_text(f"❌ فشل: {e}")


async def forward_user_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """تحويل رسائل المستخدمين العاديين إلى المشرفين، واستخراج file_id من الصور للمشرفين"""
    if not update.message:
        return

    message = update.message
    user = update.effective_user
    is_admin = user.id in ADMIN_IDS

    # 🖼️ معالجة الصور: استخراج file_id
    if message.photo:
        file_id = message.photo[-1].file_id
        logger.info(f"🖼️ file_id المستلم من {user.first_name} (ID: {user.id}): {file_id}")

        if is_admin:
            await message.reply_text(
                f"✅ file_id الصحيح:\n<code>{file_id}</code>",
                parse_mode="HTML"
            )
            return
        else:
            for admin_id in ADMIN_IDS:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=(
                        f"📸 صورة من {user.first_name} (ID: {user.id})\n"
                        f"✅ file_id:\n<code>{file_id}</code>"
                    ),
                    parse_mode="HTML"
                )
            return

    if is_admin:
        return

    # 📨 تحويل رسائل المستخدمين العاديين إلى المشرفين
    msg_date_utc = message.date
    local_tz = pytz.timezone("Africa/Tripoli")
    msg_date_local = msg_date_utc.astimezone(local_tz)
    date_str = msg_date_local.strftime("%Y-%m-%d %H:%M:%S")

    header = (
        f"👤 : <a href='tg://user?id={user.id}'>{user.first_name} {user.last_name or ''}</a>\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"📅 : {date_str}\n"
    )

    for admin_id in ADMIN_IDS:
        try:
            if message.text:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=header + "📩: " + message.text,
                    parse_mode="HTML",
                )
            else:
                await message.copy(
                    chat_id=admin_id,
                    caption=header + (message.caption or ""),
                    parse_mode="HTML",
                )
        except Exception as e:
            logger.error(f"Error forwarding: {e}")


async def admin_reply_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالج ردود المشرفين على رسائل المستخدمين"""
    if update.effective_user.id not in ADMIN_IDS or not update.message.reply_to_message:
        return

    original_msg = update.message.reply_to_message
    content = original_msg.text or original_msg.caption
    if not content:
        return

    match = re.search(r"(?:ID|🆔)\s*:\s*(\d+)", content)
    if match:
        user_id = int(match.group(1))
        try:
            await update.message.copy(chat_id=user_id)
            await update.message.reply_text("✅ تم إرسال ردك للمستخدم.")
        except Exception as e:
            logger.error(f"فشل إرسال الرد إلى {user_id}: {e}")
            await update.message.reply_text("❌ فشل الإرسال.")


async def get_file_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """أمر /fileid لاستخراج file_id من صورة مرفقة أو معاد توجيهها"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    # الحالة 1: رد على صورة
    if update.message.reply_to_message and update.message.reply_to_message.photo:
        file_id = update.message.reply_to_message.photo[-1].file_id
        await update.message.reply_text(
            f"🖼️ <b>file_id الصورة:</b>\n<code>{file_id}</code>",
            parse_mode="HTML"
        )
        return

    # الحالة 2: صورة مرفقة مع الأمر مباشرة
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
        await update.message.reply_text(
            f"🖼️ <b>file_id الصورة:</b>\n<code>{file_id}</code>",
            parse_mode="HTML"
        )
        return

    # الحالة 3: لم ترفق صورة
    await update.message.reply_text(
        "📸 استخدم الأمر مع صورة:\n"
        "• أرسل صورة واكتب /fileid في التعليق، أو\n"
        "• رد على صورة بالأمر /fileid"
    )
async def get_file_id_from_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يعترض صور المشرف تلقائياً ويرد بـ file_id"""
    if not update.message or not update.message.photo:
        return
    file_id = update.message.photo[-1].file_id
    await update.message.reply_text(
        f"🖼️ <b>file_id الصورة:</b>\n<code>{file_id}</code>",
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════════════════════════════════
# نظام استيراد الأسئلة عبر إعادة التوجيه
# ══════════════════════════════════════════════════════════════════════════════

async def set_topic_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/settopic [id] — تحديد الاختبار الذي ستُضاف إليه الأسئلة المُوجَّهة"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    # /settopic off — إيقاف وضع الاستيراد
    if context.args and context.args[0].lower() == "off":
        context.bot_data.pop("import_topic_id", None)
        await update.message.reply_text("🔴 تم إيقاف وضع استيراد الأسئلة.")
        return

    if not context.args or not context.args[0].isdigit():
        # عرض قائمة الاختبارات المتاحة
        from database import get_all_topics
        topics = get_all_topics()
        if not topics:
            await update.message.reply_text("لا توجد اختبارات في قاعدة البيانات.")
            return
        lines = ["📚 <b>الاختبارات المتاحة:</b>\n"]
        for t in topics:
            lines.append(f"• <code>/settopic {t['id']}</code> — {t['name']}")
        lines.append("\nبعد التحديد، أعد توجيه الأسئلة مباشرة.")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return

    topic_id = int(context.args[0])

    # تحقق من وجود الاختبار
    from database import get_topic_name
    topic_name = get_topic_name(topic_id)
    if topic_name == "غير معروف":
        await update.message.reply_text(f"❌ الاختبار رقم {topic_id} غير موجود.")
        return

    context.bot_data["import_topic_id"] = topic_id
    await update.message.reply_text(
        f"✅ <b>وضع الاستيراد نشط</b>\n\n"
        f"📚 الاختبار: <b>{topic_name}</b> (ID: {topic_id})\n\n"
        f"الآن أعد توجيه أي Quiz Poll وسيُحفظ تلقائياً.\n"
        f"لإيقاف الاستيراد: /settopic off",
        parse_mode="HTML"
    )


async def import_forwarded_poll(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يستقبل Quiz Poll مُعاد توجيهه من المشرف ويحفظه في قاعدة البيانات"""
    if update.effective_user.id not in ADMIN_IDS:
        return

    message = update.message
    if not message or not message.poll:
        return

    poll = message.poll

    # تحقق من وجود topic نشط
    topic_id = context.bot_data.get("import_topic_id")
    if not topic_id:
        await message.reply_text(
            "⚠️ لم تحدد الاختبار بعد.\n"
            "استخدم /settopic [رقم] أولاً."
        )
        return

    # استخراج بيانات السؤال
    question_text     = poll.question
    options           = [opt.text for opt in poll.options]
    correct_option_id = poll.correct_option_id  # None إذا لم يكن Quiz
    explanation       = poll.explanation or ""

    from database import save_forwarded_question, get_topic_name

    if correct_option_id is None:
        # استطلاع مجهول — نحفظه مؤقتاً ونطلب الإجابة الصحيحة
        context.bot_data["pending_question"] = {
            "topic_id": topic_id,
            "text": question_text,
            "options": options,
            "explanation": explanation
        }
        options_text = "\n".join([f"{i}. {opt}" for i, opt in enumerate(options)])
        await message.reply_text(
            f"⚠️ هذا استطلاع مجهول — لا تظهر الإجابة الصحيحة.\n\n"
            f"❓ <b>السؤال:</b>\n{question_text}\n\n"
            f"<b>الخيارات:</b>\n{options_text}\n\n"
            f"أرسل <b>رقم الإجابة الصحيحة</b> (0، 1، 2...)",
            parse_mode="HTML"
        )
        return

    question_id = save_forwarded_question(
        topic_id=topic_id,
        text=question_text,
        options=options,
        correct_option_id=correct_option_id,
        explanation=explanation
    )

    topic_name = get_topic_name(topic_id)
    await message.reply_text(
        f"✅ <b>تم حفظ السؤال بنجاح!</b>\n\n"
        f"🆔 رقم السؤال: <code>{question_id}</code>\n"
        f"📚 الاختبار: {topic_name}\n"
        f"❓ {question_text[:80]}\n"
        f"✔️ الإجابة الصحيحة: {options[correct_option_id]}",
        parse_mode="HTML"
    )
    logger.info(f"📥 سؤال جديد [{question_id}] أُضيف للاختبار [{topic_id}]")


async def handle_correct_answer_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """يستقبل رقم الإجابة الصحيحة للسؤال المجهول المعلّق"""
    if update.effective_user.id not in ADMIN_IDS:
        return

    pending = context.bot_data.get("pending_question")
    if not pending:
        return

    text = update.message.text.strip()
    if not text.isdigit():
        return

    correct_id = int(text)
    options = pending["options"]

    if correct_id >= len(options):
        await update.message.reply_text(
            f"❌ رقم غير صحيح. الخيارات من 0 إلى {len(options)-1}"
        )
        return

    from database import save_forwarded_question, get_topic_name
    question_id = save_forwarded_question(
        topic_id=pending["topic_id"],
        text=pending["text"],
        options=options,
        correct_option_id=correct_id,
        explanation=pending.get("explanation", "")
    )

    context.bot_data.pop("pending_question", None)
    topic_name = get_topic_name(pending["topic_id"])

    await update.message.reply_text(
        f"✅ <b>تم حفظ السؤال!</b>\n\n"
        f"🆔 رقم السؤال: <code>{question_id}</code>\n"
        f"📚 الاختبار: {topic_name}\n"
        f"✔️ الإجابة الصحيحة: {options[correct_id]}",
        parse_mode="HTML"
    )
    logger.info(f"📥 سؤال مجهول [{question_id}] أُضيف بعد تحديد الإجابة")
