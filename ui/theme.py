"""모든 화면이 함께 쓰는 모양: 짧은 공통 CSS, 막대 그래프, 바닥글.

색·글꼴은 .streamlit/config.toml의 테마가 맡고, 테마로 안 되는 것만 아래 CSS로 맞춘다(짧은 공통 CSS).
"""
import html
import re
import zlib
from contextlib import nullcontext

import altair as alt
import pandas as pd
import streamlit as st

INDIGO = "#185FA4"
MID = "#87898d"
RAIL = "#E3E9F1"
MUTED = "#606065"
FONT = "-apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif"

CSS = """<style>
/* 폭 기준선은 두 개뿐이다(Apple HIG Layout의
   '요소를 정렬해 훑어보기 쉽게', '글 폭을 제한하는 레이아웃 가이드'를 따름).
   - 본문 열 880px: 표·그림·카드·숫자 칸·나란한 그림처럼 열을 채우는 것. 그 전 1080px에서는 표가 1080px, 문단이 720px라 양쪽이 180px씩 들쭉날쭉했다.
   - 글 폭: 처음에는 720px(문단·작은 글·안내 칸·정의 줄, 한 줄 45자 안팎)이었다. 표와 글의 폭 차이가 커서 부자연스러워
     글도 880px로 맞췄다.
     그래서 지금은 글·표·그림·접는 칸 모두 880px 한 폭이다. 가운데 글은 문장 단위로 줄을 바꾸고(sentences), 표 바로 아래 문단은 왼쪽 정렬(para(left=True)).
   좌우 여백은 보고서 .wrap과 같다(40px · 950px 이하 28px · 700px 이하 20px). Streamlit 기본 여백(5rem)이면 좁은 화면에서 표가 괜히 가로로 밀렸다 */
[data-testid="stMainBlockContainer"].block-container{max-width:calc(880px + 80px);padding-left:40px;padding-right:40px}
@media (max-width:950px){[data-testid="stMainBlockContainer"].block-container{padding-left:28px;padding-right:28px}}
@media (max-width:700px){[data-testid="stMainBlockContainer"].block-container{padding-left:20px;padding-right:20px}}
/* 한국어는 낱말 단위로 줄을 바꾼다(보고서 body와 같음) */
[data-testid="stMain"] :is(p,li,td,th,span,div){word-break:keep-all;overflow-wrap:anywhere}
/* 회색 카드: st.container(key="card_…") */
[class*="st-key-card_"]{background:#f6f6f8;border-radius:12px;padding:30px 36px 34px}
/* 회색 안내 칸: st.container(key="note_…", width=720) (보고서 .note는 740px. 본문 글 폭 720px과 바깥선을 맞춤) */
[class*="st-key-note_"]{background:#f5f5f7;border-radius:10px;padding:16px 24px}
[class*="st-key-note_"] .ntitle{display:block;margin-bottom:4px}
/* 접는 칸 안 두 칸 목록(theme.kv): 항목 150px | 내용, 줄 선, 700px 이하는 위아래 */
[data-testid="stMain"] dl.kv{display:grid;grid-template-columns:150px 1fr;margin:8px 0 4px;padding:0;border-top:1px solid #e5e5e8}  /* Streamlit이 dl에 주는 왼쪽 34px를 없앰 */
.kv dt,.kv dd{margin:0;padding:12px 15px;border-bottom:1px solid #e5e5e8;text-wrap:pretty}
.kv dt{font-weight:600}
@media (max-width:700px){[data-testid="stMain"] dl.kv{grid-template-columns:1fr}.kv dt{padding:12px 11px 2px;border-bottom:0}.kv dd{padding:0 11px 12px}}
/* 3칸 단계: 칸마다 위에 가는 줄 (st.container(key="steps_…")) */
[class*="st-key-steps_"] [data-testid="stColumn"]{border-top:1px solid #e5e5e8;padding-top:14px}
/* 접는 칸 묶음(st.container(key="folds_…", gap=None)): 상자 대신 줄, 제목 가운데, 화살표 오른쪽 */
[class*="st-key-folds_"]{border-top:1px solid #e5e5e8;max-width:960px;margin:16px auto 0}
[data-testid="stExpander"] details{border:0;border-bottom:1px solid #e5e5e8;border-radius:0}
[data-testid="stExpander"] summary{position:relative;font-weight:550;padding:16px 36px}
[data-testid="stExpander"] summary > span{width:100%;justify-content:center}
[data-testid="stExpander"] summary p{font-size:1rem;font-weight:550;text-align:center}
[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"]{width:100%}
/* 접는 칸 안 글: 표와 같은 880px, 안쪽 여백 15px로 표 칸 글자와 왼쪽 선을 맞춘다(700px 이하 11px) */
[data-testid="stExpanderDetails"] :is([data-testid="stMarkdownContainer"] p,[data-testid="stCaptionContainer"]){max-width:none;margin-inline:0;padding-inline:15px}
@media (max-width:700px){[data-testid="stExpanderDetails"] :is([data-testid="stMarkdownContainer"] p,[data-testid="stCaptionContainer"]){padding-inline:11px}}
/* 표 바로 아래 문단(theme.para(left=True)): 왼쪽 정렬, 표 칸 글자와 같은 선 */
[class*="st-key-lefty_"] [data-testid="stMarkdownContainer"] p{padding-inline:15px}
@media (max-width:700px){[class*="st-key-lefty_"] [data-testid="stMarkdownContainer"] p{padding-inline:11px}}
/* 가운데 글의 문장 묶음(theme.sentences): 한 줄에 다 들어가지 않는 문장은 통째로 다음 줄로 */
[data-testid="stMain"] span.s{display:inline-block;max-width:100%}
/* 표(st.table): 보고서 표처럼 머리 줄 회색, 칸 여백 13px 15px(보고서 th,td. 700px 이하 11px).
   Streamlit은 칸 여백(:first-of-type 0.5rem, :not(:first-of-type) 1rem, :last-child 0.375rem)과 칸 안 글 상자 폭(max-width 25rem = 425px)을
   더 센 선택자로 정해 두어 !important가 필요하다. 글 상자 폭을 풀지 않으면 넓은 칸에서도 글이 425px에서 줄을 바꿔 오른쪽이 비고,
   머리 칸(1rem)과 본문 칸(0.375rem)의 왼쪽 끝이 어긋난다(2026-12-13 학습 설정 표). 표 안 문단은 접는 칸의 '문단 720px·가운데'도 푼다.
   줄바꿈도 Streamlit이 칸 안 글에 word-break:normal을 걸어 한글이 글자 단위로 끊긴다("중/앙값"). 보고서 body처럼 낱말 단위(keep-all)로.
   white-space: Streamlit은 칸(td)을 nowrap으로 두고 칸 안 글에 normal을 건다. 그래서 숫자 칸의 nowrap(보고서 td.num)은 table()이 칸 안 글에 따로 건다.
   글자: 보고서 table은 .94rem·줄 간격 1.6인데 보고서 뿌리 글자는 16px라 15.04px다. 앱 뿌리 글자는 17px(config baseFontSize)라 .94rem이면 15.98px가 되어 15.04px로 적는다 */
/* 자간 -.018em: 보고서 body와 같음. 본문 열이 880px로 줄어든 뒤 보통 자간이면 품질 점검 표 첫 줄이 한 줄 넘쳐 '검사했습니다.'만 남았다(12/13) */
[data-testid="stTableStyledTable"] :is(th,td){padding:13px 15px!important;font-size:15.04px;line-height:1.6;letter-spacing:-.018em;color:#1d1d1f;vertical-align:top}
[data-testid="stTableStyledTable"] :is(th,td) > div{max-width:none!important}
[data-testid="stTableStyledTable"] :is(th,td) :is(div,p){word-break:keep-all!important;overflow-wrap:anywhere!important;line-height:inherit!important}
/* 접는 칸 안: 보고서 details는 960px, 안쪽(.inset) 좌우 여백 0이라 표가 960px다. Streamlit 기본 좌우 여백(1rem)을 빼 표 폭을 맞춘다(문단은 위 720px 가운데 그대로) */
[data-testid="stExpanderDetails"]{padding-left:0!important;padding-right:0!important}
[data-testid="stTableStyledTable"] :is(th,td) p{max-width:none!important;margin-inline:0!important;padding-inline:0!important}
@media (max-width:700px){[data-testid="stTableStyledTable"] :is(th,td){padding:11px!important}}
[data-testid="stTableStyledTable"] thead th{background:#f5f5f7}
[data-testid="stTableStyledTable"] :is(thead th,tbody th) p{font-weight:550}
/* 제목 크기(보고서 h2 2rem, h3 1.375rem, 접는 칸 안 h3 1.125rem). 큰 숫자(마크다운 ##)는 stHeading이 아니라 그대로 */
[data-testid="stHeading"] h2{font-size:2rem}
[data-testid="stHeading"] h3{font-size:1.375rem}
[data-testid="stExpanderDetails"] h4{font-size:1.125rem}
/* 좁은 화면 제목(보고서 h1 clamp 2rem~, 700px 이하 h2 1.625rem·h3 1.25rem) */
@media (max-width:640px){[data-testid="stMain"] h1{font-size:2rem}}
@media (max-width:700px){[data-testid="stHeading"] h2{font-size:1.625rem}[data-testid="stHeading"] h3{font-size:1.25rem}}
/* 줄바꿈: 문단과 작은 글은 pretty(줄을 글 폭 끝까지 채우고 마지막 줄에 낱말 하나만 남지 않게), 제목만 balance.
   그 전에는 문단에도 balance(보고서와 같음)를 걸어, 720px 상자 안에서 실제 글 폭이 문단마다 380~590px로 달라지고
   줄을 반으로 나누느라 "(최종 학습 / 구간에서"처럼 어정쩡한 곳에서 끊겼다 */
[data-testid="stMarkdown"] p,[data-testid="stCaptionContainer"]{text-wrap:pretty}
[data-testid="stHeading"] :is(h1,h2,h3,h4){text-wrap:balance}
/* 나란한 그림(theme.pair): 950px 이하는 위아래로(보고서 .pair 한 칸, 사이 28px) */
@media (max-width:950px){[class*="st-key-pair_"] [data-testid="stHorizontalBlock"]{flex-wrap:wrap;row-gap:28px}
 [class*="st-key-pair_"] [data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important;min-width:100%!important}}
/* 절 제목 아래 한 줄 정의(theme.definition, 보고서 .def: 15px 남색 500, 제목과 14px, 아래 요소와 26px) */
.op-def{font-size:15px;color:#185FA4;font-weight:500;text-align:center;max-width:880px;margin:0 auto;line-height:1.6;text-wrap:pretty}
/* 말머리 '소개'(보고서 .def .tag: 정의 줄과 아래 문단이 섞여 읽히지 않게) */
.op-def .op-tag{display:inline-block;margin-right:6px;padding:2px 9px;border-radius:6px;background:#E9F1FA;color:#0C457D;font-size:13px;font-weight:650;line-height:1.6;vertical-align:1px}
/* 아래 요소와 26px(보고서 .def+*{margin-top:26px}): 칸 사이 1rem(17px) + 9px. 바로 뒤가 탭 줄이면 탭 줄 자체 위 여백은 뺀다. 글자는 px(앱 rem = 17px) */
[data-testid="stElementContainer"]:has(.op-def){margin-top:-2px;margin-bottom:9px}
[data-testid="stElementContainer"]:has(.op-def) + [data-testid="stTabs"] [role="tablist"]{margin-top:0}
/* 다른 절로 가는 링크(theme.jump): 보고서 a.jump는 남색 밑줄 글, a.goto는 테두리 단추 */
[class*="st-key-jump_"] a{font-weight:550;text-underline-offset:5px}
[class*="st-key-goto_"] a{display:inline-flex;align-items:center;gap:18px;min-height:44px;box-sizing:border-box;padding:9px 18px;border:1px solid #c7c9ca;border-radius:10px;color:#1d1d1f!important;text-decoration:none!important;font-weight:550;font-size:.94rem}
[class*="st-key-goto_"] a:hover{background:#f5f5f7}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"]{position:absolute;right:10px;top:50%;transform:translateY(-50%)}
/* 전환 단추(theme.switch, 보고서 .switch): 회색 바탕 안에서 고른 칸만 흰 단추. 좁은 화면에서는 3칸이 폭을 채운다 */
[class*="st-key-switch_"] [role="radiogroup"]{background:#eff0f1;border-radius:11px;padding:4px;gap:3px}
[class*="st-key-switch_"] [role="radio"]{border:0!important;border-radius:8px!important;background:transparent!important;color:#545458;padding:8px 20px;margin:0!important;min-height:0}
[class*="st-key-switch_"] [role="radio"] p{font-size:.95rem}
[class*="st-key-switch_"] [role="radio"][aria-checked="true"]{background:#fff!important;color:#0C457D!important;box-shadow:0 1px 4px #0C2A4A22,inset 0 0 0 1px #ddd}
[class*="st-key-switch_"] [role="radio"][aria-checked="true"] p{font-weight:650}
@media (max-width:700px){[class*="st-key-switch_"] :is([data-testid="stElementContainer"],[data-testid="stButtonGroup"]){width:100%!important}
 [class*="st-key-switch_"] [role="radiogroup"]{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));width:100%;max-width:none}
 [class*="st-key-switch_"] [role="radio"]{padding:6px 3px}[class*="st-key-switch_"] [role="radio"] p{font-size:.9rem}}
/* 가는 막대(theme.rail, 보고서 .rail): 높이 10px, 남색 채움 */
[class*="st-key-rail_"] [data-testid="stProgressBarTrack"]{height:10px;border-radius:3px;background:#eeeff0}
[class*="st-key-rail_"] [data-testid="stProgressBarTrack"] > div{border-radius:3px;background:#185FA4}
/* 데이터 시연 실제 집계: 좁은 화면에서도 3칸을 한 줄에(보고서 #actualResult). 폭은 본문 열(880px)을 채운다(보고서 850px과 15px 차이로 어긋나 보여서, 2026-12-13) */
@media (max-width:700px){.st-key-demo_actual_metrics [data-testid="stHorizontalBlock"]{flex-wrap:nowrap}
 .st-key-demo_actual_metrics [data-testid="stColumn"]{min-width:0!important;width:auto!important;flex:1 1 0!important}
 .st-key-demo_actual_metrics h2{font-size:clamp(1rem,4.6vw,1.45rem)}
 .st-key-demo_actual_metrics [data-testid="stColumn"] + [data-testid="stColumn"]{border-left:1px solid #e5e5e8}}
/* 영상 100개 칸 그림(theme.matrix, 보고서 #matrix)과 옆 글. 좁은 화면에서는 글이 위로 */
.matrix{display:grid;grid-template-columns:repeat(10,1fr);gap:5px;width:190px}
.matrix > *{aspect-ratio:1;background:#fff;border:1px solid #87898d;border-radius:3px}
.matrix b{background:#185FA4;border-color:#185FA4}
.st-key-demo_hundred{gap:48px}
.st-key-demo_sample_result h2{font-size:2rem}
@media (max-width:700px){.st-key-demo_hundred{flex-direction:column-reverse;gap:20px}.st-key-demo_sample_result h2{font-size:1.65rem}}
/* 사용자 유형(sections/types.py, 보고서 .records): 유형 고르기는 알약 5칸, 고른 칸은 남색 테두리 */
.st-key-types_group [data-testid="stWidgetLabel"]{display:flex;justify-content:center;width:100%;margin-bottom:8px}
.st-key-types_group [data-testid="stWidgetLabel"] p{font-size:.96rem;color:#606065}
.st-key-types_group [data-testid="stRadioGroup"]{display:grid;grid-template-columns:.88fr .98fr 1.1fr 1.1fr 1.1fr;gap:10px;width:100%;align-items:stretch}
.st-key-types_group [data-testid="stRadioOption"]{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin:0;border:1px solid #BFCAD8;border-radius:24px;padding:7px 12px}
.st-key-types_group [data-testid="stRadioOption"]:hover{border-color:#185FA4;background:#F4F8FC}
.st-key-types_group [data-testid="stRadioOption"][data-selected="true"]{border-color:#185FA4;background:#E9F1FA;color:#0C457D;box-shadow:inset 0 0 0 1px #185FA4}
.st-key-types_group [data-testid="stRadioOption"][data-selected="true"] p{font-weight:650}
.st-key-types_group [data-testid="stRadioOption"] p > span{margin-left:6px;color:#606065;font-weight:400}
@media (max-width:1020px){.st-key-types_group [data-testid="stRadioGroup"]{grid-template-columns:.7fr .9fr repeat(3,1fr);gap:7px}
 .st-key-types_group [data-testid="stRadioOption"]{padding:6px}.st-key-types_group [data-testid="stRadioOption"] p > span{display:none}}
@media (max-width:700px){.st-key-types_group [data-testid="stRadioGroup"]{grid-template-columns:auto 1fr 1fr}
 .st-key-types_group [data-testid="stRadioGroup"] > div:first-child{grid-row:span 2}
 .st-key-types_group [data-testid="stRadioOption"]{border-radius:10px;flex:1 1 auto;align-self:stretch}
 .st-key-types_group [data-testid="stRadioGroup"] > div:first-child [data-testid="stRadioOption"] > div{flex-direction:column}}
/* 사용자 목록: 줄마다 단추 하나(이름 · 유형 · 스킵률 3칸), 고른 줄은 연한 남색 */
.st-key-types_listhead{border-bottom:1px solid #e5e5e8;padding:0 12px 8px;margin-bottom:4px}
.st-key-types_listhead p{font-size:.875rem}
[class*="st-key-types_row"] button{width:100%;min-height:44px;padding:0 12px;border:1px solid transparent;border-radius:6px;background:transparent;justify-content:stretch}
[class*="st-key-types_row"] button > div,[class*="st-key-types_row"] button > div > span,[class*="st-key-types_row"] [data-testid="stMarkdownContainer"]{width:100%}
[class*="st-key-types_row"] button p{display:grid;grid-template-columns:1.1fr 1fr auto;gap:8px;text-align:left;font-size:.94rem}
[class*="st-key-types_row"] button strong{font-weight:550}
[class*="st-key-types_row"] button span.stMarkdownColoredText{color:#515458!important}
[class*="st-key-types_row_"] button:hover{background:#f5f5f7;border-color:transparent;color:inherit}
[class*="st-key-types_rowpick_"] button,[class*="st-key-types_rowpick_"] button:hover{border-color:#185FA4;background:#E9F1FA;box-shadow:inset 0 0 0 1px #185FA4}
[class*="st-key-types_rowpick_"] button :is(strong,span.stMarkdownColoredText){color:#0C457D!important}
[class*="st-key-types_rowpick_"] button strong{font-weight:700}
.st-key-types_pager{margin-top:8px}
.st-key-types_pager p{font-size:.9375rem;color:#606065}
:is(.st-key-types_pager,.st-key-types_picker) button{min-width:44px;min-height:44px;border-color:#BDC8D6;border-radius:9px}
:is(.st-key-types_pager,.st-key-types_picker) button:disabled{opacity:.35}
/* 검색 칸과 고르기 칸: 흰 바탕, 회색 테두리(보고서 .find input, #picker select) */
.st-key-types_query [data-testid="stTextInputRootElement"],.st-key-types_person .react-aria-ComboBox [role="group"]{background:#fff;border-color:#BDC8D6;border-radius:9px;min-height:44px}
.st-key-types_person input{text-align:center}
/* 개인 기록: 회색 칸, 숫자 3칸씩 두 줄, 아래 2일 단위 막대 */
.st-key-types_profile{background:#f5f5f7;border-radius:12px;padding:26px 30px}
.st-key-types_profile h4{font-size:1.375rem;padding:0}
.st-key-types_profile h4 span.stMarkdownColoredText{font-size:1rem;font-weight:450}
.st-key-types_stats{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
.st-key-types_stats strong{font-size:1.25rem;font-weight:550}
.st-key-types_trend{border-top:1px solid #dddddd;margin-top:14px;padding-top:16px}
/* 좁은 화면(860px 이하): 목록을 감추고 고르기 칸(‹ 사용자 ›)을 보인다(보고서와 같음) */
.st-key-types_picker{display:none!important}
.st-key-types_picker button{font-size:1.5rem;line-height:1}
@media (max-width:860px){[data-testid="stColumn"]:has(.st-key-types_roster){display:none}
 [data-testid="stColumn"]:has(.st-key-types_profile){flex:1 1 100%!important;width:100%!important;min-width:100%!important}
 .st-key-types_picker{display:flex!important;flex-wrap:nowrap;margin-bottom:4px}
 .st-key-types_profile{padding:18px}.st-key-types_stats{gap:10px}}
@media (max-width:700px){.st-key-types_profile{padding:16px 12px}.st-key-types_stats{grid-template-columns:1fr 1fr;gap:11px}
 .st-key-types_stats strong{font-size:1.12rem}.st-key-types_profile h4{font-size:1.22rem}}
@media (max-width:640px){.st-key-types_head [data-testid="stColumn"]:first-child{display:none}.st-key-types_search{align-items:center}}
</style>"""


