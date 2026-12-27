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
    GEMINI_RPM: int = 12             # max Gemini requests per minute per model (free plan allows 15)
    CLAUSES_PER_REQUEST: int = 6     # clauses reviewed together in one Gemini request
    ADMIN_USER: str = ""             # admin (developer) login id. Admin access is OFF unless both are set
    ADMIN_PASSWORD: str = ""         # at least 12 characters
    ADMIN_SESSION_HOURS: int = 8     # how long an admin login lasts
    LOGIN_HISTORY_DAYS: int = 90     # login records older than this are deleted automatically
    TAVILY_API_KEY: str = ""   # optional: enables references from the approved legal websites
    EMBEDDING_MODEL: str = "gemini-embedding-2"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
