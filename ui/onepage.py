"""한 쪽 보고서: 위쪽 목차(고정)와 절 6개를 한 쪽에 차례로 잇는다.

스크롤로 전체를 내리면서 볼 수 있게 쪽 전체를 잇는다.
보고서 Shortform.html의 header·nav·section과 같은 구조다.
- 절: sections/의 절 파일을 차례로 실행한다(파일 하나가 절 하나). 절마다 묶음 st.container(key="section_<이름>")가
  보고서 <section>의 위아래 여백·아래 줄을 맡고, 맨 앞의 표지 <div id="sec-…">가 목차 링크의 도착점이다.
- 목차: 보고서 header와 같은 글·링크. 스크롤하면 지금 보는 절에 밑줄(보고서 스크립트 current()와 같은 규칙),
  840px 이하에서는 '목차' 단추로 펼친다. Streamlit 기본 머리(stHeader)는 감추고 이 목차가 그 자리를 쓴다.
- 절 id는 여기 SECTIONS 한 곳에서만 정한다. 화면 파일 안의 링크(#sec-…)도 이 id를 쓴다.
"""
import runpy
from pathlib import Path

import streamlit as st

from ui import motion

ROOT = Path(__file__).resolve().parent.parent

# (절 id = 보고서 section id, 목차 글, 절 파일)
SECTIONS = [
    ("sec-overview", "개요", "sections/overview.py"),
    ("sec-data", "데이터 안내", "sections/data_guide.py"),  # 입력 정보(B0~B7)를 먼저 보도록 개요 바로 다음
    ("sec-features", "모델 비교", "sections/features.py"),
    ("sec-predict", "순위 평가", "sections/ranking.py"),
    ("sec-demo", "데이터 시연", "sections/demo.py"),
    ("sec-types", "사용자 유형", "sections/types.py"),
]

# 상표 그림: 팀 로고 SkipCast 아이콘(assets/skipcast_icon.png를 96px로 줄인 것).
# st.html은 <svg>를 걸러 내므로 CSS 바탕 그림(data URI)으로 넣는다. 글자색은 로고에서 뽑음: Skip #0C457D · Cast #368ADD
LOGO = 'url("data:image/png;base64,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")'

# 보고서 :root --header 68px(840px 이하 56px), .wrap 1080px(좌우 40px, 700px 이하 20px), header·.brand·nav·#toggle 규칙을 옮김.
# 넓은 화면은 상표와 목차를 가운데 한 줄로 모으고 사이에 세로줄(보고서 끝의 "shared center line" 규칙)
CSS = """<style>
header[data-testid="stHeader"]{display:none}
.block-container{padding-top:68px}
.op-head{position:fixed;top:0;left:0;right:0;z-index:999991;background:#fff;border-bottom:1px solid #e5e5e8;
 font-family:-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;letter-spacing:-.018em}
.op-wrap{width:min(1080px,100% - 80px);margin:auto;min-height:68px;display:flex;align-items:center;justify-content:center;gap:clamp(28px,4vw,60px);position:relative}
.op-brand{display:flex;align-items:center;gap:10px;min-height:44px;position:relative;text-decoration:none!important;color:#1d1d1f!important;font-weight:650;letter-spacing:-.035em;font-size:1.125rem}
.op-brand:before{content:'';width:32px;height:32px;flex-shrink:0;background:%(logo)s center/contain no-repeat}
.op-word{font-size:1.34em;font-weight:800;letter-spacing:-.02em;line-height:1}.op-skip{color:#0C457D}.op-cast{color:#368ADD}
/* 로고 옆 회색 보고서 이름(.op-name)은 뺐다 */
@media (min-width:841px){.op-brand:after{content:'';position:absolute;right:clamp(-30px,-2vw,-14px);height:18px;border-right:1px solid #e5e5e8}}
.op-links,.op-nav{display:flex;align-items:center;gap:clamp(18px,2.4vw,34px)}
.op-nav a,.op-live{display:flex;align-items:center;position:relative;min-height:68px;font-size:.94rem;font-weight:500;color:#606065!important;text-decoration:none!important}
.op-nav a[aria-current]{color:#185FA4!important;font-weight:650}
.op-nav a[aria-current]:after{content:'';height:2px;position:absolute;inset:auto 0 0;background:currentColor}
.op-live{color:#466F97!important}
.op-live:focus-visible{outline:3px solid #368ADD;outline-offset:3px}
@media (min-width:841px) and (max-width:1000px){
 .op-wrap{gap:22px;width:calc(100% - 32px)}
 .op-links,.op-nav{gap:14px}
 .op-brand:after{display:none}
}
.op-toggle{display:none;background:none;border:0;color:#1d1d1f;font:inherit;font-size:1rem;padding:0 4px;min-height:44px;cursor:pointer}
.op-toggle:after{content:'';width:8px;height:8px;flex-shrink:0;border:solid #565659;border-width:0 1.5px 1.5px 0;transform:rotate(45deg);margin:0 6px 4px 12px}
.op-toggle[aria-expanded=true]:after{transform:rotate(225deg);margin-bottom:-4px}
/* 절 표지: 목차 링크가 닿는 곳(절 안 첫 줄). 보고서는 절 윗변을 머리 높이 + 18px 아래에 두므로(scroll-padding-top)
   표지 위 여백 = 머리 + 18px + 절 위 여백. 표지 칸은 높이 0, 뒤 간격(1rem)도 없앤다 */
.op-mark{display:block;height:0;scroll-margin-top:170px}
[data-testid="stElementContainer"]:has(.op-mark){height:0;min-height:0;margin-bottom:-1rem;overflow:hidden}
/* 절: 보고서 section{padding:84px 0 92px;border-bottom}, #sec-overview{padding-top:68px} */
[class*="st-key-section_"]{padding:84px 0 92px;border-bottom:1px solid #e5e5e8}
.st-key-section_overview{padding-top:68px}
.st-key-section_sources{padding:54px 0;border-bottom:0}
/* 바닥글 제목(#sources)에 Streamlit이 붙이는 링크 아이콘: 보고서에 없어 감춘다 */
.st-key-section_sources [data-testid="stHeaderActionElements"]{display:none}
@media (max-width:840px){
 .block-container{padding-top:56px}
 .op-wrap{min-height:56px;gap:0;padding-inline:62px}
 .op-brand{flex:none;justify-content:center;text-align:center}
 .op-links{display:contents}
 .op-live{position:absolute;left:0;min-height:56px}
 .op-toggle{display:flex;align-items:center;position:absolute;right:0}
 .op-nav{display:none;position:absolute;top:100%;left:-28px;right:-28px;background:#fff;border-block:1px solid #e5e5e8;padding:8px 20px 16px;max-height:70vh;overflow:auto}
 .op-nav.expanded{display:block}
 .op-nav a{min-height:46px;font-size:1rem;justify-content:center}
 .op-nav a[aria-current]:after{content:'✓';position:absolute;right:10px;left:auto;top:50%;bottom:auto;transform:translateY(-50%);background:none;height:auto}
 .op-mark{scroll-margin-top:158px}
}
@media (max-width:700px){
 .op-wrap{width:calc(100% - 40px)}
 .op-brand{font-size:1rem;gap:7px}.op-brand:before{width:26px;height:26px}
 .op-nav{left:-20px;right:-20px}
 [class*="st-key-section_"]{padding:56px 0}
 .st-key-section_overview{padding-top:38px}
 .st-key-section_sources{padding:54px 0}
 .op-mark{scroll-margin-top:130px}
}
@media (max-width:360px){.op-brand{font-size:.9rem;gap:4px}.op-wrap{padding-inline:52px}.op-brand:before{width:22px;height:22px}}
.st-key-section_types{border-bottom:0}
.st-key-jump_live{margin-block:calc(-24px - 1rem) -24px}
.st-key-jump_live a{display:inline-flex;align-items:center;min-height:48px;color:#185FA4!important;text-decoration:underline}
</style>""".replace("%(logo)s", LOGO)

