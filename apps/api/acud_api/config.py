"""Cấu hình qua biến môi trường (không hardcode host/port/secret). Xem .env.example."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ACUD_", env_file=None, extra="ignore")

    env: str = "development"  # development | staging | production
    database_url: str = "postgresql+psycopg://acud:acud@localhost:5432/acud"
    redis_url: str = "redis://localhost:6379/0"
    data_dir: str = "/var/lib/acud/data"          # kho tệp gốc (ngoài webroot)
    export_dir: str = "/var/lib/acud/exports"
    sandbox_dir: str = "/var/lib/acud/sandbox"   # hàng đợi job cho service sandbox (network none)
    sandbox_mode: str = "inline"                  # inline | service
    cookie_secure: bool = True
    session_hours: int = 12
    max_upload_mb: int = 200
    login_rate_per_min: int = 10
    lease_seconds: int = 120
    max_task_attempts: int = 3
    auto_revision_rounds: int = 2
    default_budget_usd: float = 50.0
    allowed_origins: str = ""                     # CSV; rỗng = chỉ same-origin qua reverse proxy
    task_inline: bool = False                     # True: chạy task ngay trong API (test/dev không Redis)

    # Provider: key chỉ qua env/vault. Model ID phải cấu hình rõ (không hardcode).
    openai_api_key: str = ""
    openai_model: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    perplexity_api_key: str = ""
    perplexity_model: str = ""
    price_json: str = Field(default="{}", description='{"openai":{"in":..,"out":..}} USD/1M token, để ước tính')

    # Kết nối
    git_mirror_dir: str = "/var/lib/acud/git-mirror"
    git_remote_url: str = ""
    git_branch: str = "acud-brain/worker"
    # Deploy key SSH (chỉ đọc bởi container, quyền 400), ví dụ /run/acud-secrets/git_deploy_key
    git_ssh_key_file: str = ""
    drive_service_account_file: str = ""
    drive_input_folder_id: str = ""
    drive_output_folder_id: str = ""

    def effective_sandbox_mode(self) -> str:
        """Staging/production bắt buộc dùng service sandbox (container network none, không có secret)."""
        return "service" if self.env in ("staging", "production") else self.sandbox_mode

    def provider_settings(self) -> dict:
        import json
        prices = json.loads(self.price_json or "{}")
        out = {}
        for p in ("openai", "anthropic", "gemini", "perplexity"):
            out[p] = {"api_key": getattr(self, f"{p}_api_key"), "model": getattr(self, f"{p}_model"),
                      "price_in": prices.get(p, {}).get("in", 0), "price_out": prices.get(p, {}).get("out", 0)}
        return out


@lru_cache
def get_settings() -> Settings:
    return Settings()
