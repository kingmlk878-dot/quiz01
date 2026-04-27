# handlers/callback_handler.py
from telegram import Update
from telegram.ext import ContextTypes
from keyboards import main_menu_keyboard, back_to_main_keyboard
from handlers.exam_handler import show_categories, show_subcategories, show_topics, exam
from handlers.score_handler import my_score_callback
from handlers.start_handler import help_command
from handlers.admin_handler import start_broadcast
from database import clear_broadcast_state
from config import ADMIN_IDS
import logging

logger = logging.getLogger(__name__)


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user = query.from_user

    if data == "exam":
        await show_categories(update, context)

    elif data.startswith("cat_"):
        try:
            category_id = int(data.split("_", 1)[1])
            await show_subcategories(update, context, category_id)
        except Exception as e:
            logger.error(f"خطأ في التصنيف: {e}")
            await query.edit_message_text("❌ حدث خطأ.")

    elif data.startswith("sub_"):
        try:
            subcategory_id = int(data.split("_", 1)[1])
            await show_topics(update, context, subcategory_id)
        except Exception as e:
            logger.error(f"خطأ في الباب: {e}")
            await query.edit_message_text("❌ حدث خطأ.")

    elif data.startswith("topic_"):
        try:
            topic_id = int(data.split("_", 1)[1])
            await query.edit_message_text("⏳ جاري تجهيز الاختبار...")
            await exam(update, context, topic_id=topic_id)
        except Exception as e:
            logger.error(f"خطأ في بدء الاختبار: {e}")
            await query.edit_message_text("❌ حدث خطأ أثناء تشغيل الاختبار.")

    elif data == "my_score":
        await my_score_callback(update, context)

    elif data == "help":
        await help_command(update, context)

    elif data == "create_link":
        link = f"https://t.me/{context.bot.username}?start={user.id}"
        await query.edit_message_text(
            f"🔗 *رابطك الخاص*\n\n`{link}`\n\nشاركه مع أصدقائك",
            parse_mode="Markdown",
            reply_markup=back_to_main_keyboard()
        )

    elif data == "back_to_main":
        await query.edit_message_text(
            f"🌸 مرحباً بك {user.first_name}\n\n"
            "في بوت اختبارات أحكام التلاوة وأصول رواية الإمام قالون\n\n"
            "• اختر أحد الخيارات أدناه:",
            reply_markup=main_menu_keyboard()
        )

    elif data == "resume_broadcast":
        await start_broadcast(update, context, message_text=None)

    elif data == "new_broadcast":
        clear_broadcast_state()
        msg = context.user_data.get("pending_broadcast_msg")
        if msg:
            await start_broadcast(update, context, message_text=msg)
        else:
            await query.edit_message_text("أرسل الأمر /broadcast مع النص من جديد.")

    elif data == "cancel_broadcast":
        clear_broadcast_state()
        await query.edit_message_text("❌ تم إلغاء الإذاعة.")

    else:
        logger.warning(f"callback غير معروف: {data}")
        await query.edit_message_text("خيار غير معروف.")