def apply_css() -> None:
    st.html(CSS)


def _high(highlight: bool | int | None) -> int | None:
    """강조할 막대 순번: True → 0(첫 막대), False·None → 없음, 정수 → 그 순번."""
    if isinstance(highlight, bool):
        return 0 if highlight else None
    return highlight


def bars(rows: list[tuple[str, float, str]], highlight_first: bool | int | None = True, label_width: int = 116) -> alt.LayerChart:
    """보고서의 가로 막대(이름 · 회색 레일 · 값). rows = [(이름, 0~100 값, 표시 글)]

    highlight_first: True면 첫 막대, 정수면 그 순번의 막대를 남색으로(보고서 .bar.high). False·None이면 강조 없음.
    label_width: 이름 칸의 최대 폭(px). 그래프가 좁으면 폭 × 0.42(최소 96px)까지 줄고, 넘치는 이름은 말줄임표로 잘린다.
    이름 칸은 축 폭(minExtent=maxExtent=label_width)으로 고정한다. 없으면 Vega가 글자 폭을 한 번 더 비워 막대가 짧아진다.
    x축은 axis=None으로 지우면 Streamlit 1.68이 겹친 그래프를 그리지 못한다(빈 칸, 브라우저 오류 forEach).
    그래서 configure_axisX로 축의 선·글자만 숨긴다(2026-12-13 확인).
    """
    df, y, fs = _frame(rows, highlight_first, label_width)
    rail = alt.Chart(df).mark_bar(color=RAIL, cornerRadius=3, height=9).encode(y=y, x=alt.datum(100))
    bar = alt.Chart(df).mark_bar(cornerRadius=3, height=9).encode(
        y=y, x=alt.X("값:Q", scale=alt.Scale(domain=[0, 100]), title=None), color=alt.Color("색:N", scale=None))
    text = alt.Chart(df).mark_text(align="right", dx=62, fontSize=fs, fontWeight=600, color="#464648").encode(
        y=y, x=alt.datum(100), text="표시:N")
    return (rail + bar + text).properties(height=34 * len(df), padding={"left": 0, "right": 4, "top": 4, "bottom": 4}) \
        .configure_view(stroke=None).configure(background="transparent", font=FONT) \
        .configure_axisX(grid=False, labels=False, ticks=False, domain=False, title=None)


