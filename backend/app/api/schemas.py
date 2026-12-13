"""Khuon vao/ra cua API (PLAN - API (v1) muc 4; PRD 19).

Bot tu choi / hoi lai / loi DB-LLM van la HTTP 200: loi nam o metadata.error_code, `answer` la cau mau (graph da xu
ly theo PRD 24). Ma HTTP khac 200 chi cho loi NGOAI graph (body sai, qua tan suat, thread dang ban, loi he thong).
"""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

MAX_MESSAGE_CHARS = 4000       # chan body khong lo; cau > 1.000 ky tu da co prefilter tra cau mau `too_long`
MAX_CHOICE_CHARS = 64


class ChatRequest(BaseModel):
    # Frontend tao UUID va luu localStorage; thieu thi server tao ho (goi thu bang curl). Chi nhan UUID: chuoi tu do
    # de doan, nguoi khac co the doc tiep hoi thoai (Q3)
    thread_id: UUID | None = None
    message: str = Field(max_length=MAX_MESSAGE_CHARS)
    choice: str | None = Field(default=None, max_length=MAX_CHOICE_CHARS)   # ma lua chon khi bam nut


class Citation(BaseModel):
    n: int | None = None       # so [n] trong cau tra loi; None: kenh cua node announcement (khong danh so)
    title: str
    url: str
    location: str | None = None


class Choice(BaseModel):
    code: str
    name: str


class Clarification(BaseModel):
    mention: str
    choices: list[Choice]
    # Cau hoi lai khong kem danh sach: frontend hien prompt + the bam tu `choices`; `answer` van du danh sach cho
    # nguoi goi API khong co giao dien (curl). Mac dinh "" cho checkpoint cu chua co truong nay
    prompt: str = ""


class Metadata(BaseModel):
    intent: str | None
    language: str | None
    error_code: str | None
    fallback_reason: str | None
    used_template: bool
    rewrites: int


class ChatResponse(BaseModel):
    thread_id: str
    answer: str
    citations: list[Citation]
    clarification: Clarification | None
    # Cau goi y theo ngu canh (PLAN - Dot 4 Trai nghiem buoc B): code chon, toi da 3; [] khi khong goi y
    suggestions: list[str] = []
    metadata: Metadata
    # Ma luot cho 👍👎 (PLAN Dot 4 buoc C): UUID; None khi log tat -> frontend an nut (anh chot Q2 = b)
    turn_id: str | None = None


MAX_COMMENT_CHARS = 500
# Ly do khi bam 👎 (anh duyet Q3 dot 4): sai thong tin / khong dung y cau hoi / thieu thong tin / khac
FeedbackReason = Literal["sai_thong_tin", "khong_dung_y", "thieu_thong_tin", "khac"]


class FeedbackRequest(BaseModel):
    thread_id: UUID
    turn_id: UUID
    rating: Literal["up", "down"]
    reason: FeedbackReason | None = None
    comment: str | None = Field(default=None, max_length=MAX_COMMENT_CHARS)


class ErrorBody(BaseModel):
    error_code: str            # INVALID_REQUEST | THREAD_BUSY | RATE_LIMITED | DAILY_LIMIT | FEEDBACK_OFF | INTERNAL_ERROR
    message: str
    answer: str | None = None  # INTERNAL_ERROR: cau xin loi song ngu de frontend hien thang
