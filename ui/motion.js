/* 누를 때 숫자·그래프가 이어서 바뀌게 한다(설명은 ui/motion.py). 기기의 '동작 줄이기'가 켜져 있으면 아무것도 움직이지 않는다.
   Streamlit이 다시 그려도 한 번만 붙도록 window에 표시를 남긴다. 화면의 글·값은 바꾸지 않고, 움직이는 동안의 중간 모습만 그린다. */
(() => {
  if (window.__opMotion) return;
  const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const DUR = 600, FADE = 260;
  const ease = t => 1 - Math.pow(1 - t, 3);
  const mix = (a, b, k) => a + (b - a) * k;

  // 숫자가 이어서 바뀌는 곳: 숫자 자리 말고 글이 같으면 숫자를 세어 바꾸고, 글이 다르면(집단 이름 등) 살짝 흐렸다 나타낸다.
  const NUM_ZONES = [
    '.st-key-demo_actual_metrics h2',                                // 데이터 시연 집계 3칸
    '.st-key-demo_sample_result [data-testid="stMarkdownContainer"]', // 100개 환산 글
    '.st-key-types_stats [data-testid="stMarkdownContainer"]',       // 개인 기록 6칸
    '.st-key-types_listhead [data-testid="stMarkdownContainer"]',    // 목록 머리 '유형 · N명'
    '.st-key-data_search [data-testid="stCaptionContainer"]',        // 용어 검색 결과 수
  ].join(',');
  // 번호·이름이라 세지 않고 흐렸다 나타내기만 하는 곳(사용자 번호, 쪽 번호, 개인 기록 머리·설명)
  const FADE_ZONES = [
    '.st-key-types_profile h4', '.st-key-types_profile [data-testid="stCaptionContainer"]',
    '.st-key-types_profile [data-testid="stMarkdownContainer"]', '.st-key-types_pager [data-testid="stMarkdownContainer"]',
    '.st-key-types_picker [data-baseweb="select"]',
  ].join(',');

  /* ---------- 숫자 글 ---------- */
  const NUM = /\d[\d,]*(?:\.\d+)?/g;
  const shape = s => s.replace(NUM, '#');
  const parse = s => (s.match(NUM) || []).map(x => ({v: +x.replace(/,/g, ''), dec: (x.split('.')[1] || '').length, comma: x.includes(',')}));
  const fmt = (v, dec, comma) => {
    const s = v.toFixed(dec);
    if (!comma) return s;
    const [i, d] = s.split('.');
    return i.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (d ? '.' + d : '');
  };
  // 숫자 자리만 a → b 사이 값으로(소수 자리·쉼표는 목표 글을 따른다). 같은 꼴이 아니면 null
  const between = (a, b, k) => {
    const x = parse(a), y = parse(b);
    if (shape(a) !== shape(b) || !y.length || x.length !== y.length) return null;
    const parts = b.split(NUM);
    return parts.map((p, i) => i < y.length ? p + fmt(mix(x[i].v, y[i].v, k), y[i].dec, y[i].comma || x[i].comma) : p).join('');
  };
  const shown = new WeakMap();   // 글 마디 → 지금 화면에 보이는 글(마지막으로 본 값이나 이 스크립트가 쓴 값)
  const frames = new WeakMap();  // 글 마디 → 진행 중인 그림 번호
  const write = (node, s) => { shown.set(node, s); if (node.nodeValue !== s) node.nodeValue = s; };

  function fade(el) {
    if (!el || still()) return;
    el.getAnimations().forEach(a => a.id === 'op-fade' && a.cancel());
    const a = el.animate([{opacity: 0.25}, {opacity: 1}], {duration: FADE, easing: 'ease-out'});
    a.id = 'op-fade';
  }

  function tween(node, from, to) {
    cancelAnimationFrame(frames.get(node));
    if (still() || between(from, to, 0) === null) return false;
    const t0 = performance.now();
    // 그림 시각(now)은 이 그림의 시작 시각이라 t0보다 조금 앞설 수 있다: 0 아래로 내려가면 반대쪽으로 한 번 튄다(검사 A11이 잡음)
    const step = now => {
      const t = Math.min(1, Math.max(0, (now - t0) / DUR));
      if (t >= 1) { write(node, to); frames.delete(node); return; }
      write(node, between(from, to, ease(t)));
      frames.set(node, requestAnimationFrame(step));
    };
    write(node, from);
    frames.set(node, requestAnimationFrame(step));
    return true;
  }

  // 글 마디 하나가 from → to로 바뀌었을 때
  function changed(node, from, to) {
    const el = node.parentElement;
    if (!el || from == null || from === to) return;
    const num = el.closest(NUM_ZONES);
    if (num && tween(node, from, to)) return;
    const f = el.closest(FADE_ZONES) || num;
    if (f) fade(f);
  }

  /* ---------- 100칸 그림: 앞 칸 수가 바뀌면 이전 칸 수에서 차례로 채우거나 비운다 ---------- */
  const FILL = ['#185FA4', '#185FA4'], EMPTY = ['#ffffff', '#87898d'];  // [바탕, 테두리] = theme.py .matrix
  const matrixBefore = new Map();
  const slot = el => { const k = el.closest('[class*="st-key-"]'); return k ? (k.className.match(/st-key-\S+/) || [''])[0] : ''; };
  function matrix(m) {
    const key = slot(m), n = m.querySelectorAll('b').length, prev = matrixBefore.get(key);
    matrixBefore.set(key, n);
    if (prev == null || prev === n || still()) return;
    // 칸 사이 간격: 많이 바뀌면 다 합쳐 0.38초, 조금 바뀌면 칸마다 60ms(한 칸씩 보이게)
    const cells = [...m.children], lo = Math.min(prev, n), hi = Math.max(prev, n), gap = Math.min(60, 380 / (hi - lo));
    for (let i = lo; i < hi; i++) {
      const grow = n > prev, [a, b] = grow ? [EMPTY, FILL] : [FILL, EMPTY];
      cells[i].animate([{backgroundColor: a[0], borderColor: a[1]}, {backgroundColor: b[0], borderColor: b[1]}],
                       {duration: 220, delay: (grow ? i - lo : hi - 1 - i) * gap, easing: 'ease-out', fill: 'backwards'});
    }
  }

  /* ---------- 그래프(Altair → Vega SVG): 다시 그리면 직전 모습에서 새 모습으로 막대 길이·색·값 글을 잇는다 ---------- */
  const charts = new Map();  // 그래프 자리 → 직전 모습
  const busy = new Map();    // 그래프 자리 → {svg, token} 움직이는 중
  const waits = new WeakMap();
  const NUMS = /-?\d*\.?\d+(?:e[-+]?\d+)?/gi;
  const letters = s => (s || '').replace(NUMS, '#');
  const lerp = (a, b, k) => { const x = a.match(NUMS) || [], y = b.match(NUMS) || []; let i = 0;
    return b.replace(NUMS, () => { const v = mix(+x[i], +y[i], k); i++; return String(Math.round(v * 1000) / 1000); }); };
  function chartKey(svg) {
    const c = svg.closest('[data-testid="stVegaLiteChart"]'), k = c && c.closest('[class*="st-key-"]');
    if (!k) return null;
    return slot(c) + '#' + [...k.querySelectorAll('[data-testid="stVegaLiteChart"]')].indexOf(c);
  }
  const look = svg => ({
    w: svg.getAttribute('width'),
    bars: [...svg.querySelectorAll('g.mark-rect.role-mark > path')].map(el => ({el, d: el.getAttribute('d'), fill: el.getAttribute('fill')})),
    texts: [...svg.querySelectorAll('g.mark-text.role-mark > text')].map(el => ({el, tr: el.getAttribute('transform'), s: el.textContent})),
  });
  function settle(svg) {
    if (!svg.isConnected) return;
    const key = chartKey(svg);
    if (!key) return;
    const run = busy.get(key);
    if (run && run.svg === svg) return;          // 이 스크립트가 움직이는 중에 쓴 값
    if (run) run.token = -1;                      // 앞 움직임을 멈추고 새 모습으로
    const now = look(svg), old = charts.get(key);
    if (!now.bars.length && !now.texts.length) return;   // 아직 그리는 중(빈 그림)은 직전 모습으로 기억하지 않는다
    charts.set(key, now);
    if (!old || still() || old.w !== now.w || old.bars.length !== now.bars.length || old.texts.length !== now.texts.length) return;
    const jobs = [];
    now.bars.forEach((b, i) => {
      const o = old.bars[i];
      if (o.d !== b.d && o.d && b.d && letters(o.d) === letters(b.d)) jobs.push(k => b.el.setAttribute('d', k >= 1 ? b.d : lerp(o.d, b.d, k)));
      if (o.fill && b.fill && o.fill !== b.fill) b.el.animate([{fill: o.fill}, {fill: b.fill}], {duration: DUR, easing: 'ease-out'});
    });
    now.texts.forEach((t, i) => {
      const o = old.texts[i];
      if (o.tr !== t.tr && o.tr && t.tr && letters(o.tr) === letters(t.tr))
        jobs.push(k => t.el.setAttribute('transform', k >= 1 ? t.tr : lerp(o.tr, t.tr, k)));
      if (o.s !== t.s && between(o.s, t.s, 0) !== null) jobs.push(k => { t.el.textContent = k >= 1 ? t.s : between(o.s, t.s, k); });
    });
    if (!jobs.length) return;
    const me = {svg, token: 1};
    busy.set(key, me);
    const t0 = performance.now();
    const step = time => {
      if (me.token < 0) return;
      const t = Math.min(1, Math.max(0, (time - t0) / DUR));
      jobs.forEach(j => j(t >= 1 ? 1 : ease(t)));
      if (t < 1) requestAnimationFrame(step); else if (busy.get(key) === me) busy.delete(key);
    };
    jobs.forEach(j => j(0));
    requestAnimationFrame(step);
  }
  // 바로(화면에 그리기 전, 새 모습이 한 번 보였다가 되돌아가지 않게) 한 번, 그리기가 이어졌을 때를 위해 조금 뒤 한 번 더
  function soon(svg) { settle(svg); clearTimeout(waits.get(svg)); waits.set(svg, setTimeout(() => settle(svg), 40)); }

  /* ---------- 바뀐 곳 찾기 ---------- */
  const seen = node => { if (node.nodeType === 3) { if (!shown.has(node)) shown.set(node, node.nodeValue); return; }
    if (node.nodeType !== 1) return;
    if (node.matches('.matrix')) matrix(node); else node.querySelectorAll?.('.matrix').forEach(matrix);
  };
  const chartOf = node => { const el = node.nodeType === 1 ? node : node.parentElement; const c = el && el.closest('[data-testid="stVegaLiteChart"]');
    return c && c.querySelector('svg.marks'); };
  new MutationObserver(records => {
    const svgs = new Set();
    for (const r of records) {
      const svg = chartOf(r.target) || [...r.addedNodes].map(chartOf).find(Boolean);
      if (svg) { svgs.add(svg); continue; }
      if (r.type === 'characterData') {
        const node = r.target, to = node.nodeValue;
        if (shown.get(node) === to) continue;    // 이 스크립트가 쓴 값
        const from = shown.has(node) ? shown.get(node) : r.oldValue;
        shown.set(node, to);
        changed(node, from, to);
      } else if (r.type === 'childList') {
        const gone = [...r.removedNodes], come = [...r.addedNodes];
        if (gone.length === 1 && come.length === 1 && gone[0].nodeType === 3 && come[0].nodeType === 3) {
          const from = shown.has(gone[0]) ? shown.get(gone[0]) : gone[0].nodeValue;
          shown.set(come[0], come[0].nodeValue);
          changed(come[0], from, come[0].nodeValue);
        } else come.forEach(seen);
      }
    }
    svgs.forEach(soon);
  }).observe(document.body, {subtree: true, childList: true, characterData: true, characterDataOldValue: true,
                             attributes: true, attributeFilter: ['d', 'fill', 'transform']});

  // 처음 그려진 것을 직전 모습으로 기억해 둔다(처음에는 움직이지 않는다)
  document.querySelectorAll('.matrix').forEach(matrix);
  document.querySelectorAll('[data-testid="stVegaLiteChart"] svg.marks').forEach(soon);
  window.__opMotion = true;
})();
