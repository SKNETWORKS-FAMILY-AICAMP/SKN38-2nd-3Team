"""데이터 안내: 보고서 #sec-data를 옮긴 절(탭 3개: 데이터 규모 · 입력 정보 · 용어 설명).

글은 Shortform.html(작업본) 그대로이고, 숫자와 표는 ui.evidence.data_guide()가 근거 파일에서 계산한다.
- 입력 정보 표의 뜻·사용 시점 글은 보고서 글이다(근거 JSON에 없음). 열 이름과 차례, 단계별 개수(B5 13 · B6 15 · B7 17)는
  아래에서 근거(입력 열 차례)와 맞는지 확인하고, 다르면 예외를 낸다.
- 입력 범위의 값 글(hour 0~23, tab 0~31 등)은 근거 묶음 best_model.py의 검사 규칙을 옮겨 적었다.
- 용어 19개와 검색 규칙은 ui.glossary에 있다.

탭은 st.tabs(상태를 서버에 두지 않음, 누르면 브라우저 안에서만 바뀜)이고, 보고서 .switch처럼 보이게 CSS를 준다.
보고서처럼 '#sec-data-features'(입력 정보), '#sec-data-terms'(용어 설명), '#sec-data'(목차의 데이터 안내) 링크를 누르면
그 탭을 고르고 절 첫머리로 간다(보고서 스크립트의 링크 처리 show(i) + #sec-data로 이동). 아래 SCRIPT가 맡는다.
용어 검색은 보고서 searchGlossary와 같은 규칙(ui.glossary)이고, 펼침 상태는 session_state의 data_open이 갖는다.
마크다운에서 물결표 두 개는 취소선이 되므로 범위의 ~는 \\~로 적는다.
"""
import pandas as pd
import streamlit as st

from ui import evidence, theme
from ui import glossary as G

d = evidence.data_guide()
ss = st.session_state
M = d["m"]
TABS = ["데이터 규모", "입력 정보", "용어 설명"]
# 탭 링크: 보고서 hashes 차례(절 첫머리 = 첫 탭)
HASHES = ["#sec-data", "#sec-data-features", "#sec-data-terms"]

