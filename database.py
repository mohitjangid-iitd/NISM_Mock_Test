import sqlite3 as db

def make_db():
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()

    cur.execute(
        """CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY, 
        Question TEXT, 
        Option_A TEXT, 
        Option_B TEXT, 
        Option_C TEXT, 
        Option_D TEXT, 
        Answer TEXT CHECK(Answer in ('A', 'B', 'C', 'D')), 
        Explanation TEXT, 
        Chapter INTEGER, 
        Test_no INTEGER, 
        Question_no_in_test INTEGER,
        UNIQUE(Test_no, Question_no_in_test)
        )"""
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admin(
            id INTEGER PRIMARY KEY, 
            username TEXT UNIQUE,
            name TEXT,
            password_hash TEXT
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
            subscription_start_date DATE DEFAULT (date('now')),
            subscription_end_date DATE,
            test_attempted TEXT DEFAULT "[]",
            test_scores TEXT DEFAULT "[]"
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS refresh_token(
            id INTEGER PRIMARY KEY, 
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at DATETIME,
            FOREIGN KEY(user_id) REFERENCES user(id)
        )
        """
    )

    conn.commit()
    conn.close()

# ===========================================================================================
# Question CRUD operations
# ===========================================================================================

def get_a_question(id: int):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute("""SELECT * FROM questions WHERE id = ?""", (id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def get_a_question_from_test(test_no: int, question_no_in_test: int):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute("""SELECT * FROM questions WHERE Test_no = ? AND Question_no_in_test = ?""", (test_no, question_no_in_test))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def insert_a_question(question: str, option_a: str, option_b: str, option_c: str, option_d: str, answer: str, explanation: str, chapter: int, test_no: int | None = None, question_no_in_test: int | None = None):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""INSERT INTO questions
    (Question, Option_A, Option_B, Option_C, Option_D, Answer, Explanation, Chapter, Test_no, Question_no_in_test)
    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (question, option_a, option_b, option_c, option_d, answer, explanation, chapter, test_no, question_no_in_test))
    conn.commit()
    conn.close()

def insert_questions(rows: list[tuple]):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.executemany("""INSERT INTO questions
    (Question, Option_A, Option_B, Option_C, Option_D, Answer, Explanation, Chapter)
    VALUES(?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
    conn.close()

def update_a_question(id: int, question: str, option_a: str, option_b: str, option_c: str, option_d: str, answer: str, explanation: str, chapter: int, test_no: int | None = None, question_no_in_test: int | None = None):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""UPDATE questions SET
    Question = ?,
    Option_A = ?,
    Option_B = ?,
    Option_C = ?,
    Option_D = ?,
    Answer = ?,
    Explanation = ?,
    Chapter = ?,
    Test_no = ?,
    Question_no_in_test = ?
    WHERE id = ?
    """, (question, option_a, option_b, option_c, option_d, answer, explanation, chapter, test_no, question_no_in_test, id))
    conn.commit()
    conn.close()

def update_questions(rows: list[tuple]):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.executemany("""UPDATE questions SET
    Question = ?,
    Option_A = ?,
    Option_B = ?,
    Option_C = ?,
    Option_D = ?,
    Answer = ?,
    Explanation = ?,
    Chapter = ?,
    Test_no = ?,
    Question_no_in_test = ?
    WHERE id = ?
    """, rows)
    conn.commit()
    conn.close()

def delete_a_question(id: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""DELETE FROM questions WHERE id = ?""", (id,))
    conn.commit()
    conn.close()

def delete_questions(ids: list[int]):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.executemany("""DELETE FROM questions WHERE id = ?""", [(id,) for id in ids])
    conn.commit()
    conn.close()

def delete_a_question_from_test(test_no: int, question_no_in_test: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""DELETE FROM questions WHERE Test_no = ? AND Question_no_in_test = ?""", (test_no, question_no_in_test))
    conn.commit()
    conn.close()

def delete_questions_from_test(test_no: int, question_no_in_test: list[int]):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.executemany("""DELETE FROM questions WHERE Test_no = ? AND Question_no_in_test = ?""", [(test_no, q) for q in question_no_in_test])
    conn.commit()
    conn.close()

def insert_test_details(Test_no: int, question_no_in_test: int, id: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""UPDATE questions SET Test_no = ?, Question_no_in_test = ? WHERE id = ?""", (Test_no, question_no_in_test, id))
    conn.commit()
    conn.close()

# ===========================================================================================
# Test operations
# ===========================================================================================

def get_test(Test_no: int):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute("""SELECT * FROM questions WHERE Test_no = ? ORDER BY Question_no_in_test""", (Test_no,))
    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows] if rows else None

def get_ans_list(Test_no: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""SELECT Answer FROM questions WHERE Test_no = ? ORDER BY Question_no_in_test""", (Test_no,))
    rows = cur.fetchall()
    conn.close()
    return [row[0] for row in rows] if rows else None

# ===========================================================================================
# User operations
# ===========================================================================================
def get_user_by_id(user_id: int):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM user WHERE id = ?
        """, (user_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def fetch_or_create_user(google_id: str, name: str | None = None, email: str | None = None, profile_picture_url: str | None = None):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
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
    cur.execute(
        """
        SELECT * FROM user WHERE google_id = ?
        """, (google_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row)

#=================================
# Refresh token operations
#=================================

def create_refresh_token(user_id: int, token: str, duration: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO refresh_token(user_id, token, expires_at) VALUES (?, ?, datetime('now', ? || ' days'))",
        (user_id, token, f"+{duration}")
    )
    conn.commit()
    conn.close()

def get_refresh_token(token: str):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM refresh_token WHERE token = ?
        """, (token,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def delete_refresh_token(token: str):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute(
        """
        DELETE FROM refresh_token WHERE token = ?
        """, (token,))
    conn.commit()
    conn.close()

def delete_refresh_token_by_user_id(user_id: int):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute(
        """
        DELETE FROM refresh_token WHERE user_id = ?
        """, (user_id,))
    conn.commit()
    conn.close()

def clear_outdated_refresh_token():
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute(
        """
        DELETE FROM refresh_token WHERE expires_at < datetime('now')
        """
    )
    conn.commit()
    conn.close()