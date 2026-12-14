// 스킵 위험 점수 계산 (브라우저와 node 테스트에서 같이 씀)
(function (root) {
  const SESSION_GAP_MS = 10 * 60 * 1000; // 10분 이상 비면 새 세션 (보고서 기준)

  const LABELS = {
    duration_ms: "영상 길이",
    hour_sin: "시간대", hour_cos: "시간대",
    prev_mean_play_ms: "직전 영상 시청 시간",
    prev_skip_rate: "직전 영상 스킵 여부",
    prev_gap_ms: "직전 영상과의 간격",
    recent5_skip_rate: "최근 5개 스킵률",
    session_prior_events: "세션 내 본 영상 수",
    user_past_skip_rate: "누적 스킵률",
    session_past_skip_rate: "세션 스킵률",
    user_past_n: "누적 시청 수",
    session_past_n: "세션 시청 수",
  };

  // 초반 스킵: 재생시간 < min(3초, 영상 길이)
  function isSkip(playMs, durMs) { return playMs < Math.min(3000, durMs); }
  function isValid(r) { return r.duration_ms > 0 && r.play_ms > 0; }
  function rate(arr) {
    if (!arr.length) return null;
    return arr.filter(r => r.skip).length / arr.length;
  }

  // 지금 영상이 시작된 순간(now)에 알 수 있는 정보만으로 입력값을 만든다
  function features(records, now, durationMs, hourUtc8) {
    const prev = records[records.length - 1];
    const newSession = !prev || now - prev.end >= SESSION_GAP_MS;
    const sessionRecs = [];
    if (!newSession) {
      for (let i = records.length - 1; i >= 0; i--) {
        sessionRecs.unshift(records[i]);
        if (i === 0 || records[i].start - records[i - 1].end >= SESSION_GAP_MS) break;
      }
    }
    const validAll = records.filter(isValid);
    const validSession = sessionRecs.filter(isValid);
    const prevOk = prev && isValid(prev);
    return {
      duration_ms: durationMs || null,
      hour_utc8: hourUtc8,
      prev_mean_play_ms: prevOk ? prev.play_ms : null,
      prev_skip_rate: prevOk ? (prev.skip ? 1 : 0) : null,
      prev_gap_ms: prev && !newSession ? now - prev.start : null,
      recent5_skip_rate: rate(validAll.slice(-5)),
      session_prior_events: sessionRecs.length,
      user_past_skip_rate: rate(validAll),
      user_past_n: validAll.length,
      session_past_skip_rate: rate(validSession),
      session_past_n: validSession.length,
    };
  }

  function transform(v, t) {
    if (t === "log1p") return Math.log1p(Math.max(0, v));
    if (t === "sin24") return Math.sin((2 * Math.PI * v) / 24);
    if (t === "cos24") return Math.cos((2 * Math.PI * v) / 24);
    return v;
  }

  // 로지스틱 회귀: 표준화 → 가중합 → 시그모이드
  function score(feat, W) {
    let z = W.intercept;
    const contribs = [];
    for (const f of W.features) {
      let v = feat[f.source || f.name];
      v = v === null || v === undefined || !isFinite(v) ? f.fill : transform(v, f.transform);
      const c = (f.coef * (v - f.mean)) / (f.std || 1);
      z += c;
      contribs.push({ name: f.name, label: LABELS[f.name] || f.name, contrib: c });
    }
    contribs.sort((a, b) => b.contrib - a.contrib);
    return { score: 1 / (1 + Math.exp(-z)), contribs };
  }

  root.SkipModel = { SESSION_GAP_MS, isSkip, isValid, features, score };
})(typeof window !== "undefined" ? window : globalThis);
