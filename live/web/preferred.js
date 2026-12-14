// 기본 선호 목록은 최초 한 번만 추가한다. 사용자가 해제한 항목은 복원하지 않는다.
window.SkipPreferred = (() => {
  const defaults = ["HlxfwGAKveU", "PtT4__ordQ8", "C593erEoiNU", "1QYXjT1o-1w",
  "0QRiOw86ExI", "fE7PmHrwGdw", "8_oQZuZPE1g", "GUHqBexP_Fw", "-LuJG6Ygf_Q"];
  function initial(list, initialized) {
    return [...new Set([...(list || []), ...(initialized ? [] : defaults)])];
  }
  function pick(list, used, records, nextId, failed = new Set()) {
    const excluded = new Set([...used, ...records.map(r => r.id), nextId]);
    for (const id of list) {
      if (excluded.has(id) || failed.has(id)) continue;
      return id;
    }
    return null;
  }
  return { initial, pick };
})();
