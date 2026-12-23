# The API image: FastAPI + the model's runtime libraries. The model itself is mounted at run
# time from ./models (docker-compose.yml), so a new champion needs a restart, not a rebuild.
FROM python:3.12-slim

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY api/ api/

# Run as an ordinary user, never root. The user must be able to read the code, whatever
# permissions the files had on the host (COPY keeps them), hence the chmod.
RUN useradd --create-home --uid 10001 app && chmod -R a+rX /app
USER app

ENV MODEL_DIR=/app/models/champion
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
