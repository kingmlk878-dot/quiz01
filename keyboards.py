# keyboards.py
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from config import REQUIRED_CHANNEL


def main_menu_keyboard():
    keyboard = [
        [InlineKeyboardButton("📚 بدء اختبار", callback_data="exam")],
        [InlineKeyboardButton("📊 درجاتي", callback_data="my_score")],
        [InlineKeyboardButton("ℹ️ أوامر البوت", callback_data="help")],
        [InlineKeyboardButton("🔗 رابط خاص", callback_data="create_link")],
        [InlineKeyboardButton("✨ قناة البوت", url=f"https://t.me/{REQUIRED_CHANNEL.lstrip('@')}")],
    ]
    return InlineKeyboardMarkup(keyboard)


def categories_keyboard(categories):
    """قائمة التصنيفات الرئيسية"""
    keyboard = []
    for cat in categories:
        emoji = cat.get("emoji", "")
        label = f"{emoji} {cat['name']}".strip()
        keyboard.append([InlineKeyboardButton(label, callback_data=f"cat_{cat['id']}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back_to_main")])
    return InlineKeyboardMarkup(keyboard)


def subcategories_keyboard(subcategories, category_id):
    """قائمة الأبواب داخل تصنيف"""
    keyboard = []
    for sub in subcategories:
        emoji = sub.get("emoji", "")
        label = f"{emoji} {sub['name']}".strip()
        keyboard.append([InlineKeyboardButton(label, callback_data=f"sub_{sub['id']}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="exam")])
    return InlineKeyboardMarkup(keyboard)


def topics_keyboard(topics, subcategory_id):
    """قائمة الاختبارات داخل باب"""
    keyboard = []
    for topic in topics:
        keyboard.append([InlineKeyboardButton(topic["name"], callback_data=f"topic_{topic['id']}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"sub_{subcategory_id}")])
    return InlineKeyboardMarkup(keyboard)


def back_to_main_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back_to_main")]])