def _frame(rows, highlight_first, label_width):
    """bars·dots 공통: 자료표(이름·값·표시·순서·색)와 이름 축, 글자 크기 식."""
    df = pd.DataFrame(rows, columns=["이름", "값", "표시"])
    df["순서"] = range(len(df))
    hi = _high(highlight_first)
    df["색"] = [INDIGO if i == hi else MID for i in range(len(df))]
    first = df["이름"].iloc[hi].replace("'", "\\'") if hi is not None else None
    is_first = f"datum.value == '{first}'" if first else "false"
    # 이름 칸 폭은 그래프 폭에 따라 줄인다: min(label_width, max(96px, 그래프 폭 × 0.42)). 좁은 그래프(480px 미만)에서는 글자도 13px.
    # 그 전에는 늘 label_width(200px 안팎)라 휴대폰 폭에서 막대가 30px쯤으로 짧았다
    lw = alt.ExprRef(expr=f"min({label_width}, max(96, containerSize()[0] * 0.42))")
    lim = alt.ExprRef(expr=f"min({label_width}, max(96, containerSize()[0] * 0.42)) - 8")
    fs = alt.ExprRef(expr="containerSize()[0] < 480 ? 13 : 15")
    y = alt.Y("이름:N", sort=alt.SortField("순서"), title=None,
              axis=alt.Axis(domain=False, ticks=False, labelAlign="left", labelPadding=lw, labelFontSize=fs, labelLimit=lim,
                            minExtent=lw, maxExtent=lw,
                            labelColor=alt.ExprRef(expr=f"{is_first} ? '{INDIGO}' : '#464648'"),
                            labelFontWeight=alt.ExprRef(expr=f"{is_first} ? 600 : 400")))
    return df, y, fs


