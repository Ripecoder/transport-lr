from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:6543/transport_lr"
    MIGRATION_DATABASE_URL: Optional[str] = None
    SECRET_KEY: str = "dev-secret-change-me"
    JWT_SECRET_KEY: str = "dev-jwt-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    COMPANY_NAME_DEFAULT: str = "ABC Road Transport"
    COMPANY_PHONE_DEFAULT: str = "+91-98765 43210"
    COMPANY_ADDRESS_DEFAULT: str = "123 Transport Nagar, Mumbai, Maharashtra 400001"
    COMPANY_GSTIN_DEFAULT: str = "27ABCDE1234F1Z5"
    LR_PREFIX_DEFAULT: str = "LR"
    NEXT_LR_SEQUENCE_DEFAULT: int = 1
    DEFAULT_TERMS: str = (
        "1. Goods are carried at owner's risk.\n"
        "2. Freight must be paid before delivery unless 'To Pay' is specified.\n"
        "3. Company is not liable for delay due to traffic, weather, or breakdown.\n"
        "4. Any claims must be raised within 7 days of delivery.\n"
        "5. Subject to Mumbai jurisdiction."
    )
    TRACKING_TOKEN_BYTES: int = 32
    RATE_LIMIT_TRACKING: str = "30/minute"
    COOKIE_SECURE: bool = False
    TRIAL_WHATSAPP_URL: str = "https://wa.me/919876543210"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
