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
/* NOTE: the image Generate handler is the .onclick defined later (with quality,
   character, references, cinematic). A second addEventListener here used to fire
   a duplicate image job on every click - removed. */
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

/* ---- generic job poller ---- */
async function runJob(endpoint, body, progressEl, onDone, onFinally){
  progressEl.textContent = "Starting…";
  const start = await api(endpoint, body);
  if (start.error){ progressEl.textContent = "⚠ " + start.error; if(onFinally)onFinally(); return; }
  const step = async () => {
    const j = await api("/api/job/" + start.job);
    progressEl.textContent = j.progress || "Working…";
    if (j.status === "running"){ setTimeout(step, 1500); return; }
    if (onFinally) onFinally();
    if (j.status === "error"){ progressEl.textContent = "⚠ " + j.error; return; }
    progressEl.textContent = "Done · saved to your outputs folder.";
    onDone(j.result);
  };
  step();
}

/* ---- video ---- */
/* NOTE: the Generate (#vidgo) handler is defined once, below, as .onclick with the
   full options (image, effort, motion, negative). A second click handler here used
   to double every job - removed. */

/* ---- voice ---- */
$("#ttsgo").addEventListener("click", () => {
  const text = $("#ttstext").value.trim();
  if (!text){ $("#ttsprogress").textContent = "Type some text first."; return; }
  $("#ttsgo").disabled = true; $("#ttsresult").innerHTML = "";
  runJob("/api/tts", {text, voice:$("#ttsvoice").value, speed:parseFloat($("#ttsspeed").value)},
    $("#ttsprogress"),
    r => { if (r && r.audio) $("#ttsresult").innerHTML = `<audio src="${r.audio}" controls autoplay style="margin-top:14px;width:100%"></audio>`; },
    () => { $("#ttsgo").disabled = false; });
});

/* ---- settings ---- */
async function loadSettings(){
  const s = await api("/api/settings");
  const mo = $("#setmodel"); mo.innerHTML = "";
  (s.models||[]).forEach(m => { const o=document.createElement("option"); o.value=o.textContent=m; if(m===s.chat_model)o.selected=true; mo.appendChild(o); });
  if(!s.models||!s.models.length){ mo.innerHTML='<option>'+(s.chat_model||'—')+'</option>'; }
  const vo = $("#setvoice"); vo.innerHTML = '<option value="">Default</option>';
  (s.voices||[]).forEach(v => { const o=document.createElement("option"); o.value=v.id; o.textContent=v.name; if(v.id===s.voice)o.selected=true; vo.appendChild(o); });
  // also fill the voice dropdown in Voice Studio
  const tv = $("#ttsvoice"); tv.innerHTML = '<option value="">Default</option>';
  (s.voices||[]).forEach(v => { const o=document.createElement("option"); o.value=v.id; o.textContent=v.name; tv.appendChild(o); });
  const vr = $("#setvram");
  if (vr) {
    vr.innerHTML = "";
    (s.vram_modes||[]).forEach(m => { const o=document.createElement("option"); o.value=m.id; o.textContent=m.label; if(m.id===s.vram_mode)o.selected=true; vr.appendChild(o); });
    vr.onchange = async () => {
      $("#setvrammsg").textContent = "Saving…";
      const r = await api("/api/settings", {vram_mode: vr.value});
      $("#setvrammsg").textContent = r.error ? ("⚠ "+r.error) : "Saved ✓ (applies to the next image/video)";
    };
  }
  loadEngines();
}
let _engines = [];
async function loadEngines(){
  const sel = $("#setengine"); if(!sel) return;
  const r = await api("/api/engines"); _engines = r.engines||[];
  sel.innerHTML = "";
  _engines.forEach(e => { const o=document.createElement("option"); o.value=e.name;
    o.textContent = e.label + (e.running ? "  ● running" : "  ○ not running"); if(e.current)o.selected=true; sel.appendChild(o); });
  syncEngineRow();
}
function syncEngineRow(){
  const e = _engines.find(x => x.name === $("#setengine").value); if(!e) return;
  if($("#setengineurl")) $("#setengineurl").value = e.url;
  if($("#setenginehint")) $("#setenginehint").innerHTML = e.running
    ? '<span style="color:var(--good)">● This engine is running.</span>'
    : ('<span style="color:var(--bad)">○ Not running.</span> Start it: <code>'+(e.start||"see its app")+'</code>');
}
if($("#setengine")) $("#setengine").addEventListener("change", syncEngineRow);
if($("#setenginesave")) $("#setenginesave").addEventListener("click", async () => {
  $("#setenginemsg").textContent = "Saving…";
  const r = await api("/api/settings", {engine:$("#setengine").value, engine_url:$("#setengineurl").value.trim()});
  $("#setenginemsg").textContent = r.ok ? "Engine set ✓" : ("⚠ " + (r.error||""));
  if(r.ok){ await loadEngines(); refreshStatus(); }
});
$("#setsave").addEventListener("click", async () => {
  $("#setmsg").textContent = "Saving…";
  const r = await api("/api/settings", {chat_model:$("#setmodel").value, voice:$("#setvoice").value});
  $("#setmsg").textContent = r.ok ? "Saved ✓" : ("⚠ " + (r.error||""));
  refreshStatus();
});
/* load settings when those tabs open */
document.querySelectorAll('.nav[data-tab="settings"],.nav[data-tab="voice"]').forEach(b =>
  b.addEventListener("click", loadSettings));
loadSettings();

/* ---- file -> dataURL ---- */
function fileToDataURL(input){
  return new Promise((res, rej) => {
    const f = input.files && input.files[0];
    if (!f){ res(null); return; }
    const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(f);
  });
}
function addUpscaleBtn(grid, url){
  // small helper: clicking an image also offers upscale via the edit area is enough; keep simple
}

/* image quality dial feeds generate */
const _imgBody = () => ({
  prompt: $("#imgprompt").value.trim(), aspect: $("#imgaspect").value,
  count: parseInt($("#imgcount").value,10), improve: $("#imgimprove").checked,
  quality: $("#imgquality").value,
  mode: ($("#imgmode") ? $("#imgmode").value : "normal"),
  negative: ($("#imgneg") ? $("#imgneg").value.trim() : ""), ...cineGet("img") });
/* re-wire generate to include quality (override earlier handler) */
$("#imggo").onclick = async () => {
  const b = _imgBody();
  if (!b.prompt){ $("#imgprogress").textContent = "Describe the picture first."; return; }
  $("#imggo").disabled = true; $("#imggrid").innerHTML = "";
  runJob("/api/image", b, $("#imgprogress"),
    r => (r.images||[]).forEach(u => addImg($("#imggrid"), u)),
    () => { $("#imggo").disabled = false; });
};

/* ---- edit a picture ---- */
$("#editfile").addEventListener("change", async () => {
  const u = await fileToDataURL($("#editfile"));
  $("#editpreview").innerHTML = u ? `<img src="${u}" style="max-height:160px;margin-top:10px;border-radius:10px;border:1px solid var(--line)">` : "";
});
async function editAction(endpoint, extra){
  const image = await fileToDataURL($("#editfile"));
  if (!image){ $("#editprogress").textContent = "Choose a picture first."; return; }
  $("#editgrid").innerHTML = "";
  runJob(endpoint, Object.assign({image}, extra), $("#editprogress"),
    r => (r.images||[]).forEach(u => addImg($("#editgrid"), u)), null);
}
$("#editrestyle").addEventListener("click", () => {
  const prompt = $("#editprompt").value.trim();
  if (!prompt){ $("#editprogress").textContent = "Describe the change first."; return; }
  editAction("/api/edit", {prompt, strength:parseFloat($("#editstrength").value)});
});
$("#editupscale").addEventListener("click", () => editAction("/api/upscale", {}));
$("#editnobg").addEventListener("click", () => editAction("/api/removebg", {}));

