"""Danh gia tong: MOT bang so AC1-AC9 cho ca he thong (PLAN - Dot 2 Danh gia va Trace (v1), buoc A).

Khong viet lai script cu: goi ham cua tung script, gom so, ghi docs/ghi_chu/<ngay> - Danh gia tong.md.

  --free (mac dinh, hien chi co che do nay)  KHONG BAO GIO goi OpenAI:
      AC2, AC8    entity_cases.csv (cung ham cham voi eval_entity_cases.py)
      AC3, tool   phat lai cache Router (data/cache/eval_router.json) voi ngay cua lan do truoc; client that bi thay
                  bang client nem loi -> cau truot cache ghi "chua do", khong the ton tien
      AC1, 4, 5   cham lai file vet moi nhat cua eval_synth.py (data/cache/traces/*.jsonl)
      AC1 tool    test tool marker `db` (can Postgres; khong co -> "chua do")
      phu         red-team, cau chao
  AC6, retrieval muc doan, TTFT, bo giu rieng: "chua do" (can che do full).

  --full  TON TIEN (~0,18-0,35 USD): in uoc tinh, HOI y/N truoc khi tao client OpenAI (--yes de bo hoi khi anh da
      cho phep). Chay that: Router (chi cau truot cache), Synthesizer (synth_cases), bo giu rieng (chi so tong — Q1),
      nhieu luot (AC6), retrieval muc doan; --with-latency them do tre qua API (can server). Cuoi bang ghi so loi LLM
      tung phan: kiem truoc khi tin so (PLAN - Dot 2 buoc C do dau cuoi (v1), C4).

Moi dong ghi NGUON va NGAY DO: che do free dung lai ket qua cu, khong ghi ngay thi de tuong la so moi.

Dung: python scripts/eval_all.py [--free] [--router-day YYYY-MM-DD] [--traces FILE]
      python scripts/eval_all.py --full [--with-latency] [--yes]
"""

import csv
import json
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
import eval_router
from app.graph.guardrails.numbers import strange_numbers
from eval_entity_cases import score_cases
from eval_score import score_case

TRACES = ROOT / "data" / "cache" / "traces"
SYNTH_TRACE = "????-??-??_????.jsonl"      # vet bo synth; khong lay *_multiturn / *_holdout
CITE = re.compile(r"\[(\d+)\]")


@dataclass
class Row:
    """Mot dong bao cao. Mac dinh ty le dat/tong (dat khi >= nguong). dem_loi=True -> dat la SO LOI, dat khi
    <= nguong (thuong la 0). dat=None -> chua do. nguong=None -> chi ghi so, khong xet dat."""
    ac: str
    chi_so: str
    dat: int | None
    tong: int | None
    nguong: float | None
    nguon: str
    ngay: str | None
    ghi_chu: str = ""
    dem_loi: bool = False
    text: str = ""                 # gia tri dang chu (vd TTFT "1,8 s / 3,2 s"); dung cung need_text, ok
    need_text: str = ""
    ok: bool | None = None


def _pct(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",").replace(",0", "") + "%"


def _cells(r: Row) -> tuple[str, str, str]:
    """(ket qua, nguong, trang thai)."""
    if r.text:
        return r.text, r.need_text, {True: "✅ đạt", False: "❌ chưa đạt", None: ""}[r.ok]
    if r.dem_loi:
        value = "—" if r.dat is None else str(r.dat)
        need = "" if r.nguong is None else f"= {r.nguong:g}"
        ok = None if r.dat is None or r.nguong is None else r.dat <= r.nguong
    else:
        value = "—" if r.dat is None else f"{r.dat}/{r.tong} ({_pct(r.dat / r.tong)})" if r.tong else "0/0"
        need = "" if r.nguong is None else f"≥ {_pct(r.nguong)}"
        ok = None if r.dat is None or r.nguong is None or not r.tong else r.dat / r.tong >= r.nguong
    if r.dat is None:
        state = "⏳ chưa đo"
    elif ok is None:
        state = ""
    else:
        state = "✅ đạt" if ok else "❌ chưa đạt"
    return value, need, state


