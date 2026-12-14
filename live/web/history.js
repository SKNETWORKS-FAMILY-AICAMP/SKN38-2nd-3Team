// 한 번의 영상 방문을 한 행으로 표시한다. 진행 중인 행은 저장된 기록과 분리한다.
window.SkipHistory = function (panel, before, features, records, current, preview = false) {
  function node(tag, text, cls) {
    const e = document.createElement(tag);
    if (text != null) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }
  const box = node("div", null, "sd-history");
  const head = node("div", null, "sd-hhead");
  const count = node("b");
  const hint = node("span", "행 선택 시 상세 보기", "sd-hint");
  const expand = node("button", "크게 보기", "sd-btn");
  const csv = node("button", "CSV 저장", "sd-btn");
  head.append(count, hint, expand, csv);
  const scroll = node("div", null, "sd-grid");
  const table = node("table");
  const tr = table.createTHead().insertRow();
  const body = table.createTBody();
  const cols = ["시작 시각", "시청(ms)", "시청 상태", "위험도", "영상 ID", "종료 시각",
    ...features.map(f => f[0]), "임계값", "모델", "예측 일치", "영상 내 이벤트", "판정", "처리 결과"];
  // CSV 열 순서와 화면 열 순서를 분리한다.
  const summary = [0, 4, 6, 1, 2, 3, 21, 24];
  const labels = {0:"시작", 6:"영상 길이", 1:"시청 시간", 21:"예측"};
  for (const i of summary) {
    tr.append(node("th", labels[i] || cols[i], "col-" + i));
  }
  scroll.append(table);
  box.append(head, scroll);
  panel.insertBefore(box, before);
  expand.onclick = () => {
    expand.textContent = panel.classList.toggle("sd-wide") ? "원래 크기" : "크게 보기";
  };
  const timestamp = t => t ? new Date(t - new Date(t).getTimezoneOffset() * 60000)
    .toISOString().replace("T", " ").slice(0,-1) : "";
  function values(r, live) {
    const state = live ? r.state || "진행 중" : !r.play_ms || !r.duration_ms ? "측정 불가" : r.skip ? "초반 스킵" : "시청 지속";
    return [timestamp(r.start), Math.round(r.play_ms), state, r.score, r.id, timestamp(r.end),
      ...features.map(([k]) => r.inputs?.[k]), r.threshold, r.model,
      r.hit == null ? "" : r.hit ? "일치" : "불일치", r.events?.join(" · "),
      r.decision, r.action || (live ? "진행 중" : "기존 기록")];
  }
  function format(v, i) {
    if (v == null || v === "") return "—";
    if (i === 1 || i === 6) return (v / 1000).toFixed(2) + "초";
    if (i === 3 || i === 19) return Number(v).toFixed(4);
    if (typeof v === "number" && !Number.isInteger(v)) return v.toFixed(3);
    return String(v);
  }
  function draw(row, r, live) {
    const data = values(r, live);
    if (!row.cells.length) {
      row.className = live ? "sd-live" : "";
      for (const i of summary) row.insertCell().className = "col-" + i;
      const toggle = node("button", "", "sd-record");
      row.cells[0].append(toggle);
      toggle.setAttribute("aria-expanded", "false");
      toggle.title = "영상별 상세 기록 펼치기";
      row.onclick = () => {
        if (row.detail) {
          row.detail.remove();
          row.detail = null;
          toggle.setAttribute("aria-expanded", "false");
          return;
        }
        const detail = node("tr", null, "sd-detail");
        const cell = detail.insertCell();
        cell.colSpan = summary.length;
        const grid = node("dl");
        cell.append(grid);
        row.detail = detail;
        row.after(detail);
        toggle.setAttribute("aria-expanded", "true");
        cols.forEach((name, i) => {
          const field = node("div");
          const label = node("dt", i >= 6 && i < 6+features.length ? features[i-6][1] : labels[i] || name);
          label.title = name;
          field.append(label, node("dd"));
          grid.append(field);
        });
        draw(row, r, live);
      };
    }
    summary.forEach((i, j) => {
      const cell = row.cells[j];
      const target = i === 0 ? cell.firstChild : cell;
      const s = i === 0 ? data[i].slice(11,19) : format(data[i], i);
      if (target.textContent !== s) target.textContent = s;
      if (i === 24) {
        const result = /추천 전환/.test(s) ? "switch" : /광고 배치/.test(s) ? "ad" : "";
        if (cell.dataset.result !== result) cell.dataset.result = result;
      }
    });
    if (row.detail) row.detail.querySelectorAll("dd").forEach((dd,i)=>{
      const s = format(data[i], i);
      if (dd.textContent !== s) dd.textContent = s;
    });
  }
  let last, size = -1, active, liveRow;
  function update() {
    const list = records(), r = current();
    if (size !== list.length || last !== list.at(-1) || active !== r?.start) {
      const follow = scroll.scrollHeight - scroll.clientHeight - scroll.scrollTop < 15;
      if (liveRow) { liveRow.detail?.remove(); liveRow.remove(); }
      if (size < 0 || size > list.length || last !== list[size - 1]) {
        body.replaceChildren();
        size = 0;
      }
      for (; size < list.length; size++) draw(body.insertRow(), list[size], false);
      last = list.at(-1);
      active = r?.start;
      liveRow = r ? body.insertRow() : null;
      count.textContent = "영상별 기록 · " + (list.length + Number(!!r)) + "건";
      if (r) draw(liveRow, r, true);
      if (follow) scroll.scrollTop = scroll.scrollHeight;
    } else if (r) draw(liveRow, r, true);
  }
  csv.onclick = () => {
    const rows = [cols, ...records().map(r => values(r, false))];
    const r = current();
    if (r) rows.push(values(r, true));
    const quote = v => {
      let s = String(v ?? "");
      if (typeof v === "string" && /^[=+@\-\t\r]/.test(s)) s = "'" + s;
      return '"' + s.replaceAll('"','""') + '"';
    };
    const data = rows.map(row => row.map(quote).join(",")).join("\r\n");
    const a = node("a");
    a.href = URL.createObjectURL(new Blob(["\uFEFF", data], {type:"text/csv;charset=utf-8"}));
    a.download = (preview ? "preview-" : "") + "shorts-" + Date.now() + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  };
  update();
  return update;
};
