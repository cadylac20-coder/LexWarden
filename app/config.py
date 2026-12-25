from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    PORT: int = 8000
    GEMINI_API_KEY: str
    PINECONE_API_KEY: str
    PINECONE_INDEX_NAME: str = "lexwarden-safe-clauses"
    TURSO_DATABASE_URL: str
    TURSO_AUTH_TOKEN: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-2.5-flash"
    REQUIRE_LOGIN: bool = False      # True = nobody can analyse documents without logging in
    INVITE_CODE: str = ""            # if set, creating an account needs this code
    SESSION_DAYS: int = 30           # how long a login lasts
    TAVILY_API_KEY: str = ""   # optional: enables references from the approved legal websites
    EMBEDDING_MODEL: str = "gemini-embedding-2"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
