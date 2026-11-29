# Query results and table descriptions

Everything below is real output, captured with `psql` from the running
`db` container right after a fresh start (`docker compose down -v && docker compose up`),
so it shows the database exactly as created by `db/01_schema.sql` and `db/02_seed.sql`.

PostgreSQL version: `17.12 (Debian 17.12-1.pgdg13+1)`

## 1. The three report queries (`db/03_queries.sql`)

### Query 1 (JOIN): Order details with customer, book, author and publisher

```sql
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
```

Result:

```
 order_id | order_date |  status   |   customer    |                 book                  |       author        |      publisher       | quantity | unit_price | line_total 
----------+------------+-----------+---------------+---------------------------------------+---------------------+----------------------+----------+------------+------------
        1 | 2026-10-05 | delivered | Test Customer | 1984                                  | George Orwell       | Penguin Books        |        1 |     185.00 |     185.00
        1 | 2026-10-05 | delivered | Test Customer | Dune                                  | Frank Herbert       | Penguin Books        |        2 |     340.00 |     680.00
        2 | 2026-10-12 | delivered | Ayşe Yılmaz   | Designing Data-Intensive Applications | Martin Kleppmann    | O'Reilly Media       |        1 |    1450.00 |    1450.00
        2 | 2026-10-12 | delivered | Ayşe Yılmaz   | Learning SQL                          | Alan Beaulieu       | O'Reilly Media       |        1 |    1180.00 |    1180.00
        3 | 2026-10-20 | shipped   | Mehmet Demir  | Good Omens                            | Neil Gaiman         | HarperCollins        |        1 |     295.00 |     295.00
        3 | 2026-10-20 | shipped   | Mehmet Demir  | Good Omens                            | Terry Pratchett     | HarperCollins        |        1 |     295.00 |     295.00
        3 | 2026-10-20 | shipped   | Mehmet Demir  | The Fellowship of the Ring            | J.R.R. Tolkien      | HarperCollins        |        1 |     360.00 |     360.00
        3 | 2026-10-20 | shipped   | Mehmet Demir  | The Hobbit                            | J.R.R. Tolkien      | HarperCollins        |        1 |     280.00 |     280.00
        4 | 2026-11-02 | pending   | Test Customer | Sapiens: A Brief History of Humankind | Yuval Noah Harari   | HarperCollins        |        1 |     420.00 |     420.00
        5 | 2026-11-10 | cancelled | Ayşe Yılmaz   | Animal Farm                           | George Orwell       | Penguin Books        |        3 |     120.00 |     360.00
        6 | 2026-11-15 | pending   | Mehmet Demir  | 1984                                  | George Orwell       | Penguin Books        |        1 |     185.00 |     185.00
        6 | 2026-11-15 | pending   | Mehmet Demir  | Benim Adım Kırmızı                    | Orhan Pamuk         | Yapı Kredi Yayınları |        2 |     310.00 |     620.00
        7 | 2026-11-18 | delivered | Ayşe Yılmaz   | Kürk Mantolu Madonna                  | Sabahattin Ali      | Yapı Kredi Yayınları |        2 |      95.00 |     190.00
        7 | 2026-11-18 | delivered | Ayşe Yılmaz   | Tutunamayanlar                        | Oğuz Atay           | İletişim Yayınları   |        1 |     390.00 |     390.00
        8 | 2026-11-21 | shipped   | Test Customer | Çalıkuşu                              | Reşat Nuri Güntekin | İnkılâp Kitabevi     |        1 |     210.00 |     210.00
        8 | 2026-11-21 | shipped   | Test Customer | İnce Memed                            | Yaşar Kemal         | Yapı Kredi Yayınları |        1 |     345.00 |     345.00
(16 rows)

```

### Query 2 (GROUP BY + ORDER BY): Sales per category

```sql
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
```

Result:

```
     category     | order_count | copies_sold | revenue | avg_unit_price 
------------------+-------------+-------------+---------+----------------
 Computer Science |           1 |           2 | 2630.00 |        1315.00
 Fiction          |           3 |           5 | 1380.00 |         267.50
 Fantasy          |           1 |           3 |  935.00 |         311.67
 Turkish Classics |           2 |           4 |  745.00 |         216.67
 Science Fiction  |           1 |           2 |  680.00 |         340.00
(5 rows)

```

### Query 3 (SUBQUERY): Books more expensive than the average book price

```sql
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
```

Result:

```
                 title                 |     category     |  price  
---------------------------------------+------------------+---------
 Designing Data-Intensive Applications | Computer Science | 1450.00
 Learning SQL                          | Computer Science | 1180.00
 Sapiens: A Brief History of Humankind | History          |  420.00
(3 rows)

```

## 2. Row count per table

