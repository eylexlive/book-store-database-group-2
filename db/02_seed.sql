-- =====================================================================
-- Book Store Database  -  CMPE341 Group 2
-- 02_seed.sql : sample data (at least 3 rows in every table)
-- =====================================================================

-- Passwords are stored as werkzeug hashes (pbkdf2:sha256), never as plain text.
-- Test logins:  admin / admin123      customer / customer123
-- (others: manager / manager123, ayse / ayse123, mehmet / mehmet123)
INSERT INTO user_account (user_id, username, password_hash, full_name, email, phone, address, role, created_at) VALUES
(1, 'admin',    'pbkdf2:sha256:1000000$h3UZlJdtqglq1uQC$083fae7d47af29c7bf3055a1b37cfc1e6ad28458d0fdfdc84e1845e8fb6379a1', 'Admin User',     'admin@bookstore.example',   '+90 000 000 0101', 'Kızılay, Ankara',             'admin',    '2026-09-01 09:00'),
(2, 'manager',  'pbkdf2:sha256:1000000$U0dSLvB6nkfJyhxV$77aa099d9d66b420397d674578610e78c28799a4ea1f5e31dadd47de8b626ec3', 'Store Manager',  'manager@bookstore.example', '+90 000 000 0102', 'Çankaya, Ankara',             'admin',    '2026-09-01 09:30'),
(3, 'customer', 'pbkdf2:sha256:1000000$EABMqBN8VtmQSYwq$019fdd6fa05aff0313eec2359d61c18c56bde8be8b28b5db4b316f028b8977da', 'Test Customer',  'customer@example.com',      '+90 000 000 0103', 'İncek Mah. 12/4, Ankara',     'customer', '2026-09-15 14:20'),
(4, 'ayse',     'pbkdf2:sha256:1000000$H3IFaV9iCGh1XgoI$4150699bc43b4d1c36f60296dbdff76e5b11e353fc9ad297367ee4967fd40d79', 'Ayşe Yılmaz',    'ayse.yilmaz@example.com',   '+90 000 000 0104', 'Bornova, İzmir',              'customer', '2026-09-20 18:05'),
(5, 'mehmet',   'pbkdf2:sha256:1000000$RH1uOXLsY4LSMXUc$933659c8bbc56c3a99b0cd61160f6a0ac603c0396e921c71445631e3c9e5a2db', 'Mehmet Demir',   'mehmet.demir@example.com',  '+90 000 000 0105', 'Kadıköy, İstanbul',           'customer', '2026-10-02 11:45');

INSERT INTO author (author_id, first_name, last_name, nationality, birth_year) VALUES
(1,  'George',        'Orwell',    'British',  1903),
(2,  'Frank',         'Herbert',   'American', 1920),
(3,  'J.R.R.',        'Tolkien',   'British',  1892),
(4,  'Terry',         'Pratchett', 'British',  1948),
(5,  'Neil',          'Gaiman',    'British',  1960),
(6,  'Orhan',         'Pamuk',     'Turkish',  1952),
(7,  'Martin',        'Kleppmann', 'German',   NULL),
(8,  'Yuval Noah',    'Harari',    'Israeli',  1976),
(9,  'Alan',          'Beaulieu',  'American', NULL),
(10, 'Oğuz',          'Atay',      'Turkish',  1934),
(11, 'Ahmet Hamdi',   'Tanpınar',  'Turkish',  1901),
(12, 'Sabahattin',    'Ali',       'Turkish',  1907),
(13, 'Yaşar',         'Kemal',     'Turkish',  1923),
(14, 'Reşat Nuri',    'Güntekin',  'Turkish',  1889),
(15, 'İhsan Oktay',   'Anar',      'Turkish',  1960);

INSERT INTO publisher (publisher_id, name, city, country, email) VALUES
(1, 'Penguin Books',               'London',     'United Kingdom', 'contact@penguin.example'),
(2, 'HarperCollins',               'New York',   'United States',  'info@harpercollins.example'),
(3, 'O''Reilly Media',             'Sebastopol', 'United States',  'orders@oreilly.example'),
(4, 'Yapı Kredi Yayınları',        'İstanbul',   'Türkiye',        'iletisim@yky.example'),
(5, 'İletişim Yayınları',          'İstanbul',   'Türkiye',        'bilgi@iletisim.example'),
(6, 'Dergâh Yayınları',            'İstanbul',   'Türkiye',        'bilgi@dergah.example'),
(7, 'İnkılâp Kitabevi',            'İstanbul',   'Türkiye',        'bilgi@inkilap.example');

