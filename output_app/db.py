import sqlite3
from contextlib import contextmanager

import os

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "notes.db")

@contextmanager
def db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()

def create_note(title, content):
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('INSERT INTO notes (title, content) VALUES (?, ?)', (title, content))
        conn.commit()
        return cursor.lastrowid

def list_notes():
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM notes')
        return cursor.fetchall()

def delete_note(note_id):
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM notes WHERE id = ?', (note_id,))
        conn.commit()
        return cursor.rowcount

def search_notes(query):
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM notes WHERE title LIKE ? OR content LIKE ?', ('%' + query + '%', '%' + query + '%'))
        return cursor.fetchall()

if __name__ == "__main__":
    init_db()
    create_note("First Note", "This is the first note.")
    print(list_notes())
    delete_note(1)
    print(search_notes("first"))