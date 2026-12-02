from alembic import context
from sqlalchemy import create_engine, pool

from acud_api.config import get_settings
from acud_api.models import Base

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    # bỏ qua bảng hệ thống của PostGIS
    if type_ == "table" and name in ("spatial_ref_sys",):
        return False
    return True


def run_migrations_offline():
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True,
                      include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    eng = create_engine(get_settings().database_url, poolclass=pool.NullPool)
    with eng.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, include_object=include_object)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
