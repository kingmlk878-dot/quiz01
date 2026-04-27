# handlers/score_handler.py
import html
import json
from telegram import Update
from telegram.ext import ContextTypes
from database import get_user_results, delete_all_results, get_db_connection
from keyboards import back_to_main_keyboard
from config import ADMIN_IDS


def _build_score_text(user_first_name, results):
    last = results[0]
    total_score     = sum(r["score"] for r in results)
    total_questions = sum(r["total"]  for r in results)
    avg = total_score / len(results)
    return (
        f"📊 **سجل درجات الطالب:** {user_first_name}\n\n"
        f"✅ **آخر نتيجة:** {last['score']} من {last['total']}\n"
        f"📅 **التاريخ:** {last['completed_at'][:16]}\n\n"
        f"📈 **إحصائيات عامة:**\n"
        f"• عدد الاختبارات: {len(results)}\n"
        f"• مجموع الدرجات: {total_score}\n"
        f"• مجموع الأسئلة: {total_questions}\n"
        f"• متوسط الدرجات: {avg:.1f}"
    )


async def my_score_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user    = update.effective_user
    results = get_user_results(user.id)
    if not results:
        await update.message.reply_text("❌ لم تسجل أي نتائج بعد. ابدأ الاختبار بـ /exam")
        return
    await update.message.reply_text(
        _build_score_text(user.first_name, results),
        parse_mode="Markdown"
    )


async def my_score_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user    = update.effective_user
    results = get_user_results(user.id)
    text = (
        _build_score_text(user.first_name, results)
        if results
        else "❌ لم تسجل أي نتائج بعد. ابدأ الاختبار بـ /exam"
    )
    await update.callback_query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=back_to_main_keyboard()
    )


async def all_results_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض جميع النتائج مرتبة حسب الاختبار - للمشرفين فقط"""
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.user_id, r.score, r.total, r.percentage, r.completed_at, r.topic,
               u.first_name, u.last_name, u.username,
               t.name as topic_name
        FROM results r
        LEFT JOIN users u ON r.user_id = u.id
        LEFT JOIN topics t ON r.topic = t.id
        ORDER BY t.name, r.percentage DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text("📭 لا توجد نتائج مسجلة.")
        return

    topics_results = {}
    for row in rows:
        user_id, score, total, percentage, completed_at, topic_id, first_name, last_name, username, topic_name = row
        if topic_name is None:
            topic_name = f"موضوع غير معروف (ID: {topic_id})"
        if topic_name not in topics_results:
            topics_results[topic_name] = []
        if first_name:
            display_name = first_name + (f" {last_name}" if last_name else "")
        elif username:
            display_name = f"@{username}"
        else:
            display_name = f"مستخدم {user_id}"
        user_link = f"<a href='tg://user?id={user_id}'>{html.escape(display_name)}</a>"
        topics_results[topic_name].append({"link": user_link, "score": score, "total": total, "percentage": percentage})

    report_lines = ["📊 <b>نتائج جميع الاختبارات (مرتبة حسب الموضوع)</b>\n"]
    for topic_name, results in topics_results.items():
        report_lines.append(f"\n📚 <b>{html.escape(topic_name)}</b>")
        for i, r in enumerate(results, 1):
            report_lines.append(f"  {i}. {r['link']}: {r['score']}/{r['total']} ({r['percentage']:.1f}%)")

    full_report = "\n".join(report_lines)
    if len(full_report) <= 4096:
        await update.message.reply_text(full_report, parse_mode="HTML")
    else:
        for i in range(0, len(full_report), 4000):
            await update.message.reply_text(full_report[i:i+4000], parse_mode="HTML")


async def reset_all_results(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("⛔ هذا الأمر للمشرفين فقط.")
        return
    delete_all_results()
    await update.message.reply_text("✅ تم تصفير جميع نتائج الطلاب بنجاح.")


async def review_errors_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض الأسئلة التي أخطأ فيها الطالب في آخر اختبار"""
    user = update.effective_user
    results = get_user_results(user.id, limit=1)

    if not results:
        await update.message.reply_text("❌ لم تقم بأي اختبار بعد.")
        return

    last_result = results[0]
    answers = last_result.get("answers", [])

    if not answers:
        await update.message.reply_text(
            "❌ لا توجد بيانات للمراجعة.\n"
            "أعد الاختبار مرة أخرى وستُسجَّل إجاباتك تلقائياً."
        )
        return

    wrong_answers = [a for a in answers if not a.get("is_correct", False)]

    if not wrong_answers:
        await update.message.reply_text(
            "🎉 إجاباتك كلها صحيحة في آخر اختبار!\n"
            "لا توجد أخطاء لمراجعتها."
        )
        return

    status_msg = await update.message.reply_text(
        f"📝 جاري تحضير مراجعة {len(wrong_answers)} سؤال خاطئ..."
    )

    conn = get_db_connection()
    cursor = conn.cursor()
    sent = 0

    for ans in wrong_answers:
        qid = ans.get("question_id")
        if not qid:
            continue

        cursor.execute(
            "SELECT text, options, correct_option_id, explanation FROM questions WHERE id = ?",
            (qid,)
        )
        row = cursor.fetchone()
        if not row:
            continue

        q_text, options_json, correct_id, explanation = row
        options = json.loads(options_json) if options_json else []
        user_selected = ans.get("user_option_ids", [])

        report = f"❓ <b>{q_text}</b>\n\n"
        for i, opt in enumerate(options):
            if i == correct_id:
                report += f"✅ {html.escape(opt)} — الإجابة الصحيحة\n"
            elif i in user_selected:
                report += f"❌ {html.escape(opt)} — اخترتَ هذا\n"
            else:
                report += f"　 {html.escape(opt)}\n"

        if explanation:
            report += f"\n💡 <b>التوضيح:</b>\n{explanation}"

        await update.message.reply_text(report, parse_mode="HTML")
        sent += 1

    conn.close()

    try:
        await status_msg.delete()
    except Exception:
        pass

    await update.message.reply_text(
        f"✅ انتهت المراجعة — {sent} سؤال\n"
        f"أعد الاختبار لتحسين نتيجتك 💪"
    )
