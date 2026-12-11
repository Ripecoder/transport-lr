import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.database import Base, engine
import app.models  # noqa: F401  ensure models are registered

logger = logging.getLogger(__name__)

# Revision that represents the original schema created by the first migration.
_INITIAL_REVISION = "b445f47443c3"


def _alembic_config() -> Config:
    backend_dir = Path(__file__).resolve().parent.parent
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    return config


def _applied_revisions() -> list[str]:
    inspector = inspect(engine)
    if not inspector.has_table("alembic_version"):
        return []
    with engine.connect() as conn:
        return list(conn.execute(text("SELECT version_num FROM alembic_version")).scalars())


def upgrade_schema() -> None:
    """Bring the configured database up to the latest schema.

    Fresh databases are created from the current models and stamped at head.
    Databases created before Alembic was wired in (e.g. local SQLite files) are
    stamped at the initial revision so only the newer migrations are applied.
    """
    config = _alembic_config()
    inspector = inspect(engine)

    if not inspector.has_table("lorry_receipts"):
        Base.metadata.create_all(bind=engine)
        command.stamp(config, "head")
        return

    if not _applied_revisions():
        columns = {col["name"] for col in inspector.get_columns("lorry_receipts")}
        command.stamp(config, "head" if "gst_paid_by" in columns else _INITIAL_REVISION)

    command.upgrade(config, "head")


def ensure_schema() -> None:
    """Best-effort schema upgrade that never prevents the app from starting."""
    try:
        upgrade_schema()
    except Exception:  # pragma: no cover - defensive fallback for odd deployments
        logger.exception("Automatic schema upgrade failed; falling back to create_all")
        Base.metadata.create_all(bind=engine)
