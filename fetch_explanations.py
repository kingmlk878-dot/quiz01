# fetch_explanations.py
# سكربت Telethon لاستخراج التوضيحات من قناة وتحديث قاعدة البيانات
#
# التثبيت: pip install telethon
# شغّل:   python3 fetch_explanations.py

import asyncio
import sqlite3
import json
import os
from telethon import TelegramClient
from telethon.tl.types import MessageMediaPoll

# ══════════════════════════════════════════════════════════════════════════════
# ⚙️ الإعدادات — عدّل هذا القسم app_id = 31288348
#app_hash = "e515e1f2c300dbb7115bfde9d2657a71"ADMIN_IDS=6776650316
#REQUIRED_CHANNEL=@qal0n
# ══════════════════════════════════════════════════════════════════════════════

API_ID    = 31288348 # ← ضع رقمك هنا
API_HASH  = "e515e1f2c300dbb7115bfde9d2657a71"    # ← ضع الهاش هنا
PHONE     = "+218922165514"    # ← رقم هاتفك مع رمز الدولة
CHANNEL   = "@tajweed_questions01"           # ← القناة التي فيها الأسئلة
DB_PATH   = "bot_data.db"      # ← مسار قاعدة البيانات

# ══════════════════════════════════════════════════════════════════════════════


def get_db():
    return sqlite3.connect(DB_PATH)


def find_question_id(cur, q_text: str, options: list):
    """البحث عن السؤال في قاعدة البيانات بالنص والخيارات"""
    # بحث بالنص الكامل أولاً
    cur.execute("SELECT id, options FROM questions WHERE text = ?", (q_text,))
    rows = cur.fetchall()
    for row in rows:
        db_options = json.loads(row[1]) if row[1] else []
        if db_options == options:
            return row[0]

    # بحث جزئي بأول 50 حرف
    cur.execute(
        "SELECT id, text, options FROM questions WHERE text LIKE ?",
        (q_text[:50] + "%",)
    )
    rows = cur.fetchall()
    if len(rows) == 1:
        return rows[0][0]

    return None


async def main():
    if not API_ID or not API_HASH or API_HASH == "ضع_الهاش_هنا":
        print("❌ يرجى ملء الإعدادات أولاً (API_ID, API_HASH, PHONE, CHANNEL)")
        return

    if not os.path.exists(DB_PATH):
        print(f"❌ قاعدة البيانات غير موجودة: {DB_PATH}")
        return

    conn = get_db()
    cur  = conn.cursor()

    async with TelegramClient("session_fetch", API_ID, API_HASH) as client:
        await client.start(phone=PHONE)
        print("✅ تم تسجيل الدخول")

        updated   = 0
        skipped   = 0
        no_expl   = 0
        not_found = 0

        print(f"\n📥 جاري قراءة رسائل {CHANNEL}...")

        async for message in client.iter_messages(CHANNEL, limit=None):
            if not message.media or not isinstance(message.media, MessageMediaPoll):
                continue

            poll    = message.media.poll
            results = message.media.results

            # استخراج نص السؤال
            q_text = poll.question.text if hasattr(poll.question, 'text') else str(poll.question)

            # استخراج الخيارات
            options = [
                a.text.text if hasattr(a.text, 'text') else str(a.text)
                for a in poll.answers
            ]

            # استخراج التوضيح
            explanation = ""
            if results and results.solution:
                explanation = results.solution

            if not explanation:
                no_expl += 1
                continue

            # البحث في قاعدة البيانات
            q_id = find_question_id(cur, q_text, options)
            if not q_id:
                not_found += 1
                print(f"  ⚠️ لم يُعثر: {q_text[:60]}...")
                continue

            # تحديث فقط إذا كان التوضيح فارغاً
            cur.execute(
                "UPDATE questions SET explanation = ? WHERE id = ? AND (explanation IS NULL OR explanation = '')",
                (explanation, q_id)
            )
            if cur.rowcount > 0:
                updated += 1
                print(f"  ✅ [{q_id}] {q_text[:60]}")
            else:
                skipped += 1

        conn.commit()
        conn.close()

        print(f"\n{'='*50}")
        print(f"📊 النتائج النهائية:")
        print(f"  ✅ تم تحديث التوضيح: {updated} سؤال")
        print(f"  ⏭️  تجاهل (توضيح موجود مسبقاً): {skipped}")
        print(f"  🔇 بدون توضيح في القناة: {no_expl}")
        print(f"  ❓ لم يُعثر في القاعدة: {not_found}")
        print(f"{'='*50}")


if __name__ == "__main__":
    asyncio.run(main())
