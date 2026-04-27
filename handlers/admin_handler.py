# handlers/admin_handler.py
import logging
import uuid
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Poll
from telegram.ext import ContextTypes
from database import (
    get_all_users, get_broadcast_state, save_broadcast_state, clear_broadcast_state,
    save_broadcast_poll_instance, get_broadcast_results, save_poll_vote
)
from config import ADMIN_IDS
import html

logger = logging.getLogger(__name__)


async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    users = get_all_users()
    total = len(users)
    if total == 0:
        await update.message.reply_text("📭 لا يوجد مشتركون مسجلون.")
        return

    # نجهز قائمة بآخر 200 مستخدم كحد أقصى للعرض
    sorted_users = sorted(users.items(), key=lambda x: x[1].get('first_seen', ''), reverse=True)
    recent_users = sorted_users[:200]

    lines = [f"👥 <b>إجمالي المشتركين:</b> {total}\n"]

    for uid_str, data in recent_users:
        uid = int(uid_str)
        first_name = data.get("first_name")
        last_name = data.get("last_name")
        username = data.get("username")

        # بناء الاسم للعرض
        if first_name:
            display_name = first_name
            if last_name:
                display_name += f" {last_name}"
        elif username:
            display_name = f"@{username}"
        else:
            display_name = "بدون اسم"

        # رابط المستخدم
        user_link = f"<a href='tg://user?id={uid}'>{html.escape(display_name)}</a>"

        # اسم المستخدم للتليجرام (إن وجد)
        username_str = f"@{html.escape(username)}" if username else "لا يوجد"

        lines.append(f"• {user_link} ({username_str}) - <code>{uid}</code>")

    # تقسيم الرسالة إذا تجاوزت الحد
    full_text = "\n".join(lines)
    if len(full_text) <= 4096:
        await update.message.reply_text(full_text, parse_mode="HTML")
    else:
        for i in range(0, len(full_text), 4000):
            await update.message.reply_text(full_text[i:i+4000], parse_mode="HTML")


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بدء إذاعة جديدة أو استئناف إذاعة سابقة"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    old_state = get_broadcast_state()
    if old_state:
        keyboard = [
            [InlineKeyboardButton("✅ استئناف الإذاعة السابقة", callback_data="resume_broadcast")],
            [InlineKeyboardButton("🗑️ إلغاء وبدء جديدة", callback_data="new_broadcast")],
            [InlineKeyboardButton("❌ إلغاء", callback_data="cancel_broadcast")],
        ]
        await update.message.reply_text(
            f"⚠️ توجد إذاعة غير مكتملة:\n"
            f"تم إرسال {old_state['sent_count']} من {old_state['total_users']} رسالة.\n"
            f"هل تريد استئنافها؟",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        context.user_data["pending_broadcast_msg"] = " ".join(context.args) if context.args else None
        return

    await start_broadcast(update, context, " ".join(context.args) if context.args else None)


async def start_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE, message_text: str = None):
    """تنفيذ الإذاعة (قابلة للاستئناف)"""
    if not message_text:
        state = get_broadcast_state()
        if state:
            message_text = state.get("message_text")
        if not message_text:
            msg = update.message if update.message else update.callback_query.message
            await msg.reply_text("📢 استخدام: /broadcast نص الرسالة")
            return

    state = get_broadcast_state()
    start_index  = state["sent_count"]   if state else 0
    failed_users = state["failed_users"] if state else []

    users      = get_all_users()
    users_list = list(users.items())
    total_users = len(users_list)

    if not total_users:
        msg = update.message if update.message else update.callback_query.message
        await msg.reply_text("📭 لا يوجد مشتركون مسجلون.")
        return

    reply_target = update.message if update.message else update.callback_query.message
    status_msg = await reply_target.reply_text(
        f"🚀 بدء الإذاعة...\n"
        f"👥 الإجمالي: {total_users}\n"
        f"📌 الاستئناف من المستخدم رقم {start_index + 1}"
    )

    import asyncio

    success_count = start_index
    fail_count    = len(failed_users)
    BATCH_SIZE    = 25    # رسائل متوازية في كل دفعة
    BATCH_DELAY   = 1.0   # ثانية بين الدفعات

    async def send_one(uid_str, udata):
        try:
            await context.bot.send_message(chat_id=int(uid_str), text=message_text)
            return True, None
        except Exception as e:
            return False, {
                "id": uid_str,
                "name": udata.get("first_name", "غير معروف"),
                "error": str(e)
            }

    remaining = users_list[start_index:]
    processed = start_index

    for batch_start in range(0, len(remaining), BATCH_SIZE):
        batch = remaining[batch_start:batch_start + BATCH_SIZE]

        # إرسال الدفعة بشكل متوازٍ
        results = await asyncio.gather(*[send_one(uid, udata) for uid, udata in batch])

        for ok, err in results:
            if ok:
                success_count += 1
            else:
                fail_count += 1
                if err:
                    failed_users.append(err)
            processed += 1

        # حفظ الحالة وتحديث رسالة التقدم
        try:
            save_broadcast_state(message_text, total_users, success_count, failed_users)
        except Exception as e:
            logger.error(f"خطأ في حفظ حالة الإذاعة: {e}")
        try:
            await status_msg.edit_text(
                f"🚀 جاري الإرسال...\n"
                f"📊 تم: {processed}/{total_users}\n"
                f"✅ نجاح: {success_count}  ❌ فشل: {fail_count}\n"
                f"📈 نسبة الإنجاز: {round(processed/total_users*100, 1)}%"
            )
        except Exception:
            pass

        # تأخير بسيط بين الدفعات لتجنب حظر تيليجرام
        if batch_start + BATCH_SIZE < len(remaining):
            await asyncio.sleep(BATCH_DELAY)

    clear_broadcast_state()
    report = (
        f"✅ <b>اكتملت الإذاعة!</b>\n\n"
        f"📊 <b>الإحصائيات النهائية:</b>\n"
        f"• 👥 إجمالي المستخدمين: {total_users}\n"
        f"• ✅ نجاح الإرسال: {success_count}\n"
        f"• ❌ فشل الإرسال: {fail_count}\n"
        f"• 📈 نسبة النجاح: {round(success_count/total_users*100, 1)}%\n"
        f"• ⏱️ وقت الانتهاء: {datetime.now().strftime('%H:%M:%S')}"
    )
    await status_msg.edit_text(report, parse_mode="HTML")