# 보고서 스크립트의 목차 부분(openMenu·current)과 같은 동작. Streamlit이 다시 그려도 한 번만 붙도록 window에 표시를 남긴다.
# 스크롤은 Streamlit 본문 상자(stMain)에서 일어나므로 document에 capture로 듣는다.
SCRIPT = """<script>
(() => {
  if (window.__opNav) { window.__opNav(); return; }
  const $ = s => document.querySelector(s), all = s => [...document.querySelectorAll(s)];
  const open = on => { const m = $('#op-menu'), t = $('.op-toggle'); if (!m || !t) return;
    t.setAttribute('aria-expanded', on); m.classList.toggle('expanded', on); };
  const current = () => { const nav = all('.op-nav a'); let i = 0;
    nav.forEach((a, k) => { const t = document.getElementById(a.hash.slice(1)), s = t && (t.closest('[class*="st-key-section_"]') || t);
      if (s && s.getBoundingClientRect().top < 135) i = k; });
    const sc = document.querySelector('[data-testid="stMain"]');  // 맨 아래까지 내리면 마지막 절(짧아서 위로 못 올라오는 절)
    if (sc && sc.scrollTop > 0 && sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 2) i = nav.length - 1;
    nav.forEach((a, k) => k === i ? a.setAttribute('aria-current', 'location') : a.removeAttribute('aria-current')); };
  document.addEventListener('click', ev => { const t = $('.op-toggle');
    if (t && t.contains(ev.target)) open(!$('#op-menu').classList.contains('expanded')); else open(false); });
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && $('#op-menu.expanded')) { open(false); $('.op-toggle').focus(); } });
  document.addEventListener('scroll', current, {capture: true, passive: true});
  addEventListener('resize', current);
  window.__opNav = current;
  current(); setTimeout(current, 400);
})();
</script>"""


def header() -> None:
    """위쪽 목차(보고서 header). 상표를 누르면 맨 위(개요)로 간다. 쪽 전체의 움직임(ui/motion.py)도 여기서 한 번 붙인다."""
    links = "".join(f'<a href="#{sid}">{label}</a>' for sid, label, _ in SECTIONS)
    st.html(CSS + f'<header class="op-head"><div class="op-wrap"><a class="op-brand" href="#sec-overview" aria-label="SkipCast, 맨 위로"><span class="op-word"><span class="op-skip">Skip</span><span class="op-cast">Cast</span></span></a>'
            f'<button class="op-toggle" type="button" aria-expanded="false" aria-controls="op-menu">목차</button>'
            f'<div class="op-links"><nav class="op-nav" id="op-menu" aria-label="보고서 목차">{links}</nav>'
            '<a class="op-live" href="?view=live" target="_self">확장 시연</a></div></div></header>' + SCRIPT + motion.HTML,
            unsafe_allow_javascript=True)


def sections() -> None:
    """절 6개를 차례로: 절 표지(목차 링크 도착점) + 화면 파일."""
    for sid, _, path in SECTIONS:
        with st.container(key=f"section_{sid.removeprefix('sec-')}"):
            st.html(f'<span class="op-mark" id="{sid}"></span>')
            runpy.run_path(str(ROOT / path))
