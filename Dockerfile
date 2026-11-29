# Image of the web app (Flask + gunicorn).
FROM python:3.12-slim

WORKDIR /srv

# Install the Python packages first, so this layer is cached between builds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The app code, and the db folder (the Reports page reads db/03_queries.sql).
COPY app ./app
COPY db ./db

EXPOSE 8000
CMD ["gunicorn", "--chdir", "app", "--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