# 입력 정보 17개(보고서 표 t60): (분류, 사용한 정보, 무슨 뜻인가요?, 언제 알 수 있나요?)
WHEN_PREV = "이전 묶음의 기록 시각에 양수 재생시간 합계를 더한 시점이 현재보다 이를 때만 쓴다."
WHEN_META = "메타데이터에서 확인할 수 있으나 노출 당시와 같은 값이었는지 확인할 이력은 없다."
INPUT_ROWS = [
    ("B0", "duration_ms", "영상 길이 · 지금 후보로 뜬 영상의 길이다.", "후보 영상이 정해질 때 사용 가능하다고 가정한다."),
    ("B0", "tab", "노출 화면 · 지금 후보 영상이 노출되는 화면 종류다.", ""),
    ("B0", "hour_utc8", "시간대 · 지금 기록이 찍힌 시각을 UTC+8 기준 시(0\\~23)로 나타낸 값이다.", ""),
    ("B1", "prev_mean_play_ms", "직전 묶음 평균 재생 · 바로 이전 기록 묶음에서 유효 시청의 평균 재생 시간이다.", WHEN_PREV),
    ("B1", "prev_skip_rate", "직전 묶음 초반 스킵 비율 · 바로 이전 기록 묶음에서 유효 시청 중 초반 스킵이 차지한 비율이다.", WHEN_PREV),
    ("B1", "prev_gap_ms", "직전 기록과의 간격 · 지금 기록과 바로 이전 기록 사이의 시간이다.",
     "두 기록 시각의 간격을 알 수 있으면 쓴다. 이전 묶음 반응이 없어도 간격은 유지한다."),
    ("B2", "recent5_skip_rate", "최근 5개 초반 스킵 비율 · 사용 가능해진 과거 기록 최대 5건 중 초반 스킵이 차지한 비율이다.",
     "사용 가능해진 과거 기록만 반영한다."),
    ("B2", "session_prior_events", "세션 내 앞선 기록 수 · 같은 세션에서 지금 기록 전까지 쌓인 영상 기록 수다. 0ms 기록도 포함한다.",
     "현재 기록 시각 전까지 관측된 행만 센다."),
    ("B3", "video_type", "영상 유형 · 영상의 기본 정보(메타데이터) 유형이다.", WHEN_META),
    ("B3", "first_tag", "첫 태그 · 영상 태그 문자열에서 맨 앞에 나오는 숫자 태그다.", WHEN_META),
    ("B3", "upload_age_days", "업로드 후 경과일 · 노출일과 업로드일 사이의 날짜 차이다(UTC+8 기준).", "업로드일이 있고 노출일 이후가 아닐 때만 값이 있다."),
    ("B4", "user_past_skip_rate", "사용자 누적 초반 스킵 비율 · 사용자가 과거에 완료한 유효 일반 추천 시청 중 초반 스킵이 차지한 비율이다. "
     "4월 8일부터의 이력을 쓴다.", "과거에 완료한 유효 일반 추천 시청만 반영한다."),
    ("B5", "session_past_skip_rate", "세션 누적 초반 스킵 비율 · 현재 세션에서 완료한 유효 일반 추천 시청 중 초반 스킵이 차지한 비율이다.",
     "현재 세션에서 완료한 유효 일반 추천 시청만 반영한다."),
    ("B6", "user_past_n", "사용자 누적 시청 수 · 사용자 누적 초반 스킵 비율의 분모로 쓴 시청 수다. "
     "1건 중 1건을 넘긴 100%와 100건 중 100건을 넘긴 100%를 구분하게 해 준다.", "과거에 완료한 유효 일반 추천 시청만 센다. 이력이 없으면 0이다."),
    ("B6", "session_past_n", "세션 누적 시청 수 · 세션 누적 초반 스킵 비율의 분모로 쓴 시청 수다.",
     "현재 세션에서 완료한 유효 일반 추천 시청만 센다. 세션을 시작할 때는 0이다."),
    ("B7", "user_skip_smoothed", "보정한 사용자 누적 스킵 비율 · 시청 수가 적을 때 비율을 학습 구간의 스킵 비율 쪽으로 당긴 값이다. "
     f"(스킵 건수 + {M['user']} × 학습 양성률) ÷ (시청 건수 + {M['user']}).", "사용자 누적 비율과 시청 수에서 계산한다. 저장한 모델에는 따로 넣지 않는다."),
    ("B7", "session_skip_smoothed", "보정한 세션 누적 스킵 비율 · 같은 보정을 현재 세션 안에서 한 값이다. "
     f"(스킵 건수 + {M['session']} × 학습 양성률) ÷ (시청 건수 + {M['session']}).", "세션 누적 비율과 시청 수에서 계산한다. 저장한 모델에는 따로 넣지 않는다."),
]
if [r[1] for r in INPUT_ROWS] != d["columns"]:
    raise ValueError("입력 정보 표의 열 이름·차례가 근거(입력 열 차례)와 다름")
if any(sum(r[0] <= g for r in INPUT_ROWS) != n for g, n in evidence.INPUTS.items()):
    raise ValueError(f"입력 정보 표의 단계별 개수가 {evidence.INPUTS}와 다름")
# 입력 범위(보고서 표 t61)의 값 글: 근거 묶음 best_model.py validate_feature·validate_record의 규칙
RANGES = ["0 이상의 정수. duration_ms는 양수, hour_utc8은 0\\~23, tab은 0\\~31", "0\\~1", "0 이상의 유한한 수", "비어 있지 않은 문자열",
          f"비워 둘 수 없습니다. 나머지 {d['optional']}개는 이력이 없으면 비워 둘 수 있습니다."]

