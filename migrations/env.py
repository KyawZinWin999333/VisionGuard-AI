from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import make_url

from backend.config import get_settings
from backend.db.database import Base, build_engine
from backend.db import models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()

target_metadata = Base.metadata


def render_item(type_, obj, autogen_context):
    """
    Render our custom UTC type as a standard SQLAlchemy
    datetime column inside migration files.
    """

    if type_ == "type" and isinstance(
        obj, models.UTCDateTime
    ):
        return "sa.DateTime(timezone=True)"

    return False


def run_migrations_offline() -> None:
    database_url = settings.database_url

    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=(
            make_url(database_url).get_backend_name()
            == "sqlite"
        ),
        render_item=render_item,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = build_engine(settings.database_url)

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                render_as_batch=(
                    connection.dialect.name == "sqlite"
                ),
                render_item=render_item,
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()