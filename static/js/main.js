document.addEventListener('DOMContentLoaded', () => {
    // 1. Dynamic Poster Gradients (for fallback)
    initDynamicPosters();

    // 2. Search Autocomplete suggestions
    initSearchAutocomplete();

    // 3. Star Ratings Widget (details page)
    initStarRatings();

    // 4. Auto-fade Flash alerts
    initFlashFading();

    // 5. Navbar scroll listener
    initNavbarScroll();

    // 6. Hook Quick Rating stars
    initQuickRatingStars();
});

/**
 * Feature 5: Redirects to homepage when search query is empty
 */
function handleSearchSubmit(event) {
    const searchInput = document.getElementById('search-input');
    if (!searchInput) return true;
    const query = searchInput.value.trim();
    if (!query) {
        event.preventDefault();
        window.location.href = '/';
        return false;
    }
    return true;
}

/**
 * Generates beautiful, deterministic gradients for movie card placeholders based on movie title/ID hashes.
 * Only applied to elements that use custom data-id attributes (fallbacks).
 */
function initDynamicPosters() {
    const posterElements = document.querySelectorAll('.movie-poster, .list-item-poster:not(:has(img))');
    
    const gradients = [
        'linear-gradient(135deg, #8E2DE2 0%, #4A00E0 100%)',
        'linear-gradient(135deg, #f857a6 0%, #ff5858 100%)',
        'linear-gradient(135deg, #11998e 0%, #38ef7d 100%)',
        'linear-gradient(135deg, #e65c00 0%, #F9D423 100%)',
        'linear-gradient(135deg, #1F1C2C 0%, #928DAB 100%)',
        'linear-gradient(135deg, #00c6ff 0%, #0072ff 100%)',
        'linear-gradient(135deg, #f12711 0%, #f5af19 100%)',
        'linear-gradient(135deg, #7F00FF 0%, #E100FF 100%)',
        'linear-gradient(135deg, #0f2027 0%, #203a43 50%, #2c5364 100%)',
        'linear-gradient(135deg, #3a7bd5 0%, #3a6073 100%)'
    ];
    
    posterElements.forEach(el => {
        const title = el.getAttribute('data-title') || 'Movie';
        const id = parseInt(el.getAttribute('data-id')) || 0;
        
        let hash = 0;
        for (let i = 0; i < title.length; i++) {
            hash = title.charCodeAt(i) + ((hash << 5) - hash);
        }
        
        const index = Math.abs(hash + id) % gradients.length;
        el.style.background = gradients[index];
        
        if (el.classList.contains('list-item-poster')) {
            const initials = title.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
            el.innerHTML = `<span style="font-weight: 800; font-size: 13px; color: rgba(255,255,255,0.7);">${initials}</span>`;
        }
    });
}

/**
 * Autocomplete suggestions for the global search bar
 */
function initSearchAutocomplete() {
    const searchInput = document.getElementById('search-input');
    const categorySelect = document.getElementById('search-category');
    const dropdown = document.getElementById('suggestions-dropdown');
    const searchForm = document.getElementById('nav-search-form');

    if (!searchInput || !dropdown) return;

    let debounceTimeout;

    searchInput.addEventListener('input', () => {
        clearTimeout(debounceTimeout);
        const query = searchInput.value.trim();

        if (query.length < 2) {
            dropdown.style.display = 'none';
            return;
        }

        debounceTimeout = setTimeout(() => {
            fetch(`/autocomplete?q=${encodeURIComponent(query)}`)
                .then(res => res.json())
                .then(data => {
                    dropdown.innerHTML = '';
                    if (data.length === 0) {
                        dropdown.style.display = 'none';
                        return;
                    }

                    data.forEach(item => {
                        const div = document.createElement('div');
                        div.className = 'suggestion-item';
                        
                        div.innerHTML = `
                            <span>${highlightText(item.text, query)}</span>
                            <span class="suggestion-category" style="background-color: ${getCategoryColor(item.category)}">${item.category}</span>
                        `;
                        
                        div.addEventListener('click', () => {
                            searchInput.value = item.text;
                            if (item.category === 'Genre') {
                                categorySelect.value = 'genres';
                            } else if (item.category === 'Director') {
                                categorySelect.value = 'director';
                            } else {
                                categorySelect.value = 'title';
                            }
                            dropdown.style.display = 'none';
                            searchForm.submit();
                        });
                        
                        dropdown.appendChild(div);
                    });
                    
                    dropdown.style.display = 'block';
                })
                .catch(err => console.error('Autocomplete fetch error:', err));
        }, 250);
    });

    document.addEventListener('click', (e) => {
        if (!searchForm.contains(e.target)) {
            dropdown.style.display = 'none';
        }
    });

    function highlightText(text, search) {
        const index = text.toLowerCase().indexOf(search.toLowerCase());
        if (index >= 0) {
            return text.substring(0, index) + '<b>' + text.substring(index, index + search.length) + '</b>' + text.substring(index + search.length);
        }
        return text;
    }

    function getCategoryColor(cat) {
        switch (cat) {
            case 'Movie': return '#E50914';
            case 'Genre': return '#3498db';
            case 'Director': return '#2ecc71';
            default: return '#7f8c8d';
        }
    }
}

/**
 * Star ratings click listeners and post request handling on Movie Details page
 */