def dots(rows: list[tuple[str, float, str]], domain: tuple[float, float], highlight_first: bool | int | None = True,
         label_width: int = 200) -> alt.LayerChart:
    """값이 서로 아주 가까운 비교용 점 그림. rows는 bars와 같다(0~100 값). domain = 가로축 범위(0~1 단위, 예 (0.679, 0.686)).

    막대는 0에서 시작해야 길이가 정직해서, 축을 좁힐 때는 막대 대신 점을 찍고 아래 눈금(0.001 간격)과 세로 눈금선을 보여
    축을 잘랐다는 것이 그림에 드러나게 한다(개발 구간 평균 Macro F1).
    자료 열은 bars와 같아(이름·값·표시·색) 검사 A5가 같은 방법으로 읽는다.
    """
    df, y, fs = _frame(rows, highlight_first, label_width)
    lo, hi = domain
    df["점"] = df["값"] / 100
    xs = alt.Scale(domain=[lo, hi], clamp=True, nice=False, zero=False)
    ticks = [round(lo + i / 1000, 3) for i in range(int(round((hi - lo) * 1000)) + 1)]
    x = alt.X("점:Q", scale=xs, title=None,
              axis=alt.Axis(values=ticks, format=".3f", grid=True, gridColor="#ececef", domain=False, ticks=False,
                            labelColor=MUTED, labelFontSize=12, labelPadding=8, labelOverlap=True, labelFlush=True))
    rail = alt.Chart(df).mark_rule(color=RAIL, strokeWidth=2).encode(y=y, x=alt.datum(lo), x2=alt.datum(hi))
    dot = alt.Chart(df).mark_circle(size=190, opacity=1, stroke="#fff", strokeWidth=2).encode(
        y=y, x=x, color=alt.Color("색:N", scale=None), tooltip=[alt.Tooltip("이름:N", title="모델"), alt.Tooltip("표시:N", title="Macro F1")])
    text = alt.Chart(df).mark_text(align="right", dx=62, fontSize=fs, fontWeight=600, color="#464648").encode(
        y=y, x=alt.datum(hi), text="표시:N")
    return (rail + dot + text).properties(height=34 * len(df), padding={"left": 0, "right": 4, "top": 4, "bottom": 4}) \
        .configure_view(stroke=None).configure(background="transparent", font=FONT)


