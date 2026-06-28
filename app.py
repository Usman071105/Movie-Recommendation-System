import os
import csv
from io import BytesIO, StringIO
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash, send_file
import pandas as pd

# Import database and recommender modules
import database
from recommendation import MovieRecommender

app = Flask(__name__)
app.secret_key = "movie_recommender_secret_key_129847120"

# Initialize DB on startup
database.init_db()

# Instantiate the Recommender (will auto-generate CSV if missing)
recommender = MovieRecommender()

def get_logged_in_user():
    if "user_id" in session:
        return {
            "id": session["user_id"],
            "username": session["username"],
            "email": session.get("email", ""),
            "role": session["role"]
        }
    return None

# Inject user into templates automatically
@app.context_processor
def inject_user():
    return dict(current_user=get_logged_in_user())

def _enrich_movie_list(movie_list):
    """Injects avg_rating and total_ratings into a list of movie dicts."""
    for m in movie_list:
        stats = database.get_movie_rating_stats(m['movie_id'])
        m['avg_rating'] = stats['avg_rating'] or m['average_rating']
        m['total_ratings'] = stats['total_ratings']
        # Ensure poster_url is never empty
        if not m.get('poster_url') or str(m.get('poster_url')).strip() == '':
            m['poster_url'] = ''  # onerror in template will handle placeholder
    return movie_list

def get_genre_icon(genre):
    icons = {
        'Action': 'fas fa-bolt',
        'Adventure': 'fas fa-compass',
        'Comedy': 'fas fa-face-laugh-beam',
        'Family': 'fas fa-people-roof',
        'Romance': 'fas fa-heart-pulse',
        'Horror': 'fas fa-skull',
        'Thriller': 'fas fa-ghost',
        'Sci-Fi': 'fas fa-user-astronaut',
        'Animation': 'fas fa-wand-magic-sparkles',
        'Drama': 'fas fa-theater-masks',
        'Fantasy': 'fas fa-dragon',
        'Crime': 'fas fa-handcuffs',
        'Mystery': 'fas fa-magnifying-glass'
    }
    return icons.get(genre, 'fas fa-film')

