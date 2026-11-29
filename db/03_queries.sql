-- =====================================================================
-- Book Store Database  -  CMPE341 Group 2
-- 03_queries.sql : the three report queries of Chapter 5
--
-- This file is NOT run at start-up. Run it by hand with psql, or open the
-- "Reports" page of the web app (admin), which reads this same file.
-- Each query starts with a line beginning with "-- QUERY"; the web app
-- uses that line to split the file, so keep that format.
-- =====================================================================

-- QUERY 1 (JOIN): Order details with customer, book, author and publisher
-- Joins 7 tables. One row per order line and author, so a book with two
-- authors (Good Omens) appears twice. Shows who bought which book, written
-- by whom, published by whom, and the line total.
SELECT o.order_id,
       o.order_date::date                  AS order_date,
       o.status,
       u.full_name                         AS customer,
       b.title                             AS book,
       a.first_name || ' ' || a.last_name  AS author,
       p.name                              AS publisher,
       oi.quantity,
       oi.unit_price,
       oi.quantity * oi.unit_price         AS line_total
FROM orders o
JOIN user_account u ON u.user_id      = o.user_id
JOIN order_item oi  ON oi.order_id    = o.order_id
JOIN book b         ON b.book_id      = oi.book_id
JOIN book_author ba ON ba.book_id     = b.book_id
JOIN author a       ON a.author_id    = ba.author_id
JOIN publisher p    ON p.publisher_id = b.publisher_id
ORDER BY o.order_id, b.title, a.last_name;

-- QUERY 2 (GROUP BY + ORDER BY): Sales per category
-- Cancelled orders are not counted. For every category: number of different
-- orders, copies sold, revenue and the average unit price of its order
-- lines (each line counts once, whatever its quantity). HAVING keeps only
-- categories that sold at least 2 copies; best-selling category first.
SELECT c.name                                 AS category,
       COUNT(DISTINCT o.order_id)             AS order_count,
       SUM(oi.quantity)                       AS copies_sold,
       SUM(oi.quantity * oi.unit_price)       AS revenue,
       ROUND(AVG(oi.unit_price), 2)           AS avg_unit_price
FROM category c
JOIN book b        ON b.category_id = c.category_id
JOIN order_item oi ON oi.book_id    = b.book_id
JOIN orders o      ON o.order_id    = oi.order_id
WHERE o.status != 'cancelled'
GROUP BY c.category_id, c.name
HAVING SUM(oi.quantity) >= 2
ORDER BY revenue DESC, c.name;

-- QUERY 3 (SUBQUERY): Books more expensive than the average book price
-- The subquery in WHERE runs first and returns one value: the average
-- price of all books. The outer query then keeps the books whose price
-- is above that value; most expensive book first.
SELECT b.title,
       c.name  AS category,
       b.price
FROM book b
JOIN category c ON c.category_id = b.category_id
WHERE b.price > (SELECT AVG(price)
                 FROM book)
ORDER BY b.price DESC;
