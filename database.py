"""
database.py — Database Initialization and CRUD operations

Tables:
- questions       : Store mock test questions with options, answers and explanations.
- admin           : Admin user credentials (hashed passwords) for back-office tasks.
- user            : User profile data managed via Google OAuth.
- test_attempts   : Historical mock test submission scores and submitted answers.
- refresh_token   : User & Admin active session refresh tokens.
"""
import sqlite3 as db
import bcrypt
import json
import datetime
from typing import Any
from db_state import db_state

def make_db():
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()

        cur.execute(
            """CREATE TABLE IF NOT EXISTS questions(
            id INTEGER PRIMARY KEY, 
            question TEXT, 
            option_A TEXT, 
            option_B TEXT, 
            option_C TEXT, 
            option_D TEXT, 
            answer TEXT CHECK(Answer in ('A', 'B', 'C', 'D')), 
            explanation TEXT, 
            chapter INTEGER, 
            test_no INTEGER, 
            question_no_in_test INTEGER,
            UNIQUE(test_no, question_no_in_test)
            )"""
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS admin(
                id INTEGER PRIMARY KEY, 
                username TEXT UNIQUE,
                name TEXT,
                password_hash TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS user(
                id INTEGER PRIMARY KEY, 
                google_id TEXT UNIQUE NOT NULL,
                name TEXT,
                email TEXT UNIQUE CHECK (email LIKE '%_@_%._%') NOT NULL,
                profile_picture_url TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                is_paid BOOLEAN DEFAULT 0,
                subscription_start_date DATE,
                subscription_end_date DATE
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS test_attempts(
                id INTEGER PRIMARY KEY, 
                user_id INTEGER NOT NULL,
                test_no INTEGER NOT NULL,
                score INTEGER NOT NULL,
                answer_submitted TEXT DEFAULT '[]',
                attempt_date DATE DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES user(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS refresh_token(
                id INTEGER PRIMARY KEY, 
                user_id INTEGER,
                admin_id INTEGER,
                role TEXT NOT NULL,
                token TEXT UNIQUE NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME,
                FOREIGN KEY(user_id) REFERENCES user(id),
                FOREIGN KEY(admin_id) REFERENCES admin(id)
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS payment_orders(
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                order_id TEXT UNIQUE NOT NULL,
                payment_id TEXT,
                amount INTEGER NOT NULL,
                status TEXT DEFAULT 'created',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES user(id)
            )
            """
        )

        conn.commit()
        print("\u2705 Database created successfully")
    finally:
        conn.close()

# ===========================================================================================
# Question CRUD operations
# ===========================================================================================

def get_a_question(id: int) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("""SELECT * FROM questions WHERE id = ?""", (id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_questions(start_id: int = 1, end_id: int | None = None, chapter: int | None = None, test_no: int | None = None) -> list[dict[str, Any]]:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        conditions = ["id > ?"]
        params = [start_id]
        if end_id is not None:
            conditions.append("id < ?")
            params.append(end_id)
        if chapter is not None:
            conditions.append("chapter = ?")
            params.append(chapter)
        if test_no is not None:
            if test_no == 0:
                conditions.append("test_no IS NULL")
            else:
                conditions.append("test_no = ?")
                params.append(test_no)
        query = f"SELECT * FROM questions WHERE {' AND '.join(conditions)}"
        cur.execute(query, params)
        rows = cur.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def get_a_question_from_test(test_no: int, question_no_in_test: int) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("""SELECT * FROM questions WHERE test_no = ? AND question_no_in_test = ?""", (test_no, question_no_in_test))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def insert_a_question(question: str, option_A: str, option_B: str, option_C: str, option_D: str, answer: str, explanation: str, chapter: int, test_no: int | None = None, question_no_in_test: int | None = None):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute("""INSERT INTO questions
        (question, option_A, option_B, option_C, option_D, answer, explanation, chapter, test_no, question_no_in_test)
        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (question, option_A, option_B, option_C, option_D, answer, explanation, chapter, test_no, question_no_in_test))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def insert_questions(rows: list[tuple]):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.executemany("""INSERT INTO questions
        (question, option_A, option_B, option_C, option_D, answer, explanation, chapter, test_no, question_no_in_test)
        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, rows)
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def update_a_question(id: int, field: dict):
    if not field:
        raise ValueError("Field can't be empty")

    columns = ", ".join([f"{key} = ?" for key in field.keys()])

    query = f"""
        UPDATE questions
        SET {columns}
        WHERE id = ?
    """

    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(query, (*field.values(), id))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def update_questions(rows: list[dict]):
    if not rows:
        raise ValueError("rows can't be empty")
    
    if any("id" not in row for row in rows):
        raise ValueError("Every row must contain an 'id' field")
    
    rows = [row.copy() for row in rows]
    
    ids = [r.pop("id") for r in rows]

    columns = ", ".join([f"{key} = ?" for key in rows[0]])

    query = f"""
        UPDATE questions
        SET {columns}
        WHERE id = ?
    """

    values = [tuple(row.values()) + (id,)
              for row, id in zip(rows, ids)]
    
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.executemany(query, values)
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def delete_a_question(id: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute("""DELETE FROM questions WHERE id = ?""", (id,))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def delete_questions(ids: list[int]):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.executemany("""DELETE FROM questions WHERE id = ?""", [(id,) for id in ids])
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def delete_a_question_from_test(test_no: int, question_no_in_test: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute("""DELETE FROM questions WHERE test_no = ? AND question_no_in_test = ?""", (test_no, question_no_in_test))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def delete_questions_from_test(test_no: int, question_no_in_test: list[int]):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.executemany("""DELETE FROM questions WHERE test_no = ? AND question_no_in_test = ?""", [(test_no, q) for q in question_no_in_test])
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

# ===========================================================================================
# Test operations
# ===========================================================================================

def get_valid_test_no() -> list[int]:
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT test_no FROM questions WHERE test_no IS NOT NULL GROUP BY test_no HAVING count(*) >= 100 ORDER BY test_no"""
        )
        rows = cur.fetchall()
        return [row[0] for row in rows]
    finally:
        conn.close()

def get_test(test_no: int) -> list[dict[str, Any]] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("""SELECT * FROM questions WHERE test_no = ? ORDER BY question_no_in_test""", (test_no,))
        rows = cur.fetchall()
        return [dict(row) for row in rows] if rows else None
    finally:
        conn.close()

def get_ans_list(test_no: int) -> list[str] | None:
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute("""SELECT answer FROM questions WHERE test_no = ? ORDER BY question_no_in_test""", (test_no,))
        rows = cur.fetchall()
        return [row[0] for row in rows] if rows else None
    finally:
        conn.close()

def get_list_of_attempted_tests(user_id: int) -> list[int] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("""SELECT test_no FROM test_attempts WHERE user_id = ?""", (user_id,))
        rows = cur.fetchall()
        return [row["test_no"] for row in rows] if rows else None
    finally:
        conn.close()

def get_attempted_test_info(user_id: int, test_no: int) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("""SELECT * FROM test_attempts WHERE user_id = ? AND test_no = ?""", (user_id, test_no))
        row = cur.fetchone()
        if row:
            res = dict(row)
            if res.get("answer_submitted"):
                try:
                    res["answer_submitted"] = json.loads(res["answer_submitted"])
                except Exception:
                    pass
            return res
        return None
    finally:
        conn.close()

def save_test_attempt(user_id: int, test_no: int, score: int, answer_submitted: list[str]):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO test_attempts(user_id, test_no, score, answer_submitted, attempt_date)
            VALUES(?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (user_id, test_no, score, json.dumps(answer_submitted)))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def update_test_attempt(user_id: int, test_no: int, score: int, answer_submitted: list[str]):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE test_attempts
            SET 
                score = ?,
                answer_submitted = ?,
                attempt_date = CURRENT_TIMESTAMP
            WHERE user_id = ? AND test_no = ?
            """, (score, json.dumps(answer_submitted), user_id, test_no))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def save_update_test_attempt(user_id: int, test_no: int, score: int, answer_submitted: list[str]):
    test = get_attempted_test_info(user_id, test_no)
    if test:
        update_test_attempt(user_id, test_no, score, answer_submitted)
    else:
        save_test_attempt(user_id, test_no, score, answer_submitted)

def clear_test_response(user_id: int, test_no: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM test_attempts WHERE user_id = ? AND test_no = ?
            """, (user_id, test_no))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

# ===========================================================================================
# User operations
# ===========================================================================================

def get_all_users() -> list[dict[str, Any]] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM user")
        rows = cur.fetchall()
        return [dict(row) for row in rows] if rows else None
    finally:
        conn.close()

def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM user WHERE id = ?
            """, (user_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def fetch_or_create_user(google_id: str, name: str | None = None, email: str | None = None, profile_picture_url: str | None = None) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO user(google_id, name, email, profile_picture_url)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(google_id) DO UPDATE
                SET name = excluded.name,
                    email = excluded.email,
                    profile_picture_url = excluded.profile_picture_url
            """, (google_id, name, email, profile_picture_url))
        conn.commit()
        db_state.mark_dirty()
        cur.execute(
            """
            SELECT * FROM user WHERE google_id = ?
            """, (google_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_user_by_google_id(google_id: str) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM user WHERE google_id = ?
            """, (google_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def user_is_paid(user_id: int) -> bool:
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT is_paid FROM user WHERE id = ?
            """, (user_id,))
        row = cur.fetchone()
        return row[0] == 1
    finally:
        conn.close()

def update_user_is_paid(user_id: int, is_paid: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE user SET is_paid = ? WHERE id = ?
            """, (is_paid, user_id))
        conn.commit()
        db_state.mark_dirty()
        if user_is_paid(user_id):
            cur.execute(
                """
                UPDATE user SET
                subscription_start_date = DATE('now'),
                subscription_end_date = DATE('now', '+30 days')
                WHERE id = ?
                """, (user_id,))
            conn.commit()
            db_state.mark_dirty()
        else:
            cur.execute(
                """
                UPDATE user SET
                subscription_start_date = null,
                subscription_end_date = null
                WHERE id = ?
                """, (user_id,))
            conn.commit()
            db_state.mark_dirty()
    finally:
        conn.close()

def check_subscription_validity(user_id: int) -> bool:
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT subscription_end_date FROM user WHERE id = ?
            """, (user_id,))
        row = cur.fetchone()
        if row is None or row[0] is None:
            return False
        return row[0] >= datetime.datetime.today().isoformat()
    finally:
        conn.close()

def delete_expired_subscriptions() -> int:
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE user SET is_paid = 0, subscription_end_date = null, subscription_start_date = null WHERE is_paid = 1 AND subscription_end_date < date('now')
            """
        )
        conn.commit()
        if cur.rowcount > 0:
            db_state.mark_dirty()
        return cur.rowcount
    finally:
        conn.close()

def delete_user(user_id: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute("""DELETE FROM refresh_token WHERE user_id = ?""", (user_id,))
        cur.execute("""DELETE FROM user WHERE id = ?""", (user_id,))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

# ===========================================================================================
# Refresh token operations
# ===========================================================================================

def create_refresh_token(token: str, duration: int, role: str, user_id: int | None = None, admin_id: int | None = None):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO refresh_token(user_id, admin_id, role, token, expires_at) 
            VALUES (?, ?, ?, ?, datetime('now', ? || ' days'))
            """,
            (user_id, admin_id, role, token, f"+{duration}")
        )
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def get_refresh_token(token: str) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM refresh_token WHERE token = ?
            """, (token,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def delete_refresh_token(token: str):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM refresh_token WHERE token = ?
            """, (token,))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def delete_refresh_token_by_user_id(user_id: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM refresh_token WHERE user_id = ?
            """, (user_id,))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def clear_outdated_refresh_token():
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM refresh_token WHERE expires_at < datetime('now')
            """
        )
        conn.commit()
        if cur.rowcount > 0:
            db_state.mark_dirty()
    finally:
        conn.close()

# ===========================================================================================
# Admin Table Operations
# ===========================================================================================

def get_admin_by_id(admin_id: int) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM admin WHERE id = ?
            """, (admin_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def verify_admin_credentials(username: str, password: str) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM admin WHERE username = ?
            """, (username.lower(),))
        row = cur.fetchone()
        if row and bcrypt.checkpw(password.encode('utf-8'), row['password_hash']):
            return dict(row)
        return None
    finally:
        conn.close()

# ===========================================================================================
# Payment CRUD operations
# ===========================================================================================

def create_payment_order(user_id: int, order_id: str, amount: int):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO payment_orders(user_id, order_id, amount, status)
            VALUES(?, ?, ?, 'created')
            """, (user_id, order_id, amount))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def get_payment_order(order_id: str) -> dict[str, Any] | None:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM payment_orders WHERE order_id = ?
            """, (order_id,))
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def mark_payment_order_paid(order_id: str, payment_id: str):
    conn = db.connect("NISM_Mock.db")
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE payment_orders SET status = 'paid', payment_id = ? WHERE order_id = ?
            """, (payment_id, order_id))
        conn.commit()
        db_state.mark_dirty()
    finally:
        conn.close()

def get_all_payment_orders() -> list[dict[str, Any]]:
    conn = db.connect("NISM_Mock.db")
    conn.row_factory = db.Row
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM payment_orders ORDER BY created_at DESC
            """
        )
        rows = cur.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


