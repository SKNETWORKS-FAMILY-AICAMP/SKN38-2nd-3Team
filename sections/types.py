"""사용자 유형: 보고서 #sec-types를 옮긴 화면.

글은 Shortform.html(작업본, 2026-12-13 손볼 곳 반영판) 그대로다. 사용자 1,000명 자료는 근거 JSON에 없는 재검증 전 자료라
assets/users.json(보고서 스크립트의 const users를 값 그대로 옮김)에서 ui.users가 읽는다. 인원·중앙값·유형별 평균도 이 자료에서 센다.
'다시 검증하는 방법' 표는 보고서 글을 그대로 적었다(중앙값만 자료에서 계산).

움직이는 부분은 보고서 스크립트와 같게 동작한다(ui.users 머리 설명).
- 유형 고르기·검색 → 목록과 개인 기록을 다시 거르고, 번호가 똑같은 사람 또는 맨 앞 사람을 고른다.
- 목록 한 쪽 8명, 쪽을 넘기면 그 쪽 맨 앞 사람. 유형을 고르면 아래 두 그림에서 그 유형 막대를 남색으로.
- 좁은 화면(860px 이하)에서는 목록 대신 고르기 칸(‹ 사용자 · ›)이 보인다(CSS로 바꿈, 보고서와 같음).
"""
import pandas as pd
import streamlit as st

from ui import theme
from ui import users as U

s = U.summary()
TYPES = U.data()["types"]
DESCRIPTIONS = U.data()["descriptions"]
ss = st.session_state
NO_RESULT = "검색 결과 없음"  # 고르기 칸에 사람이 없을 때 보이는 글(보고서 picker)

theme.heading("05　/　사용자 유형", "사용자 유형별로 시청 행동이 어떻게 다를까?",
              define="사용자를 초반 스킵률과 시청 시간으로 네 유형으로 나누고, 유형마다 시청 행동을 비교합니다.")
theme.note("재검증 전 자료", "기존 앱의 user_types_v1.csv에 계산 코드가 없어 수치를 재현하지 못했습니다. 모델 평가와 구분해 보세요.",
           key="types_unverified")
theme.para(f"4월 22일–5월 5일 사용자 {s['total']:,}명의 초반 스킵률과 평균 시청 시간의 중앙값({s['median_skip']}%, {s['median_watch']}분)으로 "
           "유형을 나눴습니다. 다음 기록까지 10분 이상 비면 시청 끊김으로 봤습니다.")


def refilter() -> None:
    """유형이나 검색어가 바뀌면 처음 고를 사람과 쪽을 다시 정한다(보고서 filter)."""
    result = U.search(ss.types_group, ss.types_query)
    ss.types_sel = U.first_pick(result, ss.types_query)
    ss.types_page = U.page_of(result, ss.types_sel)


def pick(user_id: int) -> None:
    ss.types_sel = user_id


def go(ids: list[int], index: int) -> None:
    """고르기 칸(좁은 화면)에서 index번째 사람으로(보고서 goToUser)."""
    if 0 <= index < len(ids):
        ss.types_sel, ss.types_page = ids[index], index // U.PAGE


def step(ids: list[int], n: int) -> None:
    """쪽 넘김: 넘긴 쪽의 맨 앞 사람을 고른다(보고서 step)."""
    ss.types_page += n
    ss.types_sel = ids[ss.types_page * U.PAGE]


def on_person(ids: list[int]) -> None:
    if ss.types_person in ids:
        go(ids, ids.index(ss.types_person))


def erase() -> None:
    ss.types_query = ""
    refilter()


