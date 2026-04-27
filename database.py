# database.py
import sqlite3
import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bot_data.db")


def get_db_connection():
    return sqlite3.connect(DB_PATH)


# ══════════════════════════════════════════════════════════════════════════════
# تهيئة قاعدة البيانات
# ══════════════════════════════════════════════════════════════════════════════

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY, first_name TEXT, last_name TEXT,
        username TEXT, first_seen TEXT, interactions TEXT)''')

    cur.execute('''CREATE TABLE IF NOT EXISTS results (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        score INTEGER, total INTEGER, percentage REAL,
        answers TEXT, scores TEXT, completed_at TEXT, topic TEXT)''')

    cur.execute('''CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, emoji TEXT DEFAULT '',
        sort_order INTEGER DEFAULT 0, is_active BOOLEAN DEFAULT 1)''')

    cur.execute('''CREATE TABLE IF NOT EXISTS subcategories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER NOT NULL, name TEXT NOT NULL,
        emoji TEXT DEFAULT '', sort_order INTEGER DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        FOREIGN KEY (category_id) REFERENCES categories(id))''')

    cur.execute('''CREATE TABLE IF NOT EXISTS topics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subcategory_id INTEGER NOT NULL,
        name TEXT NOT NULL, description TEXT,
        is_active BOOLEAN DEFAULT 1,
        FOREIGN KEY (subcategory_id) REFERENCES subcategories(id))''')

    cur.execute('''CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic_id INTEGER, question_order INTEGER,
        text TEXT NOT NULL, type TEXT NOT NULL,
        options TEXT, correct_option_id INTEGER,
        explanation TEXT, expected TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        correct_option_ids TEXT,
        allows_multiple_answers BOOLEAN DEFAULT 0,
        FOREIGN KEY (topic_id) REFERENCES topics(id))''')

    cur.execute('''CREATE TABLE IF NOT EXISTS answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question_id INTEGER, option_text TEXT NOT NULL,
        is_correct INTEGER DEFAULT 0, explanation TEXT,
        FOREIGN KEY(question_id) REFERENCES questions(id) ON DELETE CASCADE)''')

    cur.execute('''CREATE TABLE IF NOT EXISTS broadcast_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        message_text TEXT, total_users INTEGER,
        sent_count INTEGER, failed_users TEXT)''')

    conn.commit()
    conn.close()
    print("✅ قاعدة البيانات جاهزة")


def init_broadcast_state():
    """يُستدعى من main.py للتأكد من وجود جدول الإذاعة"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS broadcast_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        message_text TEXT, total_users INTEGER,
        sent_count INTEGER, failed_users TEXT)''')
    conn.commit()
    conn.close()


def init_broadcast_polls_tables():
    """إنشاء جداول تتبع الاستطلاعات المُذاعة"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS broadcast_polls (
            poll_id TEXT PRIMARY KEY,
            broadcast_id TEXT NOT NULL,
            question TEXT,
            options TEXT,
            is_quiz BOOLEAN,
            correct_option_id INTEGER,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS broadcast_poll_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            poll_id TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            option_index INTEGER NOT NULL,
            voted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (poll_id) REFERENCES broadcast_polls(poll_id),
            UNIQUE(poll_id, user_id)
        )
    ''')
    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# المستخدمون
# ══════════════════════════════════════════════════════════════════════════════

def get_user(user_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, first_name, last_name, username, first_seen, interactions FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {"id": row[0], "first_name": row[1], "last_name": row[2],
                "username": row[3], "first_seen": row[4],
                "interactions": json.loads(row[5]) if row[5] else []}
    return None


def save_user(user):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''INSERT OR REPLACE INTO users
        (id, first_name, last_name, username, first_seen, interactions)
        VALUES (?, ?, ?, ?, ?, ?)''', (
        user["id"], user["first_name"], user["last_name"],
        user["username"], user["first_seen"],
        json.dumps(user.get("interactions", []), ensure_ascii=False)))
    conn.commit()
    conn.close()


def get_all_users():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, first_name, last_name, username, first_seen, interactions FROM users ORDER BY first_seen DESC")
    rows = cur.fetchall()
    conn.close()
    return {str(r[0]): {"id": r[0], "first_name": r[1], "last_name": r[2],
                         "username": r[3], "first_seen": r[4],
                         "interactions": json.loads(r[5]) if r[5] else []}
            for r in rows}


# ══════════════════════════════════════════════════════════════════════════════
# التصنيفات الهرمية: categories → subcategories → topics
# ══════════════════════════════════════════════════════════════════════════════

def get_all_categories():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, emoji, sort_order FROM categories WHERE is_active = 1 ORDER BY sort_order, id")
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "emoji": r[2] or "", "sort_order": r[3]} for r in rows]


def get_subcategories_by_category(category_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, emoji, sort_order FROM subcategories WHERE category_id = ? AND is_active = 1 ORDER BY sort_order, id", (category_id,))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "emoji": r[2] or "", "sort_order": r[3]} for r in rows]


def get_topics_by_subcategory(subcategory_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, description FROM topics WHERE subcategory_id = ? AND is_active = 1 ORDER BY id", (subcategory_id,))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1], "description": r[2]} for r in rows]


def get_all_topics():
    """للتوافق مع الكود القديم"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM topics WHERE is_active = 1 ORDER BY id")
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "name": r[1]} for r in rows]