@app.route("/")
def index():
    # Safeguard: if there is an empty search query param, clear query parameters and load homepage
    q_param = request.args.get('query', request.args.get('q', '')).strip()
    if q_param == "":
        # If the parameter exists but is empty, redirect to base URL
        if 'q' in request.args or 'query' in request.args:
            return redirect(url_for('index'))

    # Hero movie: select Interstellar (ID 1) or fallback to first
    hero_movie = recommender.get_movie_by_id(1)
    if not hero_movie:
        all_m = recommender.get_all_movies()
        hero_movie = all_m[0] if all_m else None
        
    # Inject aggregated ratings
    if hero_movie:
        stats = database.get_movie_rating_stats(hero_movie['movie_id'])
        hero_movie['avg_rating'] = stats['avg_rating'] or hero_movie['average_rating']
        hero_movie['total_ratings'] = stats['total_ratings']

    # Load all movies and inject statistics
    all_movies = recommender.get_all_movies()
    _enrich_movie_list(all_movies)
        
    # Compile base lists (up to 12 items per track)
    new_releases = sorted(all_movies, key=lambda x: x['release_year'], reverse=True)[:12]
    trending_movies = sorted(all_movies, key=lambda x: (x['avg_rating'], x['release_year']), reverse=True)[:12]
    highly_rated = sorted(all_movies, key=lambda x: x.get('avg_rating', 0) or 0, reverse=True)[:12]
    popular_movies = sorted(all_movies, key=lambda x: x['imdb_rating'], reverse=True)[:12]
    
    recent_movies = []
    user = get_logged_in_user()
    if user:
        history = database.get_user_watch_history(user['id'])[:12]
        for h in history:
            movie = recommender.get_movie_by_id(h['movie_id'])
            if movie:
                movie['watched_at'] = h['timestamp']
                stats = database.get_movie_rating_stats(movie['movie_id'])
                movie['avg_rating'] = stats['avg_rating'] or movie['average_rating']
                recent_movies.append(movie)

    # Dynamic homepage sections list
    homepage_sections = []

    # A) Add Continue Watching if it exists
    if recent_movies:
        homepage_sections.append({
            "title": "Continue Watching",
            "movies": recent_movies,
            "icon": "fas fa-history"
        })

    # B) Personalized Recommendations or Fallback sections
    user_prefs = []
    if user:
        user_prefs = database.get_user_preferences(user['id'])

    if user and user_prefs:
        # User has preferences set -> display Recommended for you + genre sections
        user_ratings = database.get_user_ratings(user['id'])
        user_history = database.get_user_watch_history(user['id'])
        
        # Recommended For You (personalized recommendations based on ratings + preferences)
        recs = recommender.get_personalized_recommendations(
            user_ratings, user_history, n=12, preferred_genres=user_prefs
        )
        recommended_movies = _enrich_movie_list(recs)
        homepage_sections.append({
            "title": "Recommended For You",
            "movies": recommended_movies,
            "icon": "fas fa-magic"
        })

        # Top Picks For You
        top_picks_recs = recommender.get_personalized_recommendations(
            user_ratings, user_history, n=12, preferred_genres=user_prefs
        )
        top_picks = _enrich_movie_list(top_picks_recs)
        homepage_sections.append({
            "title": "Top Picks For You",
            "movies": top_picks,
            "icon": "fas fa-thumbs-up"
        })

        # Render sections based on selected preferences immediately
        for genre in user_prefs:
            genre_movies = [m for m in all_movies if genre.lower() in m['genres'].lower()][:12]
            if genre_movies:
                homepage_sections.append({
                    "title": f"{genre} Movies",
                    "movies": genre_movies,
                    "icon": get_genre_icon(genre)
                })

        # Add remaining standard sections
        homepage_sections.append({
            "title": "Highly Rated Movies",
            "movies": highly_rated,
            "icon": "fas fa-trophy"
        })
        homepage_sections.append({
            "title": "Trending Movies",
            "movies": trending_movies,
            "icon": "fas fa-fire"
        })
        homepage_sections.append({
            "title": "New Releases",
            "movies": new_releases,
            "icon": "fas fa-rocket"
        })
    else:
        # Fallback Behavior: If a user has no preferences (or guest):
        # Show default sections: Trending Movies, Highly Rated Movies, New Releases, Popular Movies
        homepage_sections.append({
            "title": "Trending Movies",
            "movies": trending_movies,
            "icon": "fas fa-fire"
        })
        homepage_sections.append({
            "title": "Highly Rated Movies",
            "movies": highly_rated,
            "icon": "fas fa-trophy"
        })
        homepage_sections.append({
            "title": "New Releases",
            "movies": new_releases,
            "icon": "fas fa-rocket"
        })
        homepage_sections.append({
            "title": "Popular Movies",
            "movies": popular_movies,
            "icon": "fas fa-star"
        })

    # C) Because You Watched Section (if watch history exists)
    if user:
        history = database.get_user_watch_history(user['id'])
        if history:
            last_movie, rec_list = recommender.get_because_you_watched(history, n=12)
            if last_movie and rec_list:
                # Insert at index 1 or 2 to place it prominently near top
                insert_idx = 1 if len(homepage_sections) > 1 else 0
                homepage_sections.insert(insert_idx, {
                    "title": f"Because You Watched {last_movie['title']}",
                    "movies": _enrich_movie_list(rec_list),
                    "icon": "fas fa-film"
                })

    return render_template(
        "index.html", 
        hero_movie=hero_movie, 
        homepage_sections=homepage_sections,
        search_results=None
    )