INSERT INTO category (category_id, name, description) VALUES
(1, 'Fiction',          'Novels and literary fiction'),
(2, 'Science Fiction',  'Stories about the future, space and technology'),
(3, 'Fantasy',          'Magic, myths and imaginary worlds'),
(4, 'Computer Science', 'Programming, databases and software engineering'),
(5, 'History',          'World history and the history of ideas'),
(6, 'Turkish Classics', 'Classic novels of Turkish literature');

-- Prices are in Turkish lira.
INSERT INTO book (book_id, isbn, title, publication_year, price, stock_quantity, page_count, language,
                  cover_image, publisher_id, category_id) VALUES
(1,  '9780141036144', '1984',                                  1949,   185.00, 40, 336, 'English', 'covers/1984.jpg', 1, 1),
(2,  '9780141036137', 'Animal Farm',                           1945,   120.00, 35, 112, 'English', 'covers/animal-farm.jpg', 1, 1),
(3,  '9780441172719', 'Dune',                                  1965,   340.00, 25, 612, 'English', 'covers/dune.jpg', 1, 2),
(4,  '9780261102217', 'The Hobbit',                            1937,   280.00, 30, 310, 'English', 'covers/the-hobbit.jpg', 2, 3),
(5,  '9780261103573', 'The Fellowship of the Ring',            1954,   360.00, 20, 423, 'English', 'covers/the-fellowship-of-the-ring.jpg', 2, 3),
(6,  '9780060853983', 'Good Omens',                            1990,   295.00, 18, 412, 'English', 'covers/good-omens.jpg', 2, 3),
(7,  '9789750806209', 'Benim Adım Kırmızı',                    1998,   310.00, 22, 472, 'Turkish', 'covers/benim-adim-kirmizi.jpg', 4, 1),
(8,  '9781449373320', 'Designing Data-Intensive Applications', 2017,  1450.00, 12, 616, 'English', 'covers/designing-data-intensive-applications.jpg', 3, 4),
(9,  '9780062316097', 'Sapiens: A Brief History of Humankind', 2014,   420.00, 28, 464, 'English', 'covers/sapiens.jpg', 2, 5),
(10, '9780441104024', 'Children of Dune',                      1976,   325.00, 15, 408, 'English', 'covers/children-of-dune.jpg', 1, 2),
(11, '9781492057611', 'Learning SQL',                          2020,  1180.00, 10, 380, 'English', 'covers/learning-sql.jpg', 3, 4),
(12, '9789754700114', 'Tutunamayanlar',                        1972,   390.00, 16, 724, 'Turkish', 'covers/tutunamayanlar.jpg', 5, 1),
(13, '9789759955854', 'Saatleri Ayarlama Enstitüsü',           1961,   260.00, 24, 382, 'Turkish', 'covers/saatleri-ayarlama-enstitusu.jpg', 6, 6),
(14, '9789753638029', 'Kürk Mantolu Madonna',                  1943,    95.00, 60, 160, 'Turkish', 'covers/kurk-mantolu-madonna.jpg', 4, 6),
(15, '9789750807145', 'İnce Memed',                            1955,   345.00, 14, 436, 'Turkish', 'covers/ince-memed.jpg', 4, 6),
(16, '9789751026767', 'Çalıkuşu',                              1922,   210.00,  8, 541, 'Turkish', 'covers/calikusu.jpg', 7, 6),
(17, '9789754704723', 'Puslu Kıtalar Atlası',                  1995,   240.00, 19, 238, 'Turkish', 'covers/puslu-kitalar-atlasi.jpg', 5, 3);

-- Good Omens (book 6) has two authors: this is why BOOK-AUTHOR is M:N.
INSERT INTO book_author (book_id, author_id) VALUES
(1, 1), (2, 1), (3, 2), (4, 3), (5, 3), (6, 4), (6, 5),
(7, 6), (8, 7), (9, 8), (10, 2), (11, 9),
(12, 10), (13, 11), (14, 12), (15, 13), (16, 14), (17, 15);

