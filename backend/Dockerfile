# Build from the REPO ROOT:  docker build -f backend/Dockerfile -t cropdoctor-api .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Only what the API needs. Secrets come from environment variables, never from the image.
COPY core/ core/
COPY data/ data/
COPY backend/ backend/

RUN useradd --system --no-create-home app
USER app

# Google Cloud Run sets PORT.
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port $PORT"]
