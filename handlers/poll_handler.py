# handlers/poll_handler.py
# معالج موحّد لجميع إجابات الاستطلاعات والاختبارات
import logging
from telegram import Update
from telegram.ext import ContextTypes
from database import get_db_connection, save_poll_vote
from handlers.exam_handler import handle_poll_answer as exam_poll_handler

logger = logging.getLogger(__name__)


async def unified_poll_answer_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    يستقبل كل PollAnswer updates ويوزّعها:
    - إذا كان الاستطلاع من اختبار البوت → exam_poll_handler
    - إذا كان من إذاعة → broadcast_poll_answer_handler
    - غير معروف → يُتجاهل
    """
    ans = update.poll_answer
    if not ans or not ans.user:
        return

    poll_id = ans.poll_id
    logger.info(f"📨 PollAnswer: poll_id={poll_id}, user={ans.user.id}, opts={ans.option_ids}")

    # تحقق هل هو من اختبار البوت
    if context.user_data.get("in_exam") and context.user_data.get("last_poll_id") == poll_id:
        await exam_poll_handler(update, context)
        return

    # تحقق هل هو من إذاعة
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM broadcast_polls WHERE poll_id = ?", (poll_id,))
    is_broadcast_poll = cursor.fetchone() is not None
    conn.close()

    if is_broadcast_poll:
        option_ids = ans.option_ids
        if option_ids:
            save_poll_vote(poll_id, ans.user.id, option_ids[0])
            logger.info(f"✅ تسجيل تصويت إذاعة: المستخدم {ans.user.id} اختار {option_ids[0]}")