```sql
SELECT 'user_account' AS table_name, count(*) FROM user_account
UNION ALL SELECT 'author',      count(*) FROM author
UNION ALL SELECT 'publisher',   count(*) FROM publisher
UNION ALL SELECT 'category',    count(*) FROM category
UNION ALL SELECT 'book',        count(*) FROM book
UNION ALL SELECT 'book_author', count(*) FROM book_author
UNION ALL SELECT 'orders',      count(*) FROM orders
UNION ALL SELECT 'order_item',  count(*) FROM order_item
UNION ALL SELECT 'review',      count(*) FROM review;
```

```
  table_name  | count 
--------------+-------
 user_account |     5
 author       |    15
 publisher    |     7
 category     |     6
 book         |    17
 book_author  |    18
 orders       |     8
 order_item   |    15
 review       |    13
(9 rows)

```

## 3. Table descriptions (`\d table_name` in psql)

List of tables (`\dt`):

```
             List of relations
 Schema |     Name     | Type  |   Owner   
--------+--------------+-------+-----------
 public | author       | table | bookstore
 public | book         | table | bookstore
 public | book_author  | table | bookstore
 public | category     | table | bookstore
 public | order_item   | table | bookstore
 public | orders       | table | bookstore
 public | publisher    | table | bookstore
 public | review       | table | bookstore
 public | user_account | table | bookstore
(9 rows)

```

### user_account

```
                                      Table "public.user_account"
    Column     |            Type             | Collation | Nullable |             Default              
---------------+-----------------------------+-----------+----------+----------------------------------
 user_id       | integer                     |           | not null | generated by default as identity
 username      | character varying(50)       |           | not null | 
 password_hash | character varying(255)      |           | not null | 
 full_name     | character varying(100)      |           | not null | 
 email         | character varying(100)      |           | not null | 
 phone         | character varying(20)       |           |          | 
 address       | character varying(255)      |           |          | 
 role          | character varying(10)       |           | not null | 'customer'::character varying
 created_at    | timestamp without time zone |           | not null | CURRENT_TIMESTAMP
Indexes:
    "user_account_pkey" PRIMARY KEY, btree (user_id)
    "user_account_email_key" UNIQUE CONSTRAINT, btree (email)
    "user_account_username_key" UNIQUE CONSTRAINT, btree (username)
Check constraints:
    "user_account_role_check" CHECK (role::text = ANY (ARRAY['admin'::character varying, 'customer'::character varying]::text[]))
Referenced by:
    TABLE "orders" CONSTRAINT "orders_user_id_fkey" FOREIGN KEY (user_id) REFERENCES user_account(user_id) ON DELETE RESTRICT
    TABLE "review" CONSTRAINT "review_user_id_fkey" FOREIGN KEY (user_id) REFERENCES user_account(user_id) ON DELETE CASCADE

```

### author

```
                                     Table "public.author"
   Column    |         Type          | Collation | Nullable |             Default              
-------------+-----------------------+-----------+----------+----------------------------------
 author_id   | integer               |           | not null | generated by default as identity
 first_name  | character varying(50) |           | not null | 
 last_name   | character varying(50) |           | not null | 
 nationality | character varying(50) |           |          | 
 birth_year  | integer               |           |          | 
Indexes:
    "author_pkey" PRIMARY KEY, btree (author_id)
Check constraints:
    "author_birth_year_check" CHECK (birth_year >= 1000 AND birth_year <= 2100)
Referenced by:
    TABLE "book_author" CONSTRAINT "book_author_author_id_fkey" FOREIGN KEY (author_id) REFERENCES author(author_id) ON DELETE CASCADE

```

### publisher

```
                                    Table "public.publisher"
    Column    |          Type          | Collation | Nullable |             Default              
--------------+------------------------+-----------+----------+----------------------------------
 publisher_id | integer                |           | not null | generated by default as identity
 name         | character varying(100) |           | not null | 
 city         | character varying(50)  |           |          | 
 country      | character varying(50)  |           |          | 
 email        | character varying(100) |           |          | 
Indexes:
    "publisher_pkey" PRIMARY KEY, btree (publisher_id)
    "publisher_name_key" UNIQUE CONSTRAINT, btree (name)
Referenced by:
    TABLE "book" CONSTRAINT "book_publisher_id_fkey" FOREIGN KEY (publisher_id) REFERENCES publisher(publisher_id) ON DELETE RESTRICT

```

### category

```
                                    Table "public.category"
   Column    |          Type          | Collation | Nullable |             Default              
-------------+------------------------+-----------+----------+----------------------------------
 category_id | integer                |           | not null | generated by default as identity
 name        | character varying(50)  |           | not null | 
 description | character varying(255) |           |          | 
Indexes:
    "category_pkey" PRIMARY KEY, btree (category_id)
    "category_name_key" UNIQUE CONSTRAINT, btree (name)
Referenced by:
    TABLE "book" CONSTRAINT "book_category_id_fkey" FOREIGN KEY (category_id) REFERENCES category(category_id) ON DELETE RESTRICT

```

### book

