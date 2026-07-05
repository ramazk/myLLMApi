from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    admin_password: str = "my_secure_admin_password"
    port: int = 20129
    host: str = "127.0.0.1"
    sqlite_url: str = "sqlite+aiosqlite:///./myllmapi.db"
    log_level: str = "info"

    class Config:
        env_file = ".env"

settings = Settings()
