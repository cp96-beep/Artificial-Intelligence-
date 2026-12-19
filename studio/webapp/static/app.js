"use strict";
const $ = s => document.querySelector(s);
const api = async (path, body) => {
  const opt = body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {};
  const r = await fetch(path, opt);
  return r.json();
};

/* ---- tabs ---- */
document.querySelectorAll(".nav").forEach(b => b.addEventListener("click", () => {
  if (b.disabled) return;
  document.querySelectorAll(".nav").forEach(x => x.classList.remove("active"));
  document.querySelectorAll(".tab").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  $("#tab-" + b.dataset.tab).classList.add("active");
  if (b.dataset.tab === "gallery") loadGallery();
}));

/* ---- status ---- */
async function refreshStatus(){
  try{
    const s = await api("/api/status");
    const ok = s.engine && s.engine.running;
    $("#engdot").className = "dot " + (ok ? "on" : "off");
    $("#engtxt").textContent = (s.engine ? s.engine.name : "engine") + (ok ? " · ready" : " · not running");
    $("#chatmodel").textContent = s.model || "—";
    if (s.outputs) $("#outpath").textContent = s.outputs;
    window._outputs = s.outputs;
  }catch(e){ $("#engtxt").textContent = "app starting…"; }
}
refreshStatus(); setInterval(refreshStatus, 8000);
/* heartbeat so the server quits when this window closes */
setInterval(() => fetch("/api/ping").catch(()=>{}), 5000);

/* ---- chat ---- */
let history = [];
const log = $("#chatlog");
function bubble(role, text){
  const d = document.createElement("div");
  d.className = "msg " + (role === "user" ? "user" : "ai");
  d.textContent = text;
  log.appendChild(d); log.scrollTop = log.scrollHeight;
  return d;
}
const input = $("#chatinput");
input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight,180)+"px"; });
input.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey){ e.preventDefault(); $("#chatform").requestSubmit(); }});
$("#chatform").addEventListener("submit", async e => {
  e.preventDefault();
  const text = input.value.trim(); if (!text) return;
  input.value = ""; input.style.height = "auto";
  bubble("user", text);
  history.push({role:"user", content:text});
  const think = bubble("ai", "thinking…"); think.classList.add("think");
  $("#chatsend").disabled = true;
  try{
    const res = await api("/api/chat", {messages:history});
    think.classList.remove("think");
    if (res.error){ think.textContent = "⚠ " + res.error; }
    else { think.textContent = res.reply; history.push({role:"assistant", content:res.reply}); }
  }catch(err){ think.classList.remove("think"); think.textContent = "⚠ " + err; }
  $("#chatsend").disabled = false; log.scrollTop = log.scrollHeight;
});

/* ---- image ---- */
$("#imggo").addEventListener("click", async () => {
  const prompt = $("#imgprompt").value.trim();
  if (!prompt){ $("#imgprogress").textContent = "Describe the picture first."; return; }
  $("#imggo").disabled = true; $("#imggrid").innerHTML = "";
  $("#imgprogress").textContent = "Starting…";
  const start = await api("/api/image", {
    prompt, aspect:$("#imgaspect").value, count:parseInt($("#imgcount").value,10),
    improve:$("#imgimprove").checked });
  if (start.error){ $("#imgprogress").textContent = "⚠ " + start.error; $("#imggo").disabled = false; return; }
  poll(start.job);
});
async function poll(job){
  const j = await api("/api/job/" + job);
  $("#imgprogress").textContent = j.progress || "Working…";
  if (j.status === "running"){ setTimeout(() => poll(job), 1200); return; }
  $("#imggo").disabled = false;
  if (j.status === "error"){ $("#imgprogress").textContent = "⚠ " + j.error; return; }
  $("#imgprogress").textContent = "Done · saved to your outputs folder.";
  (j.result.images || []).forEach(u => addImg($("#imggrid"), u));
}
const sessionImages = [];
function addImg(grid, url, remember){
  if (remember !== false && !sessionImages.includes(url)) sessionImages.push(url);
  const im = document.createElement("img");
  im.src = url; im.loading = "lazy";
  im.addEventListener("click", () => window.open(url, "_blank"));
  grid.appendChild(im);
}

/* ---- gallery: shows this session's generated images ---- */
function loadGallery(){
  const g = $("#galgrid"); g.innerHTML = "";
  if (!sessionImages.length){ g.innerHTML = '<p class="muted">No pictures yet this session. Generate some in Image Studio.</p>'; return; }
  sessionImages.forEach(u => addImg(g, u, false));
}
$("#galrefresh").addEventListener("click", loadGallery);