# 데이터 안내 전용 모양(보고서 #dataTabs .switch, .glossSearch, #glossary, .topic). 공통 모양은 ui/theme.py
CSS = """<style>
/* 탭: 보고서 .switch(회색 바탕 안의 흰 단추, 가운데). Streamlit 탭의 밑줄·경계선은 감춘다 */
.st-key-data_tabs [role="tablist"]{display:flex;width:fit-content;max-width:100%;margin:26px auto 6px;padding:4px;gap:3px;border-radius:11px;background:#eff0f1}
.st-key-data_tabs [role="tab"]{border-radius:8px;padding:8px 20px;height:auto;color:#545458;flex:1 0 auto;justify-content:center}
.st-key-data_tabs [role="tab"] p{font-size:.95rem;line-height:1.35}
.st-key-data_tabs [role="tab"]:hover{color:#1d1d1f}
.st-key-data_tabs [role="tab"][aria-selected="true"]{background:#fff;color:#0C457D;box-shadow:0 1px 4px #0C2A4A22,inset 0 0 0 1px #ddd}
.st-key-data_tabs [role="tab"][aria-selected="true"] p{font-weight:650}
.st-key-data_tabs .react-aria-SelectionIndicator{display:none}
@media (max-width:700px){.st-key-data_tabs [role="tablist"]{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));width:100%}
 .st-key-data_tabs [role="tab"]{padding:6px 3px}.st-key-data_tabs [role="tab"] p{font-size:.9rem}}
/* 탭 안 도착점(#sec-data-features·#sec-data-terms): 높이 0 */
[data-testid="stElementContainer"]:has(.data-anchor){height:0;min-height:0;margin-bottom:-1rem;overflow:hidden}
/* 넓은 표는 좁은 화면에서 줄이지 않고 표 안에서 가로로 민다(보고서 .t51,.t60{min-width:780px} + .overflow) */
:is(.st-key-data_splits,.st-key-data_inputs) [data-testid="stTableStyledTable"]{min-width:max(100%,780px)}
/* 입력 정보 표 칸 폭(보고서 .t60 th:nth-child(2) 22%, td:nth-child(3) 40%, .t61 첫 칸 48%) */
.st-key-data_inputs thead th:nth-child(2){width:22%}
.st-key-data_inputs td:nth-child(3){width:40%}
.st-key-data_ranges thead th:nth-child(1){width:48%}
/* 용어 검색 칸과 결과 수(보고서 .glossSearch, #matches) */
.st-key-data_search{gap:14px;margin:32px 0 36px}
.st-key-data_query{max-width:70%}
.st-key-data_query [data-testid="stTextInputRootElement"]{background:#fff;border-color:#BDC8D6;border-radius:9px;min-height:44px}
.st-key-data_search [data-testid="stCaptionContainer"] p{font-size:.92rem;color:#606065}
/* 용어: 주제 두 칸(900px 이하 한 칸, 720px) */
.st-key-data_glossary{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:44px 5%;align-items:start}
.st-key-data_glossary [class*="st-key-data_topic_"]{min-width:0;gap:0}
.st-key-data_glossary h4{display:flex;align-items:center;gap:9px;font-size:1.2rem;font-weight:620;letter-spacing:-.025em;margin:0;padding:0 0 13px;border-bottom:1px solid #A9B7C8}
.st-key-data_glossary h4 [data-testid="stIconMaterial"]{font-size:21px}
/* 주제 제목 칸: Streamlit 마크다운의 마지막 줄 음수 여백(-1rem) 때문에 첫 용어 줄이 제목 줄에 겹쳐서 되돌린다 */
.st-key-data_glossary [data-testid="stMarkdownContainer"]:has(h4){margin-bottom:0}
/* 용어 줄: 이름 8.2rem · 짧은 설명, 오른쪽 +(펼치면 −). 공통 접는 칸 규칙(가운데 제목, 화살표)을 이 칸에서는 되돌린다 */
.st-key-data_glossary [data-testid="stExpander"] details{border:0;border-bottom:1px solid #e5e5e8;border-radius:0;margin:0}
.st-key-data_glossary [data-testid="stExpander"] summary{padding:16px 29px 16px 3px;min-height:59px;font-weight:400}
.st-key-data_glossary [data-testid="stExpander"] summary:hover{background:#F5F8FC}
.st-key-data_glossary [data-testid="stExpander"] summary > span{justify-content:flex-start}
.st-key-data_glossary [data-testid="stExpander"] summary p{display:grid;grid-template-columns:8.2rem 1fr;gap:12px;align-items:baseline;text-align:left;line-height:1.55;font-weight:400;text-wrap:wrap}
.st-key-data_glossary [data-testid="stExpander"] summary strong{font-size:1rem;font-weight:600;letter-spacing:-.025em;color:#1d1d1f}
.st-key-data_glossary [data-testid="stExpander"] summary span.stMarkdownColoredText{color:#52535b!important;font-size:.935rem;letter-spacing:-.02em}
.st-key-data_glossary [data-testid="stExpander"] details[open] summary strong,.st-key-data_glossary [data-testid="stExpander"] summary:hover strong{color:#185FA4}
.st-key-data_glossary [data-testid="stExpander"] summary > span > span:has([data-testid="stIconMaterial"]){display:none}
.st-key-data_glossary [data-testid="stExpander"] summary:after{content:'';position:absolute;right:6px;top:50%;width:14px;height:14px;transform:translateY(-50%);
 background:linear-gradient(#185FA4,#185FA4) center/100% 1.5px no-repeat,linear-gradient(#185FA4,#185FA4) center/1.5px 100% no-repeat}
.st-key-data_glossary [data-testid="stExpander"] details[open] summary:after{background-size:100% 1.5px,0 0}
/* 펼친 설명: 회색 칸(보고서 .topic details p) */
.st-key-data_glossary [data-testid="stExpanderDetails"]{padding:0}
.st-key-data_glossary [data-testid="stExpanderDetails"] [data-testid="stMarkdownContainer"]{margin-bottom:0}
.st-key-data_glossary [data-testid="stExpanderDetails"] [data-testid="stMarkdownContainer"] p{max-width:none;margin:0 0 16px;padding:14px 16px;background:#f5f5f7;border-radius:8px;
 line-height:1.75;font-size:.955rem;text-align:left;text-wrap:pretty}
/* 일치하는 용어가 없을 때(보고서 #noTerms, #resetTerms) */
.st-key-data_noterms{padding:20px 0}
.st-key-data_reset button p{color:#185FA4;font-weight:600;text-decoration:underline;text-underline-offset:4px}
@media (max-width:1110px) and (min-width:901px),(max-width:600px){
 .st-key-data_glossary [data-testid="stExpander"] summary p{grid-template-columns:1fr;gap:3px}
 .st-key-data_glossary [data-testid="stExpander"] summary{padding-block:12px}}
@media (max-width:900px){.st-key-data_glossary{grid-template-columns:1fr;gap:34px;max-width:720px;margin:auto}
 .st-key-data_search{margin:20px 0 26px}}
</style>"""

