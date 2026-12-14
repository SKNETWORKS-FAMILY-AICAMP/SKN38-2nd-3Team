"""사용자 유형 화면(#sec-types)의 자료와 고르기 규칙.

자료는 assets/users.json이다. 보고서 Shortform.html 맨 아래 스크립트의 const users·types·descriptions를 값 그대로 옮겼다(2026-12-13).
보고서는 이 값이 기존 앱의 user_types_v1.csv에서 왔고 계산 코드가 없어 재현하지 못한 '재검증 전 자료'라고 적는다.
모델 평가 숫자(ui.evidence)와 섞지 않는다.

고르기 규칙은 보고서 스크립트의 filter·step·goToUser와 같다.
- 거르기: 유형(전체 = -1)이 맞고, 사용자 번호 글자에 검색어(앞뒤 빈칸 제거)가 들어 있는 사람. 번호 순서 그대로.
- 거른 뒤 고른 사람: 검색어와 번호가 똑같은 사람, 없으면 맨 앞 사람. 쪽은 그 사람이 있는 쪽(한 쪽 8명).
- 쪽 넘김: 넘긴 쪽의 맨 앞 사람을 고른다.
"""
import json
import statistics
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ui.evidence import js_round

DATA = Path(__file__).resolve().parent.parent / "assets" / "users.json"
PAGE = 8  # 목록 한 쪽의 사람 수
TREND_DAYS = ["4/22", "4/24", "4/26", "4/28", "4/30", "5/2", "5/4"]  # 2일 묶음의 시작일
ALL = -1  # 유형 '전체'


@dataclass(frozen=True)
class User:
    id: int
    type: int
    skip: int  # 초반 스킵률(%)
    cut: int  # 시청 끊김 비율(%)
    watch: float  # 평균 시청 시간(분)
    visits: float  # 하루 평균 방문(번)
    videos: int  # 본 영상(개)
    hour: int  # 가장 많이 본 시각(시, UTC+8)
    trend: tuple[int | None, ...]  # 2일 묶음별 초반 스킵률(%), 기록이 없으면 None


@lru_cache(maxsize=None)
def data() -> dict:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    users = tuple(User(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7],
                       tuple(None if v == "" else int(v) for v in r[8].split("|"))) for r in raw["rows"])
    if [u.id for u in users] != list(range(len(users))) or any(len(u.trend) != len(TREND_DAYS) for u in users):
        raise ValueError("users.json: 사용자 번호가 0부터 차례대로가 아니거나 2일 묶음이 7개가 아님")
    return {"users": users, "types": tuple(raw["types"]), "descriptions": tuple(raw["descriptions"])}


def js_num(x: float) -> str:
    """자바스크립트가 숫자를 글자로 바꿀 때처럼: 10.0 → '10', 12.4 → '12.4' (보고서 u[5]+'번')."""
    return f"{x:g}"


def type_name(group: int) -> str:
    return "전체" if group == ALL else data()["types"][group]


def search(group: int, query: str) -> list[User]:
    q = query.strip()
    return [u for u in data()["users"] if (group == ALL or u.type == group) and q in str(u.id)]


def first_pick(result: list[User], query: str) -> int | None:
    """거른 뒤 처음 고를 사람: 번호가 검색어와 똑같은 사람, 없으면 맨 앞 사람, 아무도 없으면 None."""
    if not result:
        return None
    q = query.strip()
    return next((u.id for u in result if str(u.id) == q), result[0].id)


def page_of(result: list[User], user_id: int | None) -> int:
    ids = [u.id for u in result]
    return ids.index(user_id) // PAGE if user_id in ids else 0


def summary() -> dict:
    """유형별 인원·평균과 나누는 기준(중앙값). 평균은 보고서 그림처럼 사용자별 값(정수 %)의 평균을 반올림한다."""
    d = data()
    users, types = d["users"], d["types"]
    groups = [[u for u in users if u.type == t] for t in range(len(types))]
    skip = [js_round(sum(u.skip for u in g) / len(g)) for g in groups]
    cut = [js_round(sum(u.cut for u in g) / len(g)) for g in groups]
    if cut.index(max(cut)) != types.index("이탈 주의형"):
        raise ValueError("시청 끊김 비율이 가장 높은 유형이 이탈 주의형이 아님: 화면 글을 고쳐야 함")
    return {
        "total": len(users),
        "counts": [len(g) for g in groups],
        "median_skip": js_num(statistics.median(u.skip for u in users)),
        "median_watch": js_num(statistics.median(u.watch for u in users)),
        "skip_bars": [(t, v, f"{v}%") for t, v in zip(types, skip)],
        "cut_bars": [(t, v, f"{v}%") for t, v in zip(types, cut)],
    }
