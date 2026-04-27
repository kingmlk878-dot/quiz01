# add_questions.py
# سكربت لإضافة أسئلة من ملف JSON إلى قاعدة البيانات الجديدة
# الهيكل: category → subcategory → topic
#
# طريقة الاستخدام:
#   1. عدّل القسم "الإعدادات" أدناه
#   2. شغّل: python3 add_questions.py

import sqlite3
import json
import os

# ══════════════════════════════════════════════════════════════════════════════
# ⚙️  الإعدادات — عدّل هذا القسم فقط
# ══════════════════════════════════════════════════════════════════════════════

DB_PATH       = "bot_data.db"        # مسار قاعدة البيانات
JSON_FILE     = "questions9.json"    # ملف الأسئلة

# التصنيف الرئيسي (سيُنشأ إذا لم يكن موجوداً)
CATEGORY_NAME  = "جديد 🔥: المتشابهات"
CATEGORY_EMOJI = "🔍"

# الباب (سيُنشأ إذا لم يكن موجوداً)
SUBCATEGORY_NAME  = "جديد 🔥: متشابهات الربع الأخير"
SUBCATEGORY_EMOJI = "🔍"

# الاختبار (سيُنشأ إذا لم يكن موجوداً)
TOPIC_NAME        = "متشابهات جزء قد سمع "
TOPIC_DESCRIPTION = " "

# ══════════════════════════════════════════════════════════════════════════════

def get_or_create(cur, table, match_col, match_val, insert_data: dict):
    """جلب سجل أو إنشاؤه إذا لم يكن موجوداً، يُرجع الـ id"""
    cur.execute(f"SELECT id FROM {table} WHERE {match_col} = ?", (match_val,))
    row = cur.fetchone()
    if row:
        print(f"  ✓ موجود مسبقاً [{table}]: {match_val}")
        return row[0]
    cols = ", ".join(insert_data.keys())
    vals = ", ".join(["?"] * len(insert_data))
    cur.execute(f"INSERT INTO {table} ({cols}) VALUES ({vals})", list(insert_data.values()))
    print(f"  ➕ تم إنشاء [{table}]: {match_val}")
    return cur.lastrowid


def main():
    # تحقق من الملفات
    if not os.path.exists(DB_PATH):
        print(f"❌ قاعدة البيانات غير موجودة: {DB_PATH}")
        return
    if not os.path.exists(JSON_FILE):
        print(f"❌ ملف الأسئلة غير موجود: {JSON_FILE}")
        return

    # تحميل الأسئلة
    with open(JSON_FILE, 'r', encoding='utf-8') as f:
        questions = json.load(f)
    print(f"📂 تم تحميل {len(questions)} سؤال من {JSON_FILE}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    print("\n📁 التصنيف الرئيسي:")
    category_id = get_or_create(cur, "categories", "name", CATEGORY_NAME, {
        "name": CATEGORY_NAME, "emoji": CATEGORY_EMOJI, "sort_order": 99, "is_active": 1
    })

    print("\n📂 الباب:")
    subcategory_id = get_or_create(cur, "subcategories", "name", SUBCATEGORY_NAME, {
        "category_id": category_id, "name": SUBCATEGORY_NAME,
        "emoji": SUBCATEGORY_EMOJI, "sort_order": 99, "is_active": 1
    })

    print("\n📝 الاختبار:")
    topic_id = get_or_create(cur, "topics", "name", TOPIC_NAME, {
        "subcategory_id": subcategory_id, "name": TOPIC_NAME,
        "description": TOPIC_DESCRIPTION, "is_active": 1
    })

    # حذف الأسئلة القديمة لنفس الاختبار (لتجنب التكرار)
    cur.execute("SELECT COUNT(*) FROM questions WHERE topic_id = ?", (topic_id,))
    existing = cur.fetchone()[0]
    if existing > 0:
        print(f"\n⚠️  يوجد {existing} سؤال موجود مسبقاً لهذا الاختبار.")
        ans = input("هل تريد حذفها واستبدالها؟ (y/n): ").strip().lower()
        if ans == 'y':
            cur.execute("DELETE FROM questions WHERE topic_id = ?", (topic_id,))
            print(f"  🗑️  تم حذف {existing} سؤال قديم")
        else:
            print("  ↩️  تم الإلغاء. لم يتغير شيء.")
            conn.close()
            return

    # إدخال الأسئلة
    print(f"\n📥 إضافة الأسئلة إلى الاختبار (ID: {topic_id})...")
    count = 0
    for order, (q_id, q) in enumerate(sorted(questions.items(), key=lambda x: int(x[0]))):
        cur.execute('''
            INSERT INTO questions
                (topic_id, question_order, text, type, options,
                 correct_option_id, correct_option_ids, allows_multiple_answers, explanation, expected)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            topic_id, order,
            q["text"],
            q.get("type", "poll"),
            json.dumps(q.get("options", []), ensure_ascii=False),
            q.get("correct_option_id"),
            json.dumps(q["correct_option_ids"], ensure_ascii=False) if q.get("correct_option_ids") else None,
            1 if q.get("allows_multiple_answers") else 0,
            q.get("explanation", ""),
            json.dumps(q["expected"], ensure_ascii=False) if q.get("expected") else None,
        ))
        count += 1

    conn.commit()
    conn.close()

    print(f"\n🎉 اكتملت العملية بنجاح!")
    print(f"   ✅ أُضيف {count} سؤال")
    print(f"   📚 الاختبار: {TOPIC_NAME}")
    print(f"   📂 الباب: {SUBCATEGORY_NAME}")
    print(f"   📁 التصنيف: {CATEGORY_NAME}")


if __name__ == "__main__":
    main()