def heading(eyebrow: str, title: str, define: str | None = None) -> None:
    """절 머리: 작은 회색 머리말(보고서 .eyebrow) + 제목(h2) + 한 줄 정의(보고서 p.def). 목차 링크의 도착점은 절 표지(ui.onepage)라 제목에는 anchor를 달지 않는다."""
    st.caption(eyebrow, text_alignment="center")
    st.header(title, anchor=False, text_alignment="center")
    if define:
        definition(define)


def definition(text: str) -> None:
    """절 제목 바로 아래 한 줄 정의(보고서 p.def). 남색 15px, 가운데 720px.
    앞에 말머리 '소개'(보고서 b.tag): 정의 줄이 아래 결과 문단과 섞여 읽히지 않게 붙였다. 아래 결과 문단은 화살표 없이 그 전 모양(theme.para·가운데)이다."""
    st.html(f'<p class="op-def"><b class="op-tag">소개</b> {html.escape(text)}</p>')


def jump(label: str, target: str, key: str, button: bool = False) -> None:
    """같은 쪽의 다른 절로 가는 링크(보고서 a.jump, button=True면 a.goto 단추). target은 ui.onepage.SECTIONS의 절 id 등 '#…'."""
    with st.container(horizontal_alignment="center", key=f"{'goto' if button else 'jump'}_{key}"):
        st.markdown(f"[{label}]({target})", text_alignment="center")


