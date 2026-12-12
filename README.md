<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/readme/logo-dark.png">
    <img src="docs/readme/logo-light.png" alt="Book Store logo: an open book with a bookmark" width="290">
  </picture>
</p>

<h1 align="center">Book Store Database - Group 2</h1>

<p align="center">
  Term project for CMPE341 Database Design and Management, Atılım University, 2026-2027 Fall.
</p>

<p align="center">
  <a href="https://github.com/eylexlive/book-store-database-group-2/actions/workflows/ci.yml"><img src="https://github.com/eylexlive/book-store-database-group-2/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="#the-database"><img src="https://img.shields.io/badge/PostgreSQL-17-1658c8?style=flat&labelColor=132a5c&logo=postgresql&logoColor=white" alt="PostgreSQL 17"></a>
  <a href="#project-structure"><img src="https://img.shields.io/badge/Python-Flask-1658c8?style=flat&labelColor=132a5c&logo=python&logoColor=white" alt="Python and Flask"></a>
  <a href="#run-it"><img src="https://img.shields.io/badge/Docker-Compose-1658c8?style=flat&labelColor=132a5c&logo=docker&logoColor=white" alt="Docker Compose"></a>
  <a href="https://bookstore.kahvenikaptin.com"><img src="https://img.shields.io/badge/live%20site-online-f5b01e?style=flat&labelColor=132a5c" alt="Live site"></a>
</p>

<p align="center">
  <a href="#run-it">Run it</a> · <a href="#test-users">Test users</a> · <a href="#start-stop-reset">Start, stop, reset</a> · <a href="#what-to-try">What to try</a> · <a href="#the-database">The database</a> · <a href="#project-structure">Project structure</a> · <a href="#configuration">Configuration</a> · <a href="#how-it-works">How it works</a> · <a href="#deployment">Deployment</a>
</p>

An online book store. Customers register, browse books, place orders and review
the books they ordered. Admins manage the catalog, the orders and the users.
The database is PostgreSQL 17 with 9 tables. The web application is written in
Python with Flask. Every query is hand-written SQL sent with psycopg 3; there is
no ORM and no JavaScript.

<p align="center">
  <a href="https://bookstore.kahvenikaptin.com"><img src="docs/readme/home.jpg" alt="Home page of the book store: search, new arrivals banner, best sellers, categories and the first shelf of books" width="860"></a>
</p>

## Run it

Only Docker with Docker Compose is needed.

```bash
git clone https://github.com/eylexlive/book-store-database-group-2.git
cd book-store-database-group-2
docker compose up
```

Then open **http://localhost:8080**

The same application is online at **https://bookstore.kahvenikaptin.com** and, by the IP address of the server, at **http://35.202.102.170**

## Test users

| Role     | Username   | Password      |
|----------|------------|---------------|
| Admin    | `admin`    | `admin123`    |
| Customer | `customer` | `customer123` |

- **Customer:** browse and search books, place orders, see and cancel own pending orders, add, edit and delete own reviews.
- **Admin:** everything a customer can do, plus the Back office: insert, update and delete books, authors, publishers and categories; see all orders and change their status; change user roles and delete users; the Reports page.

The sample data has three more users: `manager` (admin), `ayse` and `mehmet`
(customers). Their passwords follow the same pattern, username + `123`.

Accounts created on the Register page are always customers. The database stores
only a hash of each password (`password_hash` column, PBKDF2-SHA256 from
`werkzeug.security`). The role is checked on the server for every request
(`login_required` and `admin_required` in `app/auth.py`); a customer who opens
an `/admin/` address gets a 403 page.

## Start, stop, reset

`docker compose up` starts two containers:

- `db`: PostgreSQL 17. On the first start it creates the tables (`db/01_schema.sql`) and loads the sample data (`db/02_seed.sql`).
- `web`: the Flask application. It waits until the database is ready.

If port 8080 is busy on your computer: `WEB_PORT=8081 docker compose up`, then open http://localhost:8081.

Stop with `Ctrl+C`, or `docker compose down` from another terminal. The data stays in a Docker volume.

To go back to the sample data:

```bash
docker compose down -v     # removes the containers and both volumes (database, uploaded covers)
docker compose up          # tables and sample data are created again
```

## What to try

**As a customer** (`customer`):

1. Search for a book or choose a category, then open a book.
2. Place an order with quantity 1. The order appears under "My orders" and the stock of the book goes down.
3. Open "SQL behind this page" at the bottom of the page. It shows `BEGIN`, the `SELECT ... FOR UPDATE` that locks your account row and the check of your last order number (so a double click places only one order), the two `INSERT` statements, the `UPDATE` of the stock and `COMMIT`.
4. Order the same book again, this time with a quantity larger than the stock shown. The `CHECK (stock_quantity >= 0)` rule of the `book` table refuses the stock update. The list now ends with `ROLLBACK`, and the order that was inserted a moment before is gone.
5. Write a review for a book you ordered (for example *Çalıkuşu*), edit it, delete it. A book you did not order cannot be reviewed.
6. Cancel a pending order under "My orders". The copies go back to stock.

**As an admin** (`admin`, link "Back office" at the top):

1. Books: add a book (insert), edit it (update), delete it (delete). A book needs at least one author, otherwise it is not saved.
2. Try to delete a book that was sold, for example *1984*. The foreign key in `order_item` (`ON DELETE RESTRICT`) refuses it. *Children of Dune* has no orders in the sample data and can be deleted.
3. Authors, Publishers, Categories: the same three operations. A publisher or category that still has books cannot be deleted. An author who is the only author of a book cannot be deleted.
4. Orders: change the status of an order. Setting it to cancelled puts the copies back in stock.
5. Users: change a role, delete a user. A user who has orders cannot be deleted, so register a new account first and delete that one.
6. Reports: the three queries of `db/03_queries.sql` with their results, read from that file and run live.