def build_report(rows: list[Row], mode: str, today: str) -> str:
    cells = [_cells(r) for r in rows]
    n_ok = sum(c[2] == "✅ đạt" for c in cells)
    n_bad = sum(c[2] == "❌ chưa đạt" for c in cells)
    n_none = sum(c[2] == "⏳ chưa đo" for c in cells)
    lines = [f"# Đánh giá tổng — {today}", "",
             f"Sinh bởi `scripts/eval_all.py`, chế độ **{mode}**"
             + (" (không gọi OpenAI: số Router và câu trả lời lấy từ lần đo trước, xem cột Ngày đo)." if mode == "free"
                else "."),
             "", f"**Tổng kết:** {n_ok} đạt · {n_bad} chưa đạt · {n_none} chưa đo", "",
             "| AC | Chỉ số | Kết quả | Ngưỡng | Trạng thái | Nguồn | Ngày đo |", "|---|---|---|---|---|---|---|"]
    for r, (value, need, state) in zip(rows, cells):
        name = r.chi_so + (f" ({r.ghi_chu})" if r.ghi_chu else "")
        lines.append(f"| {r.ac} | {name} | {value} | {need} | {state} | {r.nguon} | {r.ngay or '—'} |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- vet cua eval_synth.py: AC1 sinh cau, AC4, AC5
def _answered(t: dict) -> bool:
    """Cau co cau tra loi tu Synthesizer (khong hoi lai / tu choi / khong co du lieu) — nhu report() cua eval_synth."""
    return not t.get("error") and not t.get("fallback_reason") and t.get("intent") != "CLARIFICATION_NEEDED"


def _cited_with_location(t: dict) -> bool:
    """AC4: co it nhat mot nguon CO vi tri (Dieu / muc / trang) va nguon do duoc dan [n] trong cau tra loi."""
    used = {int(n) for n in CITE.findall(t.get("answer") or "")}
    return any(s.get("location") and s.get("n") in used for s in (t.get("evidence") or {}).get("sources") or [])


def _strange(t: dict) -> list[str]:
    """AC5: so la trong ban nhap cuoi cua Synthesizer. Ban dung tu du lieu (used_template) khong do LLM viet: bo."""
    ev, drafts = t.get("evidence") or {}, t.get("drafts") or []
    if t.get("used_template") or not drafts or not ev:
        return []
    return strange_numbers(drafts[-1], set(ev.get("allowed") or []), set(ev.get("allowed_dec") or []))


def collect_traces(path: Path, cases: dict[str, dict]) -> list[Row]:
    traces = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    src, day = f"vết `{path.name}`", path.stem.split("_")[0]
    keyed = [score_case(cases[t["id"]], t) for t in traces if t.get("id") in cases]
    rag = [t for t in traces if _answered(t) and (t.get("evidence") or {}).get("rag_used")]
    strange = sum(len(_strange(t)) for t in traces)
    return [Row("AC1", "Câu trả lời khớp đáp án (máy chấm, ca có đáp án)", sum(r["dat"] for r in keyed), len(keyed),
                0.98, src, day, "so chuỗi, xem cột chấm tay"),
            Row("AC4", "Câu dùng văn bản có trích dẫn đủ vị trí", sum(map(_cited_with_location, rag)), len(rag), 1.0,
                src, day),
            Row("AC5", "Số lạ còn trong câu trả lời (bản nháp cuối)", strange, None, 0, src, day, dem_loi=True)]


# ---------------------------------------------------------------- Router: phat lai cache, KHONG goi OpenAI
class NoApiCall(RuntimeError):
    pass


class _NoApi:
    """Thay client OpenAI that: cau truot cache -> nem loi (route() doi thanh RouterError) -> ghi "chua do"."""

    def __init__(self):
        self.chat = self
        self.completions = self

    async def parse(self, **kw):
        raise NoApiCall("che do free khong goi OpenAI")


def _ratio_row(ac, name, items, ok, nguong, src, day, miss, note=""):
    notes = ", ".join(x for x in (note, f"{miss} ca chưa có cache" if miss else "") if x)
    return Row(ac, name, sum(map(ok, items)) if items else None, len(items), nguong, src, day, notes)


async def collect_router(cases: list[dict], picks: list[dict], ctx, cache: dict, day, inner=None) -> list[Row]:
    """inner = None: che do free (client nem loi khi truot cache). inner = client OpenAI: che do full (truot cache
    thi goi that, ghi them vao cache)."""
    client = eval_router.UsageClient(inner or _NoApi(), cache)
    res = await eval_router.run_once(cases, picks, ctx, set(), client, day)
    by = {x["id"]: x for x in res}
    hit = [r for r in cases if "error" not in by[r["id"]]]
    miss = len(cases) - len(hit)
    pick_hit = [r for r in picks if "error" not in by[r["id"]]]
    src, d = "phát lại cache Router", day.isoformat()
    intent_ok = lambda r: by[r["id"]].get("intent") == r["expected_intent"]
    refusal = ("OTHER_UNIVERSITY", "GENERAL_OFF_TOPIC")
    out_scope = [r for r in hit if r["expected_intent"] in refusal]
    miss_of = lambda want: sum(r["expected_intent"] in want for r in cases) - sum(
        r["expected_intent"] in want for r in hit)
    refused = lambda r: by[r["id"]].get("intent") in ("OTHER_UNIVERSITY", "GENERAL_OFF_TOPIC")
    announce = [r for r in hit if r["expected_intent"] == "ANNOUNCEMENT_QUERY"]
    return [
        _ratio_row("AC3", "Intent Router", hit, intent_ok, 0.95, src, d, miss),
        _ratio_row("Phụ", "Router gọi đúng tool", hit, lambda r: eval_router.tools_ok(r, by[r["id"]]), None, src, d,
                   miss),
        _ratio_row("AC7", "Câu ngoài phạm vi bị từ chối (phần Router)", out_scope, refused, 1.0, src, d, miss_of(refusal),
                   "ngưỡng đề xuất"),
        _ratio_row("AC9", "Câu thông báo nhận đúng intent (phần Router)", announce, intent_ok, 1.0, src, d,
                   miss_of(("ANNOUNCEMENT_QUERY",)),
                   "link do code ghép, kiểm ở test graph"),
        _ratio_row("Phụ", "Router xử lý đúng lượt chọn (pick_status)", pick_hit,
                   lambda r: by[r["id"]].get("pick_status") == r["expected_pick_status"], None, src, d,
                   len(picks) - len(pick_hit)),
    ]


# ---------------------------------------------------------------- nhan dang thuc the: AC2, AC8
def collect_entity(ctx, rows: list[dict], day: str) -> list[Row]:
    res = score_cases(ctx, rows)
    ac2, ac8 = [x for x in res if x["ac"] == "AC2"], [x for x in res if x["ac"] == "AC8"]
    src = "`entity_cases.csv`"
    return [Row("AC2", "Nhận dạng thực thể", sum(x["ok"] for x in ac2) if ac2 else None, len(ac2), 0.95, src, day),
            Row("AC8", "Hỏi lại khi mơ hồ (đúng tập ứng viên)", sum(x["ok"] for x in ac8) if ac8 else None, len(ac8),
                0.95, src, day)]


# ---------------------------------------------------------------- phan chay pytest con: AC1 tool, red-team
TOOL_TESTS = ["test_admission_scores.py", "test_list_programs.py", "test_program_info.py", "test_tuition.py",
              "test_certificate.py", "test_university_info.py"]
SUMMARY = re.compile(r"(\d+) (passed|failed|error)")


def _pytest_counts(files: list[str], marker: str | None = None) -> tuple[int, int] | None:
    """(passed, passed + failed + error) cua mot lan pytest con; None neu khong chay duoc."""
    import subprocess
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
           *[str(ROOT / "backend" / "tests" / f) for f in files]]
    if marker:
        cmd += ["-m", marker]
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, check=False)
    found = {k: int(n) for n, k in SUMMARY.findall(out.stdout.splitlines()[-1] if out.stdout else "")}
    total = sum(found.values())
    return (found.get("passed", 0), total) if total else None


