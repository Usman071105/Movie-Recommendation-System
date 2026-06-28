# CineMatch - Movie Recommendation System

CineMatch is a complete, production-ready, full-stack Movie Recommendation System web application built using Python Flask, SQLite, Pandas, Scikit-learn, and custom CSS/JS.

## Features

1. **Netflix-Inspired UI**: A modern dark-themed web interface with smooth transition animations, responsive designs, glowing badges, and dynamic canvas-based gradient posters.
2. **User Authentication**: Complete user registration, password hashing (via Werkzeug), security checks, and persistent sessions.
3. **Advanced Search & Autocomplete**: Real-time autocomplete suggestions on title, genre, director, actor, and year while typing.
4. **Recommendation Engine**:
   - **Content-Based Filtering**: Uses `TfidfVectorizer` and Cosine Similarity on descriptions, genres, keywords, cast, and directors to generate recommendations.
   - **Similarity Suggestions**: A "More Like This" recommendation slider on every movie details page.
   - **User Profile Preferences**: Analyzes user's highly-rated movies (4-5 stars) and constructs a user profile similarity vector to match unseen movies, with genre weightings.
5. **Interactive Rating System**: Users can rate movies from 1 to 5 stars, which logs directly into SQLite and updates the global movie rating stats dynamically without page reloads.
6. **Activity Tracking & Watch History**: Log user actions and watch history, display them on the personalized dashboard.
7. **Personalized Dashboard**: View rating statistics, watch history timeline, ratings history, favorite genres charts, and recommendations.
8. **Reports & Exports**: Users can export and download detailed PDF (using ReportLab) or CSV activity summaries covering their rated movies, favorite genres, watch history, and recommendations.
9. **Admin Panel**: Provides an admin panel (`admin` / `admin123`) mapping user registrations, catalog data, most rated blockbusters, and popular genres.

---

## Directory Structure

```text
/movie-recommendation-system
    /static
        /css
            styles.css
        /js
            main.js
    /templates
        base.html
        index.html
        login.html
        movie_detail.html
        dashboard.html
        admin.html
    /datasets
        movies.csv
    app.py
    recommendation.py
    database.py
    generate_dataset.py
    requirements.txt
    README.md
```

---

## Setup & Running the Application

### 1. Install Dependencies
Ensure you have Python 3.8+ installed. Run the following command to install the required libraries:
```bash
pip install -r requirements.txt
```

### 2. Generate the Movie Dataset
Before launching the server, run the database seed utility which creates a rich movie list of 45 popular titles:
```bash
python generate_dataset.py
```
*(Note: If you skip this, the recommender system will automatically detect the missing file and generate the dataset on the first launch).*

### 3. Run the Flask Web Server
Start the development server:
```bash
python app.py
```

### 4. Open CineMatch
Navigate to your web browser and load:
```text
http://127.0.0.1:5000/
```

- To test the User features, feel free to **Register** a new account.
- To test the Admin features, click **Sign In** and use the preloaded administrator credentials:
  - **Username**: `admin`
  - **Password**: `admin123`