def get_topic_name(topic_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM topics WHERE id = ?", (topic_id,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else "غير معروف"


# ══════════════════════════════════════════════════════════════════════════════
# الأسئلة
# ══════════════════════════════════════════════════════════════════════════════

def get_questions_by_topic(topic_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''SELECT id, text, options, correct_option_id,
                          correct_option_ids, allows_multiple_answers, explanation,
                          question_photo, options_photos
                   FROM questions WHERE topic_id = ? ORDER BY question_order''', (topic_id,))
    rows = cur.fetchall()
    conn.close()
    return {str(r[0]): {
        "text": r[1], "type": "poll",
        "options": json.loads(r[2]) if r[2] else [],
        "correct_option_id": r[3],
        "correct_option_ids": json.loads(r[4]) if r[4] else None,
        "allows_multiple_answers": bool(r[5]) if r[5] is not None else False,
        "explanation": r[6] or "",
        "question_photo": r[7],
        "options_photos": json.loads(r[8]) if r[8] else []
    } for r in rows}


# ══════════════════════════════════════════════════════════════════════════════
# النتائج
# ══════════════════════════════════════════════════════════════════════════════

def save_exam_result(user_info, score, total, answers, scores, topic=None):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''INSERT INTO results
        (user_id, score, total, percentage, answers, scores, completed_at, topic)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (
        user_info["id"], score, total,
        (score / total * 100) if total else 0,
        json.dumps(answers, ensure_ascii=False),
        json.dumps(scores, ensure_ascii=False),
        datetime.now().isoformat(), topic))
    conn.commit()
    conn.close()


def get_user_results(user_id, limit=None):
    conn = get_db_connection()
    cur = conn.cursor()
    q = "SELECT id, user_id, score, total, percentage, answers, scores, completed_at, topic FROM results WHERE user_id = ? ORDER BY completed_at DESC"
    if limit:
        q += f" LIMIT {limit}"
    cur.execute(q, (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "user_id": r[1], "score": r[2], "total": r[3],
             "percentage": r[4], "answers": json.loads(r[5]) if r[5] else [],
             "scores": json.loads(r[6]) if r[6] else [],
             "completed_at": r[7], "topic": r[8]} for r in rows]


def get_all_results():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, user_id, score, total, percentage, answers, scores, completed_at, topic FROM results ORDER BY completed_at DESC")
    rows = cur.fetchall()
    conn.close()
    results = []
    for r in rows:
        user = get_user(r[1])
        results.append({"id": r[0], "user_id": r[1],
                         "first_name": user["first_name"] if user else "غير معروف",
                         "username": user["username"] if user else None,
                         "score": r[2], "total": r[3], "percentage": r[4],
                         "answers": json.loads(r[5]) if r[5] else [],
                         "scores": json.loads(r[6]) if r[6] else [],
                         "completed_at": r[7], "topic": r[8]})
    return results


def delete_all_results():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM results")
    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# الإذاعة
# ══════════════════════════════════════════════════════════════════════════════

def save_broadcast_state(message_text, total_users, sent_count, failed_users):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''INSERT OR REPLACE INTO broadcast_state
        (id, message_text, total_users, sent_count, failed_users) VALUES (1, ?, ?, ?, ?)''',
        (message_text, total_users, sent_count,
         json.dumps(failed_users, ensure_ascii=False)))
    conn.commit()
    conn.close()


def get_broadcast_state():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT message_text, total_users, sent_count, failed_users FROM broadcast_state WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    if row:
        return {"message_text": row[0], "total_users": row[1],
                "sent_count": row[2],
                "failed_users": json.loads(row[3]) if row[3] else []}
    return None


def clear_broadcast_state():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM broadcast_state WHERE id = 1")
    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# دوال إذاعة الاستطلاعات
# ══════════════════════════════════════════════════════════════════════════════

def save_broadcast_poll_instance(poll_id: str, broadcast_id: str, question: str, options: list, is_quiz: bool, correct_option_id: int = None):
    """حفظ بيانات استطلاع مُرسل (ربطه بمعرف الإذاعة)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO broadcast_polls (poll_id, broadcast_id, question, options, is_quiz, correct_option_id)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (poll_id, broadcast_id, question, json.dumps(options, ensure_ascii=False), is_quiz, correct_option_id))
    conn.commit()
    conn.close()


def save_poll_vote(poll_id: str, user_id: int, option_index: int):
    """تسجيل تصويت مستخدم على استطلاع معين"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO broadcast_poll_votes (poll_id, user_id, option_index)
            VALUES (?, ?, ?)
        ''', (poll_id, user_id, option_index))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()


def get_broadcast_results(broadcast_id: str):
    """جلب نتائج إذاعة كاملة"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT question, options, is_quiz, correct_option_id
        FROM broadcast_polls
        WHERE broadcast_id = ?
        LIMIT 1
    ''', (broadcast_id,))
    poll_data = cursor.fetchone()
    if not poll_data:
        conn.close()
        return None
    question, options_json, is_quiz, correct = poll_data
    options = json.loads(options_json)

    cursor.execute('''
        SELECT poll_id FROM broadcast_polls WHERE broadcast_id = ?
    ''', (broadcast_id,))
    poll_ids = [row[0] for row in cursor.fetchall()]

    votes = {i: 0 for i in range(len(options))}
    for pid in poll_ids:
        cursor.execute('''
            SELECT option_index, COUNT(*) FROM broadcast_poll_votes
            WHERE poll_id = ?
            GROUP BY option_index
        ''', (pid,))
        for opt_idx, count in cursor.fetchall():
            votes[opt_idx] += count
    conn.close()
    return {
        "question": question,
        "options": options,
        "is_quiz": is_quiz,
        "correct": correct,
        "votes": votes
    }

def save_forwarded_question(topic_id: int, text: str, options: list, correct_option_id: int, explanation: str = '') -> int:
    """حفظ سؤال مُعاد توجيهه — بنفس هيكل باقي الأسئلة في قاعدة البيانات"""
    import json as _json
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT MAX(question_order) FROM questions WHERE topic_id = ?", (topic_id,))
    row = cur.fetchone()
    next_order = (row[0] + 1) if row and row[0] is not None else 0

    cur.execute(
        """INSERT INTO questions
            (topic_id, question_order, text, type, options,
             correct_option_id, correct_option_ids, allows_multiple_answers,
             explanation, expected)
           VALUES (?, ?, ?, 'poll', ?, ?, NULL, 0, ?, NULL)""",
        (topic_id, next_order, text,
         _json.dumps(options, ensure_ascii=False),
         correct_option_id, explanation)
    )
    question_id = cur.lastrowid
    conn.commit()
    conn.close()
    return question_id