SENTENCE = re.compile(r"(?<=[.?!])\s+(?=\S)")  # 빈칸 앞의 마침표만 문장 끝(0.4320처럼 빈칸 없는 점은 나누지 않음)
DIRECTIVE = re.compile(r":(\w+)\[")


def sentences(text: str) -> str:
    """가운데 정렬 글을 문장마다 <span class="s">(inline-block)로 묶는다. 그러면 둘째 문장이 첫 줄 끝에 몇 낱말만 걸리지 않고,
    한 줄에 다 들어가지 않는 문장은 통째로 다음 줄로 간다. 한 줄보다 긴 문장은 그 안에서 줄을 바꾼다.
    문장을 넘는 :gray[…]와 **…**는 문장마다 닫고 다시 연다. 마크다운으로 보내므로 unsafe_allow_html=True로 그린다."""
    parts = SENTENCE.split(text)
    if len(parts) < 2:
        return text
    out, carry = [], ""
    for part in parts:
        part = carry + part
        carry = ""
        opened = [m.group(0) for m in DIRECTIVE.finditer(part)]
        if len(opened) > part.count("]"):  # 닫히지 않은 :이름[ 는 이 문장에서 닫고 다음 문장에서 다시 연다
            carry += opened[-1]
            part += "]"
        if part.count("**") % 2:
            carry = "**" + carry
            part += "**"
        out.append(f'<span class="s">{part}</span>')
    return " ".join(out)


def para(text: str, width: int = 880, left: bool = False) -> None:
    """본문 문단: 가운데 880px 열, 문장 단위 줄바꿈. left=True면 표 바로 아래 문단: 왼쪽 정렬, 표 칸 글자와 같은 선."""
    if left:
        key = "lefty_" + format(zlib.crc32(text.encode()), "08x")
        with st.container(key=key):
            st.markdown(sentences(text), width=width, text_alignment="left", unsafe_allow_html=True)  # 왼쪽 정렬도 문장 단위
        return
    with st.container(horizontal_alignment="center"):
        st.markdown(sentences(text), width=width, text_alignment="center", unsafe_allow_html=True)


def metrics(items: list[tuple[str, str, str | None]], accent_first: bool | int = False, key: str | None = None) -> None:
    """큰 숫자 칸(보고서 dl.metrics): [(이름, 값, 작은 글 또는 None)]. 칸 사이 세로줄, 좁은 화면에서는 세로로 쌓인다.

    accent_first: True면 첫 칸, 정수면 그 순번 칸의 값을 남색으로. key: 칸 묶음의 이름(st-key-<key>, CSS로 좁은 화면 배치를 바꿀 때).
    """
    hi = _high(accent_first)
    with st.container(key=key, gap=None) if key else nullcontext():  # key가 없으면 1·2단계 화면과 같은 구조
        for i, (col, (label, value, sub)) in enumerate(zip(st.columns(len(items), divider=True), items)):
            with col, st.container(gap=None):
                st.caption(label, text_alignment="center")
                st.markdown(f"## :primary[{value}]" if i == hi else f"## {value}", text_alignment="center", anchors=False)
                if sub is not None:
                    st.caption(sub, text_alignment="center")