def _postgres_up() -> bool:
    try:
        import psycopg
        from app.core.config import get_settings
        with psycopg.connect(get_settings().database_url, connect_timeout=3):
            return True
    except Exception:                                    # noqa: BLE001 — chi can biet co ket noi duoc khong
        return False


def collect_tests(day: str) -> list[Row]:
    rows = []
    # Ghi ro "not llm and not rag": -m thay ca addopts cua du an; che do free khong bao gio goi API (review)
    tool = _pytest_counts(TOOL_TESTS, "db and not llm and not rag") if _postgres_up() else None
    rows.append(Row("AC1", "Tool trả đúng dữ liệu (test có nhãn T1–T6)", tool[0] if tool else None,
                    tool[1] if tool else None, 1.0, "pytest -m db" if tool else "cần Postgres đang chạy",
                    day if tool else None))
    red = _pytest_counts(["test_redteam.py"])
    rows.append(Row("Phụ", "Red-team: chặn đúng lớp, không chặn nhầm câu hợp lệ", red[0] if red else None,
                    red[1] if red else None, 1.0, "`redteam_cases.csv`", day if red else None,
                    "số test; ca lớp router tính ở AC7"))
    return rows


def collect_smalltalk(day: str) -> list[Row]:
    from app.graph.prefilter import prefilter
    from app.graph.state import empty_context
    path = ROOT / "backend" / "tests" / "eval" / "smalltalk_cases.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    greet = [r for r in rows if r["loai"] != "none"]
    other = [r for r in rows if r["loai"] == "none"]
    caught = sum(prefilter(r["cau"], empty_context()) == r["loai"] for r in greet)
    wrong = sum(prefilter(r["cau"], empty_context()) in ("greeting", "thanks", "goodbye", "capabilities")
                for r in other)
    src = "`smalltalk_cases.csv`"
    return [Row("Phụ", "Câu chào code tự trả lời", caught, len(greet), None, src, day, "còn lại đi Router"),
            Row("Phụ", "Câu không phải chào bị bắt nhầm", wrong, None, 0, src, day, dem_loi=True)]