/* ---- image -> video start image, extra video opts ---- */
$("#vidgo").onclick = async () => {
  const prompt = $("#vidprompt").value.trim();
  if (!prompt){ $("#vidprogress").textContent = "Describe the shot first."; return; }
  const image = await fileToDataURL($("#vidstart"));
  $("#vidgo").disabled = true; $("#vidresult").innerHTML = "";
  runJob("/api/video", {prompt, seconds:parseInt($("#vidsecs").value,10), quality:$("#vidqual").value,
    aspect:$("#vidaspect").value, level:$("#vidlevel").value, smooth:$("#vidsmooth").checked, image,
    ...cineGet("vid"),
    motion: ($("#vidmotion")?$("#vidmotion").value:"normal"),
    sampler: ($("#vidsampler")?$("#vidsampler").value:""),
    scheduler: ($("#vidscheduler")?$("#vidscheduler").value:""),
    shift: ($("#vidshift")&&$("#vidshift").value?parseFloat($("#vidshift").value):""),
    negative: ($("#vidneg")?$("#vidneg").value.trim():"")},
    $("#vidprogress"),
    r => {
      if (!r || !r.video) return;
      let html = `<video src="${r.video}" controls style="margin-top:14px;max-width:100%;border-radius:12px;border:1px solid var(--line)"></video>`;
      if (r.parts && r.parts.length > 1) {
        html += `<div class="muted" style="font-size:12.5px;margin-top:8px">Each part was also saved on its own:</div><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:6px">`;
        r.parts.forEach((u,i) => { html += `<a href="${u}" target="_blank" class="chip" style="text-decoration:none">Part ${i+1}</a>`; });
        html += `</div>`;
      }
      $("#vidresult").innerHTML = html;
    },
    () => { $("#vidgo").disabled = false; });
};

/* ---- edit a video ---- */
async function videoEdit(extra){
  const video = await fileToDataURL($("#vefile"));
  if (!video){ $("#veprogress").textContent = "Choose a video first."; return; }
  $("#veresult").innerHTML = "";
  runJob("/api/videoedit", Object.assign({video}, extra), $("#veprogress"),
    r => { if (r && r.video) $("#veresult").innerHTML = `<video src="${r.video}" controls style="margin-top:14px;max-width:100%;border-radius:12px;border:1px solid var(--line)"></video>`; }, null);
}
$("#vetrim").addEventListener("click", () => videoEdit({action:"trim", start:parseFloat($("#vestart").value), end:parseFloat($("#veend").value)}));
$("#vespeed").addEventListener("click", () => videoEdit({action:"speed", speed:2}));
$("#veupscale").addEventListener("click", () => videoEdit({action:"upscale"}));
$("#vecaptions").addEventListener("click", () => videoEdit({action:"captions"}));
$("#vemusicgo").addEventListener("click", async () => {
  const audio = await fileToDataURL($("#vemusic"));
  if (!audio){ $("#veprogress").textContent = "Choose a music file first."; return; }
  videoEdit({action:"music", audio, volume:0.2});
});

