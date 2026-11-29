# Experimental offline container. No exposed network listener.
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG BPV_REVISION=development
LABEL org.opencontainers.image.title="Bestpreis-Validator" \
      org.opencontainers.image.source="https://github.com/GreenkeeperX/Bestpreis-Validator" \
      org.opencontainers.image.revision="${BPV_REVISION}" \
      org.opencontainers.image.description="Isolated offline development image"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd --gid 10001 bpv && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin bpv \
    && install -d -m 0700 -o 10001 -g 10001 /data \
    && install -m 0600 -o 10001 -g 10001 /dev/null /data/.bpv-volume
WORKDIR /app
COPY tools/ /app/tools/
USER 10001:10001
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 CMD ["python","-c","import http.client; c=http.client.HTTPConnection('127.0.0.1',8788,timeout=3); c.request('GET','/healthz'); r=c.getresponse(); r.read(); c.close(); raise SystemExit(0 if r.status==200 else 1)"]
CMD ["python","tools/web_preview.py","--db","/data/bestpreis.sqlite","--port","8788"]
