FROM python:3.13-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git openssh-client ca-certificates tzdata util-linux \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 beyin \
 && mkdir -p /kasa /durum /app \
 && chown beyin:beyin /kasa /durum

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY kopru ./kopru
COPY bin ./bin
RUN chmod +x bin/*.sh

ENV PYTHONUNBUFFERED=1 \
    TZ=Europe/Istanbul \
    AISBRAIN_KASA=/kasa \
    AISBRAIN_DURUM=/durum \
    PYTHONPATH=/app

USER beyin
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
  CMD python3 -c "import socket; socket.create_connection(('127.0.0.1', 8000), 3)" || exit 1
CMD ["/app/bin/baslat.sh"]
