import os
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class MovieRecommender:
    def __init__(self, dataset_path="datasets/movies.csv"):
        self.dataset_path = dataset_path
        self.movies_df = None
        self.tfidf_matrix = None
        self.cosine_sim = None
        self.id_to_idx = {}
        self.idx_to_id = {}
        self.load_data()

    def load_data(self):
        import sqlite3
        db_path = "movies.db"
        # Auto-generate dataset if not present
        if not os.path.exists(self.dataset_path) or not os.path.exists(db_path):
            print(f"Database or dataset missing. Re-generating and seeding...")
            from generate_dataset import create_dataset
            create_dataset()
            import database
            database.init_db()
            
        # Load from SQLite database rather than CSV directly
        conn = sqlite3.connect(db_path, timeout=30.0)
        self.movies_df = pd.read_sql_query("SELECT * FROM movies", conn)
        conn.close()
        
        # Ensure correct datatypes
        self.movies_df['movie_id'] = self.movies_df['movie_id'].astype(int)
        self.movies_df['release_year'] = self.movies_df['release_year'].astype(int)
        self.movies_df['average_rating'] = self.movies_df['average_rating'].astype(float)
        self.movies_df['imdb_rating'] = self.movies_df['imdb_rating'].astype(float)
        
        # Clean nulls
        self.movies_df['genres'] = self.movies_df['genres'].fillna('')
        self.movies_df['director'] = self.movies_df['director'].fillna('')
        self.movies_df['cast'] = self.movies_df['cast'].fillna('')
        self.movies_df['overview'] = self.movies_df['overview'].fillna('')
        self.movies_df['keywords'] = self.movies_df['keywords'].fillna('')
        self.movies_df['duration'] = self.movies_df['duration'].fillna('')
        self.movies_df['poster_path'] = self.movies_df['poster_path'].fillna('')
        self.movies_df['poster_url'] = self.movies_df['poster_url'].fillna('')
        self.movies_df['banner_url'] = self.movies_df['banner_url'].fillna('')
        self.movies_df['ott_platforms'] = self.movies_df['ott_platforms'].fillna('')
        self.movies_df['trailer_url'] = self.movies_df['trailer_url'].fillna('')

        # Construct poster_url dynamically if it is empty but poster_path exists
        for idx, row in self.movies_df.iterrows():
            if not row['poster_url'] and row['poster_path']:
                self.movies_df.at[idx, 'poster_url'] = f"https://image.tmdb.org/t/p/w500{row['poster_path']}"
        
        # Create mapping dictionary for speedy lookups
        self.id_to_idx = {int(row['movie_id']): idx for idx, row in self.movies_df.iterrows()}
        self.idx_to_id = {idx: int(row['movie_id']) for idx, row in self.movies_df.iterrows()}
        
        # Build recommendations vectorizer
        self._build_similarity_matrix()

    def _build_similarity_matrix(self):
        # Generate metadata soup
        # We give more weight to genres, keywords, cast, and director by repeating them in the soup
        def create_soup(row):
            genres_soup = " ".join([g.strip().replace(" ", "").lower() for g in row['genres'].split(',')])
            keywords_soup = " ".join([k.strip().replace(" ", "").lower() for k in row['keywords'].split(',')])
            cast_soup = " ".join([c.strip().replace(" ", "").lower() for c in row['cast'].split(',')[:3]]) # Top 3 cast
            director_soup = row['director'].strip().replace(" ", "").lower()
            
            return f"{row['overview'].lower()} {genres_soup} {genres_soup} {keywords_soup} {cast_soup} {director_soup}"

        self.movies_df['soup'] = self.movies_df.apply(create_soup, axis=1)
        
        # Compute TF-IDF
        vectorizer = TfidfVectorizer(stop_words='english')
        self.tfidf_matrix = vectorizer.fit_transform(self.movies_df['soup'])
        
        # Compute Cosine Similarity
        self.cosine_sim = cosine_similarity(self.tfidf_matrix, self.tfidf_matrix)

    def get_movie_by_id(self, movie_id):
        movie_id = int(movie_id)
        if movie_id not in self.id_to_idx:
            return None
        idx = self.id_to_idx[movie_id]
        return self.movies_df.iloc[idx].to_dict()

    def get_all_movies(self):
        return self.movies_df.to_dict(orient='records')

    def search_movies(self, query, category=None):
        if not query:
            return self.get_all_movies()
            
        q = str(query).lower().strip()
        
        if category and category in ['title', 'genres', 'cast', 'director', 'release_year']:
            if category == 'release_year':
                try:
                    year = int(q)
                    mask = self.movies_df['release_year'] == year
                except ValueError:
                    return []
            else:
                mask = self.movies_df[category].str.lower().str.contains(q)
            results = self.movies_df[mask]
        else:
            # Broad keyword search across multiple fields
            mask = (
                self.movies_df['title'].str.lower().str.contains(q) |
                self.movies_df['genres'].str.lower().str.contains(q) |
                self.movies_df['cast'].str.lower().str.contains(q) |
                self.movies_df['director'].str.lower().str.contains(q) |
                self.movies_df['overview'].str.lower().str.contains(q) |
                self.movies_df['release_year'].astype(str).str.contains(q)
            )
            results = self.movies_df[mask]
            
        return results.to_dict(orient='records')

    def get_search_suggestions(self, query):
        if not query or len(query) < 2:
            return []
        
        q = str(query).lower().strip()
        matches = []
        
        # Title matches (limit to 5)
        titles = self.movies_df[self.movies_df['title'].str.lower().str.contains(q)]['title'].head(5).tolist()
        for title in titles:
            matches.append({"text": title, "category": "Movie"})
            
        # Genre matches
        genres_seen = set()
        for genres_str in self.movies_df['genres']:
            for g in genres_str.split(','):
                g_clean = g.strip()
                if q in g_clean.lower() and g_clean.lower() not in genres_seen:
                    genres_seen.add(g_clean.lower())
                    matches.append({"text": g_clean, "category": "Genre"})
                    if len(matches) >= 8:
                        break
            if len(matches) >= 8:
                break
                
        # Director matches
        directors = self.movies_df[self.movies_df['director'].str.lower().str.contains(q)]['director'].unique()[:3]
        for d in directors:
            matches.append({"text": d, "category": "Director"})
            
        return matches[:8]

    def get_similar_movies(self, movie_id, n=10):
        movie_id = int(movie_id)
        if movie_id not in self.id_to_idx:
            return []
            
        idx = self.id_to_idx[movie_id]
        
        # Get pairwise similarity scores
        sim_scores = list(enumerate(self.cosine_sim[idx]))
        
        # Sort by similarity score
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        
        # Get top N similar (skip the first element because it's the movie itself)
        similar_indices = [i for i, score in sim_scores[1:n+1]]
        
        return self.movies_df.iloc[similar_indices].to_dict(orient='records')

    def get_personalized_recommendations(self, user_ratings, watch_history=None, n=10, preferred_genres=None):
        """
        user_ratings: list of dicts: [{'movie_id': int, 'rating': int}, ...]
        watch_history: list of dicts: [{'movie_id': int}, ...]
        preferred_genres: list of genre strings from user preferences setup
        """
        rated_ids = {int(r['movie_id']) for r in user_ratings}
        watched_ids = {int(w['movie_id']) for w in (watch_history or [])}
        excluded_ids = rated_ids.union(watched_ids)

        # If user has no ratings or history, use genre preferences or fall back to top rated
        if not user_ratings:
            if preferred_genres:
                # Filter movies by preferred genres and sort by rating
                genre_filter = preferred_genres
                def genre_score(row):
                    row_genres = row['genres'].lower()
                    return sum(1 for g in genre_filter if g.lower() in row_genres)
                
                df_copy = self.movies_df.copy()
                df_copy['_pref_score'] = df_copy.apply(genre_score, axis=1)
                top_movies = df_copy.sort_values(
                    by=['_pref_score', 'average_rating', 'release_year'], ascending=False
                ).head(n)
                return top_movies.drop(columns=['_pref_score']).to_dict(orient='records')
            else:
                # Sort by rating and year
                top_movies = self.movies_df.sort_values(by=['average_rating', 'release_year'], ascending=False).head(n)
                return top_movies.to_dict(orient='records')
            
        # Construct user profile similarity vector
        profile_sim = np.zeros(len(self.movies_df))
        weight_sum = 0
        
        for r in user_ratings:
            m_id = int(r['movie_id'])
            rating = int(r['rating'])
            
            if m_id in self.id_to_idx:
                idx = self.id_to_idx[m_id]
                # Weight ratings: 5 -> 2.0, 4 -> 1.0, 3 -> 0.0, 2 -> -1.0, 1 -> -2.0
                weight = float(rating - 3)
                profile_sim += self.cosine_sim[idx] * weight
                weight_sum += abs(weight)
                
        # If weight sum is 0 (e.g. only 3-star ratings), just use averages of positive scores
        if weight_sum > 0:
            profile_sim = profile_sim / weight_sum
        
        # Boost genre preferences: add a small boost for preferred genres
        if preferred_genres:
            for idx, row in self.movies_df.iterrows():
                row_genres = row['genres'].lower()
                boost = sum(0.05 for g in preferred_genres if g.lower() in row_genres)
                profile_sim[idx] += boost
            
        # Get sorted similarity indices
        sorted_indices = np.argsort(profile_sim)[::-1]
        
        recommendations = []
        for idx in sorted_indices:
            m_id = self.idx_to_id[idx]
            if m_id not in excluded_ids:
                recommendations.append(self.movies_df.iloc[idx].to_dict())
                if len(recommendations) >= n:
                    break
                    
        # Fallback: if we don't have enough recommendations, fill with top-rated unseen movies
        if len(recommendations) < n:
            top_rated = self.movies_df.sort_values(by=['average_rating'], ascending=False)
            for _, row in top_rated.iterrows():
                m_id = int(row['movie_id'])
                if m_id not in excluded_ids and m_id not in [m['movie_id'] for m in recommendations]:
                    recommendations.append(row.to_dict())
                    if len(recommendations) >= n:
                        break
                        
        return recommendations

    def get_because_you_watched(self, watch_history, n=12):
        """
        Gets similar movies based on the last watched movie.
        """
        if not watch_history:
            return None, []
            
        last_watched_id = int(watch_history[0]['movie_id'])
        last_watched_movie = self.get_movie_by_id(last_watched_id)
        if not last_watched_movie:
            return None, []
            
        similar = self.get_similar_movies(last_watched_id, n=n)
        
        # Filter out movies that have been watched
        watched_ids = {int(w['movie_id']) for w in watch_history}
        filtered_similar = [m for m in similar if int(m['movie_id']) not in watched_ids]
        
        return last_watched_movie, filtered_similar
        
    def get_favorite_genres(self, user_ratings):
        """
        Computes favorite genres and percentage score.
        """
        if not user_ratings:
            return []
            
        genre_weights = {}
        for r in user_ratings:
            m_id = int(r['movie_id'])
            rating = int(r['rating'])
            if m_id in self.id_to_idx:
                movie = self.get_movie_by_id(m_id)
                genres = [g.strip() for g in movie['genres'].split(',') if g.strip()]
                for g in genres:
                    # Give higher weight to 4 & 5 stars
                    weight = rating if rating >= 3 else 1
                    genre_weights[g] = genre_weights.get(g, 0) + weight
                    
        if not genre_weights:
            return []
            
        total_weight = sum(genre_weights.values())
        sorted_genres = sorted(genre_weights.items(), key=lambda x: x[1], reverse=True)
        
        favorites = []
        for genre, weight in sorted_genres[:4]:
            percentage = int((weight / total_weight) * 100)
            favorites.append({"genre": genre, "percentage": percentage})
            
        return favorites
