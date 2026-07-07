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
    conn.commit()
    conn.close()

def insert_a_question(question, option_a, option_b, option_c, option_d, answer, explanation, chapter, test_no = None, question_no_in_test = None):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""INSERT INTO questions
    (Question, Option_A, Option_B, Option_C, Option_D, Answer, Explanation, Chapter, Test_no, Question_no_in_test)
    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (question, option_a, option_b, option_c, option_d, answer, explanation, chapter, test_no, question_no_in_test))
    conn.commit()
    conn.close()

def insert_questions(rows):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.executemany("""INSERT INTO questions
    (Question, Option_A, Option_B, Option_C, Option_D, Answer, Explanation, Chapter)
    VALUES(?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)
    conn.commit()
    conn.close()

def insert_test_details(Test_no, question_no_in_test, id):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""UPDATE questions SET Test_no = ?, Question_no_in_test = ? WHERE id = ?""", (Test_no, question_no_in_test, id))
    conn.commit()
    conn.close()

def get_test(Test_no):
    conn = db.connect("NISM_Moke.db")
    conn.row_factory = db.Row
    cur = conn.cursor()
    cur.execute("""SELECT * FROM questions WHERE Test_no = ?""", (Test_no,))
    rows = cur.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_ans_list(Test_no):
    conn = db.connect("NISM_Moke.db")
    cur = conn.cursor()
    cur.execute("""SELECT Answer FROM questions WHERE Test_no = ?""", (Test_no,))
    rows = cur.fetchall()
    conn.close()
    return [row[0] for row in rows]