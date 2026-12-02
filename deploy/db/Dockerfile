# PostgreSQL 16 + PostGIS 3.6 + pgvector cho ACUD Brain.
# pgvector được lấy từ image chính thức pgvector/pgvector:pg16 (cùng major PG16),
# không cần apt khi build => build được cả trên máy chủ chỉ cho phép kéo image.
# Khi đưa vào production: ghim digest cụ thể của 2 image (xem docs/RUNBOOK_IT.md).
ARG PGVECTOR_IMAGE=pgvector/pgvector:pg16
ARG POSTGIS_IMAGE=postgis/postgis:16-3.6
FROM ${PGVECTOR_IMAGE} AS pgvector
FROM ${POSTGIS_IMAGE}
COPY --from=pgvector /usr/lib/postgresql/16/lib/vector.so /usr/lib/postgresql/16/lib/
COPY --from=pgvector /usr/share/postgresql/16/extension/vector* /usr/share/postgresql/16/extension/
COPY init/ /docker-entrypoint-initdb.d/
