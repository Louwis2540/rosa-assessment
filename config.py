from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    database_url: str = ""                   # optional fallback: full Postgres URL
    db_host: str = ""                        # Supabase pooler host (aws-...pooler.supabase.com)
    db_port: int = 6543
    db_user: str = ""                        # rosa_app.<project-ref>
    db_password: str = ""
    db_name: str = "postgres"
    admin_password: str = "admin1234"        # dashboard password
    app_title: str = "ระบบประเมินความเสี่ยง ROSA"
    app_version: str = "1.0.0"

    class Config:
        env_file = ".env"


settings = Settings()
