# PostgreSQL 16 + PostGIS 3.6 + pgvector cho ACUD Brain.
# pgvector được lấy từ image chính thức pgvector/pgvector:pg16 (cùng major PG16),
# không cần apt khi build => build được cả trên máy chủ chỉ cho phép kéo image.
# Image PostGIS chính thức chỉ có bản amd64 => ghim linux/amd64 (máy Mac chip Apple chạy qua giả lập, các dịch vụ khác vẫn chạy bản gốc).
# Khi đưa vào production: ghim digest cụ thể của 2 image (xem docs/RUNBOOK_IT.md).
ARG PGVECTOR_IMAGE=pgvector/pgvector:pg16
ARG POSTGIS_IMAGE=postgis/postgis:16-3.6
FROM --platform=linux/amd64 ${PGVECTOR_IMAGE} AS pgvector
FROM --platform=linux/amd64 ${POSTGIS_IMAGE}
COPY --from=pgvector /usr/lib/postgresql/16/lib/vector.so /usr/lib/postgresql/16/lib/
COPY --from=pgvector /usr/share/postgresql/16/extension/vector* /usr/share/postgresql/16/extension/
COPY init/ /docker-entrypoint-initdb.d/
