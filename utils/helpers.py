# utils/helpers.py
from telegram.ext import ContextTypes
# utils/helpers.py
from config import REQUIRED_CHANNEL

async def is_subscribed(user_id: int, context) -> bool:
    try:
        member = await context.bot.get_chat_member(REQUIRED_CHANNEL, user_id)
        return member.status in ["member", "administrator", "creator"]
    except Exception:
        return False