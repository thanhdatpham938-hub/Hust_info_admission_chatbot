"""Tran chi phi ngay cho ca he thong (PLAN - Dot 3 An toan va chi phi, buoc B; anh chot 2 USD va 3.000 luot / ngay).

Vi sao: gioi han theo IP van ne duoc (nhieu IP, mang di dong); tran ngay chan thiet hai toi da du bi ne cach nao.
Dem trong bo nho cua MOT tien trinh (1 worker, nhu limits.py). "Ngay" theo gio Viet Nam: qua 0 gio thi dem lai.
Them tran so luot: phong khi bang gia PRICES sai / model chua co gia (chi phi None).
"""

import time
from collections.abc import Callable
from datetime import date, datetime
from datetime import time as dtime
from zoneinfo import ZoneInfo

VN = ZoneInfo("Asia/Ho_Chi_Minh")


class DailyBudget:
    def __init__(self, cap_usd: float, cap_turns: int, clock: Callable[[], float] = time.time) -> None:
        """clock: dong ho tuong (epoch giay) — test truyen dong ho gia."""
        self.cap_usd, self.cap_turns, self.clock = cap_usd, cap_turns, clock
        self.day: date = self._today()
        self.spent, self.turns = 0.0, 0

    def _today(self) -> date:
        return datetime.fromtimestamp(self.clock(), VN).date()

    def _roll(self) -> None:
        today = self._today()
        if today != self.day:
            self.day, self.spent, self.turns = today, 0.0, 0

    def start_of_day(self) -> datetime:
        """0 gio hom nay (gio VN) — moc doc tong da tieu tu turn_logs khi mo server."""
        self._roll()
        return datetime.combine(self.day, dtime(), VN)

    def seed(self, spent: float, turns: int) -> None:
        """Mo lai server giua ngay: cong so da tieu hom nay (doc tu turn_logs) -> khoi dong lai khong xoa so."""
        self._roll()
        self.spent += spent
        self.turns += turns

    def allow(self) -> bool:
        self._roll()
        return self.spent < self.cap_usd and self.turns < self.cap_turns

    def add(self, cost_usd: float | None) -> None:
        self._roll()
        self.spent += cost_usd or 0.0
        self.turns += 1

    def snapshot(self) -> dict:
        """Cho /api/health."""
        self._roll()
        return {"spent_usd": round(self.spent, 6), "turns": self.turns, "cap_usd": self.cap_usd,
                "cap_turns": self.cap_turns}
