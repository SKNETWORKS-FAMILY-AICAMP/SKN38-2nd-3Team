"""데이터 안내의 '용어 설명': 주제 4개 · 용어 19개와 검색 규칙.

글은 Shortform.html(작업본)의 #sec-data-terms 그대로이고, 설명 안의 숫자는 ui.evidence.data_guide()가 근거 파일에서 계산한다.
글에 그대로 적은 값(기간 글, 3초, 10분, 70%)은 보고서·결과서 글이다(23_새형식/숫자_대조_결과.md 'v2' 절에서 근거와 맞춤).

검색은 보고서 맨 아래 스크립트의 searchGlossary와 같은 규칙이다.
- 비교 글(compact): 소문자 → NFC → 빈칸과 '·', '(', ')'를 지운다.
- 주제 이름이나 용어 줄(이름 + 짧은 설명)에 검색어가 있으면 그 용어를 보인다.
  긴 설명에만 있으면 그 용어를 보이고 펼친다(자동 펼침). 아무 데도 없으면 감춘다. 보이는 용어가 없는 주제는 감춘다.
- 다음 검색 때 자동으로 펼친 칸은 다시 접는다. 사용자가 직접 펼친 칸은 그대로 둔다(그 상태는 화면 쪽 sections/data_guide.py가 갖는다).
"""
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from ui import evidence


@dataclass(frozen=True)
class Term:
    id: int        # 쪽 전체에서 차례 번호(위젯 key data_term_<id>)
    name: str      # 용어(보고서 summary b)
    short: str     # 짧은 설명(summary span)
    long: str      # 펼치면 보이는 설명(p)


@dataclass(frozen=True)
class Topic:
    title: str
    icon: str      # Material Symbols 이름(보고서 SVG 그림과 비슷한 것)
    terms: tuple[Term, ...]


