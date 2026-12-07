"""Luu log tung luot vao Postgres `app.turn_logs` (PLAN - Dot 2 buoc E luu log Postgres (v1)).

- Pool RIENG, ghi duoc, search_path = app — nhu checkpointer (schema langgraph). Pool cua tool giu chi doc (D9);
  build_db.py xoa dung lai schema `hust`, log khong mat theo.
- Tu tao schema + bang luc mo (du an khong dung Alembic). `IF NOT EXISTS` KHONG them cot moi vao bang da co: doi cot
  thi viet ALTER tay va tang so trong COMMENT ON TABLE (TABLE_VERSION).
- Ban ghi da che o build_log_row (buoc D); o day chi ghi.
"""

import logging

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.core.config import get_settings

log = logging.getLogger(__name__)
SCHEMA = "app"
TABLE_VERSION = "turn_logs v1"
COLUMNS = ("thread_id", "question", "answer", "intent", "fallback_reason", "error_code", "language", "used_template",
           "rewrites", "cancelled", "ttft_ms", "total_ms", "stage_ms", "tokens_in", "tokens_cached", "tokens_out",
           "cost_usd", "prompt_version", "trace")
JSON_COLUMNS = {"stage_ms", "trace"}
DDL = f"""
CREATE TABLE IF NOT EXISTS {SCHEMA}.turn_logs (
  id bigserial PRIMARY KEY,
  created_at timestamptz NOT NULL DEFAULT now(),
  thread_id text NOT NULL,
  question text NOT NULL,
  answer text NOT NULL,
  intent text, fallback_reason text, error_code text, language text,
  used_template boolean, rewrites int, cancelled boolean NOT NULL DEFAULT false,
  ttft_ms int, total_ms int, stage_ms jsonb,
  tokens_in int, tokens_cached int, tokens_out int, cost_usd numeric(12, 6),
  prompt_version text, dataset_version text,
  trace jsonb
);
CREATE INDEX IF NOT EXISTS turn_logs_created_at ON {SCHEMA}.turn_logs (created_at);
CREATE INDEX IF NOT EXISTS turn_logs_thread_id ON {SCHEMA}.turn_logs (thread_id);
COMMENT ON TABLE {SCHEMA}.turn_logs IS '{TABLE_VERSION}';
"""
INSERT = (f"INSERT INTO {SCHEMA}.turn_logs ({', '.join(COLUMNS)}, dataset_version) "
          f"VALUES ({', '.join(['%s'] * len(COLUMNS))}, %s)")


class PgLogSink:
    def __init__(self, pool: AsyncConnectionPool, dataset_version: str | None) -> None:
        self.pool, self.dataset_version = pool, dataset_version

    async def write(self, row: dict) -> None:
        values = [Jsonb(row.get(c)) if c in JSON_COLUMNS else row.get(c) for c in COLUMNS]
        async with self.pool.connection() as con:
            await con.execute(INSERT, (*values, self.dataset_version))

    async def purge(self, days: int) -> int:
        """Xoa ban ghi qua `days` ngay (anh chot giu 30 ngay). Tra so dong da xoa."""
        async with self.pool.connection() as con:
            cur = await con.execute(f"DELETE FROM {SCHEMA}.turn_logs WHERE created_at < now() - make_interval(days => %s)",
                                    (days,))
            return cur.rowcount

    async def delete_thread(self, thread_id: str) -> int:
        """B08 (anh chot Q5 dot 3): nguoi dung xoa hoi thoai -> xoa NOI DUNG log cua no (cau hoi, cau tra loi, vet co
        ca cau hoi, ma hoi thoai). GIU dong so tien / token / thoi gian (review dot 3): xoa han dong thi tran ngay doc lai
        khi khoi dong (totals_since) thieu -> ne duoc tran; chi phi theo ngay cua review_logs.py cung thieu.
        Tra so dong da xoa noi dung."""
        async with self.pool.connection() as con:
            cur = await con.execute(f"UPDATE {SCHEMA}.turn_logs SET thread_id = '', question = '', answer = '', "
                                    f"trace = NULL WHERE thread_id = %s", (thread_id,))
            return cur.rowcount

    async def totals_since(self, since) -> tuple[float, int]:
        """(tong USD, so luot) tu moc `since` (datetime co mui gio) — tran ngay doc lai khi mo server (PLAN Dot 3 B).
        Luot chi phi NULL (model chua co gia) van tinh vao so luot."""
        async with self.pool.connection() as con:
            cur = await con.execute(f"SELECT coalesce(sum(cost_usd), 0) AS spent, count(*) AS turns "
                                    f"FROM {SCHEMA}.turn_logs WHERE created_at >= %s", (since,))
            r = await cur.fetchone()
            return float(r["spent"]), int(r["turns"])

    async def ping(self) -> None:
        async with self.pool.connection() as con:
            await con.execute(f"SELECT 1 FROM {SCHEMA}.turn_logs LIMIT 1")

    async def close(self) -> None:
        await self.pool.close()


async def open_log_sink(url: str | None = None, *, dataset_version: str | None = None, max_size: int = 3,
                        timeout: float = 10) -> PgLogSink:
    pool = AsyncConnectionPool(url or get_settings().database_url, min_size=1, max_size=max_size, open=False,
                               kwargs={"autocommit": True, "row_factory": dict_row,
                                       "options": f"-c search_path={SCHEMA}"})
    await pool.open(wait=True, timeout=timeout)
    try:
        async with pool.connection() as con:
            await con.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
            await con.execute(DDL)
    except Exception:
        await pool.close()
        raise
    return PgLogSink(pool, dataset_version)


async def open_sink_or_none(enabled: bool, *, url: str | None = None, dataset_version: str | None = None,
                            timeout: float = 10) -> tuple[PgLogSink | None, str]:
    """(sink, trang thai cho /api/health): tat -> (None, "off"); mo loi -> (None, "error") va server VAN CHAY.
    Log la phu, cau tra loi la chinh (PLAN Dot 2 buoc E)."""
    if not enabled:
        return None, "off"
    try:
        return await open_log_sink(url, dataset_version=dataset_version, timeout=timeout), "ok"
    except Exception as e:                       # noqa: BLE001 — moi loi mo DB deu chi tat log
        log.warning("Khong mo duoc bang log app.turn_logs, server chay tiep khong ghi log: %s", e)
        return None, "error"
