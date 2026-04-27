# handlers/start_handler.py
from telegram import Update
from telegram.ext import ContextTypes
from datetime import datetime
from database import get_user, save_user
from keyboards import main_menu_keyboard
from config import ADMIN_IDS
import logging

logger = logging.getLogger(__name__)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args

    if args:
        try:
            referrer_id = int(args[0])
            if referrer_id != user.id:
                logger.info(f"دخول عبر رابط دعوة من: {referrer_id}")
        except Exception as e:
            logger.error(f"خطأ في رابط الدعوة: {e}")

    if not get_user(user.id):
        user_data = {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "username": user.username,
            "first_seen": datetime.now().isoformat(),
        }
        save_user(user_data)
        logger.info(f"🆕 مستخدم جديد: {user.first_name} (@{user.username})")

    await update.message.reply_text(
        f"🌸 مرحباً بك {user.first_name}\n\n"
        "في بوت اختبارات أحكام التلاوة وأصول رواية الإمام قالون\n\n"
        "• اختر أحد الخيارات أدناه:",
        reply_markup=main_menu_keyboard()
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    is_admin = user.id in ADMIN_IDS

    text = (
        "📖 <b>دليل الأوامر</b>\n\n"
        "👤 <b>لجميع المستخدمين:</b>\n\n"
        "/start – تشغيل البوت\n\n"
        "/exam – بدء اختبار جديد\n\n"
        "/my_score – عرض سجل درجاتك\n\n"
        "/help – عرض هذه الرسالة\n\n"
    )
    if is_admin:
        text += (
            "\n🛠 <b>أوامر المشرفين:</b>\n"
            "/users – عرض المشتركين\n\n"
            "/all_results – أفضل النتائج\n\n"
            "/reset_all – تصفير النتائج\n\n"
            "/sendmsg – إرسال رسالة لمستخدم\n\n"
            "/reply – الرد على مستخدم\n\n"
            "/broadcast – إذاعة نصية للجميع\n\n"
            "/broadcast_failed – عرض فاشلي الإذاعة\n\n"
            "/broadcast_resume – استئناف إذاعة متوقفة\n\n"
            "/fileid – استخراج file_id لصورة\n\n"
            "/broadcast_poll – إذاعة استطلاع رأي\n\n"
            "/broadcast_quiz – إذاعة اختبار مع إجابة صحيحة\n\n"
            "/poll_results – عرض نتائج استطلاع سابق\n\n"
            "/clean_blocked – حذف المستخدمين المحظورين\n\n"
        )

    if update.callback_query:
        await update.callback_query.message.reply_text(text, parse_mode="HTML")
    else:
        await update.message.reply_text(text, parse_mode="HTML")
        
async def back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """العودة إلى القائمة الرئيسية"""
    query = update.callback_query
    await query.answer()
    user = update.effective_user
    await query.edit_message_text(
        f"🌸 مرحباً بك {user.first_name}\n\n"
        "في بوت اختبارات أحكام التلاوة وأصول رواية الإمام قالون\n\n"
        "• اختر أحد الخيارات أدناه:",
        reply_markup=main_menu_keyboard()
    )
