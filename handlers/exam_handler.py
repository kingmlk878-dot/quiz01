# handlers/exam_handler.py
# النسخة المحدثة مع دعم صور الأسئلة والخيارات + Mighty Polls
from telegram import Update, Poll
from telegram.ext import ContextTypes
from database import (
    get_all_categories, get_subcategories_by_category,
    get_topics_by_subcategory, get_questions_by_topic,
    get_topic_name, save_exam_result
)
from utils.helpers import is_subscribed
from keyboards import categories_keyboard, subcategories_keyboard, topics_keyboard
from config import ADMIN_IDS, REQUIRED_CHANNEL
import logging
import json

logger = logging.getLogger(__name__)


# ── المستوى الأول: عرض التصنيفات ────────────────────────────────────────────
async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض التصنيفات - تدعم الاستدعاء من الأمر أو من الأزرار"""
    categories = get_all_categories()
    if not categories:
        msg = update.message if update.message else update.callback_query.message
        await msg.reply_text("لا توجد تصنيفات متاحة حالياً.")
        return

    # تحديد الهدف المناسب للرد
    if update.callback_query:
        target = update.callback_query
        await target.answer()
        await target.edit_message_text(
            "📚 اختر التصنيف:",
            reply_markup=categories_keyboard(categories)
        )
    else:
        await update.message.reply_text(
            "📚 اختر التصنيف:",
            reply_markup=categories_keyboard(categories)
        )


# ── المستوى الثاني: عرض الأبواب ─────────────────────────────────────────────
async def show_subcategories(update: Update, context: ContextTypes.DEFAULT_TYPE, category_id: int):
    query = update.callback_query
    subcategories = get_subcategories_by_category(category_id)
    if not subcategories:
        await query.answer("⚠️ لا توجد أبواب في هذا التصنيف حالياً.", show_alert=True)
        return
    await query.edit_message_text(
        "📖 اختر الباب:",
        reply_markup=subcategories_keyboard(subcategories, category_id)
    )


# ── المستوى الثالث: عرض الاختبارات ──────────────────────────────────────────
async def show_topics(update: Update, context: ContextTypes.DEFAULT_TYPE, subcategory_id: int):
    query = update.callback_query
    topics = get_topics_by_subcategory(subcategory_id)
    if not topics:
        await query.edit_message_text("لا توجد اختبارات في هذا الباب.")
        return
    await query.edit_message_text(
        "✅ اختر الاختبار:",
        reply_markup=topics_keyboard(topics, subcategory_id)
    )


# ── تشغيل الاختبار ───────────────────────────────────────────────────────────
async def exam(update: Update, context: ContextTypes.DEFAULT_TYPE, topic_id: int = None):
    """بدء اختبار (مع topic_id) أو عرض التصنيفات (بدون topic_id)"""
    user = update.effective_user
    
    # التحقق من الاشتراك
    if not await is_subscribed(user.id, context):
        sub_msg = f"⚠️ يرجى الانضمام للقناة أولاً: {REQUIRED_CHANNEL}"
        if update.callback_query:
            await update.callback_query.message.reply_text(sub_msg)
        else:
            await update.message.reply_text(sub_msg)
        return

    # إذا لم يتم تحديد topic_id، نعرض التصنيفات
    if topic_id is None:
        await show_categories(update, context)
        return

    # وإلا، نبدأ الاختبار المحدد
    questions_dict = get_questions_by_topic(topic_id)
    if not questions_dict:
        msg = update.callback_query.message if update.callback_query else update.message
        await msg.reply_text("لا توجد أسئلة لهذا الاختبار بعد.")
        return

    questions_list = []
    for key in sorted(questions_dict.keys(), key=int):
        q = questions_dict[key]
        q['q_id'] = key
        questions_list.append(q)

    context.user_data["current_questions"] = questions_list
    context.user_data["topic_id"] = topic_id
    total = len(questions_list)
    topic_name = get_topic_name(topic_id)

    user_display = user.first_name or user.username or str(user.id)
    logger.info(f"📚 {user_display} START '{topic_name}' - {total} Questions")

    start_msg = f"📚 الاختبار يحتوي على {total} سؤالاً\n📖 {topic_name}\n\nابدأ الإجابة..."
    if update.callback_query:
        await update.callback_query.message.reply_text(start_msg)
    else:
        await update.message.reply_text(start_msg)

    context.user_data.update({"in_exam": True, "current_q": 0, "score": 0, "exam_answers": []})
    await send_question(update, context)

async def send_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    idx = context.user_data.get("current_q", 0)
    questions = context.user_data.get("current_questions", [])

    if idx >= len(questions):
        await finish_exam(update, context)
        return

    q_data = questions[idx]
    user_id = update.effective_user.id

    # 📸 إذا كان للسؤال صورة، أرسلها أولاً
    question_photo = q_data.get("question_photo")
    if question_photo:
        try:
            await context.bot.send_photo(
                chat_id=user_id,
                photo=question_photo,
                caption="📌 صورة توضيحية للسؤال"
            )
        except Exception as e:
            logger.warning(f"تعذر إرسال صورة السؤال: {e}")

    if q_data.get("type") == "poll":
        options = q_data["options"]
        
        poll_kwargs = {
            "chat_id": user_id,
            "question": q_data["text"],
            "options": options,
            "type": Poll.QUIZ,
            "is_anonymous": False,
            "open_period": 300,
            "api_kwargs": {
                "shuffle_options": True,
                "allows_revoting": False,
            }
        }

        if q_data.get("allows_multiple_answers") and q_data.get("correct_option_ids"):
            poll_kwargs["allows_multiple_answers"] = True
            poll_kwargs["correct_option_ids"] = q_data["correct_option_ids"]
        else:
            poll_kwargs["correct_option_id"] = q_data.get("correct_option_id", 0)

        msg = await context.bot.send_poll(**poll_kwargs)
        context.user_data["last_poll_id"] = msg.poll.id
    else:
        await context.bot.send_message(chat_id=user_id, text=q_data["text"])


async def handle_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ans = update.poll_answer
    if not context.user_data.get("in_exam") or context.user_data.get("last_poll_id") != ans.poll_id:
        return

    questions    = context.user_data.get("current_questions", [])
    current_idx  = context.user_data.get("current_q", 0)

    if current_idx >= len(questions):
        return

    q_data   = questions[current_idx]
    selected = ans.option_ids
    is_correct = False

    if q_data.get("allows_multiple_answers") and q_data.get("correct_option_ids"):
        is_correct = set(selected) == set(q_data["correct_option_ids"])
    else:
        is_correct = bool(selected and selected[0] == q_data.get("correct_option_id", -1))

    if is_correct:
        context.user_data["score"] = context.user_data.get("score", 0) + 1

    # حفظ تفاصيل الإجابة للمراجعة
    context.user_data.setdefault("exam_answers", []).append({
        "question_id": int(q_data.get("q_id", 0)),
        "is_correct": is_correct,
        "user_option_ids": selected
    })

    if hasattr(ans, 'user') and ans.user:
        user_display = ans.user.first_name or ans.user.username or str(ans.user.id)
        logger.info(f"{user_display} - Q{current_idx+1}: {'✅' if is_correct else '❌'}")

    # إرسال النتيجة والتوضيح والإجابة الصحيحة
    if hasattr(ans, 'user') and ans.user:
        explanation = q_data.get("explanation", "").strip()
        options     = q_data.get("options", [])
        correct_id  = q_data.get("correct_option_id", -1)

        result_line = "✅ إجابة صحيحة" if is_correct else "❌ إجابة خاطئة"

        correct_answer_text = ""
        if not is_correct and 0 <= correct_id < len(options):
            correct_answer_text = f"\n📌 الإجابة الصحيحة: {options[correct_id]}"

        feedback_msg = f"{result_line}{correct_answer_text}"
        if explanation:
            feedback_msg += f"\n\n💡 <b>التوضيح:</b>\n{explanation}"

        try:
            await context.bot.send_message(
                chat_id=ans.user.id,
                text=feedback_msg,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"تعذر إرسال التوضيح: {e}")

    context.user_data["current_q"] = current_idx + 1

    if context.user_data["current_q"] >= len(questions):
        await finish_exam(update, context)
    else:
        await send_question(update, context)


async def finish_exam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user     = update.effective_user
    score    = context.user_data.get("score", 0)
    total    = len(context.user_data.get("current_questions", []))
    topic_id = context.user_data.get("topic_id", 1)

    exam_answers = context.user_data.get("exam_answers", [])
    save_exam_result(
        {"id": user.id, "first_name": user.first_name,
         "last_name": user.last_name, "username": user.username},
        score, total, exam_answers, [], topic_id
    )

    percentage = round((score / total) * 100, 1) if total > 0 else 0
    result_text = (
        f"🎉 <b>انتهى الاختبار بنجاح!</b>\n\n"
        f"✅ نتيجتك: <b>{score}</b> من <b>{total}</b>\n"
        f"📊 النسبة: <b>{percentage}%</b>\n\n"
        f"/review – مراجعة الأسئلة الخاطئة من آخر اختبار (جديد 🔥) \n\n"
        f"/start — العودة للقائمة"
    )

    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_message(
                admin_id,
                f"📝 نتيجة اختبار\n"
                f"👤 <a href='tg://user?id={user.id}'>{user.first_name}</a> "
                f"({'@' + user.username if user.username else 'بدون معرف'})\n"
                f"📊 {score}/{total} ({percentage}%)\n"
                f"📚 {get_topic_name(topic_id)}",
                parse_mode="HTML"
            )
        except Exception:
            pass

    await context.bot.send_message(user.id, result_text, parse_mode="HTML")
    context.user_data.clear()