def figure(caption: str, rows: list[tuple[str, float, str]], highlight_first: bool | int | None = False, label_width: int = 200,
           domain: tuple[float, float] | None = None) -> None:
    """제목 붙은 가로 막대 그림(보고서 figure + figcaption). domain을 주면 막대 대신 좁힌 축의 점 그림(dots)."""
    st.markdown(f"**{caption}**", text_alignment="center")
    chart = dots(rows, domain, highlight_first, label_width) if domain else bars(rows, highlight_first, label_width)
    st.altair_chart(chart, width="stretch", alt=caption)


def pair(figs: list[tuple[str, list, bool | int | None]]) -> None:
    """그림 두 개를 나란히(보고서 .pair). figs = [(제목, rows, 강조: True=첫 막대 · 정수=그 순번 · None=없음)].
    950px 이하에서는 위아래로 쌓는다(보고서 @media(max-width:950px) .pair 한 칸). Streamlit 기본은 640px 이하에서만 쌓아
    그 사이 폭에서 막대가 아주 짧아졌다. key는 제목에서 만든다(쪽 전체에서 겹치지 않게)."""
    key = "pair_" + format(zlib.crc32("|".join(c for c, _, _ in figs).encode()), "08x")
    with st.container(key=key):
        for col, (caption, rows, high) in zip(st.columns(2, gap="medium"), figs):
            with col:
                figure(caption, rows, high)


# 표에서 고른 줄(보고서 tr.pick): 연한 남색 바탕, 진한 남색 굵은 글자, 이름 앞 ✓
PICK = "background-color:#E9F1FA;color:#0C457D;font-weight:600"


def table(df: pd.DataFrame, num: tuple[str, ...] = (), pick: str | None = None, first_width: str | None = None,
          wide: bool = False) -> None:
    """보고서 표(st.table). df의 인덱스가 줄 머리(th scope=row)가 된다.

    num: 오른쪽 정렬할 숫자 칸(보고서 .num). pick: 강조할 줄의 인덱스 이름(앞에 ✓를 붙인다).
    first_width: 줄 머리 칸 폭(보고서 .t14 th:first-child{width:23%} 등).
    wide: 보고서 .t20·.t40·.t51·.t60처럼 최소 폭 780px(아니면 570px, 보고서 table{min-width:570px}).
      표는 늘 칸 폭을 채우고(width 100%, 가운데) 칸이 최소 폭보다 좁으면 줄이지 않고 표 안에서 가로로 민다(보고서 .overflow).
      Streamlit 표 바깥 칸이 이미 overflow:auto라 min-width만 준다. 값은 max(100%, N px): 그냥 N px를 주면 Streamlit의
      min-width:100%를 덮어 넓은 화면에서 표가 N px로 왼쪽에 붙는다(2026-12-13 데이터 안내 시간순 분할 표). 선택자 ""는 표 자신(#T_<uuid>).
    pandas Styler의 줄 머리 꾸밈(apply_index)은 Streamlit이 옮기지 않아, 고른 줄과 숫자 칸 머리는 table_styles(CSS)로 꾸민다.
    Streamlit은 칸마다 style="text-align:left"를 직접 넣으므로 정렬에는 !important가 필요하다(2026-12-13 확인).
    pandas는 선택자를 쉼표에서 나누므로 :is(a,b) 대신 선택자를 하나씩 적는다.
    """
    styles = [{"selector": "", "props": f"min-width:max(100%, {780 if wide else 570}px)"}]
    styles += [{"selector": f"thead th:nth-child({list(df.columns).index(c) + 2})", "props": "text-align:right !important"} for c in num]
    if first_width:
        styles.append({"selector": "thead th:nth-child(1)", "props": f"width:{first_width}"})
    if pick is not None:
        row = list(df.index).index(pick) + 1
        df = df.rename(index={pick: f"✓ {pick}"})
        styles += [{"selector": f"tbody tr:nth-child({row}) {el}", "props": PICK} for el in ("th", "td", "p")]
    sty = df.style.set_table_styles(styles)
    if num:
        sty = sty.set_properties(subset=list(num), **{"text-align": "right !important", "white-space": "nowrap"})
        # 칸에 건 nowrap은 Streamlit이 칸 안 글 상자에 건 white-space:normal에 진다("1,299,243 / 527,205"가 세 줄). 칸 안 글에도 건다(보고서 td.num)
        styles += [{"selector": f"tbody td:nth-child({list(df.columns).index(c) + 2}) {el}", "props": "white-space:nowrap !important"}
                   for c in num for el in ("div", "p")]
        sty = sty.set_table_styles(styles)
    st.table(sty, border="horizontal")


def switch(label: str, options: list[str], key: str) -> int:
    """전환 단추(보고서 .switch): 가운데, 늘 하나가 골라져 있다(required). 고른 순번을 돌려준다.

    label은 화면에 보이지 않고 읽기 도구에만 쓰인다. 숫자를 넣지 않는다(검사 A2가 화면 글자로 숫자를 센다).
    """
    with st.container(horizontal_alignment="center", key=f"switch_{key}"):
        name = st.segmented_control(label, options, default=options[0], required=True, key=key, label_visibility="collapsed")
    return options.index(name)