async def broadcast_failed_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض المستخدمين الذين فشل الإرسال لهم من آخر إذاعة"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    state = get_broadcast_state()
    failed_users = state.get("failed_users", []) if state else []

    if not failed_users:
        await update.message.reply_text("📭 لا توجد بيانات عن مستخدمين فشل الإرسال لهم.")
        return

    report = f"❌ <b>المستخدمون الذين فشل الإرسال لهم:</b>\n\n"
    for i, user in enumerate(failed_users[:50], 1):
        report += f"{i}. {html.escape(user['name'])} (<code>{user['id']}</code>)\n"
        report += f"   ↳ {html.escape(user['error'][:60])}\n\n"

    if len(failed_users) > 50:
        report += f"... و {len(failed_users) - 50} مستخدم آخر."

    await update.message.reply_text(report, parse_mode="HTML")


async def resume_broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """استئناف آخر إذاعة غير مكتملة عبر أمر"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ غير مصرح.")
        return
    state = get_broadcast_state()
    if not state:
        await update.message.reply_text("لا توجد إذاعة غير مكتملة.")
        return
    await start_broadcast(update, context, message_text=state.get("message_text"))


# ══════════════════════════════════════════════════════════════════════════════
# إذاعة استطلاع رأي أو اختبار
# ══════════════════════════════════════════════════════════════════════════════

async def broadcast_poll_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إذاعة استطلاع رأي لجميع المشتركين"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    if not context.args:
        await update.message.reply_text(
            "📊 <b>صيغة الأمر:</b>\n"
            "<code>/broadcast_poll السؤال | خيار1 | خيار2 | خيار3</code>\n\n"
            "مثال:\n"
            "<code>/broadcast_poll ما رأيك في مستوى الاختبارات؟ | ممتاز | جيد | يحتاج تحسين</code>",
            parse_mode="HTML"
        )
        return

    full_text = " ".join(context.args)
    parts = [p.strip() for p in full_text.split("|")]

    if len(parts) < 3:
        await update.message.reply_text(
            "❌ يجب أن يحتوي الاستطلاع على سؤال وخيارين على الأقل.\n"
            "الصيغة: <code>/broadcast_poll السؤال | خيار1 | خيار2</code>",
            parse_mode="HTML"
        )
        return

    question = parts[0]
    options  = parts[1:]

    if len(question) > 300:
        await update.message.reply_text("❌ السؤال طويل جداً (الحد الأقصى 300 حرف).")
        return
    if len(options) > 10:
        await update.message.reply_text("❌ الحد الأقصى للخيارات هو 10.")
        return

    await _broadcast_poll(update, context, question=question, options=options, is_quiz=False, correct_option_id=None)


async def broadcast_quiz_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إذاعة اختبار لجميع المشتركين"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    if not context.args:
        await update.message.reply_text(
            "📝 <b>صيغة الأمر:</b>\n"
            "<code>/broadcast_quiz السؤال | خيار1 | الإجابة الصحيحة* | خيار3</code>\n\n"
            "• ضع <b>*</b> بعد الإجابة الصحيحة\n\n"
            "مثال:\n"
            "<code>/broadcast_quiz معنى كلمة قالون؟ | القارئ المتقن | جيد* | الصادق</code>",
            parse_mode="HTML"
        )
        return

    full_text = " ".join(context.args)
    parts = [p.strip() for p in full_text.split("|")]

    if len(parts) < 3:
        await update.message.reply_text(
            "❌ يجب أن يحتوي الاختبار على سؤال وخيارين على الأقل.\n"
            "الصيغة: <code>/broadcast_quiz السؤال | خيار1 | خيار2* | خيار3</code>",
            parse_mode="HTML"
        )
        return

    question = parts[0]
    raw_options = parts[1:]

    options = []
    correct_option_id = None
    for i, opt in enumerate(raw_options):
        if opt.endswith("*"):
            correct_option_id = i
            options.append(opt[:-1].strip())
        else:
            options.append(opt)

    if correct_option_id is None:
        await update.message.reply_text(
            "❌ لم تحدد الإجابة الصحيحة.\n"
            "ضع <b>*</b> بعد الإجابة الصحيحة. مثال: <code>جيد*</code>",
            parse_mode="HTML"
        )
        return

    await _broadcast_poll(update, context, question=question, options=options, is_quiz=True, correct_option_id=correct_option_id)


async def _broadcast_poll(update: Update, context: ContextTypes.DEFAULT_TYPE, question: str, options: list, is_quiz: bool, correct_option_id: int = None):
    """تنفيذ إذاعة الاستطلاع أو الاختبار لجميع المشتركين مع تسجيل النتائج"""
    users = get_all_users()
    users_list = list(users.items())
    total_users = len(users_list)

    if not total_users:
        await update.message.reply_text("📭 لا يوجد مشتركون مسجلون.")
        return

    broadcast_id = str(uuid.uuid4())[:8]
    poll_type = "اختبار 📝" if is_quiz else "استطلاع رأي 📊"

    status_msg = await update.message.reply_text(
        f"🚀 بدء إذاعة {poll_type}...\n"
        f"🆔 معرف الإذاعة: <code>{broadcast_id}</code>\n"
        f"👥 الإجمالي: {total_users}"
    )

    success_count = 0
    fail_count = 0

    for i, (user_id_str, _) in enumerate(users_list):
        try:
            poll_kwargs = {
                "chat_id": int(user_id_str),
                "question": question,
                "options": options,
                "is_anonymous": False,
            }
            
            if is_quiz:
                poll_kwargs["type"] = Poll.QUIZ
                poll_kwargs["correct_option_id"] = correct_option_id
            else:
                poll_kwargs["type"] = Poll.REGULAR
                poll_kwargs["allows_multiple_answers"] = False

            msg = await context.bot.send_poll(**poll_kwargs)
            poll_id = msg.poll.id
            save_broadcast_poll_instance(poll_id, broadcast_id, question, options, is_quiz, correct_option_id)
            success_count += 1

        except Exception as e:
            logger.warning(f"فشل الإرسال للمستخدم {user_id_str}: {e}")
            fail_count += 1

        if (i + 1) % 10 == 0 or (i + 1) == total_users:
            try:
                await status_msg.edit_text(
                    f"🚀 جاري الإرسال...\n"
                    f"🆔 <code>{broadcast_id}</code>\n"
                    f"📊 تم: {i+1}/{total_users}\n"
                    f"✅ نجاح: {success_count}  ❌ فشل: {fail_count}\n"
                    f"📈 نسبة الإنجاز: {round((i+1)/total_users*100, 1)}%"
                )
            except Exception:
                pass

    poll_type_ar = "الاختبار" if is_quiz else "الاستطلاع"
    report = (
        f"✅ <b>اكتملت إذاعة {poll_type_ar}!</b>\n\n"
        f"🆔 معرف الإذاعة: <code>{broadcast_id}</code>\n"
        f"❓ السؤال: {question}\n\n"
        f"📊 <b>الإحصائيات:</b>\n"
        f"• 👥 الإجمالي: {total_users}\n"
        f"• ✅ نجاح: {success_count}\n"
        f"• ❌ فشل: {fail_count}\n"
        f"• ⏱️ {datetime.now().strftime('%H:%M:%S')}\n\n"
        f"📈 لعرض النتائج لاحقاً استخدم:\n"
        f"<code>/poll_results {broadcast_id}</code>"
    )
    await status_msg.edit_text(report, parse_mode="HTML")


async def poll_results_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض نتائج استطلاع مُذاع سابقاً"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    if not context.args:
        await update.message.reply_text("📝 الاستخدام: /poll_results <معرف_الإذاعة>")
        return

    broadcast_id = context.args[0].strip()
    results = get_broadcast_results(broadcast_id)
    if not results:
        await update.message.reply_text("❌ لا توجد نتائج لهذا المعرف.")
        return

    question = results["question"]
    options = results["options"]
    votes = results["votes"]
    total_votes = sum(votes.values())
    is_quiz = results["is_quiz"]
    correct = results.get("correct")

    report = f"📊 <b>نتائج الاستطلاع</b>\n"
    report += f"🆔 <code>{broadcast_id}</code>\n\n"
    report += f"❓ <b>{question}</b>\n\n"

    for i, opt in enumerate(options):
        count = votes.get(i, 0)
        percent = (count / total_votes * 100) if total_votes > 0 else 0
        report += f"{i+1}. {opt}: <b>{count}</b> صوت ({percent:.1f}%)\n"

    report += f"\n👥 إجمالي المصوتين: {total_votes}"
    if is_quiz and correct is not None:
        report += f"\n✅ الإجابة الصحيحة: {options[correct]}"

    await update.message.reply_text(report, parse_mode="HTML")



async def clean_blocked_users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """فحص جميع المستخدمين المسجلين وحذف من حظر البوت أو حذف حسابه، مع حفظ القائمة الكاملة"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    users = get_all_users()
    if not users:
        await update.message.reply_text("📭 لا يوجد مستخدمون مسجلون.")
        return

    total = len(users)
    blocked_list = []
    deleted_list = []
    success_count = 0

    status_msg = await update.message.reply_text(f"🔍 جاري فحص {total} مستخدم...")

    from database import get_db_connection
    for i, (uid_str, data) in enumerate(users.items()):
        uid = int(uid_str)
        name = data.get('first_name', '') or ''
        if data.get('last_name'):
            name += f" {data.get('last_name')}"
        username = data.get('username')
        if not name and username:
            name = f"@{username}"
        if not name:
            name = f"مستخدم {uid}"

        try:
            await context.bot.send_chat_action(chat_id=uid, action="typing")
            success_count += 1
        except Exception as e:
            error_msg = str(e).lower()
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM users WHERE id = ?", (uid,))
            conn.commit()
            conn.close()

            entry = f"{name} (ID: {uid})"
            if username:
                entry += f" @{username}"
            if "bot was blocked" in error_msg:
                blocked_list.append(entry)
            elif "user is deactivated" in error_msg or "chat not found" in error_msg:
                deleted_list.append(entry)

        if (i + 1) % 20 == 0 or (i + 1) == total:
            try:
                await status_msg.edit_text(
                    f"🔍 تقدم الفحص: {i+1}/{total}\n"
                    f"✅ نشط: {success_count}\n"
                    f"🚫 محظور/محذوف: {len(blocked_list) + len(deleted_list)}"
                )
            except:
                pass

    # حفظ القوائم في ملف
    output_path = "/storage/emulated/0/Download/blocked_users.txt"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("🚫 المستخدمون المحظورون:\n")
        f.write("=" * 50 + "\n")
        for item in blocked_list:
            f.write(item + "\n")
        f.write("\n⚠️ المستخدمون المحذوفة حساباتهم:\n")
        f.write("=" * 50 + "\n")
        for item in deleted_list:
            f.write(item + "\n")

    # إرسال الملف للمشرف
    await update.message.reply_document(document=open(output_path, "rb"))

    # التقرير النصي المختصر
    report = (
        f"✅ اكتمل تنظيف المستخدمين!\n\n"
        f"📊 إجمالي المسجلين: {total}\n"
        f"✅ مستخدمون نشطون: {success_count}\n"
        f"🚫 تم حذف: {len(blocked_list) + len(deleted_list)}\n"
        f"   - محظور: {len(blocked_list)}\n"
        f"   - محذوف الحساب: {len(deleted_list)}\n\n"
        f"📁 القائمة الكاملة مرفقة في الملف."
    )
    await status_msg.edit_text(report)

