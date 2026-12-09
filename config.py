from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    database_url: str = ""                   # Supabase Postgres (transaction pooler) URL
    admin_password: str = "admin1234"        # dashboard password
    app_title: str = "ระบบประเมินความเสี่ยง ROSA"
    app_version: str = "1.0.0"

    class Config:
        env_file = ".env"


settings = Settings()