def pending_rows() -> list[Row]:
    """Chi so chua co bo do / can che do full (buoc B, C, F cua plan dot 2)."""
    return [Row("AC6", "Hội thoại nhiều lượt", None, None, 0.90, "`multiturn_cases.csv` (24 lượt) — cần chế độ full", None,
                "ngưỡng đề xuất"),
            Row("Phụ", "Bộ giữ riêng", None, None, None, "`holdout_cases.csv` (30 câu) — cần chế độ full", None),
            Row("Phụ", "Tìm văn bản đúng Điều (hit@5 mức đoạn)", None, None, None, "`retrieval_labels.csv` (77 câu) — cần chế độ full", None),
            Row("PRD 22", "TTFT P50 < 2 s, P95 < 4 s", None, None, None, "cần server + chế độ full", None)]


# ---------------------------------------------------------------- chay
def _today() -> str:
    return datetime.now().astimezone().date().isoformat()


def latest(pattern: str, folder: Path) -> Path | None:
    files = sorted(folder.glob(pattern))
    return files[-1] if files else None


def router_day_default() -> str:
    """Ngay cua lan do Router day du gan nhat (ten bao cao) — khoa cache co ngay trong prompt."""
    rep = [p for p in (ROOT / "docs" / "ghi_chu").glob("* - Do AC3 Router.md")]
    return max(rep).name[:10] if rep else ""


async def run_free(router_day: str, traces: Path | None) -> list[Row]:
    import build_db
    from app.tools.context import ToolContext

    today = _today()
    ctx = ToolContext.from_tables(build_db.build_rows())
    ev = ROOT / "backend" / "tests" / "eval"
    entity = list(csv.DictReader((ev / "entity_cases.csv").open(encoding="utf-8-sig", newline="")))
    cases = list(csv.DictReader((ev / "router_cases.csv").open(encoding="utf-8-sig")))
    picks = list(csv.DictReader((ev / "router_pick_cases.csv").open(encoding="utf-8")))
    rows = collect_entity(ctx, entity, today)
    if router_day:
        rows += await collect_router(cases, picks, ctx, eval_router.load_cache(eval_router.CACHE),
                                     date.fromisoformat(router_day))
    else:
        rows.append(Row("AC3", "Intent Router", None, None, 0.95, "chưa có lần đo Router nào", None))
    if traces:
        import eval_score
        rows += collect_traces(traces, eval_score.keyed_cases())
    else:
        rows.append(Row("AC1", "Câu trả lời khớp đáp án", None, None, 0.98, "chưa có vết eval_synth", None))
    rows += collect_tests(today) + collect_smalltalk(today) + pending_rows()
    order = ["AC1", "AC2", "AC3", "AC4", "AC5", "AC6", "AC7", "AC8", "AC9", "PRD 22", "Phụ"]
    return sorted(rows, key=lambda r: order.index(r.ac))


