# Deployment

How the live site was put on the internet. The steps follow Chapter 7 of the
project guidelines: get a server, set it up, open the app to the internet,
then connect a domain.

| | |
|---|---|
| By IP address | http://35.202.102.170 |
| By domain     | https://bookstore.kahvenikaptin.com |

![Deployment diagram](../docs/diagrams/deployment.png)

## 1. The server

A virtual machine on Google Cloud (Compute Engine):

| Setting    | Value |
|------------|-------|
| Machine    | `e2-micro`, zone `us-central1-a` |
| System     | Ubuntu 24.04 LTS, 30 GB disk |
| IP address | `35.202.102.170`, reserved as a static address so it does not change |
| Firewall   | ports 22 (SSH), 80 (HTTP) and 443 (HTTPS) are open; everything else is closed |

The machine has 1 GB of memory, so a 1 GB swap file was added.

## 2. Software and the project

Connect with SSH, install the software, clone the repository:

```bash
sudo apt update
sudo apt install docker.io docker-compose-v2 nginx certbot

cd /opt
sudo git clone https://github.com/eylexlive/book-store-database-group-2.git
cd book-store-database-group-2
```

Create the `.env` file on the server (it is not in the repository, because it
holds the real password and secret key):

```text
POSTGRES_PASSWORD=<long random value>
SECRET_KEY=<long random value>
WEB_PORT=127.0.0.1:8090
```

`WEB_PORT=127.0.0.1:8090` publishes the web container only on the server
itself. From outside, the only way in is through nginx.

Start the two containers (`db` and `web`), the same command as on any computer:

```bash
sudo docker compose up -d --build
```

## 3. Opening the app to the internet

nginx listens on port 80 and passes every request to the web container on
`127.0.0.1:8090`. The file is [`nginx-bookstore.conf`](nginx-bookstore.conf),
a copy of the one on the server.

```bash
sudo cp deploy/nginx-bookstore.conf /etc/nginx/sites-available/bookstore
sudo ln -s /etc/nginx/sites-available/bookstore /etc/nginx/sites-enabled/bookstore
sudo nginx -t
sudo systemctl reload nginx
```

The first `server` block in that file is the `default_server` for port 80.
That is why the site opens when the IP address is typed in a browser.

Path of one request:

```text
browser -> port 80 or 443 -> nginx -> 127.0.0.1:8090 -> web container (Flask) -> db container (PostgreSQL)
```

## 4. Domain

The domain `kahvenikaptin.com` is managed in Cloudflare. One DNS record was
added for this project:

| Type | Name        | Value            |
|------|-------------|------------------|
| A    | `bookstore` | `35.202.102.170` |

The record is proxied: a visitor connects to Cloudflare over HTTPS, and
Cloudflare connects to nginx on port 443 of the server.

For HTTPS the server needs a certificate for that name. It comes from
Let's Encrypt, requested with certbot:

```bash
sudo mkdir -p /var/www/acme
sudo certbot certonly --webroot -w /var/www/acme -d bookstore.kahvenikaptin.com
```

Let's Encrypt checks that we own the domain by asking for a file under
`/.well-known/acme-challenge/`. The port 80 block of the nginx file serves
that folder from `/var/www/acme`. The second `server` block (port 443) uses
the certificate. A cron job runs `certbot renew` every Monday at 04:00, so the
certificate is renewed before it expires.

## 5. Updating and resetting

After a new commit on GitHub:

```bash
cd /opt/book-store-database-group-2
sudo git pull
sudo docker compose up -d --build
```

To bring the database back to the sample data (this deletes all orders and
users created on the site):

```bash
sudo docker compose down -v
sudo docker compose up -d --build
```
