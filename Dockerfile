FROM python:3.12-slim

# espeak-ng is only used by the benchmark to synthesise spoken prompts offline
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY scripts ./scripts
COPY models ./models
RUN python scripts/fetch_vad_model.py
COPY app ./app
COPY web ./web
COPY bench ./bench
COPY tests ./tests
COPY pytest.ini .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