/* ---- stories ---- */
let lastStory = "";
$("#storygo").addEventListener("click", () => {
  const idea = $("#storyidea").value.trim();
  $("#storygo").disabled = true; $("#storyout").style.display = "none"; $("#storyaudio").innerHTML = "";
  runJob("/api/story", {idea, genre:$("#storygenre").value, length:$("#storylen").value},
    $("#storyprogress"),
    r => { if (r && r.text){ lastStory = r.text; $("#storyout").textContent = r.text; $("#storyout").style.display = "block"; $("#storyread").disabled = false; } },
    () => { $("#storygo").disabled = false; });
});
$("#storyread").addEventListener("click", () => {
  if (!lastStory) return;
  $("#storyread").disabled = true;
  runJob("/api/tts", {text: lastStory.replace(/[#*_]/g,"")}, $("#storyprogress"),
    r => { if (r && r.audio) $("#storyaudio").innerHTML = `<audio src="${r.audio}" controls autoplay style="margin-top:12px;width:100%"></audio>`; },
    () => { $("#storyread").disabled = false; });
});

/* ---- music ---- */
$("#musicgo").addEventListener("click", () => {
  const prompt = $("#musicprompt").value.trim();
  if (!prompt){ $("#musicprogress").textContent = "Describe the music first."; return; }
  $("#musicgo").disabled = true; $("#musicresult").innerHTML = "";
  runJob("/api/music", {prompt, seconds:parseInt($("#musicsecs").value,10)},
    $("#musicprogress"),
    r => { if (r && r.audio) $("#musicresult").innerHTML = `<audio src="${r.audio}" controls style="margin-top:14px;width:100%"></audio>`; },
    () => { $("#musicgo").disabled = false; });
});


/* ---- stop + outputs ---- */
$("#stopbtn").addEventListener("click", async () => {
  $("#stopbtn").textContent = "Stopping…";
  await api("/api/stop"); 
  setTimeout(() => { $("#stopbtn").textContent = "⏹ Stop"; }, 1200);
});
$("#openout").addEventListener("click", () => api("/api/open-outputs"));

/* ---- prompt helper: chips, examples, improve ---- */
const IMG_CHIPS = {
  "Style": ["photorealistic","cinematic","watercolour","oil painting","3D render","anime","minimalist","vintage photo"],
  "Lighting": ["golden hour","soft morning light","studio lighting","dramatic shadows","neon glow","overcast"],
  "Detail": ["highly detailed","8k","sharp focus","bokeh background","wide angle","close-up portrait"]
};
const VID_CHIPS = {
  "Camera": ["slow push in","dolly out","pan left","orbit around","crane up","handheld","drone fly-over"],
  "Motion": ["gentle movement","walking","wind in the trees","flowing water","slow motion"],
  "Look": ["cinematic","golden hour","moody lighting","film grain","smooth motion"]
};
const IMG_EX = ["a red fox on a mossy rock, misty forest, golden hour, 85mm photo, highly detailed",
  "cozy reading nook by a rainy window, warm lamp light, cinematic",
  "modern garden design with stone path and a small pond, soft daylight, architectural render"];
const VID_EX = ["a hummingbird hovering over a flower, slow motion, soft daylight, macro",
  "waves rolling onto a quiet beach at sunset, slow dolly out, cinematic",
  "a paper boat floating down a gentle stream, gentle movement, golden hour"];

function buildChips(container, groups, targetSel){
  const box = $(container); box.innerHTML = "";
  Object.entries(groups).forEach(([head, items]) => {
    const h = document.createElement("span"); h.className = "chip head"; h.textContent = head; box.appendChild(h);
    items.forEach(w => {
      const ch = document.createElement("span"); ch.className = "chip"; ch.textContent = w;
      ch.addEventListener("click", () => {
        const t = $(targetSel); const v = t.value.trim();
        t.value = v ? (v.replace(/[,\s]+$/,"") + ", " + w) : w; t.focus();
      });
      box.appendChild(ch);
    });
  });
}
function buildExamples(container, list, targetSel){
  const box = $(container); box.innerHTML = '<span class="muted" style="font-size:12.5px">Try: </span>';
  list.forEach((ex,i) => {
    const a = document.createElement("span"); a.className = "ex"; a.textContent = "example " + (i+1);
    a.title = ex;
    a.addEventListener("click", () => { $(targetSel).value = ex; });
    box.appendChild(a);
  });
}
buildChips("#imgchips", IMG_CHIPS, "#imgprompt");
buildChips("#vidchips", VID_CHIPS, "#vidprompt");
buildExamples("#imgex", IMG_EX, "#imgprompt");
buildExamples("#videx", VID_EX, "#vidprompt");

async function improve(targetSel, kind, msgSel){
  const t = $(targetSel); const text = t.value.trim();
  if (!text){ $(msgSel).textContent = "Type a few words first."; return; }
  $(msgSel).textContent = "Improving…";
  const r = await api("/api/improve", {prompt:text, kind});
  if (r.prompt){ t.value = r.prompt; }
  $(msgSel).textContent = r.note ? ("⚠ " + r.note) : "Improved ✓ (edit freely)";
}
$("#imgimprovebtn").addEventListener("click", () => improve("#imgprompt","image","#imgimprovemsg"));
$("#vidimprovebtn").addEventListener("click", () => improve("#vidprompt","video","#vidimprovemsg"));

/* ---- characters / seed (image) ---- */
async function loadChars(){
  const r = await api("/api/characters");
  const sel = $("#imgchar"); if(!sel) return;
  sel.innerHTML = '<option value="">None</option>';
  (r.characters||[]).forEach(ch => { const o=document.createElement("option"); o.value=ch.id; o.textContent=`${ch.name} (${ch.kind})${ch.has_ref?" ★":""}`; sel.appendChild(o); });
}
loadChars();
if ($("#imgsavechar")) $("#imgsavechar").addEventListener("click", async () => {
  const name = prompt("Name this character / style:"); if(!name) return;
  const description = $("#imgprompt").value.trim();
  const seed = $("#imgseed").value || "";
  const refimg = $("#imgref") ? await fileToDataURL($("#imgref")) : null;
  await api("/api/save-character", {name, description, seed, kind:"character", ref_image:refimg});
  loadChars(); $("#imgprogress").textContent = `Saved "${name}" — pick it from Character / Style to reuse the same look.`;
});
async function filesToDataURLs(input){
  const out = [];
  for (const f of (input.files||[])) {
    out.push(await new Promise(res => { const r=new FileReader(); r.onload=()=>res(r.result); r.readAsDataURL(f); }));
  }
  return out;
}
if($("#imgrefs")) $("#imgrefs").addEventListener("change", () => {
  const n = ($("#imgrefs").files||[]).length;
  $("#imgrefscount").textContent = n ? `${n} reference image(s) — will make ${n}× your "How many" count` : "";
});
if($("#imgrefsclear")) $("#imgrefsclear").addEventListener("click", () => { $("#imgrefs").value=""; $("#imgrefscount").textContent=""; });
if($("#imgref")) $("#imgref").addEventListener("change", async () => {
  const u = await fileToDataURL($("#imgref"));
  $("#imgrefpreview").innerHTML = u ? `<img src="${u}" style="max-height:140px;margin-top:10px;border-radius:10px;border:1px solid var(--line)">` : "";
});
if($("#imgrefclear")) $("#imgrefclear").addEventListener("click", () => { $("#imgref").value=""; $("#imgrefpreview").innerHTML=""; });

/* feed character + seed into image generate (wrap existing handler body) */
const _imgGo = $("#imggo").onclick;
$("#imggo").onclick = async () => {
  const b = _imgBody(); b.seed = $("#imgseed") ? $("#imgseed").value : "";
  b.character = $("#imgchar") ? $("#imgchar").value : "";
  const refMany = $("#imgrefs") ? await filesToDataURLs($("#imgrefs")) : [];
  if (refMany.length){ b.ref_images = refMany; b.ref_strength = parseFloat($("#imgrefstrength").value); }
  else { const refimg = $("#imgref") ? await fileToDataURL($("#imgref")) : null;
         if (refimg){ b.ref_image = refimg; b.ref_strength = parseFloat($("#imgrefstrength").value); } }
  if (!b.prompt){ $("#imgprogress").textContent = "Describe the picture first."; return; }
  $("#imggo").disabled = true; $("#imggrid").innerHTML = "";
  runJob("/api/image", b, $("#imgprogress"),
    r => (r.images||[]).forEach(u => addImg($("#imggrid"), u)),
    () => { $("#imggo").disabled = false; });
};

/* ---- coding ---- */
async function loadCodeModel(){ const s = await api("/api/settings"); /* reuse */ }
if ($("#codego")) $("#codego").addEventListener("click", async () => {
  const kind = $("#codekind").value;
  const task = $("#codetask").value.trim();
  const code = $("#codein").value;
  if (kind!=="explain" && kind!=="fix" && !task){ $("#codeprogress").textContent="Describe what you need."; return; }
  if ((kind==="explain"||kind==="fix") && !code.trim()){ $("#codeprogress").textContent="Paste some code first."; return; }
  $("#codego").disabled = true; $("#codeprogress").textContent="Thinking…"; $("#codeout").style.display="none";
  const r = await api("/api/code", {kind, task, code});
  $("#codego").disabled = false; $("#codeprogress").textContent = r.error ? ("⚠ "+r.error) : "";
  if (r.reply){ $("#codeout").textContent = r.reply; $("#codeout").style.display="block"; if(r.model)$("#codemodel").textContent=r.model; }
});
if ($("#openagent")) $("#openagent").addEventListener("click", async () => {
  const r = await api("/api/open-agent", {});
  $("#codeprogress").textContent = r.error ? ("⚠ "+r.error) : "Opening the coding agent window…";
});

/* ---- my laptop ---- */
async function loadLaptop(){
  const sp = await api("/api/specs");
  $("#specs").innerHTML = `
    <div><b>Processor:</b> ${sp.cpu||"?"}</div>
    <div><b>Memory:</b> ${sp.ram_gb||"?"} GB</div>
    <div><b>Graphics:</b> ${sp.gpu||"?"} ${sp.vram_gb?("("+sp.vram_gb+" GB)"):""}</div>
    <div><b>AI drive:</b> ${sp.disk_free_gb||"?"} GB free of ${sp.disk_total_gb||"?"} GB</div>
    <div style="margin-top:6px"><b>Tier:</b> <span style="color:var(--accent)">${sp.tier||"?"}</span></div>`;
  const dk = await api("/api/disk");
  $("#diskinfo").innerHTML = `Free space: <b>${dk.free}</b> of ${dk.total}` +
    (dk.folders||[]).map(f=>`<div class="muted" style="font-size:12.5px">• ${f.name}: ${f.size}</div>`).join("");
  const ml = await api("/api/manage-models");
  $("#modellist").innerHTML = (ml.models&&ml.models.length)
    ? ml.models.map(m=>`<div class="modelrow"><span>${m.name} <span class="muted">${m.size}</span></span><button class="ghost small delmodel" data-m="${m.name}">Delete</button></div>`).join("")
    : '<span class="muted">No models listed (start Ollama).</span>';
  document.querySelectorAll(".delmodel").forEach(b=>b.addEventListener("click", async ()=>{
    if(!confirm("Delete model "+b.dataset.m+"?")) return;
    await api("/api/delete-model",{name:b.dataset.m}); loadLaptop();
  }));
}
if ($("#benchgo")) $("#benchgo").addEventListener("click", () => {
  $("#benchgo").disabled = true; $("#benchresult").innerHTML="";
  runJob("/api/benchmark", {}, $("#benchprogress"), r => {
    const rows=[];
    if(r.cpu_gflops)rows.push(`Processor: ${r.cpu_gflops} GFLOPS`);
    if(r.disk_read)rows.push(`Drive: read ${r.disk_read} MB/s, write ${r.disk_write} MB/s`);
    if(r.text_tok_s)rows.push(`Text AI (${r.text_model}): ${r.text_tok_s} words/sec`);
    if(r.image_seconds)rows.push(`Image: ${r.image_seconds}s per picture`);
    $("#benchresult").innerHTML = rows.map(x=>`<div>• ${x}</div>`).join("");
  }, () => { $("#benchgo").disabled=false; });
});
if ($("#cleanupgo")) $("#cleanupgo").addEventListener("click", () => {
  $("#cleanupgo").disabled=true;
  runJob("/api/cleanup", {}, $("#cleanmsg"), r => { $("#cleanmsg").textContent = "Freed "+(r.freed||"space")+"."; loadLaptop(); },
    () => { $("#cleanupgo").disabled=false; });
});
document.querySelectorAll('.nav[data-tab="laptop"]').forEach(b=>b.addEventListener("click", loadLaptop));
document.querySelectorAll('.nav[data-tab="code"]').forEach(b=>b.addEventListener("click", async ()=>{
  const s=await api("/api/settings"); // show model hint
}));


/* ---- AI Catalog ---- */
const VCOL = {full:"var(--good)", slow:"var(--gold)", basic:"var(--gold)", no:"var(--bad)"};
const VLBL = {full:"Runs well", slow:"Works, slower", basic:"Basic version only", no:"Too heavy for now"};
async function loadCatalog(){
  if($("#catprogress")) $("#catprogress").textContent = "Checking against your laptop…";
  const r = await api("/api/catalog");
  if($("#catlaptop") && r.tier) $("#catlaptop").textContent = r.tier + " laptop";
  const groups = {};
  (r.items||[]).forEach(it => { (groups[it.cat] = groups[it.cat]||[]).push(it); });
  let html = "";
  Object.keys(groups).forEach(cat => {
    html += `<h3 style="margin:18px 0 8px">${cat}</h3><div class="panel" style="padding:12px 16px">`;
    groups[cat].forEach(it => {
      const col = VCOL[it.verdict]||"var(--muted)", lbl = VLBL[it.verdict]||it.verdict;
      const heavy = (it.verdict==="no" || it.verdict==="basic");
      const btn = it.installed
        ? '<span class="muted" style="font-size:12.5px">✓ Installed</span>'
        : (heavy
            ? `<button class="ghost small catinstall" data-n="${it.name}" style="flex:0 0 auto">Add anyway</button>`
            : `<button class="small catinstall" data-n="${it.name}" style="flex:0 0 auto">Add</button>`);
      html += `<div class="modelrow"><span><b>${it.name}</b> <span class="muted">${it.what||""}</span>`+
              `<div style="font-size:12px;color:${col}">● ${lbl}${it.why?(" — "+it.why):""}${it.req?(" · "+it.req):""}</div></span>${btn}</div>`;
    });
    html += "</div>";
  });
  if($("#catlist")) $("#catlist").innerHTML = html || '<span class="muted">Nothing to show.</span>';
  if($("#catprogress")) $("#catprogress").textContent = "";
  document.querySelectorAll(".catinstall").forEach(b => b.addEventListener("click", () => {
    b.disabled = true; b.textContent = "Adding…";
    runJob("/api/install", {name:b.dataset.n}, $("#catprogress"),
      () => { $("#catprogress").textContent = b.dataset.n + " added."; loadCatalog(); },
      () => { b.disabled = false; });
  }));
}
document.querySelectorAll('.nav[data-tab="catalog"]').forEach(b => b.addEventListener("click", loadCatalog));
if($("#catrefresh")) $("#catrefresh").addEventListener("click", loadCatalog);


/* ---- sound effects ---- */
if($("#sfxgo")) $("#sfxgo").addEventListener("click", () => {
  const prompt = $("#sfxprompt").value.trim();
  if(!prompt){ $("#sfxprogress").textContent = "Describe the sound first."; return; }
  $("#sfxgo").disabled = true; $("#sfxresult").innerHTML = "";
  runJob("/api/sfx", {prompt, seconds:parseInt($("#sfxsecs").value,10), count:parseInt($("#sfxcount").value,10)},
    $("#sfxprogress"),
    r => { (r.audio||[]).forEach(u => { const a=document.createElement("audio"); a.src=u; a.controls=true;
             a.style.cssText="margin:8px 8px 0 0;width:100%;max-width:340px"; $("#sfxresult").appendChild(a); }); },
    () => { $("#sfxgo").disabled = false; });
});

/* ---- safety ---- */
async function loadGolden(){
  if(!$("#goldeninfo")) return;
  const g = await api("/api/golden");
  $("#goldeninfo").innerHTML = g.exists
    ? `Last Golden Copy: <b>${g.when}</b> (${g.size_mb} MB)${g.has_settings?" · settings saved":""}`
    : "No Golden Copy saved yet.";
}
if($("#panicbtn")) $("#panicbtn").addEventListener("click", async () => {
  $("#panicmsg").textContent = "Stopping…";
  const r = await api("/api/panic", {});
  $("#panicmsg").textContent = r.ok ? `Stopped. ${r.stopped} task(s) halted.` : ("⚠ " + (r.error||""));
  refreshStatus();
});
if($("#goldenmake")) $("#goldenmake").addEventListener("click", () => {
  $("#goldenmake").disabled = true;
  runJob("/api/golden-make", {}, $("#goldenmsg"),
    () => { $("#goldenmsg").textContent = "Golden Copy saved ✓"; loadGolden(); },
    () => { $("#goldenmake").disabled = false; });
});
if($("#goldenrestore")) $("#goldenrestore").addEventListener("click", async () => {
  if(!confirm("Restore your settings from the Golden Copy?")) return;
  const r = await api("/api/golden-restore", {});
  $("#goldenmsg").textContent = r.ok ? ("Restored ✓ " + (r.note||"")) : ("⚠ " + (r.error||""));
});
if($("#improvego")) $("#improvego").addEventListener("click", () => {
  $("#improvego").disabled = true; $("#improveout").style.display = "none";
  runJob("/api/suggest-improvement", {area:$("#improvearea").value.trim()}, $("#improvemsg2"),
    r => { if(r && r.text){ $("#improveout").textContent = r.text; $("#improveout").style.display = "block"; } },
    () => { $("#improvego").disabled = false; });
});
document.querySelectorAll('.nav[data-tab="safety"]').forEach(b => b.addEventListener("click", loadGolden));

/* ---- themes ---- */
const THEMES = [
  {id:"enchanted",  name:"Enchanted", a:"#35e0d6", b:"#7b6bff", bg:"#0a1020"},
  {id:"red-light",  name:"Red · light",  a:"#dc2626", b:"#f87171", bg:"#fff5f5"},
  {id:"red-dark",   name:"Red · dark",   a:"#ef4444", b:"#f87171", bg:"#120707"},
  {id:"blue-light", name:"Blue · light", a:"#2563eb", b:"#60a5fa", bg:"#f3f8ff"},
  {id:"blue-dark",  name:"Blue · dark",  a:"#3b82f6", b:"#60a5fa", bg:"#060a16"},
  {id:"green-light",name:"Green · light",a:"#16a34a", b:"#4ade80", bg:"#f1fbf4"},
  {id:"green-dark", name:"Green · dark", a:"#22c55e", b:"#4ade80", bg:"#05120a"},
  {id:"gold-light", name:"Gold · light", a:"#ca8a04", b:"#facc15", bg:"#fffdf2"},
  {id:"gold-dark",  name:"Gold · dark",  a:"#eab308", b:"#facc15", bg:"#12100a"},
];
function applyTheme(id){
  if(id==="enchanted") document.documentElement.removeAttribute("data-theme");
  else document.documentElement.setAttribute("data-theme", id);
  try{ localStorage.setItem("theme", id); }catch(e){}
  document.querySelectorAll("#themepicker .swatch").forEach(s =>
    s.classList.toggle("active", s.dataset.t === id));
}
function renderThemes(){
  const box = $("#themepicker"); if(!box) return;
  let cur = "enchanted"; try{ cur = localStorage.getItem("theme")||"enchanted"; }catch(e){}
  box.innerHTML = "";
  THEMES.forEach(t => {
    const d = document.createElement("div");
    d.className = "swatch" + (t.id===cur?" active":""); d.dataset.t = t.id;
    d.innerHTML = `<span class="sw-top" style="background:linear-gradient(135deg,${t.a},${t.b})"></span>`+
                  `<span class="sw-name">${t.name}</span>`;
    d.addEventListener("click", () => applyTheme(t.id));
    box.appendChild(d);
  });
}
renderThemes();
/* ---- guest mode ---- */
function showChatTab(){
  const chat = document.querySelector('.nav[data-tab="chat"]');
  if(chat) chat.click();
}
function applyGuest(on){
  document.body.classList.toggle("guest", on);
  document.querySelectorAll(".owner-only").forEach(b => { b.style.display = on ? "none" : ""; });
  const ban = $("#guestbanner"); if(ban) ban.style.display = on ? "block" : "none";
  const ex = $("#guestexit"); if(ex) ex.style.display = on ? "block" : "none";
  // if a now-hidden tab is active, fall back to Chat
  if(on){
    const act = document.querySelector(".nav.active");
    if(act && act.classList.contains("owner-only")) showChatTab();
  }
}
async function loadGuest(){
  try{ const g = await api("/api/guest"); applyGuest(!!g.on); return g; }catch(e){ return {}; }
}
if($("#guestsetpin")) $("#guestsetpin").addEventListener("click", async () => {
  const pin = $("#guestpin").value.trim();
  const r = await api("/api/guest-setpin", {pin});
  $("#guestmsg").textContent = r.ok ? (r.has_pin ? "PIN saved ✓" : "PIN cleared") : ("⚠ " + (r.error||""));
  if(r.ok) $("#guestpin").value = "";
});
if($("#gueston")) $("#gueston").addEventListener("click", async () => {
  const g = await api("/api/guest");
  if(!g.has_pin && !confirm("No PIN is set — anyone will be able to switch Guest Mode off. Turn it on anyway?")) return;
  const r = await api("/api/guest-on", {});
  if(r.ok){ applyGuest(true); showChatTab(); }
});
if($("#guestexit")) $("#guestexit").addEventListener("click", async () => {
  const g = await api("/api/guest");
  let pin = "";
  if(g.has_pin){ pin = prompt("Enter the owner PIN to exit Guest Mode:") || ""; if(!pin) return; }
  const r = await api("/api/guest-off", {pin});
  if(r.ok) applyGuest(false);
  else alert(r.error || "Could not exit Guest Mode.");
});
loadGuest();


/* ---- recipes ---- */
let _recipe = "illustrated-story";
document.querySelectorAll(".recipebtn").forEach(b => b.addEventListener("click", () => {
  _recipe = b.dataset.r;
  document.querySelectorAll(".recipebtn").forEach(x => x.classList.toggle("active", x===b));
  runRecipe();
}));
function runRecipe(){
  const idea = $("#recipeidea").value.trim();
  if(!idea){ $("#recipeprogress").textContent = "Describe your idea first."; return; }
  $("#recipesteps").innerHTML = ""; $("#recipetext").style.display="none";
  $("#recipeimages").innerHTML = ""; $("#recipeaudio").innerHTML = "";
  document.querySelectorAll(".recipebtn").forEach(x => x.disabled = true);
  runJob("/api/recipe", {recipe:_recipe, idea}, $("#recipeprogress"),
    r => {
      if(r.steps) $("#recipesteps").innerHTML = r.steps.map(s =>
        `<div style="font-size:13px;color:${s.ok?'var(--good)':'var(--muted)'}">${s.ok?'✓':'○'} ${s.label}${s.ok?'':' — skipped'+(s.why?(' ('+s.why+')'):'')}</div>`).join("");
      if(r.text){ $("#recipetext").textContent = r.text; $("#recipetext").style.display="block"; }
      (r.images||[]).forEach(u => addImg($("#recipeimages"), u));
      (r.audio||[]).forEach(u => { const a=document.createElement("audio"); a.src=u; a.controls=true;
        a.style.cssText="margin:10px 8px 0 0;width:100%;max-width:360px"; $("#recipeaudio").appendChild(a); });
    },
    () => { document.querySelectorAll(".recipebtn").forEach(x => x.disabled = false); });
}

/* ---- recipe batch ---- */
if($("#recipebatchgo")) $("#recipebatchgo").addEventListener("click", () => {
  const ideas = $("#recipeideas").value.split("\n").map(s=>s.trim()).filter(Boolean);
  if(!ideas.length){ $("#recipebatchprogress").textContent = "Add at least one idea."; return; }
  $("#recipebatchgo").disabled = true; $("#recipebatchout").innerHTML = "";
  runJob("/api/recipe-batch", {recipe:_recipe, ideas}, $("#recipebatchprogress"),
    r => {
      (r.runs||[]).forEach(run => {
        const card = document.createElement("div"); card.className = "panel"; card.style.marginTop = "10px";
        let html = `<b>${run.idea}</b>`;
        if(run.error){ html += `<div style="color:var(--bad);font-size:13px">⚠ ${run.error}</div>`; }
        else {
          html += (run.steps||[]).map(s =>
            `<div style="font-size:12.5px;color:${s.ok?'var(--good)':'var(--muted)'}">${s.ok?'✓':'○'} ${s.label}${s.ok?'':' — skipped'}</div>`).join("");
          if(run.text) html += `<div class="msg ai" style="max-width:100%;white-space:pre-wrap;margin-top:8px">${run.text.replace(/</g,'&lt;')}</div>`;
        }
        card.innerHTML = html;
        (run.images||[]).forEach(u => addImg(card, u));
        (run.audio||[]).forEach(u => { const a=document.createElement("audio"); a.src=u; a.controls=true;
          a.style.cssText="margin:8px 8px 0 0;width:100%;max-width:340px"; card.appendChild(a); });
        $("#recipebatchout").appendChild(card);
      });
    },
    () => { $("#recipebatchgo").disabled = false; });
});

/* ---- scheduler ---- */
async function loadSched(){
  const box = $("#schedlist"); if(!box) return;
  const r = await api("/api/schedule");
  if(!r.tasks || !r.tasks.length){ box.innerHTML = '<span class="muted" style="font-size:12.5px">Nothing scheduled.</span>'; return; }
  const col = {pending:"var(--gold)", running:"var(--glow)", done:"var(--good)", error:"var(--bad)", cancelled:"var(--muted)"};
  box.innerHTML = r.tasks.map(t =>
    `<div class="modelrow"><span><b>${t.when}</b> · ${t.recipe} · ${t.count} idea(s)`+
    `<div style="font-size:12px;color:${col[t.status]||'var(--muted)'}">● ${t.status}${t.done_count?(" — "+t.done_count+" done"):""}${t.note?(" · "+t.note):""}</div></span>`+
    (t.status==="pending"?`<button class="ghost small schedcancel" data-id="${t.id}" style="flex:0 0 auto">Cancel</button>`:"")+
    `</div>`).join("");
  document.querySelectorAll(".schedcancel").forEach(b => b.addEventListener("click", async () => {
    await api("/api/schedule-cancel", {id:b.dataset.id}); loadSched();
  }));
}
if($("#schedadd")) $("#schedadd").addEventListener("click", async () => {
  const ideas = $("#recipeideas").value.split("\n").map(s=>s.trim()).filter(Boolean);
  if(!ideas.length){ $("#schedmsg").textContent = "Add ideas in the batch box above first."; return; }
  const r = await api("/api/schedule-add", {recipe:_recipe, ideas, at:$("#schedat").value});
  $("#schedmsg").textContent = r.ok ? ("Scheduled for " + r.task.when) : ("⚠ " + (r.error||""));
  loadSched();
});
document.querySelectorAll('.nav[data-tab="recipes"]').forEach(b => b.addEventListener("click", loadSched));
setInterval(() => { if($("#tab-recipes") && $("#tab-recipes").classList.contains("active")) loadSched(); }, 5000);

/* ---- crypto lab ---- */
async function loadCrypto(){
  const g = await api("/api/crypto");
  if($("#cryptogpu")) $("#cryptogpu").innerHTML = g.known
    ? `${g.gpu} — rough estimate <b>${g.mh} MH/s</b> at about <b>${g.watt} W</b>. Adjust below with real numbers.`
    : `${g.gpu}. No reference hashrate — enter your card's real figures below.`;
  if(g.mh && $("#cmh")){ $("#cmh").value = g.mh; $("#cwatt").value = g.watt; }
  const s = await api("/api/settings");
  if($("#cwallet")) $("#cwallet").value = s.crypto_wallet || "";
  if($("#cenabled")) $("#cenabled").checked = !!s.crypto_enabled;
}
function cryptoCalc(){
  const mh=+$("#cmh").value, watt=+$("#cwatt").value, cost=+$("#ccost").value, rev=+$("#crev").value;
  const gross = mh*rev;
  const power = (watt/1000)*24*cost;
  const net = gross - power;
  const col = net>0 ? "var(--good)" : "var(--bad)";
  $("#cresult").innerHTML =
    `Gross: <b>$${gross.toFixed(2)}/day</b> &nbsp; Electricity: <b>$${power.toFixed(2)}/day</b><br>`+
    `<span style="color:${col};font-size:16px">Net: $${net.toFixed(2)}/day &nbsp;(~$${(net*30).toFixed(2)}/month)</span>`+
    (net<=0 ? '<div class="muted" style="margin-top:6px">At these numbers it loses money — mining is not worth it here.</div>' : '');
}
if($("#ccalc")) $("#ccalc").addEventListener("click", cryptoCalc);
if($("#cwalletsave")) $("#cwalletsave").addEventListener("click", async () => {
  const r = await api("/api/settings", {crypto_wallet:$("#cwallet").value.trim()});
  $("#cmsg").textContent = r.ok ? "Wallet saved ✓" : ("⚠ " + (r.error||""));
});
if($("#cenabled")) $("#cenabled").addEventListener("change", async () => {
  await api("/api/settings", {crypto_enabled:$("#cenabled").checked});
  $("#cmsg").textContent = $("#cenabled").checked ? "Crypto features enabled." : "Crypto features off.";
});
document.querySelectorAll('.nav[data-tab="crypto"]').forEach(b => b.addEventListener("click", loadCrypto));

/* ---- extend a clip ---- */
if($("#xtgo")) $("#xtgo").addEventListener("click", async () => {
  const video = await fileToDataURL($("#xtfile"));
  if(!video){ $("#xtprogress").textContent = "Choose a video to extend first."; return; }
  const prompt = $("#xtprompt").value.trim();
  $("#xtgo").disabled = true; $("#xtresult").innerHTML = "";
  runJob("/api/video-extend",
    {video, prompt, seconds:parseInt($("#xtsecs").value,10), quality:$("#xtqual").value,
     aspect:$("#xtaspect").value, motion:$("#xtmotion").value},
    $("#xtprogress"),
    r => { if(r.video){ const v=document.createElement("video"); v.src=r.video; v.controls=true;
             v.style.cssText="margin-top:12px;width:100%;max-width:560px;border-radius:12px;border:1px solid var(--line)";
             $("#xtresult").appendChild(v); } },
    () => { $("#xtgo").disabled = false; });
});

/* ---- Apps hub (module suite) ---- */
const STATUS_COL = {partial:"var(--gold)", planned:"var(--muted)", ready:"var(--good)"};
const STATUS_LBL = {partial:"Partly ready", planned:"Planned", ready:"Ready"};
async function loadApps(){
  const r = await api("/api/modules");
  let html = "";
  (r.modules||[]).forEach(m => {
    const col = STATUS_COL[m.status]||"var(--muted)", lbl = STATUS_LBL[m.status]||m.status;
    html += `<div class="panel" style="padding:14px 16px;margin-top:10px">`+
      `<div class="modelrow" style="border:0;padding:0">`+
      `<span><b>${m.name}</b> <span class="muted">— ${m.covers}</span><span class="muted appcount" data-id="${m.id}"></span>`+
      `<div style="font-size:12.5px;color:${col}">● ${lbl}${m.note?(" · "+m.note):""}${m.backups?(" · "+m.backups+" backup(s)"):""}</div></span>`+
      `<span style="display:flex;gap:6px">`+
      (BUILDABLE_APPS[m.id]?`<button class="primary small appopen" data-id="${m.id}" style="flex:0 0 auto">Open</button>`:"")+
      `<button class="ghost small appbackup" data-id="${m.id}" style="flex:0 0 auto">Back up</button>`+
      `<button class="ghost small apprestore" data-id="${m.id}" style="flex:0 0 auto"${m.backups?"":" disabled"}>Restore…</button></span>`+
      `</div></div>`;
  });
  $("#appslist").innerHTML = html;
  $("#appview").style.display = "none"; $("#appslist").style.display = ""; $("#appsperms").style.display = "";
  // at-a-glance item counts for the ready modules
  mod({action:"counts"}).then(cr => {
    const c = (cr && cr.counts) || {};
    Object.keys(c).forEach(id => {
      const el = document.querySelector(`.appcount[data-id="${id}"]`);
      if (el) el.textContent = c[id].n ? ` · ${c[id].n} ${c[id].noun}${c[id].n===1?"":"s"}` : "";
    });
  }).catch(()=>{});
  document.querySelectorAll(".appopen").forEach(b => b.addEventListener("click", () => openApp(b.dataset.id)));
  document.querySelectorAll(".appbackup").forEach(b => b.addEventListener("click", async () => {
    b.disabled = true; $("#appsprogress").textContent = "Backing up "+b.dataset.id+"…";
    const r = await api("/api/module-backup", {id:b.dataset.id});
    $("#appsprogress").textContent = r.ok ? "Backup saved ✓" : ("⚠ "+(r.error||"")); b.disabled=false; loadApps();
  }));
  document.querySelectorAll(".apprestore").forEach(b => b.addEventListener("click", async () => {
    const r = await api("/api/module-backups", {id:b.dataset.id});
    const list = r.backups||[]; if(!list.length){ $("#appsprogress").textContent="No backups yet."; return; }
    const pick = prompt("Restore which backup?\n\n"+list.map((x,i)=>`${i+1}. ${x.when}  (${x.file})`).join("\n")+"\n\nType a number:");
    const n = parseInt(pick,10); if(!n || n<1 || n>list.length) return;
    const rr = await api("/api/module-restore", {id:b.dataset.id, file:list[n-1].file});
    $("#appsprogress").textContent = rr.ok ? ("Restored ✓ (safety backup "+rr.safety_backup+")") : ("⚠ "+(rr.error||""));
    loadApps();
  }));
  loadPerms();
}
async function loadPerms(){
  const r = await api("/api/permissions");
  $("#permlist").innerHTML = (r.permissions||[]).map(p =>
    `<label class="check" style="margin-top:8px"><input type="checkbox" class="permtoggle" data-k="${p.key}"${p.granted?" checked":""}> ${p.what}</label>`
  ).join("");
  document.querySelectorAll(".permtoggle").forEach(t => t.addEventListener("change", async () => {
    await api("/api/permission", {key:t.dataset.k, granted:t.checked});
  }));
}
document.querySelectorAll('.nav[data-tab="apps"]').forEach(b => b.addEventListener("click", loadApps));

/* ---- local module mini-apps (Workspace / Projects / Scheduler / Support / SEO) ---- */
const BUILDABLE_APPS = {workspace:1, projects:1, scheduler:1, support_desk:1, seo_lab:1};
const mod = (b) => api("/api/mod", b);
const esc = s => (s==null?"":String(s)).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

function openApp(id){
  $("#appslist").style.display = "none"; $("#appsperms").style.display = "none";
  const v = $("#appview"); v.style.display = "";
  v.innerHTML = `<button class="ghost small" id="appback">← All apps</button>`+
    `<h2 id="apptitle" style="margin:8px 0 12px"></h2><div id="appbody"></div>`;
  $("#appback").onclick = () => loadApps();
  ({workspace:appWorkspace, projects:appProjects, scheduler:appScheduler,
    support_desk:appSupport, seo_lab:appSeo}[id] || (()=>{}))();
}

async function appWorkspace(){
  $("#apptitle").textContent = "Workspace — notes & pages";
  const body = $("#appbody");
  async function draw(){
    const {items=[]} = await mod({module:"workspace",action:"list",collection:"notes"});
    body.innerHTML =
      `<button class="small" id="wsnew">+ New note</button><div id="wsedit" style="margin:12px 0"></div><div id="wslist"></div>`;
    $("#wsnew").onclick = () => edit({});
    $("#wslist").innerHTML = items.length ? items.map(n =>
      `<div class="modelrow"><span><b>${esc(n.title||"(untitled)")}</b>`+
      `<div class="muted" style="font-size:12px">${esc((n.body||"").slice(0,80))}</div></span>`+
      `<span style="display:flex;gap:6px"><button class="ghost small wse" data-id="${n.id}">Edit</button>`+
      `<button class="ghost small wsd" data-id="${n.id}">Delete</button></span></div>`).join("")
      : `<p class="muted">No notes yet.</p>`;
    document.querySelectorAll(".wse").forEach(b => b.onclick = () => edit(items.find(n=>n.id===b.dataset.id)));
    document.querySelectorAll(".wsd").forEach(b => b.onclick = async () => {
      await mod({module:"workspace",action:"delete",collection:"notes",id:b.dataset.id}); draw(); });
  }
  function edit(n){
    $("#wsedit").innerHTML =
      `<div class="panel" style="padding:12px"><input id="wst" placeholder="Title" value="${esc(n.title||"")}" style="width:100%;margin-bottom:8px">`+
      `<textarea id="wsb" rows="6" placeholder="Write here…" style="width:100%">${esc(n.body||"")}</textarea>`+
      `<div style="margin-top:8px"><button class="small" id="wssave">Save</button></div></div>`;
    $("#wssave").onclick = async () => {
      await mod({module:"workspace",action:"save",collection:"notes",
                 item:{id:n.id,title:$("#wst").value,body:$("#wsb").value}}); draw(); };
  }
  draw();
}

async function appProjects(){
  $("#apptitle").textContent = "Projects — task board";
  const cols = [["todo","To do"],["doing","Doing"],["done","Done"]];
  const body = $("#appbody");
  async function draw(){
    const {items=[]} = await mod({module:"projects",action:"list",collection:"cards"});
    body.innerHTML =
      `<div style="display:flex;gap:8px;margin-bottom:10px"><input id="pjnew" placeholder="New task…" style="flex:1">`+
      `<button class="small" id="pjadd">Add</button></div>`+
      `<div style="display:flex;gap:10px;flex-wrap:wrap">`+
      cols.map(([id,lbl]) => `<div class="panel" style="flex:1;min-width:150px;padding:10px"><b>${lbl}</b>`+
        `<div id="pj-${id}" style="margin-top:8px"></div></div>`).join("") + `</div>`;
    $("#pjadd").onclick = async () => { const t=$("#pjnew").value.trim(); if(!t) return;
      await mod({module:"projects",action:"save",collection:"cards",item:{title:t,column:"todo"}}); draw(); };
    cols.forEach(([id],i) => {
      const here = items.filter(c => (c.column||"todo")===id);
      $("#pj-"+id).innerHTML = here.length ? here.map(c =>
        `<div class="modelrow" style="padding:6px 0"><span>${esc(c.title)}</span><span style="display:flex;gap:4px">`+
        (i>0?`<button class="ghost small pjm" data-id="${c.id}" data-col="${cols[i-1][0]}">←</button>`:"")+
        (i<cols.length-1?`<button class="ghost small pjm" data-id="${c.id}" data-col="${cols[i+1][0]}">→</button>`:"")+
        `<button class="ghost small pjd" data-id="${c.id}">✕</button></span></div>`).join("")
        : `<span class="muted" style="font-size:12px">—</span>`;
    });
    document.querySelectorAll(".pjm").forEach(b => b.onclick = async () => {
      const card = items.find(c=>c.id===b.dataset.id); card.column = b.dataset.col;
      await mod({module:"projects",action:"save",collection:"cards",item:card}); draw(); });
    document.querySelectorAll(".pjd").forEach(b => b.onclick = async () => {
      await mod({module:"projects",action:"delete",collection:"cards",id:b.dataset.id}); draw(); });
  }
  draw();
}

async function appScheduler(){
  $("#apptitle").textContent = "Scheduler — bookings (local)";
  const body = $("#appbody");
  async function draw(){
    const {items:bk=[]} = await mod({module:"scheduler",action:"list",collection:"bookings"});
    body.innerHTML =
      `<p class="muted">Bookings are recorded on this PC. A public booking page stays off until you allow it in Permissions.</p>`+
      `<div class="panel" style="padding:12px;margin-bottom:12px"><b>New booking</b>`+
      `<input id="scn" placeholder="Person's name" style="width:100%;margin-top:8px">`+
      `<input id="scw" placeholder="When (e.g. 2026-12-31 14:00)" style="width:100%;margin-top:8px">`+
      `<input id="sce" placeholder="Email (optional)" style="width:100%;margin-top:8px">`+
      `<div style="margin-top:8px"><button class="small" id="scadd">Add booking</button> <span id="scmsg" class="muted"></span></div></div>`+
      `<div style="display:flex;align-items:center;gap:10px"><b>Bookings (${bk.length})</b>`+
      (bk.length?`<button class="ghost small" id="scics">Export to calendar (.ics)</button>`:"")+
      `</div><div id="sclist" style="margin-top:8px"></div>`;
    const ics = $("#scics");
    if (ics) ics.onclick = async () => {
      const r = await mod({action:"scheduler.ics"});
      if (r.error || !r.ics) return;
      const blob = new Blob([r.ics], {type:"text/calendar"});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = "bookings.ics"; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    };
    $("#scadd").onclick = async () => {
      const r = await mod({action:"scheduler.book",name:$("#scn").value,when:$("#scw").value,email:$("#sce").value});
      $("#scmsg").textContent = r.error ? ("⚠ "+r.error) : "Added ✓"; if(!r.error) draw(); };
    $("#sclist").innerHTML = bk.length ? bk.map(b =>
      `<div class="modelrow"><span><b>${esc(b.name)}</b> <span class="muted">${esc(b.when)}</span>`+
      `${b.email?(" · "+esc(b.email)):""}</span><button class="ghost small scd" data-id="${b.id}">✕</button></div>`).join("")
      : `<p class="muted">No bookings yet.</p>`;
    document.querySelectorAll(".scd").forEach(x => x.onclick = async () => {
      await mod({module:"scheduler",action:"delete",collection:"bookings",id:x.dataset.id}); draw(); });
  }
  draw();
}

async function appSupport(){
  $("#apptitle").textContent = "Support Desk — help centre + bot";
  const body = $("#appbody");
  async function draw(){
    const {items=[]} = await mod({module:"support_desk",action:"list",collection:"articles"});
    body.innerHTML =
      `<div class="panel" style="padding:12px;margin-bottom:12px"><b>Ask the bot</b> <span class="muted">(answers only from your articles, offline)</span>`+
      `<input id="suq" placeholder="Ask a question…" style="width:100%;margin-top:8px">`+
      `<div style="margin-top:8px"><button class="small" id="suask">Ask</button></div><div id="suans" style="margin-top:10px"></div></div>`+
      `<div class="panel" style="padding:12px;margin-bottom:12px"><b>New article</b>`+
      `<input id="sut" placeholder="Title (e.g. Refund policy)" style="width:100%;margin-top:8px">`+
      `<textarea id="sub" rows="4" placeholder="Answer / article text…" style="width:100%;margin-top:8px"></textarea>`+
      `<div style="margin-top:8px"><button class="small" id="suadd">Add article</button></div></div>`+
      `<b>Articles (${items.length})</b><div id="sulist" style="margin-top:8px"></div>`;
    $("#suask").onclick = async () => {
      $("#suans").textContent = "Thinking…";
      const r = await mod({action:"support.ask",question:$("#suq").value});
      if(r.error){ $("#suans").textContent = "⚠ "+r.error; return; }
      $("#suans").innerHTML = `<div class="panel" style="padding:10px"><div>${esc(r.answer)}</div>`+
        (r.sources&&r.sources.length?`<div class="muted" style="font-size:12px;margin-top:6px">From: `+
          `${r.sources.map(s=>esc(s.title)).join(", ")}${r.used_model?"":" (no model running — showing the closest article)"}</div>`:"")+`</div>`; };
    $("#suadd").onclick = async () => { const t=$("#sut").value.trim(); if(!t) return;
      await mod({module:"support_desk",action:"save",collection:"articles",item:{title:t,body:$("#sub").value}}); draw(); };
    $("#sulist").innerHTML = items.length ? items.map(a =>
      `<div class="modelrow"><span><b>${esc(a.title)}</b><div class="muted" style="font-size:12px">${esc((a.body||"").slice(0,80))}</div></span>`+
      `<button class="ghost small sud" data-id="${a.id}">✕</button></div>`).join("") : `<p class="muted">No articles yet.</p>`;
    document.querySelectorAll(".sud").forEach(x => x.onclick = async () => {
      await mod({module:"support_desk",action:"delete",collection:"articles",id:x.dataset.id}); draw(); });
  }
  draw();
}

async function appSeo(){
  $("#apptitle").textContent = "SEO Lab — on-page audit + keywords";
  const body = $("#appbody");
  body.innerHTML =
    `<div class="panel" style="padding:12px;margin-bottom:12px"><b>On-page audit</b> <span class="muted">(paste your page's HTML — it stays on your PC)</span>`+
    `<input id="sekw" placeholder="Target keyword (optional)" style="width:100%;margin-top:8px">`+
    `<textarea id="sehtml" rows="6" placeholder="Paste page HTML here…" style="width:100%;margin-top:8px"></textarea>`+
    `<div style="margin-top:8px"><button class="small" id="seaudit">Audit</button></div><div id="seout" style="margin-top:10px"></div></div>`+
    `<div class="panel" style="padding:12px"><b>Keyword ideas</b>`+
    `<input id="seseed" placeholder="Seed keyword (e.g. garden design)" style="width:100%;margin-top:8px">`+
    `<div style="margin-top:8px"><button class="small" id="sekey">Get ideas</button></div><div id="sekout" style="margin-top:10px"></div></div>`;
  $("#seaudit").onclick = async () => {
    $("#seout").textContent = "Auditing…";
    const r = await mod({action:"seo.audit",html:$("#sehtml").value,keyword:$("#sekw").value});
    if(r.error){ $("#seout").textContent = "⚠ "+r.error; return; }
    $("#seout").innerHTML = `<div style="font-size:22px;font-weight:700;margin-bottom:6px">Score: ${r.score}/100</div>`+
      `<div class="muted" style="font-size:12px;margin-bottom:8px">Title: ${esc(r.title||"—")} · ${r.word_count} words · ${r.images} images</div>`+
      r.issues.map(i => `<div style="color:${i.ok?'#3ba55d':'#e06c60'}">${i.ok?'✓':'✗'} ${esc(i.msg)}</div>`).join(""); };
  $("#sekey").onclick = async () => {
    const r = await mod({action:"seo.keywords",seed:$("#seseed").value});
    if(r.error){ $("#sekout").textContent = "⚠ "+r.error; return; }
    $("#sekout").innerHTML = r.ideas.map(k => `<span class="pill" style="margin:3px;display:inline-block">${esc(k)}</span>`).join(""); };
}
/* ---- Movie Maker ---- */
function mvAddScene(prefill){
  const wrap = $("#mvscenes"); if (!wrap) return;
  const row = document.createElement("div");
  row.className = "panel mvscene"; row.style = "padding:10px;margin-bottom:8px";
  row.innerHTML =
    `<div style="display:flex;gap:8px;align-items:flex-start">`+
    `<textarea class="mvprompt" rows="2" placeholder="Describe this scene, e.g. a lighthouse at dawn, waves crashing, slow camera push" style="flex:1"></textarea>`+
    `<button class="ghost small mvdel" title="Remove scene">\u2715</button></div>`+
    `<div class="row" style="margin-top:6px">`+
    `<label>Length <select class="mvsecs"><option value="5">5s</option><option value="10">10s</option><option value="15">15s</option></select></label>`+
    `<label>Start frame <select class="mvframemode"><option value="auto">Auto (from text)</option><option value="upload">Upload my frame</option><option value="continue">From previous scene</option><option value="none">None (text only)</option></select></label>`+
    `<input class="mvframefile" type="file" accept="image/*" style="display:none">`+
    `<label>Caption <input class="mvcap" type="text" placeholder="on-screen text" style="width:180px"></label>`+
    `</div><div class="mvframeprev" style="margin-top:6px"></div>`;
  wrap.appendChild(row);
  row.querySelector(".mvdel").onclick = () => { row.remove(); if(!wrap.children.length) mvAddScene(); };
  const modeSel = row.querySelector(".mvframemode"), fileIn = row.querySelector(".mvframefile");
  modeSel.onchange = () => { fileIn.style.display = modeSel.value==="upload" ? "" : "none"; };
  fileIn.onchange = () => {
    const f = fileIn.files[0]; if(!f) return;
    const rd = new FileReader();
    rd.onload = () => { row._frameImage = rd.result;
      row.querySelector(".mvframeprev").innerHTML = `<img src="${rd.result}" style="max-height:84px;border-radius:8px;border:1px solid var(--line)"> <span class="muted" style="font-size:11px">your frame</span>`; };
    rd.readAsDataURL(f);
  };
  if (prefill && prefill.prompt) row.querySelector(".mvprompt").value = prefill.prompt;
}
function mvSceneFrame(row){
  const mode = row.querySelector(".mvframemode").value;
  const img = row._frameImage || "";
  return (img && img.startsWith("data:")) ? {mode:"upload", image:img} : {mode};
}
function mvCollect(){
  return [...document.querySelectorAll(".mvscene")].map(r => ({
    prompt: r.querySelector(".mvprompt").value.trim(),
    seconds: parseInt(r.querySelector(".mvsecs").value, 10),
    caption: r.querySelector(".mvcap").value.trim(),
    frame: mvSceneFrame(r)
  })).filter(s => s.prompt);
}
function mvSeed(){ if(!window._mvSeed) window._mvSeed = Math.floor(Math.random()*1e9); return window._mvSeed; }
(function(){
  const wrap = $("#mvscenes");
  if (wrap && !wrap.children.length){ mvAddScene(); mvAddScene(); }
  if ($("#mvaddscene")) $("#mvaddscene").onclick = () => mvAddScene();
  if ($("#mvframes")) $("#mvframes").onclick = () => {
    const scenes = mvCollect();
    if (!scenes.length){ $("#mvframesmsg").textContent = "Add a scene with a description first."; return; }
    $("#mvframes").disabled = true;
    runJob("/api/movie-frames",
      {scenes, aspect:$("#mvaspect").value, characters:$("#mvchars").value.trim(), seed:mvSeed()},
      $("#mvframesmsg"),
      r => {
        if (!r || !r.frames) return;
        const rows = [...document.querySelectorAll(".mvscene")];
        r.frames.forEach(fr => {
          const row = rows[fr.scene-1]; if (!row) return;
          const prev = row.querySelector(".mvframeprev");
          if (fr.url) prev.innerHTML = `<img src="${fr.url}" style="max-height:84px;border-radius:8px;border:1px solid var(--line)"> <span class="muted" style="font-size:11px">${fr.source}</span>`;
          else prev.innerHTML = `<span class="muted" style="font-size:11px">${fr.source}</span>`;
        });
      },
      () => { $("#mvframes").disabled = false; });
  };
  if ($("#mvgo")) $("#mvgo").onclick = () => {
    const scenes = mvCollect();
    if (!scenes.length){ $("#mvprogress").textContent = "Add at least one scene with a description."; return; }
    $("#mvgo").disabled = true; $("#mvresult").innerHTML = "";
    runJob("/api/movie", {
      scenes, transition:$("#mvtransition").value, quality:$("#mvqual").value, aspect:$("#mvaspect").value,
      level:$("#mvlevel").value, motion:$("#mvmotion").value, characters:$("#mvchars").value.trim(), seed:mvSeed(), ...cineGet("mv"),
      title:$("#mvtitle").value.trim(), subtitle:$("#mvsubtitle").value.trim(), end_text:$("#mvend").value.trim()
    }, $("#mvprogress"),
      r => {
        if (!r || !r.video) return;
        let html = `<video src="${r.video}" controls style="margin-top:14px;max-width:100%;border-radius:12px;border:1px solid var(--line)"></video>`;
        if (r.scenes && r.scenes.length){
          html += `<div class="muted" style="font-size:12.5px;margin-top:8px">Scenes saved on their own:</div><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:6px">`;
          r.scenes.forEach((u,i) => { html += `<a href="${u}" target="_blank" class="chip" style="text-decoration:none">Scene ${i+1}</a>`; });
          html += `</div>`;
        }
        $("#mvresult").innerHTML = html;
      },
      () => { $("#mvgo").disabled = false; });
  };
})();

/* ---- Cinematic preset selectors (shot / angle / camera / lens / light / mood) ---- */
const CINE = {
  shot: [["Shot size",""],["Extreme wide","extreme wide shot"],["Wide","wide shot"],["Full","full shot"],["Medium","medium shot"],["Medium close","medium close-up"],["Close-up","close-up"],["Extreme close","extreme close-up"],["Establishing","establishing shot"]],
  angle: [["Angle",""],["Eye level","eye-level angle"],["Low angle","low angle looking up"],["High angle","high angle looking down"],["Bird's eye","bird's-eye top-down view"],["Dutch tilt","dutch tilt"],["Over shoulder","over-the-shoulder shot"],["POV","first-person POV"]],
  camera: [["Camera move",""],["Static","static locked-off camera"],["Push in","slow dolly push-in"],["Pull out","slow dolly pull-out"],["Pan left","camera pans left"],["Pan right","camera pans right"],["Tilt up","camera tilts up"],["Orbit","camera orbits the subject"],["Tracking","tracking shot following the subject"],["Handheld","handheld camera with subtle shake"],["Crane up","crane shot rising up"],["Zoom in","smooth zoom in"],["Drone","aerial drone shot"]],
  lens: [["Lens",""],["24mm wide","24mm wide lens"],["35mm","35mm lens"],["50mm","50mm lens"],["85mm portrait","85mm portrait lens, shallow depth of field"],["Telephoto","200mm telephoto, compressed"],["Macro","macro lens"],["Anamorphic","anamorphic lens with lens flare"]],
  light: [["Lighting",""],["Golden hour","golden hour warm light"],["Blue hour","blue hour"],["Night","night, moody lighting"],["Studio","soft studio three-point lighting"],["Rim light","rim backlight"],["Silhouette","silhouette, strong backlight"],["High key","bright high-key lighting"],["Low key","dramatic low-key lighting"],["Neon","neon practical lights"],["Overcast","soft overcast light"]],
  mood: [["Mood",""],["Cinematic","cinematic film still, highly detailed"],["Dreamy","dreamy, soft, ethereal"],["Tense","tense, dramatic"],["Epic","epic, grand scale"],["Noir","film noir, high contrast"],["Warm","warm and cozy"],["Cold","cold, desaturated"],["Vibrant","vibrant, saturated colours"]]
};
function buildCine(){
  document.querySelectorAll(".cinerow").forEach(div => {
    const p = div.dataset.prefix;
    div.innerHTML = Object.keys(CINE).map(field =>
      `<select id="${p}${field}" style="margin:2px 4px 2px 0">`+
      CINE[field].map(([lab,val]) => `<option value="${val}">${lab}</option>`).join("")+
      `</select>`).join("");
  });
}
function cineGet(p){
  const o = {};
  ["shot","angle","camera","lens","light","mood"].forEach(f => { const el = $("#"+p+f); if (el && el.value) o[f] = el.value; });
  return o;
}
buildCine();
