# add_photos.py
import sqlite3
import json
import os

DB_PATH = "bot_data.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_photo_columns():
    """إضافة أعمدة الصور لجدول questions إن لم تكن موجودة"""
    conn = get_connection()
    cur = conn.cursor()
    for col in ["question_photo", "options_photos"]:
        try:
            cur.execute(f"ALTER TABLE questions ADD COLUMN {col} TEXT")
            print(f"✅ تم إضافة عمود: {col}")
        except sqlite3.OperationalError:
            pass  # العمود موجود مسبقاً
    conn.commit()
    conn.close()

def question_exists(question_id):
    """التحقق من وجود السؤال"""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM questions WHERE id = ?", (question_id,))
    exists = cur.fetchone() is not None
    conn.close()
    return exists

def list_topics():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT t.id, t.name, COUNT(q.id) as q_count
        FROM topics t LEFT JOIN questions q ON q.topic_id = t.id
        WHERE t.is_active = 1 GROUP BY t.id ORDER BY t.id
    """)
    rows = cur.fetchall()
    conn.close()
    print("\n📚 الاختبارات المتاحة:")
    for r in rows:
        print(f"  [{r[0]}] {r[1]} — {r[2]} سؤال")
    return rows

def list_questions(topic_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, question_order, text, options, question_photo, options_photos
        FROM questions WHERE topic_id = ? ORDER BY question_order
    """, (topic_id,))
    rows = cur.fetchall()
    conn.close()
    if not rows:
        print(f"❌ لا توجد أسئلة في هذا الاختبار.")
        return
    print(f"\n📝 أسئلة الاختبار [{topic_id}]:")
    for r in rows:
        options = json.loads(r[3]) if r[3] else []
        has_q_photo = "🖼️" if r[4] else "⬜"
        has_o_photos = "🖼️" if r[5] else "⬜"
        print(f"\n  [ID: {r[0]}] س{r[1]+1}: {r[2][:60]}...")
        print(f"       صورة السؤال: {has_q_photo}  |  صور الخيارات: {has_o_photos}")
        for i, opt in enumerate(options):
            print(f"       [{i}] {opt}")

def set_question_photo(question_id, file_id):
    if not question_exists(question_id):
        print(f"❌ السؤال [{question_id}] غير موجود.")
        return
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE questions SET question_photo = ? WHERE id = ?", (file_id, question_id))
    conn.commit()
    conn.close()
    print(f"✅ تم حفظ صورة السؤال [{question_id}]")

def set_option_photo(question_id, option_index, file_id):
    if not question_exists(question_id):
        print(f"❌ السؤال [{question_id}] غير موجود.")
        return
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT options, options_photos FROM questions WHERE id = ?", (question_id,))
    row = cur.fetchone()
    if not row:
        print(f"❌ السؤال [{question_id}] غير موجود")
        conn.close()
        return

    options = json.loads(row[0]) if row[0] else []
    photos = json.loads(row[1]) if row[1] else [None] * len(options)

    while len(photos) < len(options):
        photos.append(None)

    if option_index < 0 or option_index >= len(options):
        print(f"❌ الخيار [{option_index}] غير موجود. الخيارات المتاحة: 0-{len(options)-1}")
        conn.close()
        return

    photos[option_index] = file_id
    cur.execute("UPDATE questions SET options_photos = ? WHERE id = ?",
                (json.dumps(photos, ensure_ascii=False), question_id))
    conn.commit()
    conn.close()
    print(f"✅ تم حفظ صورة الخيار [{option_index}] للسؤال [{question_id}]")

def clear_photos(question_id, clear_question=True, clear_options=True):
    if not question_exists(question_id):
        print(f"❌ السؤال [{question_id}] غير موجود.")
        return
    conn = get_connection()
    cur = conn.cursor()
    if clear_question:
        cur.execute("UPDATE questions SET question_photo = NULL WHERE id = ?", (question_id,))
    if clear_options:
        cur.execute("UPDATE questions SET options_photos = NULL WHERE id = ?", (question_id,))
    conn.commit()
    conn.close()
    print(f"✅ تم حذف الصور من السؤال [{question_id}]")

def interactive_menu():
    init_photo_columns()
    while True:
        print("\n" + "="*50)
        print("1. عرض الاختبارات")
        print("2. عرض أسئلة اختبار")
        print("3. إضافة صورة لسؤال")
        print("4. إضافة صورة لخيار")
        print("5. حذف صور سؤال")
        print("0. خروج")
        print("="*50)

        choice = input("اختر: ").strip()

        if choice == "0":
            break
        elif choice == "1":
            list_topics()
        elif choice == "2":
            try:
                topic_id = int(input("رقم الاختبار: ").strip())
                list_questions(topic_id)
            except ValueError:
                print("❌ رقم غير صالح")
        elif choice == "3":
            try:
                question_id = int(input("رقم السؤال (id): ").strip())
                if question_id <= 0:
                    print("❌ رقم السؤال يجب أن يكون أكبر من 0")
                    continue
                file_id = input("file_id الصورة: ").strip()
                if file_id:
                    set_question_photo(question_id, file_id)
                else:
                    print("❌ file_id فارغ")
            except ValueError:
                print("❌ رقم غير صالح")
        elif choice == "4":
            try:
                question_id = int(input("رقم السؤال (id): ").strip())
                if question_id <= 0:
                    print("❌ رقم السؤال يجب أن يكون أكبر من 0")
                    continue
                option_index = int(input("رقم الخيار (0, 1, 2...): ").strip())
                file_id = input("file_id الصورة: ").strip()
                if file_id:
                    set_option_photo(question_id, option_index, file_id)
                else:
                    print("❌ file_id فارغ")
            except ValueError:
                print("❌ رقم غير صالح")
        elif choice == "5":
            try:
                question_id = int(input("رقم السؤال (id): ").strip())
                if question_id <= 0:
                    print("❌ رقم السؤال يجب أن يكون أكبر من 0")
                    continue
                print("1. حذف صورة السؤال فقط")
                print("2. حذف صور الخيارات فقط")
                print("3. حذف الكل")
                sub = input("اختر: ").strip()
                clear_photos(question_id,
                            clear_question=sub in ["1", "3"],
                            clear_options=sub in ["2", "3"])
            except ValueError:
                print("❌ رقم غير صالح")

if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        print(f"❌ قاعدة البيانات غير موجودة: {DB_PATH}")
    else:
        interactive_menu()
