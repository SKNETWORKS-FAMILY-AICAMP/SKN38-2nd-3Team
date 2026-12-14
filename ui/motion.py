"""누를 때 숫자·그래프가 끊기지 않고 이어서 바뀌게 하는 움직임.

Streamlit은 누를 때마다 서버에서 화면을 다시 그린다. 그때 요소가 두 가지로 바뀐다(2026-12-13 브라우저에서 확인).
- 같은 요소에 값만 바뀜: 큰 숫자·개인 기록 숫자(글 마디), 가는 막대(st.progress의 transform).
- 통째로 새로 그림: 100칸 그림(st.html), 그래프(Altair → Vega SVG), 목록 줄(key가 바뀜), 탭 내용.
그래서 브라우저 쪽 스크립트(motion.js) 하나가 바뀐 곳을 지켜보다가, 직전 모습에서 새 모습으로 0.6초 동안 잇는다.
- 숫자: 숫자 자리 말고 글이 같으면 이전 값에서 새 값으로 센다(소수 자리·천 단위 쉼표는 새 값을 따른다).
  글이 다르면(집단 이름이 바뀜 등) 흐렸다 나타낸다. 사용자 번호·쪽 번호는 세지 않고 흐렸다 나타내기만 한다.
- 100칸 그림: 이전 칸 수에서 새 칸 수까지 차례로 채우거나 비운다.
- 그래프: 막대 길이(path d)·막대 위 값 글·강조색을 직전 모습에서 잇는다. 창 폭이 바뀌어 다시 그린 것은 움직이지 않는다.
- 가는 막대·목록 줄·탭 내용·용어 칸·전환 단추의 고른 표시: 아래 CSS(전환 시간과 짧은 나타나기).
- 접는 칸은 Streamlit 1.68이 이미 높이를 이어서 열고 닫는다(약 0.4초, 동작 줄이기와 상관없이). 여기서 CSS를 더하면
  닫을 때 두 번 닫히는 것처럼 보여서(2026-12-13 A11에서 확인) 더하지 않는다.
끝난 모습은 Streamlit이 그린 값 그대로다(움직이는 동안만 중간 값을 그린다). 처음 열 때는 움직이지 않는다.
기기에서 '동작 줄이기'(prefers-reduced-motion: reduce)를 켜면 모두 끈다. 검사 도구의 브라우저(tools/cdp.py)는 이 설정을 켜고 열어서
기존 검사는 움직임 없이 값을 읽고, 움직임 자체는 검사 A11이 이 설정을 끈 브라우저로 본다.
"""
from pathlib import Path

SCRIPT = (Path(__file__).with_name("motion.js")).read_text(encoding="utf-8")

CSS = """
@media (prefers-reduced-motion: no-preference){
/* 가는 막대(st.progress): Streamlit 기본(transform 0.5s ease)을 숫자와 같은 0.6초 감속으로 */
[class*="st-key-rail_"] [data-testid="stProgressBarTrack"] > div{transition:transform .6s cubic-bezier(.22,.61,.36,1)}
/* 새로 그려지는 목록 줄·탭 내용·용어 칸: 짧게 서서히 나타남 */
@keyframes op-in{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.st-key-types_roster [class*="st-key-types_row"], .st-key-data_tabs [role="tabpanel"], [class*="st-key-data_term_"],
.st-key-data_noterms{animation:op-in .26s ease-out both}
/* 전환 단추·탭의 고른 표시 */
[data-testid="stButtonGroup"] button, .st-key-data_tabs [role="tab"]{transition:background-color .2s ease,color .2s ease,border-color .2s ease,box-shadow .2s ease}
}
@media (prefers-reduced-motion: reduce){
[class*="st-key-rail_"] [data-testid="stProgressBarTrack"] > div{transition:none}
}
"""

HTML = f"<style>{CSS}</style><script>{SCRIPT}</script>"
