import sqlite3
from hashlib import sha256
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / 'database' / 'users.db'


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    try:
        cursor = conn.cursor()

        # Create a table for user accounts
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                password TEXT NOT NULL
            )
        ''')

        # Sample user data (You can change these values or add more users)
        users_data = [
            ('user1', '1234'),
            ('user2', 'abcd'),
            ('user3', 'test'),
        ]

        # Add sample users that are not already in the database
        added = 0
        for username, password in users_data:
            cursor.execute('SELECT 1 FROM users WHERE username=?', (username,))
            if cursor.fetchone() is None:
                hashed_password = sha256(password.encode('utf-8')).hexdigest()
                cursor.execute(
                    'INSERT INTO users (username, password) VALUES (?, ?)',
                    (username, hashed_password),
                )
                added += 1

        conn.commit()
    finally:
        conn.close()

    print(f"Database ready at {DB_PATH}. Added {added} sample user(s).")


if __name__ == '__main__':
    main()