# 링크로 탭 고르기(보고서 스크립트의 a[href^="#"] 처리 중 hashes 부분). 문서에 한 번만 붙인다.
# 목차의 '데이터 안내'(#sec-data)는 첫 탭을 고른 뒤 원래대로 이동하고, 탭 링크는 탭을 고른 뒤 절 첫머리(#sec-data)로 간다.
SCRIPT = """<script>
(() => {
  if (window.__dataTabs) return;
  window.__dataTabs = true;
  const hashes = %s;
  document.addEventListener('click', ev => {
    const a = ev.target.closest && ev.target.closest('a[href^="#"]');
    if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    const i = hashes.indexOf(a.getAttribute('href'));
    if (i < 0) return;
    const tab = document.querySelectorAll('.st-key-data_tabs [role="tab"]')[i];
    if (tab && tab.getAttribute('aria-selected') !== 'true') tab.click();
    if (i === 0) return;
    ev.preventDefault();
    if (location.hash !== a.hash) history.pushState(null, '', a.hash);
    document.getElementById(hashes[0].slice(1)).scrollIntoView();
  }, true);
})();
</script>""" % str(HASHES).replace("'", '"')

st.html(CSS)
theme.heading("01　/　데이터 안내", "데이터 안내",
              define="분석에 쓴 시청 기록의 규모, 모델에 넣은 입력 정보(B0~B7), 보고서에 나오는 용어를 설명합니다.")
scale, fields, terms = st.tabs(TABS, key="data_tabs")
st.html(SCRIPT, unsafe_allow_javascript=True)