**The three report queries:**

| # | Requirement | What it shows |
|---|-------------|---------------|
| 1 | Join | Order details with customer, book, author and publisher (7 tables) |
| 2 | GROUP BY and ORDER BY | Sales per category, with HAVING |
| 3 | Subquery | Books more expensive than the average book price |

**SQL behind this page.** Every page lists at its bottom the SQL statements
that built it, with the `%s` placeholders and the values that were sent for
them. After a form, the statements of that action are listed too. "Show on the
page" marks the part of the page that a statement builds, and "Step by step"
explains the statement clause by clause.

<p align="center">
  <img src="docs/readme/sql-behind-this-page.png" alt="The SQL behind this page section of the home page, with the Step by step box open at the SELECT clause" width="760">
  <br>
  <sub>"SQL behind this page" on the home page, with "Step by step" open for the first statement.</sub>
</p>

**Database page** (`/database`, no login needed): the ER diagram, the relational
schema, the mapping from the diagram to the tables, and the number of rows in
each table at that moment.

## The database

7 entities and 2 tables for the many-to-many relationships, 9 tables in total.

| Table          | Rows in sample data | Purpose |
|----------------|---------------------|---------|
| `user_account` | 5  | admins and customers: login data and role |
| `author`       | 15 | authors |
| `publisher`    | 7  | publishers |
| `category`     | 6  | book categories |
| `book`         | 17 | books; each has one publisher and one category |
| `book_author`  | 18 | M:N between book and author |
| `orders`       | 8  | customer orders (`order` is a reserved word in SQL) |
| `order_item`   | 15 | M:N between orders and book, with quantity and unit price |
| `review`       | 13 | one rating and comment per user per book |

The schema, the sample data and the queries are in `db/`. The psql output of the
queries, the row counts and the table descriptions are in
[`docs/query-results.md`](docs/query-results.md). The relational schema is in
[`docs/diagrams/relational-schema.png`](docs/diagrams/relational-schema.png).

<p align="center">
  <img src="docs/diagrams/er-diagram.png" alt="ER diagram of the book store database" width="600">
  <br>
  <sub>ER diagram. The SVG version is in <a href="docs/diagrams/er-diagram.svg">docs/diagrams</a>.</sub>
</p>

To look inside the running database, or to run the three queries with psql:

```bash
docker compose exec db psql -U bookstore -d bookstore
docker compose exec -T db psql -U bookstore -d bookstore < db/03_queries.sql
```

## Project structure

```text
db/
  01_schema.sql       CREATE TABLE statements with all constraints
  02_seed.sql         sample data (INSERT statements)
  03_queries.sql      the three report queries
app/
  app.py              creates the Flask app; error pages; keeps the SQL of a form for the next page
  db.py               database connection, query helpers, transaction()
  auth.py             login, logout, register, login_required, admin_required, CSRF token
  shop.py             customer pages: books, book detail, reviews, orders, Database page
  admin.py            admin pages: catalog, orders, users, reports
  explain.py          cuts an SQL statement into its clauses for "Step by step"
  templates/          HTML pages (Jinja2); templates/admin/ for the admin pages
  static/style.css    the only stylesheet
  static/covers/      cover pictures of the sample books
  static/diagrams/    the diagrams shown on the Database page
  static/img/         photos used on the login and error pages
  static/uploads/     cover pictures added in the admin book form (a Docker volume)
docs/
  query-results.md    real psql output: the three queries, row counts, table descriptions
  diagrams/           ER diagram, relational schema, architecture and deployment diagrams (SVG and PNG)
  diagrams/src/       the Python scripts that draw the diagrams
  walkthrough/        one page: how an order works, deployment, domain
requirements.txt      Python packages: Flask, psycopg, gunicorn
deploy/
  README.md           how the live site was deployed, step by step
  nginx-bookstore.conf  the nginx file used on the server
Dockerfile            image of the web application
docker-compose.yml    starts db and web
.env.example          the optional settings below
```

## Configuration

`docker compose up` works without any configuration. To change a value, copy
`.env.example` to `.env` and edit it.

| Variable            | Default                    | Meaning |
|---------------------|----------------------------|---------|
| `POSTGRES_PASSWORD` | `bookstore`                | password of the `bookstore` database user; applied only when the database volume is created |
| `SECRET_KEY`        | `dev-secret-key-change-me` | signs the Flask session cookie |
| `WEB_PORT`          | `8080`                     | port on the host where the web application is published |

The default password and secret key are public in this repository. They are
meant for running the project on your own computer. On a server both must be
replaced with long random values. The database port is not published to the
host; only the `web` container reaches it.

## How it works

[`docs/walkthrough/`](docs/walkthrough/README.md) shows on one page what happens
when a customer places an order, how the site was deployed and how the domain
was connected.

## Deployment

The live site runs on a Linux server. The repository is cloned there and
Docker Compose starts the same two containers as on any other computer. nginx
on the server works as a reverse proxy in front of the `web` container. The
domain is connected to the server through Cloudflare, and the site is served
over HTTPS.

The steps and the nginx file are in [`deploy/`](deploy/README.md).

## Group and course

Group 2: Umut Emre Erarslan (group leader), Furkan Taha Emrecan, Selim Uzunkök, Kerem Yıldırım.

Course: CMPE341, Atılım University. Instructor: Lecturer Dr. Ercüment Aydın.

## Note on images

The cover illustrations of the books and the photo on the login page were
generated with an AI image tool for this project. They are not the real covers
of the books.
