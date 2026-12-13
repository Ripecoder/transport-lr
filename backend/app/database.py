from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

_engine_kwargs = {
    "pool_pre_ping": True,
    "pool_size": 10,
    "max_overflow": 20,
}
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    # Streaming CSV exports use the request session from a worker thread.
    connect_args["check_same_thread"] = False
elif settings.DATABASE_URL.startswith("postgresql"):
    # Store/read timestamptz as UTC so naive UTC timestamps round-trip correctly
    # regardless of the database server's default timezone.
    connect_args["options"] = "-c timezone=UTC"
if connect_args:
    _engine_kwargs["connect_args"] = connect_args

engine = create_engine(settings.DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
