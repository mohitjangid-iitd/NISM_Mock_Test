import sqlite3 as db

conn = db.connect("my_database.db")
cur = conn.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS questions(
    id INTEGER PRIMARY KEY, 
    Question TEXT, 
    Option_A TEXT, 
    Option_B TEXT, 
    Option_C TEXT, 
    Option_D TEXT, 
    Answer TEXT, 
    Explanation TEXT, 
    Chapter INTEGER, 
    Test_no INTEGER, 
    Question_no_in_test INTEGER)""")