@lru_cache(maxsize=None)
def topics() -> tuple[Topic, ...]:
    d = evidence.data_guide()
    m = d["m"]
    raw = [
        ("시청 기록", "smart_display", [
            ("일반 추천", "앱이 사용자에게 추천한 영상 기록",
             "4월 22일–5월 8일 기록에는 실제 초반 스킵 여부를 표시했습니다. 4월 8–21일 기록은 이전 시청 이력을 채우는 데만 썼습니다."),
            ("유효 시청", "재생시간과 영상 길이가 모두 양수인 기록",
             f"초반 스킵은 유효 시청에 대해서만 판정합니다. 4월 22일–5월 8일 일반 추천 기록 중 중복을 제외한 유효 시청은 {d['eligible']}건입니다."),
            ("초반 스킵", "3초 미만 시청 후 영상이 끝나기 전에 넘김",
             "재생시간이 3초와 영상 길이 중 더 짧은 값보다 작을 때입니다. 예를 들어 2초짜리 영상을 끝까지 봤다면 초반 스킵으로 세지 않습니다."),
            ("기록 묶음", "같은 사용자가 같은 시각에 남긴 기록",
             "같은 사용자와 시각(time_ms)을 공유하는 기록은 영상의 시청 순서를 알 수 없어 한 묶음으로 처리했습니다. "
             f"중복 제거 후 {d['tied']}행({d['tied_pct']})이 다른 행과 사용자와 시각을 공유했습니다."),
            ("세션 경계", "시청 간격이 10분 이상이면 새 세션 시작",
             "직전 기록에서 10분 이상 지나면 새 세션으로 구분합니다. 세션 누적 스킵률은 이 경계 이후의 기록만으로 계산합니다."),
        ]),
        ("성능 지표", "bar_chart", [
            ("AP (평균 정밀도)", "실제 스킵이 위험 순위 앞쪽에 모이는 정도",
             "위험 점수가 높은 순으로 영상을 정렬했을 때 실제로 초반에 넘긴 영상이 앞에 모일수록 AP가 높아집니다. "
             f"제출 모델의 최종 테스트 AP는 {d['ap']}입니다."),
            ("기준 점수 (AP)", "전체 스킵률을 기준으로 삼은 비교 점수",
             f"모든 영상에 같은 점수를 주면 AP는 전체 스킵률과 같습니다. 최종 테스트에서는 {d['test_rows']}건 중 {d['test_skips']}건이 스킵돼 "
             f"기준 AP는 {d['base_ap']}입니다."),
            ("상위 10% 스킵률", "위험 순위 상위 10%에서 실제로 넘긴 비율",
             f"제출 모델({d['chosen']})의 위험 상위 {d['top_rows']}건 중 실제 스킵은 {d['top_skips']}건으로 {d['top_rate']}입니다. "
             f"전체 스킵 중 이 집단이 차지한 비율은 {d['recall_top']}입니다."),
            ("정밀도·재현율", "예측한 스킵 중 맞힌 비율과 실제 스킵 중 찾은 비율",
             f"정밀도는 스킵으로 예측한 {d['predicted']}건 중 맞힌 {d['tp']}건의 비율({d['precision']})입니다. "
             f"재현율은 실제 스킵 {d['test_skips']}건 중 찾아낸 {d['tp']}건의 비율({d['recall']})입니다."),
            ("Macro F1", "스킵과 비스킵의 F1 점수 평균",
             "F1은 정밀도와 재현율의 조화평균입니다. 두 분류의 F1 점수를 각각 계산한 뒤 평균합니다. "
             f"제출 모델의 최종 테스트 점수는 {d['macro_f1']}입니다."),
        ]),
        ("데이터 준비", "database", [
            ("이력 없음 (null)", "이전 기록이 없어 값을 비워 둔 상태",
             "시청 이력이 없으면 Parquet 파일에서 비율과 시간은 null로 저장합니다. 세션이 시작될 때 이전 기록 수와 세션 시청 수는 0으로 둡니다."),
            ("입력 정보", "예측할 때 모델이 참고하는 값",
             "추천 시점까지 알 수 있는 영상 길이와 이전 시청 이력 등을 사용합니다. 지금 영상에 대한 반응이나 다음 기록까지의 간격은 제외합니다."),
            ("누적률 보정", "기록이 적을수록 전체 평균을 더 반영하는 계산",
             "보정한 비율은 (스킵 건수 + m × 학습 구간 스킵률) ÷ (시청 건수 + m)입니다. "
             f"사용자에는 m={m['user']}, 세션에는 m={m['session']}을 적용해 B7의 두 입력값으로 사용합니다."),
            ("시간순 분할", "과거 기록으로 학습하고 이후 기록으로 평가",
             f"학습 시점 이후에 발생한 행동을 미리 알 수 없도록 날짜 순으로 데이터를 나눕니다. 최종 테스트에는 {d['test_days']} 기록을 사용했습니다."),
            ("개발 폴드", "학습·조정·평가를 한 번씩 진행하는 기간",
             f"조정일을 {d['cal_days']}로 바꿔 세 번 평가했습니다. 폴드마다 {d['fold_train']}건을 학습하고 세 폴드의 평균 Macro F1로 모델을 골랐습니다."),
        ]),
        ("예측과 판정", "target", [
            ("앙상블", "여러 모델의 예측을 합치는 방법",
             "여러 점수를 같은 비중으로 평균하는 방식과, 점수를 합치는 방법을 별도 모델이 학습하는 스태킹을 비교했습니다."),
            ("스태킹", "여러 모델의 점수를 새 모델로 결합하는 방식",
             "HGB, Random Forest, 로지스틱 회귀, MLP 두 개 평균의 네 점수를 로지스틱 회귀로 결합했습니다. 조정일 오전 기록으로 결합 방식을 학습한 제출 모델입니다."),
            ("임계값", "스킵으로 판정하는 최소 점수",
             f"위험 점수가 이 값 이상이면 스킵으로 판정합니다. 조정일 오후 기록에서 Macro F1이 가장 높았던 {d['threshold']}(반올림)을 사용했습니다."),
            ("확률 보정", "예측 점수를 실제 발생 확률에 맞추는 과정",
             "예를 들어 70%로 예측한 영상 중 실제로 약 70%가 스킵되도록 점수를 조정합니다. 이 분석은 확률 보정을 하지 않아 위험 점수를 확률로 해석할 수 없습니다."),
        ]),
    ]
    out, n = [], 0
    for title, icon, rows in raw:
        terms = []
        for name, short, long in rows:
            terms.append(Term(n, name, short, long))
            n += 1
        out.append(Topic(title, icon, tuple(terms)))
    return tuple(out)


def terms() -> list[Term]:
    return [t for topic in topics() for t in topic.terms]


_STRIP = re.compile(r"[\s·()]")


def compact(s: str) -> str:
    """보고서 compact: 소문자 → NFC → 빈칸·'·'·괄호 지움."""
    return _STRIP.sub("", unicodedata.normalize("NFC", s.lower()))


def search(query: str) -> list[tuple[Topic, list[tuple[Term, bool]]]]:
    """보이는 주제와 그 안의 보이는 용어: [(주제, [(용어, 긴 설명에만 맞아 펼칠 칸인지)])]. 보이는 용어가 없는 주제는 빠진다."""
    q = compact(query)
    out = []
    for topic in topics():
        title = compact(topic.title)
        shown = []
        for t in topic.terms:
            visible = q in title or q in compact(t.name + t.short)
            if visible or q in compact(t.long):
                shown.append((t, not visible))
        if shown:
            out.append((topic, shown))
    return out


def status(query: str, total: int) -> str:
    """검색 칸 옆 글(보고서 #matches): '전체 19개' / '검색 결과 2개'"""
    return f"{'검색 결과' if compact(query) else '전체'} {total}개"