@app.route("/search")
def search():
    query = request.args.get("query", request.args.get("q", "")).strip()
    category = request.args.get("category", "") # 'title', 'genres', 'cast', 'director', 'release_year' or 'all'
    
    # If the search query is empty or missing, redirect to homepage
    if not query:
        return redirect(url_for("index"))
    
    if category == 'all':
        category = None
        
    results = recommender.search_movies(query, category)
    
    # Add rating aggregates
    for m in results:
        stats = database.get_movie_rating_stats(m['movie_id'])
        m['avg_rating'] = stats['avg_rating'] or m['average_rating']
        m['total_ratings'] = stats['total_ratings']
        
    return render_template("index.html", search_results=results, query=query, category=category or 'all')

@app.route("/autocomplete")
def autocomplete():
    query = request.args.get("q", "")
    suggestions = recommender.get_search_suggestions(query)
    return jsonify(suggestions)

@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    movie = recommender.get_movie_by_id(movie_id)
    if not movie:
        flash("Movie not found.", "error")
        return redirect(url_for("index"))
        
    # Get ratings stats
    stats = database.get_movie_rating_stats(movie_id)
    movie['avg_rating'] = stats['avg_rating'] or movie['average_rating']
    movie['total_ratings'] = stats['total_ratings']
    
    # Ensure poster_url is valid
    if not movie.get('poster_url') or str(movie.get('poster_url')).strip() == '':
        movie['poster_url'] = ''
    
    # If user logged in, log watch history & fetch current rating
    user_rating = 0
    user = get_logged_in_user()
    if user:
        database.add_watch_history(user['id'], movie_id)
        ratings = database.get_user_ratings(user['id'])
        for r in ratings:
            if int(r['movie_id']) == movie_id:
                user_rating = r['rating']
                break
                
    # Get similar movies
    similar_movies = recommender.get_similar_movies(movie_id, n=6)
    for sm in similar_movies:
        sm_stats = database.get_movie_rating_stats(sm['movie_id'])
        sm['avg_rating'] = sm_stats['avg_rating'] or sm['average_rating']
        if not sm.get('poster_url') or str(sm.get('poster_url')).strip() == '':
            sm['poster_url'] = ''
        
    return render_template(
        "movie_detail.html", 
        movie=movie, 
        user_rating=user_rating, 
        similar_movies=similar_movies
    )

@app.route("/rate", methods=["POST"])
def rate_movie():
    user = get_logged_in_user()
    if not user:
        return jsonify({"success": False, "message": "Log in to rate movies."}), 401
        
    data = request.get_json()
    if not data or 'movie_id' not in data or 'rating' not in data:
        return jsonify({"success": False, "message": "Invalid request parameters."}), 400
        
    movie_id = int(data['movie_id'])
    rating = int(data['rating'])
    
    if rating < 1 or rating > 5:
        return jsonify({"success": False, "message": "Rating must be between 1 and 5."}), 400
        
    success = database.add_rating(user['id'], movie_id, rating)
    if success:
        # Re-fetch new stats
        stats = database.get_movie_rating_stats(movie_id)
        new_avg = stats['avg_rating'] or rating
        return jsonify({
            "success": True, 
            "message": "Rating updated successfully!", 
            "avg_rating": new_avg,
            "total_ratings": stats['total_ratings']
        })
    else:
        return jsonify({"success": False, "message": "Failed to update rating."}), 500

# Authentication views
@app.route("/login", methods=["GET", "POST"])
def login():
    if get_logged_in_user():
        return redirect(url_for("index"))
        
    if request.method == "POST":
        action = request.form.get("action")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        
        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("login.html")
            
        if action == "register":
            email = request.form.get("email", "").strip()
            if not email:
                flash("Email is required for registration.", "error")
                return render_template("login.html", active_tab="register")
                
            if database.register_user(username, email, password):
                flash("Registration successful! You can now log in.", "success")
                return render_template("login.html", active_tab="login", prefilled_username=username)
            else:
                flash("Username or email is already taken.", "error")
                return render_template("login.html", active_tab="register")
                
        elif action == "login":
            user = database.check_user_login(username, password)
            if user:
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["email"] = user.get("email", "")
                session["role"] = user["role"]
                flash(f"Welcome back, {username}!", "success")
                
                # Onboarding check
                if not user.get("preferences_set", 0):
                    return redirect(url_for("setup_preferences"))
                
                return redirect(url_for("index"))
            else:
                flash("Invalid username or password.", "error")
                return render_template("login.html", active_tab="login", prefilled_username=username)
                
    return render_template("login.html", active_tab="login")