with scale:
    theme.metrics([("사용자", f"{d['users']}명", "KuaiRand-1K"), ("일반 추천 원본", f"{d['raw']}행", "4월 22일–5월 8일"),
                   ("유효 시청", f"{d['eligible']}건", "중복 제거 후 길이와 재생시간이 양수")])
    st.subheader("시간순 분할", anchor=False, text_alignment="center")
    with st.container(key="data_splits"):
        theme.table(pd.DataFrame(d["splits"]).set_index("구간(UTC+8)"), num=("유효 영상", "초반 스킵", "비율"), wide=True)  # 보고서 .t51
    # 표 바로 아래 두 문단은 왼쪽 정렬. '4월 21일 23:01'은 줄이 나뉘지 않게 붙임 빈칸
    theme.para("경계는 UTC+8 기준 5/3과 5/6의 자정입니다. "
               f"파일 날짜는 4/22부터지만 UTC+8로 바꾸면 가장 이른 학습 행은 {d['first_train'].replace(' ', chr(160))}입니다.", left=True)
    theme.para(left=True, text=f"학습과 임계값 조정에는 구간이 끝나기 전에 반응이 끝난 것으로 볼 수 있는 행만 썼습니다(최종 학습 구간에서 {d['late_excluded']}건 제외). "
               f"테스트에서 같은 묶음의 이웃한 행 {d['neighbor_pairs']}쌍은 이력 정보가 서로 같았습니다.")
    folds = st.container(key="folds_data_scale", gap=None)
    with folds.expander("품질 점검과 처리"):
        theme.fpara("별도 표기가 없으면 4월 22일–5월 8일 일반 추천 원본 전체에서 센 값입니다.")
        theme.table(pd.DataFrame(d["quality"], columns=["품질 항목", "확인한 건수", "어떻게 처리했나요?"]).set_index("품질 항목"),
                    num=("확인한 건수",), first_width="23%")
    with folds.expander("영상 정보 연결"):
        theme.fpara(f"영상 유형·태그·업로드일은 영상 ID로 기본 영상 정보(메타데이터)에 연결했습니다. 연결 전과 후의 유효 행은 {d['meta_rows']}건으로 같고 "
                    f"모두 짝이 맞았습니다. 업로드일이 유효하지 않은 {d['meta_missing']}건은 관련 정보를 비워 두었고, 노출보다 뒤인 업로드일은 "
                    f"{d['future_upload']}건이었습니다. 영상 정보는 노출 당시의 값이었다고 가정했습니다. 유형·태그의 과거 값은 확인할 수 없습니다.")
    with folds.expander("표본 단위와 기록 기준"):
        theme.fpara("묶음: 같은 사용자·같은 시각의 로그를 한 묶음으로 집계합니다. 같은 시각 안의 순서는 알 수 없어, "
                    "묶음 안의 모든 영상에 같은 이전 기록 요약을 붙였습니다.")
        theme.fpara(f"영상: {d['test_rows']}개는 일반 추천 테스트 중 영상 길이와 재생시간이 유효한 영상입니다.")
        theme.fpara("시간대: UTC+8(중국 표준시)을 사용합니다. 0ms 로그: 기록 행에는 포함하지만, "
                    "양수 재생을 요구하는 스킵 판정에서는 유효 시청으로 세지 않습니다.")
        theme.fpara("정의: 스킵은 영상 길이와 3초 중 짧은 시간보다 일찍 넘긴 경우입니다.")

with fields:
    st.html(f'<span class="data-anchor" id="{HASHES[1][1:]}"></span>')
    st.subheader(f"모델 입력 정보 {d['inputs']}개", anchor=False, text_alignment="center")
    # 표 위 문단은 왼쪽 정렬로 표 칸 글자와 선을 맞추고, 뺀 정보 문장은 같은 문단 끝에 붙인다
    theme.para(f"초반 스킵 예측에 쓴 입력 정보 {d['inputs']}가지입니다. 단계(B0→B7)가 올라갈 때마다 앞 단계의 정보에 새 정보를 더합니다. "
               f"제출 모델({d['chosen']})은 {d['inputs']}가지를 모두 보고, 비교 모델({d['cmp']})은 {d['cmp_group']}까지 {d['cmp_inputs']}가지를 봅니다. "
               "지금 영상의 재생시간, 다음 기록까지의 간격, 정답, 사용자·영상 식별자는 입력에서 뺐습니다.", left=True)
    with st.container(key="data_inputs"):
        theme.table(pd.DataFrame(INPUT_ROWS, columns=["분류", "사용한 정보", "무슨 뜻인가요?", "언제 알 수 있나요?"]).set_index("분류"), wide=True)  # 보고서 .t60
    with st.container(key="folds_data_fields", gap=None).expander("저장한 모델의 입력 조건"):
        theme.fpara(f"저장한 모델에 넣는 값은 B0\\~B6의 {d['saved_inputs']}가지입니다. B7의 두 값({' '.join(d['smooth'])})은 "
                    "추론 코드가 안에서 계산하므로 따로 넣지 않습니다. 목록에 없는 항목이 들어오거나 아래 범위를 벗어나면 점수를 내지 않고 오류를 돌려줍니다.")
        ranges = [(f"{label}  \n{names}", value) for (label, names), value in zip(d["conditions"], RANGES)]
        ranges.append(("누적 시청 수와 누적 비율", "시청 수가 0이면 비율은 비어 있어야 하고, 1 이상이면 비율이 있어야 합니다. "
                                         "세션 누적 시청 수는 사용자 누적 시청 수보다 클 수 없습니다."))
        with st.container(key="data_ranges"):
            theme.table(pd.DataFrame(ranges, columns=["항목", "넣을 수 있는 값"]).set_index("항목"))


