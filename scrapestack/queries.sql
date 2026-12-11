-- name: books_per_category
SELECT category, COUNT(*) AS books, ROUND(AVG(price), 2) AS avg_price, ROUND(AVG(rating), 2) AS avg_rating
FROM books GROUP BY category ORDER BY books DESC LIMIT 10;

-- name: best_value_books
SELECT title, category, price, rating, stock
FROM books WHERE rating = 5 AND stock > 0 ORDER BY price ASC LIMIT 10;

-- name: price_bands
SELECT price_band, COUNT(*) AS books FROM books GROUP BY price_band ORDER BY MIN(price);

-- name: top_tags
SELECT tag, COUNT(*) AS quotes FROM quote_tags GROUP BY tag ORDER BY quotes DESC, tag LIMIT 10;

-- name: top_authors
SELECT author, COUNT(*) AS quotes, ROUND(AVG(word_count), 1) AS avg_words
FROM quotes GROUP BY author ORDER BY quotes DESC, author LIMIT 10;