# Genre Preferences Setup Route
@app.route("/preferences", methods=["GET", "POST"])
def setup_preferences():
    user = get_logged_in_user()
    if not user:
        flash("Please log in first.", "error")
        return redirect(url_for("login"))
    
    all_genres = [
        "Action", "Adventure", "Comedy", "Family", "Romance", 
        "Horror", "Thriller", "Sci-Fi", "Animation", "Drama",
        "Fantasy", "Crime", "Mystery"
    ]
    
    if request.method == "POST":
        selected_genres = request.form.getlist("genres")
        # Save preferences (can be empty if they skipped, or selected)
        database.save_user_preferences(user['id'], selected_genres)
        flash("Your preferences have been saved!", "success")
        return redirect(url_for("index"))
    
    # GET: show preferences form
    existing = database.get_user_preferences(user['id'])
    return render_template("preferences.html", all_genres=all_genres, selected=existing)

@app.route("/logout")
def logout():
    session.clear()
    flash("Successfully logged out.", "success")
    return redirect(url_for("index"))

# User Dashboard
@app.route("/dashboard")
def dashboard():
    user = get_logged_in_user()
    if not user:
        flash("Please log in to access the dashboard.", "error")
        return redirect(url_for("login"))
        
    user_details = database.get_user_by_id(user['id'])
    user_email = user_details.get("email", "") if user_details else ""
    
    # Get user ratings (Ratings History)
    ratings = database.get_user_ratings(user['id'])
    rated_movies = []
    for r in ratings:
        movie = recommender.get_movie_by_id(r['movie_id'])
        if movie:
            movie['user_rating'] = r['rating']
            movie['rated_at'] = r['timestamp']
            rated_movies.append(movie)
            
    # Watch History (Recently Viewed Movies)
    history = database.get_user_watch_history(user['id'])
    watched_movies = []
    for h in history:
        movie = recommender.get_movie_by_id(h['movie_id'])
        if movie:
            movie['watched_at'] = h['timestamp']
            watched_movies.append(movie)
            
    # Favorite genres (Based on Ratings)
    favorite_genres = recommender.get_favorite_genres(ratings)
    
    # Onboarding preferences list
    user_prefs = database.get_user_preferences(user['id'])
    
    # Recommendations (Recommendation History)
    recs = recommender.get_personalized_recommendations(
        ratings, history, n=6, preferred_genres=user_prefs
    )
    for r in recs:
        stats = database.get_movie_rating_stats(r['movie_id'])
        r['avg_rating'] = stats['avg_rating'] or r['average_rating']
        
    return render_template(
        "dashboard.html", 
        total_rated=len(ratings),
        favorite_genres=favorite_genres,
        user_prefs=user_prefs,
        user_email=user_email,
        watched_movies=watched_movies[:10],
        rated_movies=rated_movies,
        personalized_recs=recs
    )

# Admin panel
@app.route("/admin")
def admin():
    user = get_logged_in_user()
    if not user or user["role"] != "admin":
        flash("Unauthorized access.", "error")
        return redirect(url_for("index"))
        
    stats = database.get_admin_stats()
    
    # Map movie IDs to details for the "most rated" table
    most_rated_detailed = []
    for mr in stats["most_rated"]:
        movie = recommender.get_movie_by_id(mr["movie_id"])
        if movie:
            movie["rating_count"] = mr["rating_count"]
            movie["current_avg"] = round(mr["avg_rating"], 1)
            most_rated_detailed.append(movie)
            
    # Aggregate popular genres overall from rated movies
    genre_counts = {}
    all_movies = recommender.get_all_movies()
    total_movies = len(all_movies)
    
    for m in all_movies:
        genres = [g.strip() for g in m["genres"].split(",") if g.strip()]
        for g in genres:
            genre_counts[g] = genre_counts.get(g, 0) + 1
            
    sorted_genres = sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    popular_genres = [{"genre": g, "count": c} for g, c in sorted_genres]
    
    return render_template(
        "admin.html",
        total_users=stats["total_users"],
        total_movies=total_movies,
        total_ratings=stats["total_ratings"],
        most_rated=most_rated_detailed,
        users=stats["users"],
        popular_genres=popular_genres
    )

