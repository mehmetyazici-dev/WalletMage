import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_DATABASE_URL = "postgresql+psycopg://walletmage:walletmage@localhost:5432/walletmage"
DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES = 30
DEFAULT_CORS_ORIGINS = "http://127.0.0.1:5173,http://localhost:5173"


class Settings:
    def __init__(self) -> None:
        self.database_url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
        self.jwt_secret_key = os.getenv("JWT_SECRET_KEY")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.cors_origins = [
            origin.strip()
            for origin in os.getenv("CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
            if origin.strip()
        ]
        self.access_token_expire_minutes = int(
            os.getenv(
                "ACCESS_TOKEN_EXPIRE_MINUTES",
                str(DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES),
            )
        )


settings = Settings()
