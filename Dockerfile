FROM python:3.13-alpine

# Unprivilegierter Benutzer; /data gehört ihm, damit ein neues Volume beschreibbar ist (/geraete: nur für die gemeinsame Geräteliste)
RUN addgroup -g 10001 app && adduser -D -H -u 10001 -G app app \
    && mkdir /data /geraete && chown app:app /data /geraete

WORKDIR /srv
COPY app ./app
ENV DATA_DIR=/data PORT=8790 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Deutsche Zeit mit Sommerzeit für Datum, Sicherungen und die Nachtruhe; als Regel, weil Alpine keine Zeitzonendaten mitbringt
ENV TZ=CET-1CEST,M3.5.0,M10.5.0/3
VOLUME /data
EXPOSE 8790
USER 10001:10001
# /healthz prüft nur, ob der Datenordner beschreibbar ist. wget aus BusyBox ist im Image
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
    CMD wget -q -T 4 -O /dev/null "http://127.0.0.1:${PORT}/healthz" || exit 1
CMD ["python", "-m", "app.server"]
