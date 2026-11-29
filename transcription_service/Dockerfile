FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY server.py .

# Run as a normal user: the service parses uploaded media files with FFmpeg.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app     && mkdir -p /models     && chown app /models
USER app

EXPOSE 8001

CMD ["python", "server.py"]