```
                                         Table "public.book"
      Column      |          Type          | Collation | Nullable |             Default              
------------------+------------------------+-----------+----------+----------------------------------
 book_id          | integer                |           | not null | generated by default as identity
 isbn             | character varying(13)  |           | not null | 
 title            | character varying(200) |           | not null | 
 publication_year | integer                |           |          | 
 price            | numeric(8,2)           |           | not null | 
 stock_quantity   | integer                |           | not null | 0
 page_count       | integer                |           |          | 
 language         | character varying(30)  |           | not null | 'English'::character varying
 cover_image      | character varying(100) |           |          | 
 publisher_id     | integer                |           | not null | 
 category_id      | integer                |           | not null | 
Indexes:
    "book_pkey" PRIMARY KEY, btree (book_id)
    "book_isbn_key" UNIQUE CONSTRAINT, btree (isbn)
Check constraints:
    "book_page_count_check" CHECK (page_count > 0)
    "book_price_check" CHECK (price > 0::numeric)
    "book_stock_quantity_check" CHECK (stock_quantity >= 0)
Foreign-key constraints:
    "book_category_id_fkey" FOREIGN KEY (category_id) REFERENCES category(category_id) ON DELETE RESTRICT
    "book_publisher_id_fkey" FOREIGN KEY (publisher_id) REFERENCES publisher(publisher_id) ON DELETE RESTRICT
Referenced by:
    TABLE "book_author" CONSTRAINT "book_author_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE CASCADE
    TABLE "order_item" CONSTRAINT "order_item_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE RESTRICT
    TABLE "review" CONSTRAINT "review_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE CASCADE

```

### book_author

```
              Table "public.book_author"
  Column   |  Type   | Collation | Nullable | Default 
-----------+---------+-----------+----------+---------
 book_id   | integer |           | not null | 
 author_id | integer |           | not null | 
Indexes:
    "book_author_pkey" PRIMARY KEY, btree (book_id, author_id)
Foreign-key constraints:
    "book_author_author_id_fkey" FOREIGN KEY (author_id) REFERENCES author(author_id) ON DELETE CASCADE
    "book_author_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE CASCADE

```

### orders

```
                                          Table "public.orders"
      Column      |            Type             | Collation | Nullable |             Default              
------------------+-----------------------------+-----------+----------+----------------------------------
 order_id         | integer                     |           | not null | generated by default as identity
 user_id          | integer                     |           | not null | 
 order_date       | timestamp without time zone |           | not null | CURRENT_TIMESTAMP
 status           | character varying(10)       |           | not null | 'pending'::character varying
 shipping_address | character varying(255)      |           | not null | 
 total_amount     | numeric(10,2)               |           | not null | 
Indexes:
    "orders_pkey" PRIMARY KEY, btree (order_id)
Check constraints:
    "orders_status_check" CHECK (status::text = ANY (ARRAY['pending'::character varying, 'shipped'::character varying, 'delivered'::character varying, 'cancelled'::character varying]::text[]))
    "orders_total_amount_check" CHECK (total_amount >= 0::numeric)
Foreign-key constraints:
    "orders_user_id_fkey" FOREIGN KEY (user_id) REFERENCES user_account(user_id) ON DELETE RESTRICT
Referenced by:
    TABLE "order_item" CONSTRAINT "order_item_order_id_fkey" FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE

```

### order_item

```
                 Table "public.order_item"
   Column   |     Type     | Collation | Nullable | Default 
------------+--------------+-----------+----------+---------
 order_id   | integer      |           | not null | 
 book_id    | integer      |           | not null | 
 quantity   | integer      |           | not null | 
 unit_price | numeric(8,2) |           | not null | 
Indexes:
    "order_item_pkey" PRIMARY KEY, btree (order_id, book_id)
Check constraints:
    "order_item_quantity_check" CHECK (quantity > 0)
    "order_item_unit_price_check" CHECK (unit_price > 0::numeric)
Foreign-key constraints:
    "order_item_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE RESTRICT
    "order_item_order_id_fkey" FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE

```

### review

```
                                        Table "public.review"
   Column    |            Type             | Collation | Nullable |             Default              
-------------+-----------------------------+-----------+----------+----------------------------------
 review_id   | integer                     |           | not null | generated by default as identity
 user_id     | integer                     |           | not null | 
 book_id     | integer                     |           | not null | 
 rating      | integer                     |           | not null | 
 comment     | text                        |           |          | 
 review_date | timestamp without time zone |           | not null | CURRENT_TIMESTAMP
Indexes:
    "review_pkey" PRIMARY KEY, btree (review_id)
    "review_user_id_book_id_key" UNIQUE CONSTRAINT, btree (user_id, book_id)
Check constraints:
    "review_rating_check" CHECK (rating >= 1 AND rating <= 5)
Foreign-key constraints:
    "review_book_id_fkey" FOREIGN KEY (book_id) REFERENCES book(book_id) ON DELETE CASCADE
    "review_user_id_fkey" FOREIGN KEY (user_id) REFERENCES user_account(user_id) ON DELETE CASCADE

```
