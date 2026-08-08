# Production image. Development runs bare: `uvicorn main:app --reload`.
#
# Only the classical ML rail is installed, which keeps the image small and
# the container inside a 512 MB free instance. Add
# `pip install -r requirements-ml.txt` deliberately if the host has RAM.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MUSICDNA_ML=off

WORKDIR /app

# Copy requirements first so dependency layers cache across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Most hosts (Render, Railway, Fly, Cloud Run) inject the port to bind.
ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
