import sqlite3
import os
from pathlib import Path
import json

# Database file path
DB_PATH = os.path.join(os.path.dirname(__file__), 'paul_users.db')

def init_db():
    """Initialize the database with users and faces table"""
    if not os.path.exists(DB_PATH):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                face_data TEXT,
                has_face_login BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print(f"Database initialized at {DB_PATH}")
    else:
        # Ensure tables exist even if database file exists
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                face_data TEXT,
                has_face_login BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Add new columns if they don't exist
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN face_data TEXT')
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            cursor.execute('ALTER TABLE users ADD COLUMN has_face_login BOOLEAN DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        conn.commit()
        conn.close()

def get_db():
    """Get a connection to the database"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def user_exists(username):
    """Check if a user exists"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    return user is not None

def email_exists(email):
    """Check if an email is already registered"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
    email_record = cursor.fetchone()
    conn.close()
    return email_record is not None

def add_user(username, email, password_hash):
    """Add a new user to the database"""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'INSERT INTO users (username, email, password) VALUES (?, ?, ?)',
            (username, email, password_hash)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError as e:
        conn.close()
        return False

def get_user(username):
    """Get user by username"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_all_users():
    """Get all users with face data for face recognition"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, email, password, face_data, has_face_login, created_at FROM users')
    users = cursor.fetchall()
    conn.close()
    return users

def update_user_face(username, face_encoding):
    """Update or add face encoding for a user"""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'UPDATE users SET face_data = ?, has_face_login = 1 WHERE username = ?',
            (face_encoding, username)
        )
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error updating face: {e}")
        conn.close()
        return False

def get_user_face(username):
    """Get face encoding for a user"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT face_data FROM users WHERE username = ?', (username,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

def user_has_face(username):
    """Check if user has face login enabled"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT has_face_login FROM users WHERE username = ?', (username,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else False

def check_face_exists_for_email(email):
    """Check if an email already has face data registered"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT face_data FROM users WHERE email = ? AND face_data IS NOT NULL AND face_data != ""', (email,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

# Initialize database when module is imported
init_db()