@st.fragment
def records() -> None:
    """사용자별 기록과 유형별 평균 비교. 검색어를 칠 때마다 이 부분만 다시 그린다."""
    ss.setdefault("types_group", U.ALL)
    ss.setdefault("types_query", "")
    group, query = ss.types_group, ss.types_query
    result = U.search(group, query)
    ids = [u.id for u in result]
    if ss.get("types_sel") in ids:  # 다른 화면에 다녀오면 위젯 값이 처음으로 돌아가므로 쪽을 고른 사람에 맞춘다
        ss.types_page = ids.index(ss.types_sel) // U.PAGE
    else:
        refilter()
    sel, page = ss.types_sel, ss.types_page

    with st.container(key="types_head"):
        _, mid, right = st.columns(3, vertical_alignment="center")
        mid.subheader("사용자별 기록", anchor=False, text_alignment="center")
        with right.container(key="types_search", horizontal_alignment="right"):
            st.text_input("사용자 번호 검색", key="types_query", placeholder="사용자 번호 검색", label_visibility="collapsed",
                          type="search", icon=":material/search:", live=True, on_change=refilter, width=214)
    st.radio("유형을 선택하면 사용자 목록과 개인 기록이 함께 바뀝니다.", [U.ALL, *range(len(TYPES))], key="types_group",
             horizontal=True, on_change=refilter, width="stretch",
             format_func=lambda g: f"{U.type_name(g)} :small[{s['total'] if g == U.ALL else s['counts'][g]:,}명]")

    left, right = st.columns([35, 61], gap="large")
    with left.container(key="types_roster", gap=None):
        with st.container(key="types_listhead", horizontal=True, horizontal_alignment="distribute"):
            st.markdown(f"**{U.type_name(group)} · {len(result):,}명**", width="content")
            st.caption("초반 스킵률", width="content")
        for u in result[page * U.PAGE:(page + 1) * U.PAGE]:
            st.button(f"**사용자 {u.id}** :gray[{TYPES[u.type]}] :gray[{u.skip}%]", key=f"types_row{'pick' if u.id == sel else ''}_{u.id}",
                      on_click=pick, args=(u.id,), width="stretch")
        with st.container(key="types_pager", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.button("←", key="types_prev", help="이전 페이지", disabled=page == 0, on_click=step, args=(ids, -1))
            st.markdown(f"{page + 1} / {-(-len(result) // U.PAGE)}" if result else "0 / 0")
            st.button("→", key="types_next", help="다음 페이지", disabled=(page + 1) * U.PAGE >= len(result), on_click=step, args=(ids, 1))

    with right:
        index = ids.index(sel) if sel in ids else -1
        with st.container(key="types_picker", horizontal=True, vertical_alignment="center"):
            st.button("‹", key="types_before", help="이전 사용자", disabled=index <= 0, on_click=go, args=(ids, index - 1))
            ss.types_person = NO_RESULT if sel is None else sel  # 값이 None이면 빈 칸으로 보여서 글 하나를 고른 것으로 둔다
            st.selectbox("개인 기록을 볼 사용자", ids or [NO_RESULT], key="types_person", label_visibility="collapsed",
                         disabled=not result, on_change=on_person, args=(ids,),
                         format_func=lambda i: i if i == NO_RESULT else f"사용자 {i}  ·  {ids.index(i) + 1} / {len(ids)}")
            st.button("›", key="types_after", help="다음 사용자", disabled=index < 0 or index == len(ids) - 1,
                      on_click=go, args=(ids, index + 1))
        with st.container(key="types_profile"):
            if index < 0:
                st.markdown("이 조건에 맞는 사용자가 없습니다. 다른 유형을 선택하거나 검색어를 지워 보세요.")
                st.button("검색어 지우기", key="types_erase", on_click=erase)
            else:
                u = result[index]
                st.markdown(f"#### 사용자 {u.id}　:gray[{TYPES[u.type]}]", text_alignment="center", anchors=False)
                st.caption(DESCRIPTIONS[u.type], text_alignment="center")
                with st.container(key="types_stats"):
                    for label, value in [("초반 스킵", f"{u.skip}%"), ("시청 끊김", f"{u.cut}%"), ("평균 시청 시간", f"{U.js_num(u.watch)}분"),
                                         ("하루 평균 방문", f"{U.js_num(u.visits)}번"), ("본 영상", f"{u.videos:,}개"),
                                         ("가장 많이 본 시각", f"{u.hour}시")]:
                        with st.container(gap=None):
                            st.caption(label, text_alignment="center")
                            st.markdown(f"**{value}**", text_alignment="center")
                with st.container(key="types_trend", gap=None):
                    st.markdown("**초반 스킵률 · 2일 단위 시작일**", text_alignment="center")
                    st.altair_chart(theme.trend(list(zip(U.TREND_DAYS, u.trend))), width="stretch",
                                    alt=f"사용자 {u.id}의 2일 단위 초반 스킵률")

    st.subheader("유형별 평균 비교", anchor=False, text_alignment="center")
    high = None if group == U.ALL else group
    theme.pair([("평균 초반 스킵률", s["skip_bars"], high), ("평균 시청 끊김 비율", s["cut_bars"], high)])


records()
theme.sub("사용자마다 계산한 비율을 유형별로 평균했습니다. 이탈 주의형의 시청 끊김 비율이 가장 높습니다. "
          "첫 영상에 선호 주제를 배치하는 실험을 고려할 수 있습니다.")

with st.container(key="folds_types", gap=None).expander("유형별 수치를 다시 검증하는 방법"):
    recheck = pd.DataFrame([
        ("초반 스킵 비율  \n(사용자별 · 유형 평균 · 14일 추이)",
         "KuaiRand-1K 일반 추천 기록 log\\_standard\\_4\\_22\\_to\\_5\\_08\\_1k.csv의 user\\_id, date, time\\_ms, play\\_time\\_ms, duration\\_ms",
         "결과서 정의 그대로 재생 < min(3초, 영상 길이)로 셉니다. 재생시간과 영상 길이가 모두 0보다 큰 기록만 씁니다. 14일 추이는 date를 2일씩 묶습니다."),
        ("시청 끊김 비율", "같은 기록을 사용자별 time\\_ms 순서로 늘어놓은 것",
         "다음 기록까지 10분 이상 비면 끊김으로 봅니다(결과서 B5의 세션 경계와 같은 10분). 분모를 본 영상 수로 할지 세션 수로 할지 정해야 합니다. "
         "지금 값은 한 번에 짧게 볼수록 저절로 높아지는 구조입니다."),
        ("평균 시청 시간", "같은 기록의 time\\_ms, play\\_time\\_ms",
         "10분 경계로 나눈 세션마다 첫 기록부터 마지막 영상을 다 볼 때까지의 길이를 재고, 사용자별로 평균합니다."),
        ("하루 평균 방문", "date와 위에서 나눈 세션", "하루 세션 수를 사용자별로 평균합니다. 기록이 없는 날을 평균에 넣을지 정해야 합니다."),
        ("본 영상 · 가장 많이 본 시각", "user\\_id, hourmin", "사용자별 기록 수와, 기록이 가장 많은 시(UTC+8)입니다."),
        ("네 유형과 인원", "위의 초반 스킵 비율과 평균 시청 시간",
         f"두 값을 {s['total']:,}명의 중앙값(지금 {s['median_skip']}%, {s['median_watch']}분)으로 나눠 네 칸을 만듭니다. 비슷한 사람끼리 묶는 군집 분석이 아닙니다."),
        ("기간", "지금 4/22–5/5(14일), 결과서 4/22–5/8",
         "유형을 모델 입력으로 쓰지 않는다면 테스트 기간(5/6–5/8)을 넣어도 되지만, 어느 기간인지 보고서에 적어야 합니다."),
    ], columns=["화면 값", "필요한 자료", "계산하고 확인할 것"]).set_index("화면 값")
    theme.table(recheck, first_width="23%", wide=True)  # 보고서 .t40
    theme.fpara(f"재검증에는 사용자별 원본 CSV와 계산 코드가 필요합니다. 인원 합계 {s['total']:,}명과 유형별 평균을 확인한 뒤 "
                "결과서의 기간과 정의에 맞춰 비교합니다.")
