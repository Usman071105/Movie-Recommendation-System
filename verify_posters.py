import sqlite3

def main():
    conn = sqlite3.connect('movies.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Query all movies sorted by title
    cursor.execute("SELECT title, release_year, poster_url FROM movies ORDER BY title ASC")
    rows = cursor.fetchall()
    
    print("CineMatch Movie Posters Verification:")
    print("=" * 80)
    for row in rows:
        title = row['title']
        year = row['release_year']
        url = row['poster_url']
        print(f"{title} ({year}) -> {url}")
    print("=" * 80)
    print(f"Total Movies Verified: {len(rows)}")
    
    conn.close()

if __name__ == '__main__':
    main()
