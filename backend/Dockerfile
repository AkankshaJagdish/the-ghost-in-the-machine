FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --system --no-create-home ghost && chown -R ghost /app
USER ghost
# Apply migrations, then serve. Compose sets AUTO_CREATE_TABLES=false so Alembic is the only schema path.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
