#!/usr/bin/env bash
# Checks that the running Book Store works: database, report queries, web app,
# login and roles, and the order transaction. Used by .github/workflows/ci.yml.
#
# Start the containers first (docker compose up -d --build), then run:
#   bash tests/ci_checks.sh
# Settings (the defaults fit docker compose without a .env file):
#   BASE_URL  address of the web app
#   PSQL      command that runs psql inside the db container
# The script stops at the first failed check (exit code 1).

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8080}"
PSQL="${PSQL:-docker compose exec -T db psql -U bookstore -d bookstore}"

TMP="$(mktemp -d)"            # cookie jars and downloaded pages
trap 'rm -rf "$TMP"' EXIT

ok()   { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; exit 1; }

# Run one SQL statement and print the result without headers (-tA).
sql() { $PSQL -v ON_ERROR_STOP=1 -tAq -c "$1"; }

# Expect two values to be equal: expect <name> <expected> <actual>
expect() {
  if [ "$2" = "$3" ]; then ok "$1"; else fail "$1 (expected $2, got $3)"; fi
}

# HTTP status of a GET, with a cookie jar. Redirects are NOT followed.
status() { curl -s -o /dev/null -w '%{http_code}' -b "$TMP/$1" -c "$TMP/$1" "$BASE_URL$2"; }

# Read the hidden csrf_token from a page (the first one on the page).
csrf_from() {
  curl -s -b "$TMP/$1" -c "$TMP/$1" "$BASE_URL$2" \
    | grep -o 'name="csrf_token" value="[^"]*"' | head -n 1 | cut -d'"' -f4
}

# Read the hidden last_order_id of the order form on a book page.
last_order_from() {
  curl -s -b "$TMP/$1" -c "$TMP/$1" "$BASE_URL$2" \
    | grep -o 'name="last_order_id" value="[^"]*"' | cut -d'"' -f4
}

# POST a form with the cookie jar; prints "<status> <redirect address>".
post() {
  local jar="$1" path="$2"; shift 2
  curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -b "$TMP/$jar" -c "$TMP/$jar" "$@" "$BASE_URL$path"
}

# Log in: GET /login for the CSRF token, then POST the form. Success = 302.
login() {
  local jar="$1" user="$2" password="$3" token result
  token="$(csrf_from "$jar" /login)"
  result="$(post "$jar" /login --data-urlencode "csrf_token=$token" \
            --data-urlencode "username=$user" --data-urlencode "password=$password")"
  [ "${result%% *}" = "302" ] || fail "login as $user (got $result)"
  ok "login as $user works"
}

# ---------------------------------------------------------------- 1. start-up
echo "== 1. Containers"
for i in $(seq 1 30); do                      # wait at most about 60 seconds
  [ "$(status anon /)" = "200" ] && break
  [ "$i" = "30" ] && fail "web app answers on $BASE_URL"
  sleep 2
done
ok "web app answers on $BASE_URL (home page 200)"
expect "database answers" "1" "$(sql 'SELECT 1')"

# ------------------------------------------------- 2. schema and seed data
echo "== 2. Tables and sample data"
for pair in user_account:5 author:15 publisher:7 category:6 book:17 \
            book_author:18 orders:8 order_item:15 review:13; do
  table="${pair%%:*}"; rows="${pair##*:}"
  expect "table $table has $rows rows" "$rows" "$(sql "SELECT COUNT(*) FROM $table")"
done

# --------------------------------------------------- 3. the report queries
echo "== 3. Report queries (db/03_queries.sql)"
n=1
for rows in 16 5 3; do
  # Take the lines of query n (from its "-- QUERY n" line to the next one)
  # and count the rows it returns.
  got="$(awk -v n="$n" '/^-- QUERY/ { q++ } q == n' db/03_queries.sql \
         | $PSQL -v ON_ERROR_STOP=1 -tAq | grep -c . || true)"
  expect "query $n returns $rows rows" "$rows" "$got"
  n=$((n + 1))
done

# ------------------------------------------------ 4. login, roles, passwords
echo "== 4. Web app, login and roles"
result="$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$BASE_URL/admin/")"
case "$result" in
  "302 "*/login) ok "anonymous visitor on /admin/ is sent to /login" ;;
  *) fail "anonymous visitor on /admin/ is sent to /login (got $result)" ;;
esac

login customer customer customer123
expect "customer on /admin/ gets 403" "403" "$(status customer /admin/)"

login admin admin admin123
expect "admin on /admin/ gets 200" "200" "$(status admin /admin/)"

expect "no password is stored as plain text" "0" "$(sql "SELECT COUNT(*) FROM user_account
  WHERE password_hash = username || '123' OR password_hash IN ('admin123', 'customer123')")"
expect "every password is a pbkdf2:sha256 hash" "0" "$(sql "SELECT COUNT(*) FROM user_account
  WHERE password_hash NOT LIKE 'pbkdf2:sha256:%'")"

# ----------------------------------------------- 5. the order transaction
echo "== 5. Order transaction (as customer, book 16)"
BOOK=16
count_orders() { sql "SELECT COUNT(*) FROM orders"; }
count_items()  { sql "SELECT COUNT(*) FROM order_item"; }
stock()        { sql "SELECT stock_quantity FROM book WHERE book_id = $BOOK"; }

orders_before="$(count_orders)"; items_before="$(count_items)"; stock_before="$(stock)"

# a) One copy more than the stock: the stock CHECK fails, so ROLLBACK.
token="$(csrf_from customer "/books/$BOOK")"     # login made a new session: new token
last="$(last_order_from customer "/books/$BOOK")" # the order form's number of the last order
result="$(post customer "/books/$BOOK/order" --data-urlencode "csrf_token=$token" \
          --data-urlencode "last_order_id=$last" \
          --data-urlencode "quantity=$((stock_before + 1))" \
          --data-urlencode "shipping_address=CI test address")"
case "$result" in
  "302 "*"/books/$BOOK") ok "order larger than the stock is rejected" ;;
  *) fail "order larger than the stock is rejected (got $result)" ;;
esac
expect "ROLLBACK: orders unchanged" "$orders_before" "$(count_orders)"
expect "ROLLBACK: order_item unchanged" "$items_before" "$(count_items)"
expect "ROLLBACK: stock unchanged" "$stock_before" "$(stock)"

# b) A normal order of one copy: COMMIT. (The ROLLBACK saved no order, so the same form still works.)
result="$(post customer "/books/$BOOK/order" --data-urlencode "csrf_token=$token" \
          --data-urlencode "last_order_id=$last" \
          --data-urlencode "quantity=1" \
          --data-urlencode "shipping_address=CI test address")"
case "$result" in
  "302 "*/orders) ok "normal order is accepted" ;;
  *) fail "normal order is accepted (got $result)" ;;
esac
expect "COMMIT: one new orders row" "$((orders_before + 1))" "$(count_orders)"
expect "COMMIT: one new order_item row" "$((items_before + 1))" "$(count_items)"
expect "COMMIT: stock is one lower" "$((stock_before - 1))" "$(stock)"

# c) The same form sent again (a double click): refused, still one order and one copy less.
post customer "/books/$BOOK/order" --data-urlencode "csrf_token=$token" --data-urlencode "last_order_id=$last" \
     --data-urlencode "quantity=1" --data-urlencode "shipping_address=CI test address" > /dev/null
expect "same form sent twice: no second order" \
       "$((orders_before + 1)) $((stock_before - 1))" "$(count_orders) $(stock)"

echo "All checks passed."
