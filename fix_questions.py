# fix_questions.py
# يُصلح الأسئلة المضافة قبل التحديث (correct_option_ids=NULL, allows_multiple_answers=NULL)
# شغّل: python3 fix_questions.py

import sqlite3
import os

DB_PATH = "bot_data.db"

def fix():
    if not os.path.exists(DB_PATH):
        print(f"❌ قاعدة البيانات غير موجودة: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 1. إضافة الأعمدة الناقصة إن لم تكن موجودة
    for col, default in [
        ("correct_option_ids", "NULL"),
        ("allows_multiple_answers", "0"),
        ("expected", "NULL"),
        ("question_photo", "NULL"),
        ("options_photos", "NULL"),
    ]:
        try:
            cur.execute(f"ALTER TABLE questions ADD COLUMN {col} TEXT DEFAULT {default}")
            print(f"✅ تم إضافة عمود: {col}")
        except sqlite3.OperationalError:
            pass  # العمود موجود مسبقاً

    # 2. إصلاح الأسئلة التي allows_multiple_answers = NULL
    cur.execute("""
        UPDATE questions
        SET allows_multiple_answers = 0
        WHERE allows_multiple_answers IS NULL
    """)
    fixed = cur.rowcount
    print(f"✅ تم إصلاح {fixed} سؤال (allows_multiple_answers)")

    # 3. تأكد أن type = 'poll' لكل الأسئلة الناقصة
    cur.execute("""
        UPDATE questions
        SET type = 'poll'
        WHERE type IS NULL OR type = ''
    """)
    fixed2 = cur.rowcount
    if fixed2:
        print(f"✅ تم إصلاح {fixed2} سؤال (type)")

    # 4. عرض ملخص
    cur.execute("SELECT COUNT(*) FROM questions")
    total = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM questions WHERE correct_option_id IS NULL")
    missing_correct = cur.fetchone()[0]

    conn.commit()
    conn.close()

    print(f"\n📊 ملخص:")
    print(f"   إجمالي الأسئلة: {total}")
    if missing_correct:
        print(f"   ⚠️  أسئلة بدون إجابة صحيحة: {missing_correct} — تحتاج مراجعة يدوية")
    else:
        print(f"   ✅ جميع الأسئلة لها إجابة صحيحة")

if __name__ == "__main__":
    fix()
