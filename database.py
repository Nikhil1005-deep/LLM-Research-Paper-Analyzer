import sqlite3

DATABASE_NAME = "papers.db"

def connect_db():
    return sqlite3.connect(DATABASE_NAME)

def init_db():
    with connect_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY,
                title TEXT,
                authors TEXT,
                summary TEXT,
                gaps TEXT,
                filename TEXT,
                content TEXT
            )
        """)
        conn.commit()

if __name__ == '__main__':
    init_db()
    print("Database initialized.")