# Image Python dùng chung cho api, worker, beat, migrate, sandbox.
# INSTALL_SYSTEM_PACKAGES=1: cài git + ssh client (kết nối Git mirror). INSTALL_LIBREOFFICE=1: thêm LibreOffice để xuất PDF.
FROM python:3.12-slim AS base
ARG INSTALL_SYSTEM_PACKAGES=1
ARG INSTALL_LIBREOFFICE=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN if [ "$INSTALL_SYSTEM_PACKAGES" = "1" ]; then \
      apt-get update && apt-get install -y --no-install-recommends git openssh-client ca-certificates tini \
      $( [ "$INSTALL_LIBREOFFICE" = "1" ] && echo "libreoffice-writer-nogui fonts-dejavu" ) \
      && rm -rf /var/lib/apt/lists/*; \
    fi
WORKDIR /app
COPY packages/brain_core /app/packages/brain_core
COPY modules/urban /app/modules/urban
COPY apps/api /app/apps/api
COPY apps/worker /app/apps/worker
COPY migrations /app/migrations
COPY alembic.ini /app/alembic.ini
RUN pip install /app/packages/brain_core /app/modules/urban "/app/apps/api[live]" /app/apps/worker \
    && groupadd -g 10001 acud && useradd -u 10001 -g acud -d /app -s /usr/sbin/nologin acud \
    && mkdir -p /var/lib/acud/data /var/lib/acud/exports /var/lib/acud/git-mirror /var/lib/acud/sandbox /var/lib/acud/backups \
    && chown -R acud:acud /var/lib/acud
ARG ACUD_VERSION=dev
ENV ACUD_VERSION=$ACUD_VERSION
USER acud
EXPOSE 8000
CMD ["uvicorn", "acud_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips", "*"]
