"""
fetch_wikipedia_posters.py

For each movie in datasets/movies.csv, this script:
1. Searches Wikipedia for the film's page title (e.g. "Frozen (2013 film)")
2. Gets all images listed on that page (action=parse&prop=images)
3. Finds the most likely poster image (JPG that is NOT a logo/icon/flag)
4. Retrieves the direct Wikimedia upload URL via imageinfo API
5. Updates the poster_url and banner_url columns in movies.csv

Run from the project root:
  py fetch_wikipedia_posters.py
"""

import pandas as pd
import urllib.request
import urllib.parse
import json
import ssl
import time
import re
import sys

# Force UTF-8 output so Windows cp1252 doesn't crash on non-ASCII filenames
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ctx = ssl._create_unverified_context()
HEADERS = {'User-Agent': 'CineMatchMovieRecommendationSystem/1.0 (edu-project@cinematch.com)'}
FALLBACK_POSTER = "https://upload.wikimedia.org/wikipedia/commons/thumb/6/65/No-Image-Placeholder.svg/330px-No-Image-Placeholder.svg.png"

# Keywords that indicate an image is NOT a movie poster
NON_POSTER_KEYWORDS = [
    'svg', 'logo', 'icon', 'flag', 'commons', 'wikidata', 'wikiquote',
    'symbol', 'protection', 'shackle', 'ojs', 'noun', 'mickey', 'award',
    'premiere', 'ceremony', 'portrait', 'headshot', 'wiki',
    'category', 'smartphone', 'mouse', 'seal', 'badge', 'crew', 'cast',
    'behind', 'scene', 'location', 'screenshot', 'still', 'frame',
    'promo', 'characters', 'filmgoer', 'filming', 'waiting', 'line_to',
    'museum', 'fidm', 'costume', 'exhibit', 'dress', 'berkeley',
    'at_uc', 'on_set', 'bts', 'making', 'saul_bass',
]

def wiki_get(url):
    """Make a Wikipedia API GET request and return parsed JSON."""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"  [HTTP ERROR] {url}: {e}")
        return None

def search_wikipedia_page(title, year):
    """Find the Wikipedia page title for a film."""
    # Try exact disambiguation first: "Title (YEAR film)"
    candidates = [
        f"{title} ({year} film)",
        f"{title} (film)",
        f"{title}",
    ]
    for candidate in candidates:
        encoded = urllib.parse.quote(candidate)
        url = f"https://en.wikipedia.org/w/api.php?action=query&titles={encoded}&redirects=1&format=json"
        data = wiki_get(url)
        if not data:
            continue
        pages = data.get("query", {}).get("pages", {})
        for pid, page in pages.items():
            if pid != "-1" and "title" in page:
                return page["title"]
    # Fallback: OpenSearch
    encoded = urllib.parse.quote(f"{title} {year} film")
    url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={encoded}&limit=3&format=json"
    data = wiki_get(url)
    if data and len(data) >= 2 and len(data[1]) > 0:
        return data[1][0]
    return None

def get_page_images(page_title):
    """Get all image filenames listed on a Wikipedia page."""
    encoded = urllib.parse.quote(page_title)
    url = f"https://en.wikipedia.org/w/api.php?action=parse&page={encoded}&prop=images&format=json"
    data = wiki_get(url)
    if not data or "parse" not in data:
        return []
    return data["parse"].get("images", [])

def is_poster_candidate(filename):
    """Return True if the filename looks like a movie poster (not an icon/logo/flag)."""
    lower = filename.lower()
    # Must be JPG or PNG
    if not (lower.endswith('.jpg') or lower.endswith('.jpeg') or lower.endswith('.png')):
        return False
    # Exclude files with non-poster keywords
    for kw in NON_POSTER_KEYWORDS:
        if kw in lower:
            return False
    return True

def score_poster_image(filename, movie_title, year):
    """Score how likely a filename is the official poster."""
    lower = filename.lower()
    title_words = re.sub(r'[^a-z0-9 ]', '', movie_title.lower()).split()
    score = 0
    # Prefer files containing the word "poster"
    if 'poster' in lower:
        score += 10
    if 'film' in lower:
        score += 3
    if str(year) in lower:
        score += 3
    # Match title words
    for word in title_words:
        if len(word) > 3 and word in lower:
            score += 2
    return score

def get_image_url(filename):
    """Get the direct Wikimedia Commons/Wikipedia upload URL for an image file."""
    file_title = f"File:{filename}"
    encoded = urllib.parse.quote(file_title)
    url = f"https://en.wikipedia.org/w/api.php?action=query&titles={encoded}&prop=imageinfo&iiprop=url&iiurlwidth=500&format=json"
    data = wiki_get(url)
    if not data:
        return None
    pages = data.get("query", {}).get("pages", {})
    for pid, page in pages.items():
        if "imageinfo" in page and len(page["imageinfo"]) > 0:
            info = page["imageinfo"][0]
            # Prefer thumburl (resized), fallback to url
            return info.get("thumburl") or info.get("url")
    return None

def get_poster_for_movie(title, year):
    """Main function: find and return the Wikipedia poster URL for a movie."""
    print(f"\n[{title} ({year})]")
    
    # Step 1: Find Wikipedia page
    page_title = search_wikipedia_page(title, year)
    if not page_title:
        print(f"  -> Wikipedia page NOT FOUND")
        return FALLBACK_POSTER
    print(f"  -> Page: {page_title}")
    
    # Step 2: Get all images on the page
    images = get_page_images(page_title)
    if not images:
        print(f"  -> No images found on page")
        return FALLBACK_POSTER
    
    # Step 3: Filter and score candidates
    candidates = [(img, score_poster_image(img, title, year)) for img in images if is_poster_candidate(img)]
    if not candidates:
        print(f"  -> No poster candidates found among images: {images[:5]}")
        return FALLBACK_POSTER
    
    # Sort by score descending, pick best
    candidates.sort(key=lambda x: -x[1])
    best_image, best_score = candidates[0]
    print(f"  -> Best poster image: {best_image} (score={best_score})")
    
    # Step 4: Get direct URL
    image_url = get_image_url(best_image)
    if not image_url:
        print(f"  -> Could not get URL for {best_image}")
        return FALLBACK_POSTER
    
    print(f"  -> URL: {image_url}")
    return image_url

def main():
    df = pd.read_csv('datasets/movies.csv')
    print(f"Processing {len(df)} movies...", flush=True)

    updated_count = 0
    for idx, row in df.iterrows():
        title = row['title']
        year = row['release_year']

        # Skip if already has a working Wikipedia/Wikimedia URL
        existing = str(row.get('poster_url', ''))
        if existing.startswith('https://upload.wikimedia.org'):
            print(f"[SKIP] {title} ({year}) - already has Wikipedia URL", flush=True)
            continue

        poster_url = get_poster_for_movie(title, year)
        df.at[idx, 'poster_url'] = poster_url
        df.at[idx, 'poster_path'] = poster_url  # Keep consistent

        updated_count += 1
        # Save after every movie so crashes don't lose progress
        df.to_csv('datasets/movies.csv', index=False)

        # Be polite to Wikipedia API
        time.sleep(0.3)

    print(f"\nDone! Updated {updated_count} movies in datasets/movies.csv", flush=True)

if __name__ == '__main__':
    main()