def on_query() -> None:
    """검색어가 바뀌면: 지난번에 자동으로 펼친 칸을 접고, 긴 설명에만 맞는 칸 중 접힌 것을 펼친다(보고서 searchGlossary)."""
    ss.data_query_ran = True
    for i in ss.data_auto:
        ss.data_open[i] = False
    ss.data_auto = []
    for _, shown in G.search(ss.data_query):
        for t, long_only in shown:
            if long_only and not ss.data_open.get(t.id):
                ss.data_open[t.id] = True
                ss.data_auto.append(t.id)


def reset() -> None:
    """'전체 용어 보기': 검색어를 지우고 다시 거른다(보고서 #resetTerms)."""
    ss.data_query = ""
    on_query()


def toggled(i: int) -> None:
    """칸의 펼침 값이 바뀌어 왔을 때. 바로 data_open에 넣지 않고 적어 두었다가 glossary()가 정한다(아래 settle).
    감춰진 칸은 그리지 않아 위젯 값이 지워지므로, 펼침 상태는 data_open에 따로 둔다."""
    ss.setdefault("data_toggles", []).append(i)


def settle() -> None:
    """칸 펼침 값 바뀜을 반영한다. 같은 실행에서 검색어도 바뀌었으면 버린다.
    빠르게 칠 때 검색어 요청에는 앞 실행에서 서버가 접은 칸이 브라우저에 아직 펼친 값으로 실려 오기도 해서(2026-12-13 확인:
    빠른 입력 8번 중 4번 자동으로 펼친 칸이 남음), 그 값을 사용자가 직접 펼친 것으로 읽으면 안 된다. 칸 누름과 입력은 한 요청에 함께 오지 않는다."""
    if not ss.data_query_ran:
        for i in ss.data_toggles:
            ss.data_open[i] = bool(ss.get(f"data_term_{i}", ss.data_open.get(i, False)))
    ss.data_toggles, ss.data_query_ran = [], False


@st.fragment
def glossary() -> None:
    """용어 설명: 검색 칸 · 결과 수 · 주제별 접는 칸. 검색어를 칠 때와 칸을 여닫을 때 이 부분만 다시 그린다."""
    ss.setdefault("data_query", "")
    ss.setdefault("data_open", {})
    ss.setdefault("data_auto", [])
    ss.setdefault("data_toggles", [])
    ss.setdefault("data_query_ran", False)
    settle()
    result = G.search(ss.data_query)
    total = sum(len(shown) for _, shown in result)
    with st.container(key="data_search", horizontal=True, horizontal_alignment="center", vertical_alignment="center"):
        st.text_input("용어와 설명 검색", key="data_query", placeholder="용어와 설명 검색", label_visibility="collapsed",
                      type="search", icon=":material/search:", live=True, on_change=on_query, width=320)
        st.caption(G.status(ss.data_query, total), width="content")
    with st.container(key="data_glossary"):
        for topic, shown in result:
            with st.container(key=f"data_topic_{G.topics().index(topic)}"):
                st.markdown(f"#### :primary[:material/{topic.icon}:] {topic.title}", anchors=False)
                for t, _ in shown:
                    ss[f"data_term_{t.id}"] = ss.data_open.get(t.id, False)
                    with st.expander(f"**{t.name}** :gray[{t.short}]", key=f"data_term_{t.id}", on_change=toggled, args=(t.id,)):
                        st.markdown(t.long)
    if not total:
        with st.container(key="data_noterms", horizontal_alignment="center", gap=None):
            st.markdown("일치하는 용어가 없습니다.", text_alignment="center")
            st.button("전체 용어 보기", key="data_reset", type="tertiary", on_click=reset)


with terms:
    st.html(f'<span class="data-anchor" id="{HASHES[2][1:]}"></span>')
    glossary()