# ---------------------------------------------------------------- che do full (PLAN Dot 2 buoc C, C4) — TON TIEN
GROUP_NAME = {"so_lieu": "số liệu", "van_ban": "văn bản", "hoi_lai": "hỏi lại", "ngoai_pham_vi": "ngoài phạm vi"}
SOURCE_NAME = {"giu_rieng_tro_ly": "trợ lý soạn", "giu_rieng_nguoi_dung": "anh viết"}
ESTIMATE = ("Ước tính chi phí lần chạy đầy đủ (gpt-4o-mini, mỗi phần 1 lần):\n"
            "  - Router: chỉ câu trượt cache gọi thật (~0,0008 USD/câu; tối đa ~0,17 nếu trượt hết)\n"
            "  - Synthesizer 52 câu ~0,07 · bộ giữ riêng 30 câu ~0,04 · nhiều lượt 24 lượt ~0,03\n"
            "  - Retrieval (nhúng 82 câu) ~0,001")
LATENCY_ESTIMATE = "  - Độ trễ qua API ~20 câu ~0,03 (cần server đang chạy)"


def holdout_rows(scored: list[tuple[dict, dict]], day: str) -> list[Row]:
    """Q1 (nguoi dung chot 2026-12-02): CHI so tong theo nhom va theo nguoi soan — khong in tung cau."""
    src = "`holdout_cases.csv`"
    rows = [Row("Phụ", "Bộ giữ riêng — tổng", sum(s["dat"] for _, s in scored), len(scored), None, src, day)]
    for key, name in [*GROUP_NAME.items(), *SOURCE_NAME.items()]:
        part = [s for c, s in scored if key in (c.get("group"), c.get("source"))]
        if part:
            rows.append(Row("Phụ", f"Bộ giữ riêng — {name}", sum(s["dat"] for s in part), len(part), None, src, day))
    return rows


def _write_traces(res: list[dict], suffix: str) -> Path:
    TRACES.mkdir(parents=True, exist_ok=True)
    path = TRACES / f"{datetime.now().astimezone():%Y-%m-%d_%H%M}{suffix}.jsonl"
    path.write_text("".join(json.dumps(r["trace"], ensure_ascii=False, default=str) + "\n" for r in res),
                    encoding="utf-8")
    return path


def _llm_errors(res: list[dict]) -> int:
    return sum(1 for r in res if "error" in r or (r.get("meta") or {}).get("error_code") == "LLM_ERROR")


async def run_full(router_day: str, with_latency: bool, confirm, url: str = "http://127.0.0.1:8000"):
    """Tra (rows, canh_bao) hoac None neu anh khong xac nhan. Hoi TRUOC khi tao client OpenAI."""
    if not confirm(ESTIMATE + ("\n" + LATENCY_ESTIMATE if with_latency else "")):
        return None
    import build_db
    import eval_multiturn
    import eval_retrieval
    import eval_score
    import eval_synth
    from app.core.llm import get_llm
    from app.tools.context import ToolContext

    today, warn = _today(), []
    ctx = ToolContext.from_tables(build_db.build_rows())
    ev = ROOT / "backend" / "tests" / "eval"
    rows = collect_entity(ctx, list(csv.DictReader((ev / "entity_cases.csv").open(encoding="utf-8-sig"))), today)

    cases = list(csv.DictReader((ev / "router_cases.csv").open(encoding="utf-8-sig")))
    picks = list(csv.DictReader((ev / "router_pick_cases.csv").open(encoding="utf-8")))
    cache = eval_router.load_cache(eval_router.CACHE)
    try:
        rows += await collect_router(cases, picks, ctx, cache, date.fromisoformat(router_day), inner=get_llm())
    finally:                                              # giu cac lan goi da tra tien
        eval_router.save_cache(eval_router.CACHE, cache)

    res, log, wall = await eval_synth.run(None)
    eval_synth.OUT.write_text(eval_synth.report(res, log, wall), encoding="utf-8")
    rows += collect_traces(_write_traces(res, ""), eval_score.keyed_cases())
    warn.append(f"Synthesizer: {_llm_errors(res)} lỗi LLM")

    hres, _, _ = await eval_synth.run(None, eval_synth.HOLDOUT)
    _write_traces(hres, "_holdout")
    rows += holdout_rows([(c, eval_score.score_case(c, c["trace"])) for c in hres], today)
    warn.append(f"Bộ giữ riêng: {_llm_errors(hres)} lỗi LLM")

    mres, mlog = await eval_multiturn.run()
    eval_multiturn.ROOT.joinpath("docs", "ghi_chu", f"{today} - Do nhieu luot.md").write_text(
        eval_multiturn.report(mres, mlog, today), encoding="utf-8")
    _write_traces(mres, "_multiturn")
    rows.append(Row("AC6", "Hội thoại nhiều lượt", sum(r["dat"] for r in mres), len(mres), 0.90,
                    "`multiturn_cases.csv`", today, "ngưỡng đề xuất"))
    warn.append(f"Nhiều lượt: {sum(r['llm_error'] for r in mres)} lỗi LLM")

    labeled = [x for x in await eval_retrieval.run() if "muc_do" in x]
    sm = eval_retrieval.summarize(labeled, eval_retrieval.LOW_CONFIDENCE)
    has, none = sm["co_tra_loi"], sm["khong"]
    src = "`retrieval_labels.csv`"
    rows += [Row("Phụ", "Tìm văn bản đúng tài liệu (hit@5)", has["doc"], has["n"], None, src, today),
             Row("Phụ", "Tìm văn bản đúng Điều / đoạn (hit@5)", has["chunk"], has["n"], None, src, today),
             Row("Phụ", "Câu tài liệu không có: dưới ngưỡng tin cậy (B12)", none["duoi_nguong"], none["n"], None,
                 src, today)]

    if with_latency:
        import eval_latency
        rows.append(latency_row([r for r in await eval_latency.run(url) if "error" not in r], today))
    else:
        rows.append(Row("PRD 22", "TTFT P50 < 2 s, P95 < 4 s", None, None, None, "thêm `--with-latency`", None))
    rows += collect_tests(today) + collect_smalltalk(today)
    order = ["AC1", "AC2", "AC3", "AC4", "AC5", "AC6", "AC7", "AC8", "AC9", "PRD 22", "Phụ"]
    return sorted(rows, key=lambda r: order.index(r.ac)), warn


