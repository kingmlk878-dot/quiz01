# main.py
from telegram import Update
from telegram.ext import ContextTypes
import logging
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    PollAnswerHandler, MessageHandler, filters
)

from telegram.request import HTTPXRequest
from config import TOKEN, ADMIN_IDS
from database import init_db, init_broadcast_state, init_broadcast_polls_tables
from handlers.start_handler import start, help_command
from handlers.callback_handler import button_callback
from handlers.exam_handler import exam, handle_poll_answer
from handlers.poll_handler import unified_poll_answer_handler

from handlers.score_handler import (
    my_score_command, all_results_summary, reset_all_results, review_errors_command
)
from handlers.communication_handler import (
    send_message_to_user, reply_to_user, forward_user_message,
    admin_reply_handler, get_file_id, get_file_id_from_photo,
    set_topic_command, import_forwarded_poll, handle_correct_answer_input
)
from handlers.admin_handler import (
    users_command, broadcast_command, broadcast_failed_command,
    resume_broadcast_command, broadcast_poll_command, broadcast_quiz_command,
    poll_results_command, clean_blocked_users_command,
    send_question_to_channel, send_exam_to_channel
)

# إعداد التسجيل
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)

def main() -> None:
    """تهيئة قاعدة البيانات وتشغيل البوت."""
    # 1. تهيئة قاعدة البيانات
    init_db()
    init_broadcast_state()
    init_broadcast_polls_tables()

    # 2. ضبط مهلة الاتصال
    request = HTTPXRequest(
        connect_timeout=60.0,
        read_timeout=60.0,
        write_timeout=60.0,
        pool_timeout=60.0
    )

    # 3. بناء التطبيق
    app = Application.builder().token(TOKEN).request(request).build()

    # 4. إضافة المعالجات
    # أوامر أساسية
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("exam", exam))
    app.add_handler(CommandHandler("my_score", my_score_command))
    app.add_handler(CommandHandler("review", review_errors_command))
    app.add_handler(CommandHandler("help", help_command))

    # أوامر المشرفين
    app.add_handler(CommandHandler("users", users_command))
    app.add_handler(CommandHandler("all_results", all_results_summary))
    app.add_handler(CommandHandler("reset_all", reset_all_results))
    app.add_handler(CommandHandler("sendmsg", send_message_to_user))
    app.add_handler(CommandHandler("reply", reply_to_user))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("broadcast_failed", broadcast_failed_command))
    app.add_handler(CommandHandler("broadcast_resume", resume_broadcast_command))
    app.add_handler(CommandHandler("fileid", get_file_id))
    app.add_handler(CommandHandler("settopic", set_topic_command))
    app.add_handler(CommandHandler("broadcast_poll", broadcast_poll_command))
    app.add_handler(CommandHandler("broadcast_quiz", broadcast_quiz_command))
    app.add_handler(CommandHandler("poll_results", poll_results_command))
    app.add_handler(CommandHandler("clean_blocked", clean_blocked_users_command))
    app.add_handler(CommandHandler("send_question", send_question_to_channel))
    app.add_handler(CommandHandler("send_exam", send_exam_to_channel))

    

    # معالج أزرار الاستبيان
    app.add_handler(CallbackQueryHandler(
        button_callback,
        pattern=r"^(exam|my_score|help|back_to_main|create_link|cat_\d+|sub_\d+|topic_\d+|resume_broadcast|new_broadcast|cancel_broadcast)$"
    ))

    # معالج صور المشرف لاستخراج file_id
    app.add_handler(MessageHandler(
        filters.PHOTO & filters.User(ADMIN_IDS),
        get_file_id_from_photo
    ))

    # معالج رقم الإجابة الصحيحة للأسئلة المجهولة
    app.add_handler(MessageHandler(
        filters.TEXT & filters.User(ADMIN_IDS) & ~filters.COMMAND,
        handle_correct_answer_input
    ))

    # معالج Quiz Polls المُعاد توجيهها من المشرف
    app.add_handler(MessageHandler(
        filters.FORWARDED & filters.User(ADMIN_IDS),
        import_forwarded_poll
    ))

    # معالج تحويل رسائل المستخدمين العاديين إلى المشرفين
    app.add_handler(MessageHandler(
        filters.ALL & ~filters.COMMAND & ~filters.User(ADMIN_IDS),
        forward_user_message
    ))

    # معالج موحّد لجميع إجابات الاستطلاعات
    app.add_handler(PollAnswerHandler(unified_poll_answer_handler))

    # معالج الرد المباشر من المشرف
    app.add_handler(MessageHandler(
        filters.REPLY & filters.User(ADMIN_IDS),
        admin_reply_handler
    ))

    # 5. بدء التشغيل
    print("RUNNING...🚀")
    app.run_polling()


if __name__ == "__main__":
    main()