import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = "movies.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create Users table (with email and password fields, password stores the hash)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        preferences_set INTEGER DEFAULT 0
    )
    """)
    
    # Create Ratings table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ratings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        movie_id INTEGER NOT NULL,
        rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        UNIQUE(user_id, movie_id)
    )
    """)
    
    # Create Watch History table (using watched_at instead of timestamp)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS watch_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        movie_id INTEGER NOT NULL,
        watched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        UNIQUE(user_id, movie_id)
    )
    """)
    
    # Create User Preferences table (genre preferences)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_preferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        genre TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id),
        UNIQUE(user_id, genre)
    )
    """)
    
    # Create Movies table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS movies (
        movie_id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        genres TEXT,
        director TEXT,
        cast TEXT,
        release_year INTEGER,
        overview TEXT,
        keywords TEXT,
        average_rating REAL,
        imdb_rating REAL,
        duration TEXT,
        poster_path TEXT,
        poster_url TEXT,
        banner_url TEXT,
        ott_platforms TEXT,
        trailer_url TEXT
    )
    """)
    
    # Seed admin user if not exists
    cursor.execute("SELECT * FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        admin_pass = generate_password_hash("admin123")
        cursor.execute(
            "INSERT INTO users (username, email, password, role, preferences_set) VALUES (?, ?, ?, ?, ?)",
            ("admin", "admin@cinematch.com", admin_pass, "admin", 1)
        )
    
    conn.commit()
    conn.close()
    
    # Seed movies in database
    seed_movies()
    print("Database initialized successfully!")

def seed_movies():
    csv_path = "datasets/movies.csv"
    if not os.path.exists(csv_path):
        print("Warning: CSV not found for seeding movies.")
        return

    import pandas as pd

    df = pd.read_csv(csv_path)

    conn = get_db_connection()
    cursor = conn.cursor()

    # Always re-seed to pick up any poster URL changes from fetch_wikipedia_posters.py
    print(f"Seeding {len(df)} movies into database...")

    for _, row in df.iterrows():
        movie_id = int(row['movie_id'])
        # Use poster_url directly from CSV (set by fetch_wikipedia_posters.py)
        poster_url = str(row['poster_url']) if pd.notna(row['poster_url']) else ''
        poster_path = poster_url  # Keep poster_path same as full URL for consistency

        cursor.execute("""
            INSERT OR REPLACE INTO movies (
                movie_id, title, genres, director, cast, release_year, overview,
                keywords, average_rating, imdb_rating, duration, poster_path,
                poster_url, banner_url, ott_platforms, trailer_url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            movie_id,
            str(row['title']),
            str(row['genres']) if pd.notna(row['genres']) else '',
            str(row['director']) if pd.notna(row['director']) else '',
            str(row['cast']) if pd.notna(row['cast']) else '',
            int(row['release_year']) if pd.notna(row['release_year']) else 0,
            str(row['overview']) if pd.notna(row['overview']) else '',
            str(row['keywords']) if pd.notna(row['keywords']) else '',
            float(row['average_rating']) if pd.notna(row['average_rating']) else 0.0,
            float(row['imdb_rating']) if pd.notna(row['imdb_rating']) else 0.0,
            str(row['duration']) if pd.notna(row['duration']) else '',
            poster_path,
            poster_url,
            str(row['banner_url']) if pd.notna(row['banner_url']) else '',
            str(row['ott_platforms']) if pd.notna(row['ott_platforms']) else '',
            str(row['trailer_url']) if pd.notna(row['trailer_url']) else ''
        ))

    conn.commit()
    conn.close()
    print("SQLite movies table seeded successfully!")

# Auth functions
def register_user(username, email, password, role='user'):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        password_hash = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO users (username, email, password, role, preferences_set) VALUES (?, ?, ?, ?, ?)",
            (username, email, password_hash, role, 0)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def check_user_login(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    
    # password field stores the hash
    if user and check_password_hash(user['password'], password):
        return {
            "id": user['id'],
            "username": user['username'],
            "email": user['email'],
            "role": user['role'],
            "preferences_set": user['preferences_set']
        }
    return None

# Profile & Dashboard operations
def get_user_by_id(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, email, role, created_at FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None

def has_set_preferences(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT preferences_set FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return bool(row['preferences_set'])
    return True

def save_user_preferences(user_id, genres):
    """Save genre preferences for a user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))
        for genre in genres:
            cursor.execute(
                "INSERT OR IGNORE INTO user_preferences (user_id, genre) VALUES (?, ?)",
                (user_id, genre.strip())
            )
        cursor.execute("UPDATE users SET preferences_set = 1 WHERE id = ?", (user_id,))
        conn.commit()
        return True
    except Exception as e:
        print("Error saving preferences:", e)
        return False
    finally:
        conn.close()

def get_user_preferences(user_id):
    """Get genre preferences for a user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT genre FROM user_preferences WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [row['genre'] for row in rows]

# Ratings operations
def add_rating(user_id, movie_id, rating):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO ratings (user_id, movie_id, rating, timestamp) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id, movie_id) DO UPDATE SET rating=excluded.rating, timestamp=excluded.timestamp",
            (user_id, movie_id, rating, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
        return True
    except Exception as e:
        print("Error saving rating:", e)
        return False
    finally:
        conn.close()

def get_user_ratings(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT movie_id, rating, timestamp FROM ratings WHERE user_id = ? ORDER BY timestamp DESC", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_movie_rating_stats(movie_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT AVG(rating) as avg_rating, COUNT(rating) as total_ratings FROM ratings WHERE movie_id = ?", (movie_id,))
    row = cursor.fetchone()
    conn.close()
    avg = round(row['avg_rating'], 1) if row['avg_rating'] else None
    count = row['total_ratings'] if row['total_ratings'] else 0
    return {"avg_rating": avg, "total_ratings": count}

# Watch History operations
def add_watch_history(user_id, movie_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO watch_history (user_id, movie_id, watched_at) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, movie_id) DO UPDATE SET watched_at=excluded.watched_at",
            (user_id, movie_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
    except Exception as e:
        print("Error saving watch history:", e)
    finally:
        conn.close()

def get_user_watch_history(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT movie_id, watched_at FROM watch_history WHERE user_id = ? ORDER BY watched_at DESC", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    # map watched_at to 'timestamp' key for compatibility
    return [{"movie_id": r["movie_id"], "timestamp": r["watched_at"]} for r in rows]

# Administrative panel statistics
def get_admin_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Total Users
    cursor.execute("SELECT COUNT(*) FROM users WHERE role != 'admin'")
    total_users = cursor.fetchone()[0]
    
    # Total Ratings
    cursor.execute("SELECT COUNT(*) FROM ratings")
    total_ratings = cursor.fetchone()[0]
    
    # Most rated movies (top 10 ids and their counts)
    cursor.execute("""
        SELECT movie_id, COUNT(rating) as rating_count, AVG(rating) as avg_rating 
        FROM ratings 
        GROUP BY movie_id 
        ORDER BY rating_count DESC 
        LIMIT 10
    """)
    most_rated = [dict(row) for row in cursor.fetchall()]
    
    # User Details
    cursor.execute("""
        SELECT u.id, u.username, u.email, u.created_at, COUNT(r.id) as ratings_count 
        FROM users u 
        LEFT JOIN ratings r ON u.id = r.user_id 
        WHERE u.role != 'admin'
        GROUP BY u.id
        ORDER BY ratings_count DESC
    """)
    user_list = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    return {
        "total_users": total_users,
        "total_ratings": total_ratings,
        "most_rated": most_rated,
        "users": user_list
    }
