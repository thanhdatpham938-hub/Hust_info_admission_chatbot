"""Tran chi phi ngay (PLAN - Dot 3 An toan va chi phi, buoc B; anh chot 2 USD va 3.000 luot / ngay)."""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.api.budget import DailyBudget

VN = ZoneInfo("Asia/Ho_Chi_Minh")


class Wall:
    """Dong ho tuong (epoch giay) gia."""

    def __init__(self, when: datetime):
        self.t = when.timestamp()

    def __call__(self) -> float:
        return self.t


def at(h: int, m: int = 0, day: int = 7) -> datetime:
    return datetime(2026, 12, day, h, m, tzinfo=VN)


def test_cham_tran_tien_thi_khong_cho_chay_luot_moi():
    b = DailyBudget(cap_usd=0.01, cap_turns=1000, clock=Wall(at(10)))
    b.add(0.006)
    assert b.allow()
    b.add(0.004)
    assert not b.allow()


def test_cham_tran_so_luot_thi_chan_du_chi_phi_bang_0():
    """Phong khi bang gia PRICES sai / model chua co gia (cost None): so luot khong phu thuoc bang gia."""
    b = DailyBudget(cap_usd=2.0, cap_turns=2, clock=Wall(at(10)))
    b.add(None)
    assert b.allow()
    b.add(0.0)
    assert not b.allow()


def test_qua_0_gio_gio_viet_nam_thi_dem_lai_tu_dau():
    clock = Wall(at(23, 50))
    b = DailyBudget(cap_usd=0.01, cap_turns=1000, clock=clock)
    b.add(0.02)
    assert not b.allow()
    clock.t = at(0, 5, day=8).timestamp()          # 0:05 ngay hom sau (gio VN; UTC van la ngay 7)
    assert b.allow()
    assert b.snapshot() == {"spent_usd": 0.0, "turns": 0, "cap_usd": 0.01, "cap_turns": 1000}


def test_seed_lay_so_da_tieu_hom_nay_khi_mo_lai_server():
    b = DailyBudget(cap_usd=0.01, cap_turns=1000, clock=Wall(at(10)))
    assert b.start_of_day() == at(0)
    b.seed(spent=0.009, turns=5)
    b.add(0.002)
    assert not b.allow()
    assert b.snapshot()["turns"] == 6