-- total_amount = sum of quantity * unit_price of the items below.
INSERT INTO orders (order_id, user_id, order_date, status, shipping_address, total_amount) VALUES
(1, 3, '2026-10-05 10:15', 'delivered', 'İncek Mah. 12/4, Ankara',    865.00),
(2, 4, '2026-10-12 16:40', 'delivered', 'Bornova, İzmir',            2630.00),
(3, 5, '2026-10-20 09:05', 'shipped',   'Kadıköy, İstanbul',          935.00),
(4, 3, '2026-11-02 20:30', 'pending',   'İncek Mah. 12/4, Ankara',    420.00),
(5, 4, '2026-11-10 13:10', 'cancelled', 'Bornova, İzmir',             360.00),
(6, 5, '2026-11-15 08:50', 'pending',   'Kadıköy, İstanbul',          805.00),
(7, 4, '2026-11-18 14:20', 'delivered', 'Bornova, İzmir',             580.00),
(8, 3, '2026-11-21 11:05', 'shipped',   'İncek Mah. 12/4, Ankara',    555.00);

INSERT INTO order_item (order_id, book_id, quantity, unit_price) VALUES
(1, 1,   1,   185.00),
(1, 3,   2,   340.00),
(2, 8,   1,  1450.00),
(2, 11,  1,  1180.00),
(3, 4,   1,   280.00),
(3, 5,   1,   360.00),
(3, 6,   1,   295.00),
(4, 9,   1,   420.00),
(5, 2,   3,   120.00),
(6, 7,   2,   310.00),
(6, 1,   1,   185.00),
(7, 14,  2,    95.00),
(7, 12,  1,   390.00),
(8, 15,  1,   345.00),
(8, 16,  1,   210.00);

-- A review is written only by a user who ordered that book (the app checks it),
-- so every row below has a matching order above, and its date is after that order.
INSERT INTO review (review_id, user_id, book_id, rating, comment, review_date) VALUES
(1, 3, 1,  5, 'A frightening classic. Still relevant today.',            '2026-10-10 19:00'),
(2, 3, 3,  4, 'Great world building, the first 100 pages are slow.',      '2026-10-11 21:30'),
(3, 4, 8,  5, 'The best book about how databases really work.',          '2026-10-18 12:00'),
(4, 4, 11, 4, 'Clear examples, very useful for our database course.',    '2026-10-19 12:20'),
(5, 5, 4,  5, 'I read it in two days. Perfect adventure.',               '2026-10-27 17:45'),
(6, 5, 6,  4, 'Very funny. Two authors, one voice.',                     '2026-10-28 09:10'),
(7, 3, 9,  3, 'Interesting ideas but some chapters are too general.',    '2026-11-08 22:15'),
(8, 5, 7,  4, 'A murder story told by many voices. Slow, but worth it.', '2026-11-19 20:10'),
(9, 5, 1,  5, 'Read it for the second time. Even better.',               '2026-11-17 18:40'),
(10, 5, 5, 5, 'A long road, and I did not want it to end.',              '2026-11-05 21:05'),
(11, 4, 14, 5, 'Kısa ama unutulmaz bir roman. Bir günde bitti.',          '2026-11-20 22:10'),
(12, 4, 12, 4, 'Zor bir kitap ama okuduğuma değdi.',                      '2026-11-22 19:30'),
(13, 3, 15, 5, 'Çukurova bundan güzel anlatılamaz.',                      '2026-11-24 21:45');

-- The rows above were inserted with explicit ids, so the identity sequences
-- still start at 1. Move each sequence to the highest used id; otherwise the
-- first INSERT from the web app would fail with a duplicate key error.
SELECT setval(pg_get_serial_sequence('user_account', 'user_id'),   (SELECT MAX(user_id)      FROM user_account));
SELECT setval(pg_get_serial_sequence('author',       'author_id'), (SELECT MAX(author_id)    FROM author));
SELECT setval(pg_get_serial_sequence('publisher', 'publisher_id'), (SELECT MAX(publisher_id) FROM publisher));
SELECT setval(pg_get_serial_sequence('category',  'category_id'),  (SELECT MAX(category_id)  FROM category));
SELECT setval(pg_get_serial_sequence('book',         'book_id'),   (SELECT MAX(book_id)      FROM book));
SELECT setval(pg_get_serial_sequence('orders',       'order_id'),  (SELECT MAX(order_id)     FROM orders));
SELECT setval(pg_get_serial_sequence('review',       'review_id'), (SELECT MAX(review_id)    FROM review));
