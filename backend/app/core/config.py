"""Cau hinh backend doc tu bien moi truong / file .env o goc du an (PRD muc 23).

Dung get_settings() thay vi bien toan cuc: import module khong doi DATABASE_URL phai co san, nen test
khong can DB (chuan hoa chuoi o Entity Resolution) van chay duoc khi chua co .env.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]       # backend/app/core/config.py -> goc du an


class Settings(BaseSettings):
    # extra="ignore": .env con bien cua docker-compose (POSTGRES_PASSWORD, POSTGRES_PORT) khong thuoc backend
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # 127.0.0.1, khong phai localhost — xem .env.example (localhost thu IPv6 truoc, treo ket noi)
    database_url: str
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "hust_rag_2026_1"
    embedding_model: str = "text-embedding-3-large"
    # SecretStr: in Settings ra log khong lo key
    openai_api_key: SecretStr | None = None
    # LLM cho Router va Synthesizer (PRD 17); nhiet do dat o noi goi, khong o day
    chat_model: str = "gpt-4o-mini"
    # Langfuse (PRD 18): thieu key thi tu tat, code van chay
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"
    # API (PLAN - API (v1) muc 7). Origin la chuoi trinh duyet gui nen dung "localhost" duoc; nhieu origin cach dau phay
    cors_origins: str = "http://localhost:3000"
    rate_limit_per_min: int = 20          # plan Tuan 4 Q7: dem trong bo nho theo IP
    # So tang proxy cua minh truoc server (B09, PLAN Dot 3 buoc A). 0 = chay may: IP ket noi, bo qua X-Forwarded-For.
    # Deploy sau 1 proxy (Render/Railway) thi dat 1 — dat khi chon noi deploy (dot 6)
    trusted_proxy_hops: int = 0
    # Xoa hoi thoai (B08) dem RIENG: don lich su sau khi vua hoi nhieu khong bi 429 (review dot 3)
    delete_rate_limit_per_min: int = 60
    feedback_rate_limit_per_min: int = 30          # 👍👎 dem rieng (PLAN Dot 4 buoc C)
    # Tran ca he thong moi ngay, gio VN (PLAN Dot 3 buoc B; anh chot 2026-12-07). Qua tran -> 503 DAILY_LIMIT
    daily_cost_cap_usd: float = 2.0
    daily_turn_cap: int = 3000
    turn_timeout_s: float = 60            # PLAN - API Q7: chan ca luot (Router + tool + Synthesizer viet lai)
    # Log tung luot vao Postgres app.turn_logs (PLAN - Dot 2 buoc E; anh chot bat mac dinh, giu 30 ngay)
    turn_log_enabled: bool = True
    turn_log_retention_days: int = 30
    # Hoi thoai (checkpoint schema langgraph) khong dung qua N ngay thi tu xoa (B08, PLAN Dot 3 buoc D; anh chot 30)
    thread_retention_days: int = 30


# Gia USD / 1M token: (vao, vao da cache, ra). Model khong co o day -> chi phi None, van ghi token (PLAN Dot 2 buoc D).
# Mot cho sua khi doi model; dot 3 dung de dat tran chi phi.
PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-4o-mini": (0.15, 0.075, 0.60),
    "text-embedding-3-large": (0.13, 0.13, 0.0),
}


@lru_cache
def get_settings() -> Settings:
    return Settings()