function initStarRatings() {
    const stars = document.querySelectorAll('.detail-sidebar-box .star-interactive');
    const statusText = document.getElementById('rating-status-text');
    const averageRatingDisplay = document.getElementById('average-rating-display');
    const totalRatingsDisplay = document.getElementById('total-ratings-display');

    if (stars.length === 0) return;

    stars.forEach(star => {
        star.addEventListener('click', () => {
            const ratingValue = parseInt(star.getAttribute('data-value'));
            const container = star.parentElement;
            const movieId = container.getAttribute('data-movie-id');

            fetch('/rate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ movie_id: movieId, rating: ratingValue })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    const sibs = Array.from(container.children);
                    sibs.forEach(s => {
                        const val = parseInt(s.getAttribute('data-value'));
                        if (val <= ratingValue) {
                            s.classList.add('selected');
                        } else {
                            s.classList.remove('selected');
                        }
                    });

                    if (statusText) {
                        statusText.innerHTML = `Your rating has been updated: <b>${ratingValue} star(s)</b>`;
                        statusText.style.color = '#2ecc71';
                    }
                    if (averageRatingDisplay) averageRatingDisplay.innerText = data.avg_rating;
                    if (totalRatingsDisplay) totalRatingsDisplay.innerText = data.total_ratings;
                } else {
                    if (statusText) {
                        statusText.innerText = data.message || 'Failed to update rating.';
                        statusText.style.color = '#e74c3c';
                    }
                }
            })
            .catch(err => {
                console.error('Rating API error:', err);
            });
        });
    });
}

/**
 * Automatically hides flash messages after 5 seconds
 */
function initFlashFading() {
    const flashContainer = document.getElementById('flash-container');
    if (!flashContainer) return;

    setTimeout(() => {
        const alerts = flashContainer.querySelectorAll('.flash-message');
        alerts.forEach((alert, idx) => {
            setTimeout(() => {
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-20px)';
                alert.style.transition = 'all 0.5s ease';
                setTimeout(() => alert.remove(), 500);
            }, idx * 200);
        });
    }, 5000);
}

/**
 * Navbar scroll opaque class toggle (Netflix theme)
 */
function initNavbarScroll() {
    const navbar = document.getElementById('main-navbar');
    if (!navbar) return;

    // Check on load
    if (window.scrollY > 30) {
        navbar.classList.add('navbar-scrolled');
    }

    window.addEventListener('scroll', () => {
        if (window.scrollY > 30) {
            navbar.classList.add('navbar-scrolled');
        } else {
            navbar.classList.remove('navbar-scrolled');
        }
    });
}

/**
 * Horizontal Scrolling Carousels Slide Methods
 */
function slideLeft(btnElement) {
    const container = btnElement.parentElement;
    const track = container.querySelector('.slider-track');
    if (track) {
        // scroll left by width of about 2 cards
        track.scrollBy({ left: -420, behavior: 'smooth' });
    }
}

function slideRight(btnElement) {
    const container = btnElement.parentElement;
    const track = container.querySelector('.slider-track');
    if (track) {
        // scroll right by width of about 2 cards
        track.scrollBy({ left: 420, behavior: 'smooth' });
    }
}

/**
 * Quick Rating Modal triggering & handlers
 */
function openQuickRateModal(movieId, movieTitle) {
    const modal = document.getElementById('rating-modal');
    const modalTitle = document.getElementById('rating-modal-title');
    const starRatingContainer = document.getElementById('quick-star-rating');
    const statusText = document.getElementById('quick-rating-status-text');

    if (!modal || !modalTitle) return;

    modalTitle.innerText = `Rate ${movieTitle}`;
    
    if (starRatingContainer) {
        starRatingContainer.setAttribute('data-movie-id', movieId);
        // Reset star selections
        const stars = starRatingContainer.querySelectorAll('.star-interactive');
        stars.forEach(s => s.classList.remove('selected'));
    }

    if (statusText) {
        statusText.innerText = "Click a star to submit your rating.";
        statusText.style.color = 'var(--text-muted)';
    }

    modal.style.display = 'flex';
}

function closeQuickRateModal() {
    const modal = document.getElementById('rating-modal');
    if (modal) {
        modal.style.display = 'none';
    }
}

function initQuickRatingStars() {
    const starRatingContainer = document.getElementById('quick-star-rating');
    const statusText = document.getElementById('quick-rating-status-text');

    if (!starRatingContainer) return;

    const stars = starRatingContainer.querySelectorAll('.star-interactive');
    stars.forEach(star => {
        star.addEventListener('click', () => {
            const ratingValue = parseInt(star.getAttribute('data-value'));
            const movieId = starRatingContainer.getAttribute('data-movie-id');

            // Light up stars
            const sibs = Array.from(starRatingContainer.children);
            sibs.forEach(s => {
                const val = parseInt(s.getAttribute('data-value'));
                if (val <= ratingValue) {
                    s.classList.add('selected');
                } else {
                    s.classList.remove('selected');
                }
            });

            // Post request to rate endpoint
            fetch('/rate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ movie_id: movieId, rating: ratingValue })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    if (statusText) {
                        statusText.innerHTML = `<i class="fas fa-check-circle"></i> Rating saved! (${ratingValue} stars)`;
                        statusText.style.color = '#2ecc71';
                    }
                    // Auto-close modal after 1.2s on success
                    setTimeout(() => {
                        closeQuickRateModal();
                    }, 1200);
                } else {
                    if (statusText) {
                        statusText.innerText = data.message || 'Failed to submit rating.';
                        statusText.style.color = '#e74c3c';
                    }
                }
            })
            .catch(err => {
                console.error('Quick rating submission error:', err);
                if (statusText) {
                    statusText.innerText = 'Server error. Try again.';
                    statusText.style.color = '#e74c3c';
                }
            });
        });
    });
}
