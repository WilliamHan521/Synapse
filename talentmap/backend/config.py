from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://talentmap:changeme@localhost:5432/talentmap"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    dashscope_api_key: str = ""
    embedding_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    embedding_model: str = "text-embedding-v4"
    s2_api_key: str = ""
    smtp_host: str = "smtp.qq.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    external_api_qps: int = 10
    external_api_retry: int = 3
    llm_model: str = "gpt-4o-mini"
    llm_provider: str = "openai"
    opencode_url: str = "http://localhost:3000"
    opencode_model: str = "opencode/deepseek-v4-flash-free"
    github_token: str = ""

    model_config = {
        "env_file": str(Path(__file__).resolve().parent.parent / ".env"),
        "env_file_encoding": "utf-8",
    }

settings = Settings()