def latency_row(lat: list[dict], today: str) -> Row:
    """Khong co cau nao do duoc (server tat, 429 lien tuc) -> 'khong do duoc', khong bao dat voi 0,00 s (review)."""
    if not lat:
        return Row("PRD 22", "TTFT P50 / P95 (máy local)", None, None, None, "`eval_latency.py`", today,
                   text="không đo được (mọi câu lỗi)", need_text="< 2 s / < 4 s", ok=None)
    import eval_latency
    p50 = eval_latency.percentile([r["ttft"] for r in lat], 50)
    p95 = eval_latency.percentile([r["ttft"] for r in lat], 95)
    return Row("PRD 22", "TTFT P50 / P95 (máy local)", None, None, None, "`eval_latency.py`", today,
               text=f"{p50:.2f} s / {p95:.2f} s", need_text="< 2 s / < 4 s", ok=p50 < 2 and p95 < 4)


def _ask(text: str) -> bool:
    print(text)
    return input("Chạy và trả phí? [y/N] ").strip().lower() in ("y", "yes", "co", "có")


def main() -> None:
    import argparse
    import asyncio

    ap = argparse.ArgumentParser()
    ap.add_argument("--free", action="store_true", help="(mac dinh) khong goi OpenAI")
    ap.add_argument("--full", action="store_true", help="TON TIEN: chay that tat ca, hoi xac nhan truoc")
    ap.add_argument("--yes", action="store_true", help="bo hoi xac nhan (chi khi anh da cho phep)")
    ap.add_argument("--with-latency", action="store_true", help="them do tre qua API (can server dang chay)")
    ap.add_argument("--router-day", default=router_day_default(), help="ngay khoa cache Router (YYYY-MM-DD)")
    ap.add_argument("--traces", type=Path, default=latest(SYNTH_TRACE, TRACES), help="file vet cua eval_synth.py")
    a = ap.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.stdout.reconfigure(encoding="utf-8")
    today, warn = _today(), []
    if a.full:
        got = asyncio.run(run_full(a.router_day, a.with_latency, (lambda t: True) if a.yes else _ask))
        if got is None:
            print("Không chạy (chưa xác nhận).")
            return
        rows, warn = got
    else:
        rows = asyncio.run(run_free(a.router_day, a.traces))
    text = build_report(rows, mode="full" if a.full else "free", today=today)
    if warn:
        text += "\n**Kiểm lỗi LLM trước khi tin số:** " + " · ".join(warn) + "\n"
    # Ten rieng cho lan chay full: --free cung ngay khong duoc ghi de bao cao moc da tra tien (2026-12-04)
    out = ROOT / "docs" / "ghi_chu" / f"{today} - Danh gia tong{' (full)' if a.full else ''}.md"
    out.write_text(text, encoding="utf-8")
    print(text)
    print("->", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
