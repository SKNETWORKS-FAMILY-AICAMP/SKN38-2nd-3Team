// Streamlit component messages. Match replies to the active visit.
const host = new URL(document.referrer || location.href).origin;
function send(type, options={}) {
  parent.postMessage({isStreamlitMessage:true,type:"streamlit:"+type,...options}, host);
}
let active;
function requestScore(input) {
  const id = crypto.randomUUID();
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error("응답 시간 초과")),12000);
    active={id,resolve,reject,timer};
    send("setComponentValue",{value:{id,input},dataType:"json"});
  });
}
window.addEventListener("message",e=>{
  if(e.source!==parent || e.origin!==host || e.data?.type!=="streamlit:render")return;
  const {reply,info}=e.data.args;
  status(info);
  if(active && reply.id===active.id) {
    clearTimeout(active.timer);
    if(reply.result.error)active.reject(Error(reply.result.error));
    else active.resolve(reply.result);
    active=null;
  }
});
function resizeViewer(){
  send("setFrameHeight",{height:Math.ceil(document.body.getBoundingClientRect().height)+4});
}
// Streamlit sizes this iframe from its content, so measure the outer viewport.
function fitVideo() {
  const hostFrame = window.frameElement;
  if (!hostFrame) return;
  const main = hostFrame.closest('[data-testid="stMain"]');
  const top = hostFrame.getBoundingClientRect().top + (main?.scrollTop || 0);
  const available = (parent.visualViewport?.height || parent.innerHeight) - top;
  const chromeHeight = document.querySelector("header").offsetHeight + document.querySelector("nav").offsetHeight;
  const videoHeight = Math.max(240, available - chromeHeight - 14);
  document.documentElement.style.setProperty("--fit-width", Math.floor(videoHeight * 9/16)+"px");
}
if (window.frameElement) {
  const layout = new ResizeObserver(fitVideo);
  layout.observe(parent.document.documentElement);
  layout.observe(document.querySelector("nav"));
  layout.observe(window.frameElement);
  parent.visualViewport?.addEventListener("resize", fitVideo);
  window.addEventListener("pagehide", () => {
    layout.disconnect();
    parent.visualViewport?.removeEventListener("resize", fitVideo);
  });
  fitVideo();
}
send("componentReady",{apiVersion:1});
new ResizeObserver(resizeViewer).observe(document.body);
resizeViewer();
