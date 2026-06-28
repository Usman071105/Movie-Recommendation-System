# Implementation Plan - Movie Recommendation System

This plan outlines the design and implementation details for a complete, full-stack Movie Recommendation System. The application features a Netflix-inspired dark UI, local user authentication, personalized recommendation engines (Content-Based and Collaborative/Genre-based), user analytics dashboards, download reports, and an admin statistics panel.

---

## User Review Required

> [!IMPORTANT]
> - We will use Python's built-in `sqlite3` for local storage of users, ratings, and watch history.
> - The movie catalog will be loaded from a custom `datasets/movies.csv` file. To ensure the application runs out of the box, we will include a `generate_dataset.py` script that creates a rich, realistic dataset of 100+ popular movies spanning multiple genres, directors, and actors.
> - The UI will feature a high-end dark theme inspired by modern streaming platforms, utilizing custom gradients and dynamic cards instead of heavy UI libraries.

---

## Technical Architecture & Database Schema

### SQLite Database Schema (`database.py`)
- **`users` Table**:
  - `id` (INTEGER, Primary Key)
  - `username` (TEXT, Unique, Indexed)
  - `password_hash` (TEXT)
  - `role` (TEXT, default 'user' or 'admin')
  - `created_at` (TIMESTAMP)
- **`ratings` Table**:
  - `id` (INTEGER, Primary Key)
  - `user_id` (INTEGER, Foreign Key)
  - `movie_id` (INTEGER)
  - `rating` (INTEGER, 1 to 5)
  - `timestamp` (TIMESTAMP)
- **`watch_history` Table**:
  - `id` (INTEGER, Primary Key)
  - `user_id` (INTEGER, Foreign Key)
  - `movie_id` (INTEGER)
  - `timestamp` (TIMESTAMP)

### Recommendation Engine (`recommendation.py`)
1. **Content-Based Filtering**:
   - **Soup Generation**: Combine movie `description`, `genres`, `cast`, `director`, and `keywords` into a single lowercase string.
   - **Vectorization**: Run `TfidfVectorizer(stop_words='english')` on the text soup.
   - **Cosine Similarity**: Compute a pairwise cosine similarity matrix.
   - **More Like This**: Retrieve top 10 movies with highest similarity scores for a given movie.
2. **User Profile/Preference Recommendations**:
   - Retrieve all movies rated 4 or 5 stars by the user.
   - Formulate a weighted user profile vector by averaging the TF-IDF vectors of their highly rated movies, or construct a genre-matching score.
   - Calculate cosine similarity between the user profile vector and all other movies.
   - Exclude already rated/watched movies and return the top recommendations.

---

## Proposed Changes

We will create the following files in the workspace:

### 1. Root Scripts & Backend Configuration
- **[NEW] [requirements.txt](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/requirements.txt)**: Python dependencies including `flask`, `pandas`, `scikit-learn`, and `reportlab` (for PDF exports).
- **[NEW] [database.py](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/database.py)**: Module for initializing the SQLite database, creating tables, registering users, checking passwords, recording ratings, logging watch history, and querying stats for dashboards.
- **[NEW] [generate_dataset.py](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/generate_dataset.py)**: Generates `datasets/movies.csv` with a rich sample dataset of 100+ classic/modern movies.
- **[NEW] [recommendation.py](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/recommendation.py)**: Core ML logic containing the `MovieRecommender` class, which loads the movies CSV, builds the TF-IDF cosine similarity matrix, and runs personalized recommendation queries.
- **[NEW] [app.py](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/app.py)**: The main entry point. Houses routing, authentication sessions, movie search endpoints, admin statistics, and reports generation (PDF and CSV exports).

### 2. Frontend Templates (`/templates`)
- **[NEW] [base.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/base.html)**: The base skeleton. Handles navigation header (branding, search input, auth links, theme status) and footer.
- **[NEW] [index.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/index.html)**: The homepage. Features a rich hero slider, trending movies grid, live search suggestions, recently viewed section, and personalized suggestions.
- **[NEW] [login.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/login.html)**: Integrated login/registration interface.
- **[NEW] [movie_detail.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/movie_detail.html)**: Comprehensive movie detail view showing ratings, meta-info, user rating widget, and a "More Like This" similar movies carousel.
- **[NEW] [dashboard.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/dashboard.html)**: User dashboard depicting rated counts, favorite genres (using CSS bar charts), rating timeline, and printable export buttons.
- **[NEW] [admin.html](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/templates/admin.html)**: Admin metrics dashboard showcasing user base statistics, system usage, and chart distributions.

### 3. Frontend Assets (`/static`)
- **[NEW] [styles.css](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/static/css/styles.css)**: Modern dark UI stylesheets incorporating custom glassmorphism, glowing accents, transition animations, and responsive flex/grid layouts.
- **[NEW] [main.js](file:///c:/Users/SyedM/OneDrive/Documents/Projects/Movie%20Recommendation%20System/static/js/main.js)**: Interactivity script covering real-time autocomplete suggestions, rating submission hooks, watch history updates, and animation controllers.

---

## Verification Plan

### Automated/Unit Checks
- Build the dataset using `python generate_dataset.py` and verify shape and columns.
- Test recommendations engine logic directly in terminal via a quick run check.
- Launch the Flask server and run basic page loading tests.

### Manual Verification
1. Open the browser and test user registration & authentication flow.
2. Search movies by genre, actor, director, and year. Verify autocomplete suggestions work.
3. Open a movie details page, click rating stars (1-5), and check if average rating updates and the movie appears in user rating history.
4. Visit the dashboard to see user statistics and click the PDF/CSV export buttons to check download results.
5. Log in as an admin (we will seed an admin account `admin` / `admin123`) and verify the admin panel page displays metrics.
