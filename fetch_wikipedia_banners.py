"""
fetch_wikipedia_banners.py  (v2)

Key insight: Wikipedia movie pages embed two types of images:
  - Fair-use images (/wikipedia/en/)  → actual movie stills, characters, scenes
  - Commons images (/wikipedia/commons/) → actor headshots, festival photos, etc.

Strategy:
  1. Get all images from the movie's Wikipedia page
  2. Get imageinfo for each candidate to check its URL domain
  3. STRONGLY prefer /wikipedia/en/ images (movie-specific fair-use)
  4. Accept /wikipedia/commons/ ONLY if it references the movie by title/year
  5. Skip the poster image already saved in poster_url
  6. Skip actor headshots, festival photos, award ceremonies

Run from project root:
  py fetch_wikipedia_banners.py
"""

import pandas as pd
import urllib.request
import urllib.parse
import json
import ssl
import time
import re
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ctx = ssl._create_unverified_context()
HEADERS = {'User-Agent': 'CineMatchMovieRecommendationSystem/1.0 (edu-project@cinematch.com)'}
FALLBACK_BANNER = '/static/images/default-banner.jpg'

# ── Filename patterns that DISQUALIFY any image ────────────────────────────
ALWAYS_BAD = [
    '.svg',
    # festival / celebrity photo patterns
    'cannes', 'tiff', 'venice', 'sundance', 'berlinale', 'tribeca',
    'comic_con', 'comiccon', 'sdcc', 'd23', 'san_diego',
    'gage_skidmore', 'by_gage', 'flickr',
    # person/headshot patterns
    'cropped', '_at_the_', 'interview', 'panel_',
    # Wikipedia UI images
    'wikidata', 'wikiquote', 'commons-logo', 'ojs_ui', 'noun-',
    'protection', 'shackle', 'mickey_mouse', 'disambig',
    # award / ceremony
    'award', 'ceremony', 'oscar', 'bafta', 'golden_globe',
    # production-side (crew photos)
    'filming_of', 'on_set', 'at_uc_berkeley',
    # already a poster
    'poster',
]

# ── Filename keywords that make a COMMONS image acceptable ─────────────────
COMMONS_GOOD_KEYWORDS = [
    'scene', 'still', 'screenshot', 'trailer', 'characters', 'backdrop',
    'maquette', 'location', 'house', 'set_design', 'production_design',
    'film_set', 'stunt', 'endurance', 'sandscreen', 'baja',
]

def wiki_get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"    [HTTP ERR] {e}", flush=True)
        return None

def search_wikipedia_page(title, year):
    """Find the Wikipedia page title for a film."""
    for candidate in [f"{title} ({year} film)", f"{title} (film)", f"{title}"]:
        data = wiki_get(
            f"https://en.wikipedia.org/w/api.php?action=query"
            f"&titles={urllib.parse.quote(candidate)}&redirects=1&format=json"
        )
        if not data:
            continue
        for pid, page in data.get("query", {}).get("pages", {}).items():
            if pid != "-1":
                return page["title"]
    # OpenSearch fallback
    data = wiki_get(
        f"https://en.wikipedia.org/w/api.php?action=opensearch"
        f"&search={urllib.parse.quote(title+' '+str(year)+' film')}&limit=3&format=json"
    )
    if data and len(data) >= 2 and data[1]:
        return data[1][0]
    return None

def get_page_images(page_title):
    """Get all image filenames listed on a Wikipedia page."""
    data = wiki_get(
        f"https://en.wikipedia.org/w/api.php?action=parse"
        f"&page={urllib.parse.quote(page_title)}&prop=images&format=json"
    )
    if not data or "parse" not in data:
        return []
    return data["parse"].get("images", [])

def is_always_bad(filename):
    """Return True if this filename should NEVER be used as a banner."""
    lower = filename.lower()
    # Must be an image format
    if not any(lower.endswith(ext) for ext in ('.jpg', '.jpeg', '.png')):
        return True
    return any(kw in lower for kw in ALWAYS_BAD)

def get_imageinfo(filename):
    """Get imageinfo for a single file. Returns (image_url, is_en_wiki) or (None, False)."""
    encoded = urllib.parse.quote(f"File:{filename}")
    data = wiki_get(
        f"https://en.wikipedia.org/w/api.php?action=query"
        f"&titles={encoded}&prop=imageinfo&iiprop=url&iiurlwidth=1280&format=json"
    )
    if not data:
        return None, False
    for pid, page in data.get("query", {}).get("pages", {}).items():
        if "imageinfo" in page and page["imageinfo"]:
            info = page["imageinfo"][0]
            url = info.get("thumburl") or info.get("url") or ""
            is_en = "/wikipedia/en/" in url
            return url, is_en
    return None, False