# Export Reports (CSV / PDF)
@app.route("/reports/download/<format_type>")
def download_report(format_type):
    user = get_logged_in_user()
    if not user:
        flash("Authentication required to download reports.", "error")
        return redirect(url_for("login"))
        
    user_id = user["id"]
    username = user["username"]
    
    # Retrieve user data
    ratings = database.get_user_ratings(user_id)
    history = database.get_user_watch_history(user_id)
    favorite_genres = recommender.get_favorite_genres(ratings)
    user_prefs = database.get_user_preferences(user_id)
    recs = recommender.get_personalized_recommendations(ratings, history, n=10, preferred_genres=user_prefs)
    
    # Detail mappings
    rated_detailed = []
    for r in ratings:
        movie = recommender.get_movie_by_id(r['movie_id'])
        if movie:
            rated_detailed.append({
                "title": movie["title"],
                "genres": movie["genres"],
                "rating": r["rating"],
                "timestamp": r["timestamp"]
            })
            
    history_detailed = []
    for h in history:
        movie = recommender.get_movie_by_id(h['movie_id'])
        if movie:
            history_detailed.append({
                "title": movie["title"],
                "genres": movie["genres"],
                "timestamp": h["timestamp"]
            })
            
    recs_detailed = []
    for r in recs:
        recs_detailed.append({
            "title": r["title"],
            "genres": r["genres"],
            "director": r["director"],
            "rating": r["average_rating"]
        })

    if format_type == "csv":
        si = StringIO()
        writer = csv.writer(si)
        
        # User details
        writer.writerow(["MOVIE RECOMMENDATION SYSTEM - ACTIVITY REPORT"])
        writer.writerow(["Generated on", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
        writer.writerow(["Username", username])
        writer.writerow([])
        
        # Favorite Genres
        writer.writerow(["FAVORITE GENRES"])
        writer.writerow(["Genre", "Interest Percentage"])
        for fg in favorite_genres:
            writer.writerow([fg["genre"], f"{fg['percentage']}%"])
        writer.writerow([])
        
        # Rated Movies
        writer.writerow(["RATED MOVIES"])
        writer.writerow(["Movie Title", "Genres", "My Rating (1-5)", "Timestamp"])
        for rm in rated_detailed:
            writer.writerow([rm["title"], rm["genres"], rm["rating"], rm["timestamp"]])
        writer.writerow([])
        
        # Watch History
        writer.writerow(["WATCH HISTORY"])
        writer.writerow(["Movie Title", "Genres", "Watched Timestamp"])
        for hm in history_detailed:
            writer.writerow([hm["title"], hm["genres"], hm["timestamp"]])
        writer.writerow([])
        
        # Recommendations
        writer.writerow(["PERSONALIZED RECOMMENDATIONS"])
        writer.writerow(["Movie Title", "Genres", "Director", "System Avg Rating"])
        for rc in recs_detailed:
            writer.writerow([rc["title"], rc["genres"], rc["director"], rc["rating"]])
            
        output = BytesIO()
        output.write(si.getvalue().encode('utf-8'))
        output.seek(0)
        
        return send_file(
            output,
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"{username}_movie_activity_report.csv"
        )
        
    elif format_type == "pdf":
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            
            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
            story = []
            
            styles = getSampleStyleSheet()
            
            # Custom Styles
            title_style = ParagraphStyle(
                'DocTitle',
                parent=styles['Heading1'],
                fontSize=20,
                textColor=colors.HexColor('#E50914'), # Netflix Red
                spaceAfter=15
            )
            
            h2_style = ParagraphStyle(
                'SectionTitle',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#1f1f1f'),
                spaceBefore=12,
                spaceAfter=6,
                borderColor=colors.HexColor('#E50914'),
                borderWidth=1,
                borderPadding=4
            )
            
            normal_style = styles['Normal']
            
            # Title
            story.append(Paragraph("Movie Recommendation System - User Activity Report", title_style))
            story.append(Paragraph(f"<b>Username:</b> {username}", normal_style))
            story.append(Paragraph(f"<b>Report Date:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
            story.append(Spacer(1, 15))
            
            # Favorite Genres Table
            story.append(Paragraph("Favorite Genres", h2_style))
            genre_table_data = [["Genre", "Interest Percentage"]]
            for fg in favorite_genres:
                genre_table_data.append([fg["genre"], f"{fg['percentage']}%"])
            
            if len(genre_table_data) == 1:
                genre_table_data.append(["No ratings available to compute preferences.", ""])
                
            genre_table = Table(genre_table_data, colWidths=[200, 200])
            genre_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#111111')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 6),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey)
            ]))
            story.append(genre_table)
            story.append(Spacer(1, 15))
            
            # Rated Movies Table
            story.append(Paragraph("Rated Movies", h2_style))
            rated_table_data = [["Movie Title", "Genres", "My Rating", "Timestamp"]]
            for rm in rated_detailed[:15]: # Limit to top 15 in PDF for length
                rated_table_data.append([
                    Paragraph(rm["title"][:40], normal_style),
                    Paragraph(rm["genres"][:40], normal_style),
                    str(rm["rating"]),
                    rm["timestamp"][:10]
                ])
                
            if len(rated_table_data) == 1:
                rated_table_data.append(["No movies rated yet.", "", "", ""])
                
            rated_table = Table(rated_table_data, colWidths=[150, 150, 80, 120])
            rated_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#111111')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey)
            ]))
            story.append(rated_table)
            story.append(Spacer(1, 15))
            
            # Watch History Table
            story.append(Paragraph("Watch History (Recent)", h2_style))
            watch_table_data = [["Movie Title", "Genres", "Watched Timestamp"]]
            for hm in history_detailed[:15]:
                watch_table_data.append([
                    Paragraph(hm["title"][:40], normal_style),
                    Paragraph(hm["genres"][:40], normal_style),
                    hm["timestamp"]
                ])
                
            if len(watch_table_data) == 1:
                watch_table_data.append(["No watch history recorded.", "", ""])
                
            watch_table = Table(watch_table_data, colWidths=[180, 180, 140])
            watch_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#111111')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey)
            ]))
            story.append(watch_table)
            story.append(Spacer(1, 15))
            
            # Personalized Recommendations Table
            story.append(Paragraph("Personalized Recommendations", h2_style))
            recs_table_data = [["Movie Title", "Genres", "Director", "Avg Rating"]]
            for rc in recs_detailed[:10]:
                recs_table_data.append([
                    Paragraph(rc["title"][:40], normal_style),
                    Paragraph(rc["genres"][:40], normal_style),
                    Paragraph(rc["director"][:30], normal_style),
                    str(rc["rating"])
                ])
                
            recs_table = Table(recs_table_data, colWidths=[150, 150, 120, 80])
            recs_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#111111')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey)
            ]))
            story.append(recs_table)
            
            doc.build(story)
            buffer.seek(0)
            
            return send_file(
                buffer,
                mimetype="application/pdf",
                as_attachment=True,
                download_name=f"{username}_movie_activity_report.pdf"
            )
        except Exception as e:
            flash(f"PDF library error: {str(e)}", "error")
            return redirect(url_for("dashboard"))
            
    else:
        flash("Invalid report format requested.", "error")
        return redirect(url_for("dashboard"))

if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