# ══════════════════════════════════════════════════════════════════════════════
# إرسال سؤال أو اختبار كامل لقناة محددة
# ══════════════════════════════════════════════════════════════════════════════

async def send_question_to_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /send_question [question_id] [channel]
    مثال: /send_question 45 @mychannel
    """
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    if len(context.args) < 2:
        await update.message.reply_text(
            "📌 <b>الاستخدام:</b>\n"
            "<code>/send_question [رقم السؤال] [القناة]</code>\n\n"
            "مثال:\n"
            "<code>/send_question 45 @mychannel</code>",
            parse_mode="HTML"
        )
        return

    try:
        question_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ رقم السؤال يجب أن يكون رقماً.")
        return

    channel = context.args[1]
    # إصلاح chat_id للقنوات الخاصة
    if channel.lstrip('-').isdigit():
        channel = int(channel)
        if channel > 0:
            channel = int(f"-100{channel}")

    from database import get_db_connection
    import json as _json
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT text, options, correct_option_id, explanation FROM questions WHERE id = ?",
        (question_id,)
    )
    row = cur.fetchone()
    conn.close()

    if not row:
        await update.message.reply_text(f"❌ السؤال رقم {question_id} غير موجود.")
        return

    q_text, options_json, correct_id, explanation = row
    options = _json.loads(options_json) if options_json else []

    try:
        from telegram import Poll
        await context.bot.send_poll(
            chat_id=channel,
            question=f"❓ {q_text}",
            options=options,
            type=Poll.QUIZ,
            correct_option_id=correct_id,
            explanation=explanation or None,
            is_anonymous=True,
        )
        await update.message.reply_text(
            f"✅ تم إرسال السؤال [{question_id}] إلى {channel}"
        )
        logger.info(f"📤 سؤال [{question_id}] أُرسل إلى {channel}")
    except Exception as e:
        await update.message.reply_text(f"❌ فشل الإرسال: {e}")


async def send_exam_to_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /send_exam [topic_id] [channel]
    مثال: /send_exam 3 @mychannel
    """
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ ليس لديك صلاحية.")
        return

    if len(context.args) < 2:
        # عرض قائمة الاختبارات
        from database import get_all_topics
        topics = get_all_topics()
        lines = ["📌 <b>الاستخدام:</b>\n<code>/send_exam [رقم الاختبار] [القناة]</code>\n\n📚 <b>الاختبارات المتاحة:</b>\n"]
        for t in topics:
            lines.append(f"• <code>/send_exam {t['id']} @channel</code> — {t['name']}")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")
        return

    try:
        topic_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ رقم الاختبار يجب أن يكون رقماً.")
        return

    channel = context.args[1]
    # إصلاح chat_id للقنوات الخاصة
    if channel.lstrip('-').isdigit():
        channel = int(channel)
        if channel > 0:
            channel = int(f"-100{channel}")

    from database import get_questions_by_topic, get_topic_name
    import json as _json
    import asyncio as _asyncio

    questions_dict = get_questions_by_topic(topic_id)
    if not questions_dict:
        await update.message.reply_text(f"❌ الاختبار رقم {topic_id} لا يحتوي أسئلة.")
        return

    questions = []
    for key in sorted(questions_dict.keys(), key=int):
        questions.append(questions_dict[key])

    topic_name = get_topic_name(topic_id)
    total = len(questions)

    status_msg = await update.message.reply_text(
        f"📤 جاري إرسال اختبار <b>{topic_name}</b> إلى {channel}\n"
        f"📊 العدد: {total} سؤال",
        parse_mode="HTML"
    )

    success = 0
    fail    = 0

    from telegram import Poll
    for i, q in enumerate(questions):
        options = q.get("options", [])
        correct_id = q.get("correct_option_id", 0)
        explanation = q.get("explanation", "") or None

        try:
            await context.bot.send_poll(
                chat_id=channel,
                question=f"❓ {q['text']}",
                options=options,
                type=Poll.QUIZ,
                correct_option_id=correct_id,
                explanation=explanation,
                is_anonymous=True,
            )
            success += 1
        except Exception as e:
            logger.warning(f"فشل إرسال سؤال {i+1}: {e}")
            fail += 1

        # تأخير بين الأسئلة لتجنب الحظر
        await _asyncio.sleep(0.5)

        # تحديث رسالة التقدم كل 5 أسئلة
        if (i + 1) % 5 == 0 or (i + 1) == total:
            try:
                await status_msg.edit_text(
                    f"📤 جاري الإرسال...\n"
                    f"📊 {i+1}/{total} — ✅ {success} ❌ {fail}"
                )
            except Exception:
                pass

    await status_msg.edit_text(
        f"✅ <b>اكتمل الإرسال!</b>\n\n"
        f"📚 الاختبار: {topic_name}\n"
        f"📤 القناة: {channel}\n"
        f"✅ نجح: {success} | ❌ فشل: {fail}",
        parse_mode="HTML"
    )