def rail(value: float, key: str) -> None:
    """가는 가로 막대 하나(보고서 #actualResult .rail): 0~100 값, 남색 채움."""
    with st.container(key=f"rail_{key}"):
        st.progress(value / 100)


def matrix(n: int) -> None:
    """영상 100개 칸 그림(보고서 #matrix): 10×10, 앞 n칸 남색. 옆 글과 같은 내용이라 읽기 도구에는 숨긴다.

    그래프(Altair)로 그리면 검사 A3·A5가 세는 그래프 수가 보고서 figure 수와 어긋나서 짧은 HTML로 둔다.
    """
    st.html('<div class="matrix" aria-hidden="true">' + "<b></b>" * n + "<i></i>" * (100 - n) + "</div>", width=190)


def trend(rows: list[tuple[str, int | None]]) -> alt.LayerChart:
    """개인 기록의 2일 단위 막대(보고서 .trend): 세로 막대, 막대 위 값, 아래 날짜. rows = [(날짜, 값 또는 None)]

    값이 없으면 막대 없이 '—'. 막대 높이는 보고서처럼 1%당 1px(세로 범위 0~125, 높이 125px).
    자료 열은 bars와 같은 이름(이름·값·표시·색)이라 검사가 같은 방법으로 읽는다. 색 열은 'trend'(강조 아님).
    """
    df = pd.DataFrame([{"이름": day, "값": v or 0, "표시": "—" if v is None else f"{v}%", "색": "trend", "순서": i}
                       for i, (day, v) in enumerate(rows)])
    x = alt.X("이름:N", sort=alt.SortField("순서"), title=None,
              axis=alt.Axis(labelAngle=0, ticks=False, domainColor="#aaaaaa", labelColor=MUTED, labelFontSize=13, labelPadding=7))
    y = alt.Y("값:Q", scale=alt.Scale(domain=[0, 125]), title=None)
    bar = alt.Chart(df).mark_bar(color=INDIGO, width=alt.RelativeBandSize(0.48), cornerRadiusTopLeft=3,
                                 cornerRadiusTopRight=3).encode(x=x, y=y)
    text = alt.Chart(df).mark_text(baseline="bottom", dy=-5, fontSize=15, fontWeight=600, color="#464648").encode(
        x=x, y=y, text="표시:N")
    return (bar + text).properties(height=125, padding={"left": 0, "right": 0, "top": 4, "bottom": 0}) \
        .configure_view(stroke=None).configure(background="transparent", font=FONT) \
        .configure_axisY(grid=False, labels=False, ticks=False, domain=False, title=None)


def sub(text: str) -> None:
    """작은 회색 글(보고서 p.sub): 가운데 880px 열, 문장 단위 줄바꿈."""
    with st.container(horizontal_alignment="center"):
        st.caption(sentences(text), text_alignment="center", width=880, unsafe_allow_html=True)


def note(title: str, text: str, key: str) -> None:
    """회색 안내 칸(보고서 p.note): 가운데 880px(본문 글·표와 같은 선), 왼쪽 정렬, 굵은 제목은 제 줄, 설명은 문장 단위 줄바꿈."""
    with st.container(horizontal_alignment="center"):
        with st.container(key=f"note_{key}", width=880):
            st.markdown(f'<b class="ntitle">{html.escape(title)}</b>' + sentences(text), text_alignment="left", unsafe_allow_html=True)


def fpara(text: str) -> None:
    """접는 칸 안 문단: 왼쪽 정렬, 문장 단위 줄바꿈."""
    st.markdown(sentences(text), unsafe_allow_html=True)


def fsub(text: str) -> None:
    """접는 칸 안 작은 회색 글: 왼쪽 정렬, 문장 단위 줄바꿈."""
    st.caption(sentences(text), unsafe_allow_html=True)


def kv(rows: list[tuple[str, str]]) -> None:
    """접는 칸 안 '항목 | 내용' 두 칸 목록. 짧은 줄이 왼쪽에 몰리던 문단 묶음을 칸 폭 전체에 편다
    (순위 평가 '평가 조건' 칸). 글은 그대로 보이는 글(마크다운 아님)."""
    items = "".join(f"<dt>{html.escape(k)}</dt><dd>{sentences(html.escape(v))}</dd>" for k, v in rows)
    st.html(f'<dl class="kv">{items}</dl>')


def footer() -> None:
    """쪽 맨 아래 한 번: 자료와 참고 문헌(보고서 footer#sources). 위 절의 아래 줄이 구분선을 맡는다."""
    with st.container(key="section_sources"):
        _footer()


def _footer() -> None:
    st.subheader("자료와 참고 문헌", anchor="sources", text_alignment="center")
    st.caption("KuaiRand-1K · 콰이쇼우 일반 추천 시청 기록 · 2022년 4월 8일–5월 8일", text_alignment="center")
    with st.container(horizontal_alignment="center"):
        st.caption("Pan et al. (2023). [Learning and Optimization of Implicit Negative Feedback for Industrial "
                   "Short-video Recommender System](https://dl.acm.org/doi/10.1145/3583780.3615482). CIKM, 2.1절 표 1.",
                   text_alignment="center", width=880)  # 글 폭 기준선(880px)에 맞춤. 그 전 720px·560px
    jump("처음으로 ↑", "#sec-overview", key="top")


def todo(title: str) -> None:
    """아직 옮기지 않은 화면."""
    st.header(title, anchor=False, text_alignment="center")
    st.info("이 절은 다음 단계에서 옮깁니다.")
