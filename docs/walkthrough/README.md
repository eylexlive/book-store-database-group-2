# How it works

![One order, step by step: browser, Flask, PostgreSQL and back](one-order.png)

Live site: https://bookstore.kahvenikaptin.com · by IP address: http://35.202.102.170

## 1. Application

Each link opens the file with the lines marked.

| Step in the picture | The code |
|---|---|
| 1 · The order form | [`book_detail.html`, lines 62-69](../../app/templates/book_detail.html#L62-L69) |
| 2 · The function behind the button | [`shop.py`, lines 284-351](../../app/shop.py#L284-L351) |
| 2 · The three SQL statements in one transaction | [`shop.py`, lines 304-342](../../app/shop.py#L304-L342) |
| 2 · BEGIN, COMMIT, ROLLBACK | [`db.py`, lines 89-103](../../app/db.py#L89-L103) |
| 3 · The rule that stops an order when the stock is not enough | [`01_schema.sql`, line 49](../../db/01_schema.sql#L49) |
| 4 · The page that is sent back | [`shop.py`, lines 354-374](../../app/shop.py#L354-L374) |

| Also in the application | The code |
|---|---|
| Login | [`auth.py`, lines 84-99](../../app/auth.py#L84-L99) |
| Passwords are stored hashed | [`auth.py`, lines 122-129](../../app/auth.py#L122-L129) |
| Two roles: only an admin opens the admin pages | [`auth.py`, lines 69-79](../../app/auth.py#L69-L79) |
| Insert and update (a review) | [`shop.py`, lines 240-253](../../app/shop.py#L240-L253) |
| Delete (a review) | [`shop.py`, lines 258-269](../../app/shop.py#L258-L269) |

### Tables

- The ER diagram and the tables on the live site: https://bookstore.kahvenikaptin.com/database
- The tables of an order: [`orders` and `order_item`, lines 69-95](../../db/01_schema.sql#L69-L95)
- All nine tables: [`db/01_schema.sql`](../../db/01_schema.sql)

## 2. Deployment and domain

![Deployment and domain, step by step: server, SSH, clone, open by IP, DNS record, open by domain](deployment.png)

| Step in the picture | The file |
|---|---|
| 3 · One command starts the database and the application | [`docker-compose.yml`, lines 5-41](../../docker-compose.yml#L5-L41) |
| 4 · nginx block that also answers for the bare IP address | [`nginx-bookstore.conf`, lines 2-15](../../deploy/nginx-bookstore.conf#L2-L15) |
| 5-6 · nginx block for the domain name, with the HTTPS certificate | [`nginx-bookstore.conf`, lines 16-30](../../deploy/nginx-bookstore.conf#L16-L30) |
| All steps with the commands | [`deploy/`](../../deploy/README.md) |
