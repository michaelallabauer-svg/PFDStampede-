from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/pdf_stampede"
    use_in_memory_template_repository: bool = False
    local_output_dir: str = "output"
    local_template_store_path: str = "data/templates.json"
    local_template_asset_dir: str = "data/template-assets"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