def score_image(filename, img_url, is_en_wiki, movie_title, year, poster_filename):
    """Score an image candidate. Higher = better banner."""
    lower = filename.lower()
    url_lower = img_url.lower() if img_url else ''
    title_words = re.sub(r'[^a-z0-9 ]', '', movie_title.lower()).split()

    # Skip the poster we already have
    try:
        poster_base = urllib.parse.unquote(poster_filename.split('/')[-1]).lower()
        if poster_base and poster_base in lower:
            return -999
    except Exception:
        pass

    score = 0

    # ── DOMAIN BONUS ──────────────────────────────────────────────────────
    if is_en_wiki:
        # Fair-use film image → almost certainly movie-specific
        score += 30
    else:
        # Commons image → apply stricter check
        if not any(kw in lower for kw in COMMONS_GOOD_KEYWORDS):
            # No movie-scene keywords and it's from commons → likely a person photo
            score -= 20

    # ── CONTENT BONUSES ──────────────────────────────────────────────────
    for kw in ['scene', 'still', 'screenshot', 'trailer', 'characters',
                'backdrop', 'stunt', 'wide', 'film', 'movie']:
        if kw in lower:
            score += 6

    # Title word matches
    for word in title_words:
        if len(word) > 3 and word in lower:
            score += 5

    if str(year) in lower:
        score += 4

    # ── PENALTIES ────────────────────────────────────────────────────────
    # Patterns suggesting a person's name (two capitalised words)
    if re.search(r'[A-Z][a-z]+_[A-Z][a-z]+', filename):
        score -= 15  # Likely "FirstName_LastName"

    # Very generic Commons photo with year suffix (e.g. Actor_2019.jpg)
    if re.search(r'_20\d\d\.', filename) and not is_en_wiki:
        score -= 10

    return score

def get_imageinfo_batch(filenames):
    """Fetch imageinfo for multiple files in a single batch request."""
    if not filenames:
        return {}
    titles = "|".join(f"File:{f}" for f in filenames)
    encoded = urllib.parse.quote(titles)
    url = f"https://en.wikipedia.org/w/api.php?action=query&titles={encoded}&prop=imageinfo&iiprop=url&iiurlwidth=1280&format=json"
    data = wiki_get(url)
    if not data:
        return {}
    results = {}
    pages = data.get("query", {}).get("pages", {})
    for pid, page in pages.items():
        title = page.get("title", "")
        # Remove "File:" prefix
        filename = title[5:] if title.startswith("File:") else title
        if "imageinfo" in page and page["imageinfo"]:
            info = page["imageinfo"][0]
            url = info.get("thumburl") or info.get("url") or ""
            is_en = "/wikipedia/en/" in url
            results[filename] = (url, is_en)
    return results

def get_banner_for_movie(title, year, existing_poster_url):
    """Main: find the best Wikipedia backdrop URL for a movie."""

    page_title = search_wikipedia_page(title, year)
    if not page_title:
        return FALLBACK_BANNER

    images = get_page_images(page_title)
    if not images:
        return FALLBACK_BANNER

    # Filter obviously bad filenames first (fast, no API call)
    candidates_raw = [img for img in images if not is_always_bad(img)]
    if not candidates_raw:
        return FALLBACK_BANNER

    # Batch get imageinfo for all candidate images
    info_map = get_imageinfo_batch(candidates_raw[:50])  # Wikipedia limit is 50 titles per request
    
    candidates = []
    for img in candidates_raw:
        if img not in info_map:
            continue
        img_url, is_en = info_map[img]
        if not img_url:
            continue
        sc = score_image(img, img_url, is_en, title, year, existing_poster_url)
        candidates.append((img, img_url, sc))

    if not candidates:
        return FALLBACK_BANNER

    candidates.sort(key=lambda x: -x[2])
    best_img, best_url, best_score = candidates[0]

    # Require a positive score — don't pick terrible images
    if best_score <= 0:
        print(f"    -> No good candidate (best score={best_score}: {best_img})", flush=True)
        return FALLBACK_BANNER

    print(f"    -> [{best_score:+d}] {best_img}", flush=True)
    return best_url

def main():
    df = pd.read_csv('datasets/movies.csv')
    total = len(df)
    print(f"Fetching banners for {total} movies (v2 — en-wiki preferred)...\n", flush=True)

    wiki_count = 0
    fallback_count = 0

    for idx, row in df.iterrows():
        title = str(row['title'])
        year  = int(row['release_year'])
        existing_poster = str(row.get('poster_url', ''))
        existing_banner = str(row.get('banner_url', ''))

        # Skip if already has a good Wikipedia banner
        if existing_banner.startswith('https://upload.wikimedia.org'):
            print(f"[{idx+1}/{total}] SKIP   {title}", flush=True)
            continue

        print(f"[{idx+1}/{total}] {title} ({year})", flush=True)
        banner_url = get_banner_for_movie(title, year, existing_poster)

        if banner_url == FALLBACK_BANNER:
            fallback_count += 1
            print(f"         FALLBACK", flush=True)
        else:
            wiki_count += 1

        df.at[idx, 'banner_url'] = banner_url
        df.to_csv('datasets/movies.csv', index=False)
        time.sleep(0.3)

    print(f"\nDone!  Wikipedia banners: {wiki_count}  |  Fallback: {fallback_count}", flush=True)

if __name__ == '__main__':
    main()
