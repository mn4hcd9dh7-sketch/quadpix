/* Lesson player: scenes drawn as SVG frames from a time value, so play, pause and seek are exact.
   A scene = {title, caps:[sentences], pad?, draw(s)}; s = {t,k,c,ct,cp} (scene time, 0..1, caption index,
   seconds into caption, 0..1 through caption). Captions set the timing; optional narration holds the clock
   at each caption boundary until the voice has finished. */
{
const LINKS = {
  apb: "https://claude.ai/artifact/1RbjYuAVLUwggrNsswTcUU",
  axi: "https://claude.ai/artifact/ADjvXKLQ5xgXda3NCrE1nE",
  cdc: "https://claude.ai/artifact/Seh5LHbG8UEDa6xPTkVsqG",
  exam: "https://claude.ai/artifact/V1KrcHpeXXyrE9bhbd3Vtg"
};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ramp = (x, a, b) => clamp((x - a) / (b - a));
const ease = x => { x = clamp(x); return x < .5 ? 2 * x * x : 1 - ((-2 * x + 2) ** 2) / 2; };
const lerp = (a, b, k) => a + (b - a) * k;
let cid = 0;

function T(x, y, str, o = {}) {
  const lines = String(str).split("\n"), sz = o.s || 28, lh = o.lh || sz * 1.25;
  const y0 = o.mid ? y - (lines.length - 1) * lh / 2 : y;
  const a = `x="${x}" y="${y0}" font-size="${sz}" text-anchor="${o.a || "start"}" class="${o.c || ""}"` +
    (o.w ? ` font-weight="${o.w}"` : "") + (o.op != null ? ` opacity="${o.op}"` : "");
  return `<text ${a}>` + lines.map((l, i) => `<tspan x="${x}" dy="${i ? lh : 0}">${esc(l)}</tspan>`).join("") + `</text>`;
}
function box(x, y, w, h, label, o = {}) {
  const op = o.op ?? 1; if (op <= 0.001) return "";
  const s = o.s || 28;
  return `<g opacity="${op}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${o.r ?? 14}" class="${o.c || "bx"}"/>` +
    (label ? T(x + w / 2, y + h / 2 + s * .35, label, {s, a: "middle", mid: 1, w: o.w || 600, c: (o.tc || "") + " disp"}) : "") + `</g>`;
}
function arr(x1, y1, x2, y2, o = {}) {
  const p = o.p ?? 1; if (p <= 0.001 || (o.op ?? 1) <= 0.001) return "";
  const c = o.c || "ink", X = lerp(x1, x2, p), Y = lerp(y1, y2, p);
  return `<line x1="${x1}" y1="${y1}" x2="${X}" y2="${Y}" class="ar ar-${c}" stroke-width="${o.w || 3}"` +
    (o.dash ? ` stroke-dasharray="${o.dash}"` : "") + (o.op != null ? ` opacity="${o.op}"` : "") +
    (o.both ? ` marker-start="url(#m-${c})"` : "") + (o.nohead ? "" : ` marker-end="url(#m-${c})"`) + `/>`;
}
function path(d, o = {}) {
  const c = o.c || "ink";
  return `<path d="${d}" class="ar ar-${c}" stroke-width="${o.w || 3}"` + (o.dash ? ` stroke-dasharray="${o.dash}"` : "") +
    (o.op != null ? ` opacity="${o.op}"` : "") + (o.head === false ? "" : ` marker-end="url(#m-${c})"`) + `/>`;
}
const dot = (x, y, r = 14, c = "tok", op = 1) => op <= 0 ? "" : `<circle cx="${x}" cy="${y}" r="${r}" class="${c}" opacity="${op}"/>`;
const qpt = (x0, y0, cx, cy, x1, y1, t) => [(1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1];
const on = (s, c0, d = .6) => s.c > c0 ? 1 : s.c < c0 ? 0 : clamp(s.ct / d);
const fadeAt = (s, c0, c1) => on(s, c0) * (c1 == null ? 1 : 1 - on(s, c1));

/* Timing diagram. rows: {n, k:'clk'|'bit'|'bus'|'ev', v:[per cycle], ev:[[cycle,val]], v0, per, ph, c, ghost, dim, red}
   o: {x,y,cw,n,rows,rh,upto,lab,marks:[{c,label,col}],spans:[{c0,c1,col,label,r0,r1}],fs} */
function wave(o) {
  const {x, y, cw, n, rows} = o, rh = o.rh || 64, amp = rh * .56, up = clamp(o.upto ?? n, 0, n);
  const W = n * cw, H = rows.length * rh, sk = Math.min(10, cw * .1), fs = o.fs || 24, id = "wc" + (cid++);
  let s = `<clipPath id="${id}"><rect x="${x - 4}" y="${y - 40}" width="${up * cw + 6}" height="${H + 80}"/></clipPath>`;
  for (let i = 0; i <= n; i++) s += `<line x1="${x + i * cw}" y1="${y - 6}" x2="${x + i * cw}" y2="${y + H}" class="grid"/>`;
  (o.spans || []).forEach(p => {
    const r0 = p.r0 ?? 0, r1 = p.r1 ?? rows.length;
    s += `<rect x="${x + p.c0 * cw}" y="${y + r0 * rh}" width="${(p.c1 - p.c0) * cw}" height="${(r1 - r0) * rh}" class="span-${p.col || "co"}" opacity="${p.op ?? 1}"/>`;
    if (p.label) s += T(x + (p.c0 + p.c1) / 2 * cw, y + H + 36, p.label, {s: 22, a: "middle", w: 600, c: p.col === "red" ? "tred" : "tco", op: p.op ?? 1});
  });
  if (o.lab) o.lab.forEach((l, i) => { if (l) s += T(x + (i + .5) * cw, y - 16, l, {s: 19, a: "middle", c: "mut", w: 600}); });
  let body = "";
  rows.forEach((r, j) => {
    const yt = y + j * rh + (rh - amp) / 2, yb = yt + amp, ym = (yt + yb) / 2, op = r.dim ? .28 : 1;
    const Y = v => v === .5 ? ym : v ? yt : yb, cl = r.c || "co";
    s += T(x - 18, ym + fs * .36, r.n, {s: fs, a: "end", w: 600, c: r.red ? "tred" : "", op});
    let g = "";
    if (r.k === "clk") {
      const per = r.per || 1, ph = r.ph || 0; let d = `M${x},${yb}`;
      for (let t = ph - per; t < n; t += per) {
        const a = x + t * cw, b = x + (t + per / 2) * cw;
        if (a >= x) d += ` L${a},${yb} L${a},${yt}`; else if (b > x) d += ` L${x},${yt}`;
        if (b >= x && b <= x + W) d += ` L${b},${yt} L${b},${yb}`;
      }
      d += ` L${x + W},${yb}`;
      g += `<path d="${d}" class="w w-ink"/>`;
    } else if (r.k === "bit" || r.k === "ev") {
      const evs = r.k === "bit" ? r.v.map((v, i) => [i, v]) : [[0, r.v0 ?? 0], ...r.ev];
      const pd = list => {
        let d = `M${x},${Y(list[0][1])}`, prev = list[0][1];
        for (const [c, v] of list.slice(1)) {
          if (v === prev) continue;
          const xe = x + c * cw + (r.k === "bit" ? sk : 0);
          d += ` L${xe - 3},${Y(prev)} L${xe + 3},${Y(v)}`; prev = v;
        }
        return d + ` L${x + W},${Y(prev)}`;
      };
      g += `<path d="${pd(evs)}" class="w w-${r.red ? "red" : cl}"/>`;
      if (r.ghost) g += `<path d="${pd([[0, r.v0 ?? 0], ...r.ghost])}" class="w w-ghost"/>`;
    } else if (r.k === "bus") {
      let i = 0;
      while (i < n) {
        let j = i; while (j + 1 < n && r.v[j + 1] === r.v[i]) j++;
        const v = r.v[i], xs = x + i * cw + (i ? sk : 0), xe = x + (j + 1) * cw + (j + 1 < n ? sk : 0), e = Math.min(9, (xe - xs) / 3);
        if (v == null) g += `<line x1="${xs}" y1="${ym}" x2="${xe}" y2="${ym}" class="z"/>`;
        else {
          g += `<polygon points="${xs},${ym} ${xs + e},${yt} ${xe - e},${yt} ${xe},${ym} ${xe - e},${yb} ${xs + e},${yb}" class="${v === "X" ? "busx" : r.red ? "busr" : "bus"}"/>`;
          if (v !== "X" && xe - xs > 30) g += T((xs + xe) / 2, ym + 8, v, {s: Math.min(22, fs - 2), a: "middle", w: 600, c: "mono"});
        }
        i = j + 1;
      }
    }
    body += `<g opacity="${op}">${g}</g>`;
  });
  s += `<g clip-path="url(#${id})">${body}</g>`;
  (o.marks || []).forEach(m => {
    if (up < m.c - .02) return;
    const mx = x + m.c * cw, col = m.col || "red";
    s += `<line x1="${mx}" y1="${y - 4}" x2="${mx}" y2="${y + H + 6}" class="mark" style="stroke:var(--${col})"/>`;
    if (m.label) s += T(mx, y + H + (m.dy || 36), m.label, {s: 21, a: m.a || "middle", w: 700, c: col === "red" ? "tred" : "tco"});
  });
  if (up > 0 && up < n) s += `<line x1="${x + up * cw}" y1="${y - 10}" x2="${x + up * cw}" y2="${y + H + 4}" stroke="var(--co)" stroke-width="2" opacity=".55"/>`;
  return s;
}
window.G = {esc, clamp, ramp, ease, lerp, T, box, arr, path, dot, qpt, on, fadeAt, wave};

const ICON = {
  play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>',
  pause: '<svg viewBox="0 0 24 24"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>',
  prev: '<svg viewBox="0 0 24 24"><path d="M6 6h2v12H6zM9.5 12 18 18V6z"/></svg>',
  next: '<svg viewBox="0 0 24 24"><path d="M16 6h2v12h-2zM6 18l8.5-6L6 6z"/></svg>',
  fs: '<svg viewBox="0 0 24 24"><path d="M4 4h6v2H6v4H4zm10 0h6v6h-2V6h-4zM4 14h2v4h4v2H4zm14 0h2v6h-6v-2h4z"/></svg>'
};
const fmt = t => { t = Math.max(0, Math.floor(t)); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0"); };

window.Lesson = function (L) {
  const nav = document.getElementById("nav");
  if (nav) nav.innerHTML = [["apb", "APB"], ["axi", "AXI"], ["cdc", "CDC"], ["exam", "Exam"]]
    .map(([k, n]) => `<a href="${LINKS[k]}"${k === L.id ? ' aria-current="page"' : ""}>${n}</a>`).join("");
  const root = document.getElementById("player");
  root.innerHTML = `<div class="pl" id="pl">
  <div class="stage"><svg id="svg" viewBox="0 0 1600 900" role="img" aria-label="${esc(L.title)} animation">
   <defs>${["ink", "co", "red", "mut"].map(c => `<marker id="m-${c}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" class="mk-${c}"/></marker>`).join("")}
   <pattern id="hatch" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="12" class="hatchl"/></pattern></defs>
   <g id="lay"></g></svg>
   <button class="bigplay" id="big" aria-label="Play">${ICON.play}</button></div>
  <div class="capbar" id="capbar"><p id="cap" aria-live="polite"></p></div>
  <div class="seek" id="seek" role="slider" tabindex="0" aria-label="Position" aria-valuemin="0"><div class="rail"></div><div class="fill" id="fill"></div><div id="ticks"></div><div class="knob" id="knob"></div></div>
  <div class="ctl"><button class="ib" id="pp" aria-label="Play">${ICON.play}</button><button class="ib" id="prev" aria-label="Previous chapter">${ICON.prev}</button><button class="ib" id="next" aria-label="Next chapter">${ICON.next}</button>
   <span class="tm" id="tm"></span><span class="cn" id="cn"></span>
   <select id="rate" aria-label="Speed"><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select>
   <button class="tg" id="cc" aria-pressed="true">Captions</button><button class="tg" id="vo" aria-pressed="false">Voice</button><button class="ib" id="fs" aria-label="Full screen">${ICON.fs}</button></div></div>`;
  const $ = id => document.getElementById(id);
  const lay = $("lay"), capEl = $("cap"), sc = L.scenes, caps = [];
  let total = 0;
  sc.forEach((S, si) => {
    S.t0 = total;
    S.cl = S.caps.map(text => { const d = Math.max(3.4, text.split(/\s+/).length / 2.45 + 1.0); const c = {text, at: total, d, si}; total += d; caps.push(c); return c; });
    total += S.pad ?? 1.4; S.t1 = total;
  });
  const key = "lesson-pos:" + L.id;
  let time = 0, playing = false, rate = 1, voice = false, lastGi = -1, dirty = true, last = performance.now(), lastSave = 0;
  try { const v = parseFloat(localStorage.getItem(key)); if (v > 0 && v < total - 1) time = v; } catch (e) {}
  const hot = window.claude && window.claude.hot;
  if (hot && hot.data && typeof hot.data.time === "number") time = hot.data.time;
  if (hot && hot.snapshot) try { hot.snapshot(() => ({time})); } catch (e) {}

  $("ticks").innerHTML = sc.map(S => `<span class="tick" style="left:${S.t0 / total * 100}%"></span>`).join("");
  $("seek").setAttribute("aria-valuemax", Math.round(total));
  const chapList = document.getElementById("chapters");
  if (chapList) {
    chapList.innerHTML = sc.map((S, i) => `<li data-i="${i}"><button type="button"><span>${esc(S.title)}</span><span class="t">${fmt(S.t0)}</span></button></li>`).join("");
    chapList.querySelectorAll("li").forEach(li => li.querySelector("button").addEventListener("click", () => { seek(sc[+li.dataset.i].t0 + .01); if (!playing) setPlay(true); }));
  }
  const sceneAt = t => { let i = sc.findIndex(S => t < S.t1); return i < 0 ? sc.length - 1 : i; };
  const capAt = t => { let g = 0; for (let i = 0; i < caps.length; i++) if (caps[i].at <= t) g = i; return g; };

  // narration
  const synth = window.speechSynthesis; let tok = 0, speaking = false, spokeAt = 0, vObj = null;
  const pickVoice = () => { try { const vs = synth.getVoices().filter(v => /^en/i.test(v.lang)); vObj = vs.find(v => /natural|google|samantha|daniel/i.test(v.name)) || vs[0] || null; } catch (e) {} };
  if (synth) { pickVoice(); try { synth.addEventListener("voiceschanged", pickVoice); } catch (e) {} } else { $("vo").disabled = true; $("vo").title = "Speech is not available in this browser"; }
  function speak(text) {
    if (!synth) return;
    try {
      synth.cancel(); const my = ++tok; const u = new SpeechSynthesisUtterance(text);
      u.rate = Math.min(2, rate); if (vObj) u.voice = vObj;
      u.onend = u.onerror = () => { if (my === tok) speaking = false; };
      speaking = true; spokeAt = performance.now(); synth.speak(u);
    } catch (e) { speaking = false; }
  }
  const hush = () => { tok++; speaking = false; try { synth && synth.cancel(); } catch (e) {} };

  function render() {
    const si = sceneAt(time), S = sc[si], gi = capAt(time), C = caps[gi];
    const lt = time - S.t0, ci = Math.max(0, S.cl.indexOf(C));
    const st = {t: lt, k: clamp(lt / (S.t1 - S.t0)), c: C.si === si ? ci : 0, ct: time - C.at, cp: clamp((time - C.at) / C.d)};
    try { lay.innerHTML = S.draw(st); } catch (e) { lay.innerHTML = T(800, 450, "Scene error: " + e.message, {a: "middle", c: "tred"}); }
    if (gi !== lastGi) { capEl.textContent = C.text; if (playing && voice) speak(C.text); lastGi = gi; }
    const f = time / total * 100;
    $("fill").style.width = f + "%"; $("knob").style.left = f + "%";
    $("seek").setAttribute("aria-valuenow", Math.round(time)); $("seek").setAttribute("aria-valuetext", fmt(time));
    $("tm").textContent = fmt(time) + " / " + fmt(total);
    $("cn").textContent = S.title;
    if (chapList) chapList.querySelectorAll("li").forEach((li, i) => li.classList.toggle("on", i === si));
    $("big").hidden = playing || (time > 0.05 && time < total - .05);
  }
  function frame(now) {
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    if (playing) {
      let nt = time + dt * rate;
      const gi = capAt(time), bound = gi + 1 < caps.length ? caps[gi + 1].at : total;
      if (voice && speaking && nt >= bound - .05 && now - spokeAt < 30000) nt = Math.max(time, bound - .05);
      if (nt >= total) { nt = total; setPlay(false); }
      time = nt; dirty = true;
      if (now - lastSave > 2000) { lastSave = now; try { localStorage.setItem(key, String(time)); } catch (e) {} }
    }
    if (dirty) { dirty = false; render(); }
    requestAnimationFrame(frame);
  }
  function setPlay(p) {
    if (p && time >= total - .05) time = 0;
    playing = p; dirty = true;
    $("pp").innerHTML = p ? ICON.pause : ICON.play; $("pp").setAttribute("aria-label", p ? "Pause" : "Play");
    if (p) { lastGi = -1; } else hush();
  }
  function seek(t) { time = clamp(t, 0, total); hush(); lastGi = -1; dirty = true; if (!playing) render(); }
  const chapter = d => { const si = sceneAt(time); const tgt = d < 0 && time - sc[si].t0 > 2 ? si : clamp(si + d, 0, sc.length - 1); seek(sc[tgt].t0 + .01); };

  $("pp").onclick = () => setPlay(!playing);
  $("big").onclick = () => setPlay(true);
  $("prev").onclick = () => chapter(-1);
  $("next").onclick = () => chapter(1);
  $("rate").onchange = e => { rate = parseFloat(e.target.value) || 1; if (speaking) { lastGi = -1; dirty = true; } };
  $("cc").onclick = e => { const p = e.currentTarget.getAttribute("aria-pressed") !== "true"; e.currentTarget.setAttribute("aria-pressed", p); $("capbar").classList.toggle("off", !p); };
  $("vo").onclick = e => { voice = !voice; e.currentTarget.setAttribute("aria-pressed", voice); if (voice && playing) { lastGi = -1; dirty = true; } if (!voice) hush(); };
  $("fs").onclick = () => { try { if (document.fullscreenElement) document.exitFullscreen(); else $("pl").requestFullscreen().catch(() => {}); } catch (e) {} };
  const sk = $("seek");
  const seekEv = e => { const r = sk.getBoundingClientRect(); seek(clamp((e.clientX - r.left) / r.width) * total); };
  sk.addEventListener("pointerdown", e => { sk.setPointerCapture(e.pointerId); seekEv(e); sk.onpointermove = seekEv; });
  sk.addEventListener("pointerup", () => { sk.onpointermove = null; });
  document.addEventListener("keydown", e => {
    if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key;
    if (k === " " || k === "k") { e.preventDefault(); setPlay(!playing); }
    else if (k === "ArrowRight") { e.preventDefault(); seek(time + 5); }
    else if (k === "ArrowLeft") { e.preventDefault(); seek(time - 5); }
    else if (k === "n" || k === "N") chapter(1);
    else if (k === "p" || k === "P") chapter(-1);
    else if (k === "f") $("fs").click();
    else if (k === "c") $("cc").click();
  });
  document.querySelectorAll(".notes pre").forEach(pre => {
    const b = document.createElement("button"); b.className = "cp"; b.type = "button"; b.textContent = "Copy";
    b.onclick = () => { navigator.clipboard.writeText(pre.querySelector("code").textContent).then(() => { b.textContent = "Copied"; setTimeout(() => b.textContent = "Copy", 1500); }, () => { b.textContent = "Select and copy"; }); };
    pre.appendChild(b);
  });
  render(); requestAnimationFrame(frame);
};
}
