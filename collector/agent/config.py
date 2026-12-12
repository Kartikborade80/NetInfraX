from pydantic_settings import BaseSettings, SettingsConfigDict


class CollectorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    NETINFRAX_BACKEND_URL: str = "http://localhost:8000/api/v1"
    NETINFRAX_COLLECTOR_ID: str = ""
    NETINFRAX_COLLECTOR_TOKEN: str = ""
    COLLECTOR_BUFFER_DB: str = "./collector_buffer.db"
    COLLECTOR_MODE: str = "production"  # production | lab
    POLL_INTERVAL_SECONDS: int = 10
