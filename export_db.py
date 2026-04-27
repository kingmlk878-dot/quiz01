# export_db.py
# ينسخ كامل محتوى قاعدة البيانات إلى ملف نصي مقروء
# شغّل: python3 export_db.py

import sqlite3
import json
import os
from datetime import datetime

DB_PATH     = "bot_data.db"
OUTPUT_FILE = "db_export.txt"

def export():
    if not os.path.exists(DB_PATH):
        print(f"❌ قاعدة البيانات غير موجودة: {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    lines = []
    lines.append("=" * 70)
    lines.append(f"  تصدير قاعدة البيانات: {DB_PATH}")
    lines.append(f"  التاريخ: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("=" * 70)

    # جلب أسماء الجداول
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]

    for table in tables:
        cur.execute(f"SELECT * FROM {table}")
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]

        lines.append(f"\n{'─' * 70}")
        lines.append(f"  جدول: {table}  ({len(rows)} سجل)")
        lines.append(f"{'─' * 70}")

        if not rows:
            lines.append("  (فارغ)")
            continue

        for row in rows:
            lines.append("")
            for col, val in zip(cols, row):
                # تجميل JSON
                if val and isinstance(val, str):
                    try:
                        parsed = json.loads(val)
                        val = json.dumps(parsed, ensure_ascii=False, indent=2)
                        if "\n" in val:
                            val = "\n    " + val.replace("\n", "\n    ")
                    except:
                        pass
                lines.append(f"  {col}: {val}")
            lines.append("  " + "·" * 40)

    conn.close()

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"✅ تم التصدير إلى: {OUTPUT_FILE}")
    print(f"   الجداول: {len(tables)}")
    print(f"   الحجم: {os.path.getsize(OUTPUT_FILE):,} بايت")

if __name__ == "__main__":
    export()
