// 브라우저 시연용. 확장 프로그램과 같은 model.js로 방문 시작 시점의 피처를 계산한다.

const M = window.SkipModel;
const storeKey = "shorts.live.v1";
const saved = JSON.parse(sessionStorage.getItem(storeKey) || "{}");
const rows = saved.rows || [];
const favorites = new Set(SkipPreferred.initial(saved.favorites, saved.defaultsAdded));
const usedPref = saved.usedPref || [];
let pendingSwitch = saved.pendingSwitch || null;
let tagTimer;
let sinceAd = saved.sinceAd ?? 2;
let player, visit, lastTick, refresh, adTimer, ready = false;
let retryAt = 0, pending = false, playing = false;
const connection = document.getElementById("connection");
const next = document.querySelector("nav button:last-child");
document.querySelector("section").append(ui.ad, ui.tag);
function persist() {
  sessionStorage.setItem(storeKey, JSON.stringify({ rows:rows.slice(-500), favorites:[...favorites], defaultsAdded:true, usedPref, pendingSwitch, sinceAd }));
}
function controls() {
  back.disabled = !ready || !idx || !ui.ad.hidden;
  next.disabled = !ready || !ui.ad.hidden;
  ui.prefBtn.disabled = !ui.ad.hidden;
  ui.prefBtn.textContent = (favorites.has(clips[idx]) ? "★ 선호 해제" : "☆ 선호 등록") + " (" + favorites.size + ")";
}
function togglePreferred() {
  const id = clips[idx];
  if (favorites.has(id)) favorites.delete(id);
  else favorites.add(id);
  visit.events.push(favorites.has(id) ? "선호 등록" : "선호 해제");
  persist();
  controls();
}
function reset() {
  rows.length = 0;
  usedPref.length = 0;
  pendingSwitch = null;
  sinceAd = 2;
  persist();
  if (!ui.ad.hidden) {
    clearInterval(adTimer);
    ui.ad.hidden = true;
    player.loadVideoById(clips[idx]);
  }
  startVisit();
  refresh();
}
function status(data) {
  connection.className = data ? "" : "off";
  connection.textContent = data ? data.method + " + " + data.group + " 연결됨" : "서버 연결 실패 · 재시도 중";
  ui.status.textContent = data ? "Streamlit · 임계값 " + data.threshold.toFixed(6) :
    "모델 응답을 기다리고 있습니다.";
}
function startVisit(event) {
  clearTimeout(tagTimer);
  ui.tag.hidden = true;
  lastTick = performance.now();
  visit = {id:clips[idx],start:Date.now(),play_ms:0,duration_ms:0,events:event?[event]:[],action:"판정 대기"};
  pending = false;
  retryAt = 0;
  ui.score.textContent = "—";
  ui.decision.textContent = "영상 정보 확인 중";
  ui.decision.className = ui.score.className = "g";
  ui.fill.style.width = "0";
  ui.mark.hidden = true;
  ui.log.textContent = rows.length ? "직전 영상 · " + rows.at(-1).action : "첫 영상 · 이전 시청 기록 없음";
  const valid = rows.filter(r=>r.hit != null);
  ui.acc.textContent = "예측 일치 " + valid.filter(r=>r.hit).length + "/" + valid.length;
  controls();
}
async function predict(r) {
  pending = true;
  const input = M.features(rows, r.start, r.duration_ms, (new Date(r.start).getUTCHours()+8)%24);
  r.inputs = input;
  ui.decision.textContent = "모델 계산 중";
  try {
    const data = await requestScore(input);
    if (!Number.isFinite(data.score)) throw Error("잘못된 모델 응답");
    if (visit !== r) return;
    status(data);
    const high = data.early_skip;
    Object.assign(r, {
      inputs:{...input, tab:data.tab, ...data.smoothed}, score:data.score,
      threshold:data.threshold, model:data.method+"+"+data.group,
      decision:high?"SWITCH_REC":"AD_SLOT",
      action:high?(recommendation()?"다음에 선호 영상 재생":"남은 선호 영상 없음"):sinceAd>=2?"광고 배치 예정":"광고 대기 예정"
    });
    ui.score.textContent = r.score.toFixed(4);
    ui.decision.textContent = high?"SWITCH_REC · 광고 보류":"AD_SLOT · "+r.action;
    ui.decision.className = ui.score.className = high?"red":"yellow";
    ui.mark.hidden = false;
    ui.mark.style.left = data.threshold*100+"%";
    ui.fill.style.width = data.score*100+"%";
    ui.fill.className = high?"hi":"lo";
    ui.log.textContent = "최근 5건 스킵률 " + (input.recent5_skip_rate==null?"—":Math.round(input.recent5_skip_rate*100)+"%") +
      " · 유효 시청 " + input.user_past_n + "건 · 영상 길이 " + (r.duration_ms/1000).toFixed(1)+"초";
  } catch (err) {
    if (visit !== r) return;
    status(null);
    ui.decision.textContent = r.action = "판정 불가 · 재시도 중";
    ui.log.textContent = err.message;
    retryAt = Date.now()+2500;
  } finally {
    if (visit === r) pending = false;
  }
}
function sample() {
  const now = performance.now();
  const r = visit;
  const same = ready && player.getVideoData()?.video_id === r.id && ui.ad.hidden;
  if (same && pendingSwitch === r.id && player.getPlayerState() === 1) {
    pendingSwitch = null;
    ui.tag.textContent = "추천 전환됨 · 선호 주제";
    ui.tag.hidden = false;
    tagTimer = setTimeout(() => { ui.tag.hidden = true; }, 4000);
    persist();
  }
  const state = same ? player.getPlayerState() : -1;
  if (playing && same && !document.hidden) r.play_ms += Math.min(500, now-lastTick);
  lastTick = now;
  playing = same && state === 1 && !document.hidden;
  r.state = !ui.ad.hidden?"광고 중":document.hidden?"화면 이탈":playing?"시청 중":state===2?"일시정지":state===3?"버퍼링":"재생 대기";
  if (same && !r.duration_ms && player.getDuration()>0 && [1,2,5].includes(state)) {
    r.duration_ms = Math.round(player.getDuration()*1000);
  }
  if (same && r.duration_ms && !pending && !r.decision && Date.now()>=retryAt) predict(r);
  return r;
}
function showAd() {
  ui.ad.hidden = false;
  player.pauseVideo();
  controls();
  let left = 5;
  ui.adCount.textContent = "5초 후 광고가 끝납니다";
  adTimer = setInterval(()=>{
    ui.adCount.textContent = --left+"초 후 광고가 끝납니다";
    if (!left) {
      clearInterval(adTimer);
      ui.ad.hidden = true;
      controls();
      player.loadVideoById(clips[idx]);
    }
  },1000);
}
function recommendation() {
  return SkipPreferred.pick(favorites, usedPref, [...rows, visit], clips[idx+1], failed);
}
function queueRecommendation(at, previous) {
  const target = recommendation();
  if (!target) return false;
  usedPref.push(target);
  pendingSwitch = target;
  const pos = clips.indexOf(target, at+1);
  if (pos >= 0) clips.splice(pos,1);
  clips.splice(at,0,target);
  previous.action = "광고 보류 · 추천 전환";
  previous.events.push("추천 대상 "+target);
  return true;
}
function moveClip(n, error=false) {
  if (!ready || !ui.ad.hidden || idx+n<0) return;
  if (idx+n>=clips.length) enqueue();
  if (!clips[idx+n]) {ui.log.textContent="재생 가능한 영상이 없습니다.";return;}
  const r = sample();
  let ad = false, event;
  if (pendingSwitch === r.id) {
    pendingSwitch = null;
    if (error && rows.length) {
      const previous = rows.at(-1);
      previous.events.push("재생 불가 "+r.id);
      if (queueRecommendation(idx+1, previous)) {
        clips.splice(idx,1);
        persist();
        startVisit("선호 추천으로 재시도");
        player.loadVideoById(clips[idx]);
        refresh();
        return;
      }
      previous.action = "광고 보류 · 선호 영상 재생 불가";
      rows[rows.length-1] = {...rows.at(-1)};
      persist();
    }
  }
  if (!error) {
    r.end = Date.now();
    r.play_ms = Math.round(r.play_ms);
    r.skip = M.isValid(r) && M.isSkip(r.play_ms,r.duration_ms);
    if (r.decision && M.isValid(r)) r.hit = (r.decision==="SWITCH_REC")===r.skip;
    rows.push(r);
    if (n<0) r.action="이전 영상 이동";
    else if (!r.decision) r.action="판정 전 이동";
    else if (r.decision==="SWITCH_REC") {
      if (queueRecommendation(idx+1,r)) event="선호 추천으로 진입";
      else r.action="광고 보류 · 남은 선호 영상 없음";
    } else if (sinceAd>=2) {
      sinceAd=0;
      ad=true;
      event="가상 광고 노출";
      r.action="다음 슬롯 광고 배치";
    } else r.action="광고 대기 "+(++sinceAd)+"/2";
    persist();
  }
  playing=false;
  idx+=n;
  startVisit(event);
  if (ad) showAd();
  else player.loadVideoById(clips[idx]);
  refresh();
}
enqueue();
if (pendingSwitch) {
  const pos = clips.indexOf(pendingSwitch);
  if (pos >= 0) clips.splice(pos,1);
  clips.unshift(pendingSwitch);
}
persist();
startVisit(pendingSwitch ? "선호 추천으로 진입" : undefined);
refresh=SkipHistory(ui.panel,ui.log,FEATS,()=>rows,sample,true);
setInterval(refresh,200);
document.addEventListener("visibilitychange",sample);
frame.src="https://www.youtube.com/embed/"+clips[0]+"?autoplay=1&mute=1&playsinline=1&enablejsapi=1&origin="+encodeURIComponent(location.origin);
function onYouTubeIframeAPIReady() {
  player=new YT.Player("player",{events:{
    onReady:()=>{ready=true;controls();refresh();},
    onStateChange:e=>{
      if (!ready || !ui.ad.hidden || e.target.getVideoData().video_id!==visit.id) return;
      sample();
      if (e.data===0) moveClip(1);
    },
    onError:()=>{failed.add(clips[idx]);playing=false;moveClip(1,true);}
  }});
}
