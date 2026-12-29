/* Diplomatarium Wettingense. Kein Build, kein Framework; Gestaltung nach dem Schuldenbuch Scharnachtal. Bilder kommen über IIIF von e-codices. */
(() => {
  "use strict";
  const app = document.getElementById("app"), $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const store = { get(k, d) { try { return JSON.parse(localStorage.getItem("wt:" + k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem("wt:" + k, JSON.stringify(v)); } catch { /* privat */ } } };
  let B, byKey = new Map(), byLabel = new Map(), T = null, N = null, osd = null, cur = null, marks = [], ticket = 0;
  const fold = (c) => c.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/ß/g, "ss").replace(/[jy]/g, "i").replace(/v/g, "u");
  /* Doppelkonsonanten zählen einfach; i, x, c und m bleiben wegen der römischen Zahlen */
  const DB = /([abdefghklnopqrstuwz])\1+/g;
  const norm = (s) => fold(s).replace(/[^a-z0-9]+/g, " ").replace(DB, "$1").trim();
  const plain = (t) => t.replace(/~~.*?~~/g, "").replace(/\s*\[\?\]/g, "").replace(/[()^]/g, "");
  const thumb = (p, w) => `${p.i}/full/${w},/0/default.jpg`;
  const name = (p) => /^\d+[rv]$/.test(p.l) ? "Blatt " + p.l : ({ V1: "Vorsatz Ir", V2: "Vorsatz Iv", V3: "Titelblatt IIr", V4: "Blatt IIv", "Front cover": "Einband vorn", "Front paste-down": "Spiegel vorn", "Rear paste-down": "Spiegel hinten", "Back cover": "Einband hinten", Spine: "Rücken", "Fore edge": "Vorderschnitt", Head: "Kopfschnitt", Tail: "Fussschnitt" }[p.l] || (/^V\d/.test(p.l) ? "Beilage " + p.l : p.l));
  const href = (p, q) => `#/b/${p.k}${q ? "?" + q : ""}`;
  const plural = (n, a, b) => `${n.toLocaleString("de-CH")} ${n === 1 ? a : b}`;
  const nav = (n) => document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === n));
  function clean() { ticket++; if (osd) { osd.destroy(); osd = null; } cur = null; marks = []; }
  const html = (t) => esc(t).replace(/\[\?\]/g, '<span class="mg" title="unsichere Lesung">[?]</span>').replace(/\[\.\.\.\]/g, '<span class="mg" title="nicht lesbar">[…]</span>')
    .replace(/~~(.+?)~~/g, '<span class="md">$1</span>').replace(/\^(.+?)\^/g, '<span class="mi" title="über der Zeile">$1</span>')
    .replace(/\(([^()]*)\)/g, '<span class="ma"><span class="br">(</span>$1<span class="br">)</span></span>');

  /* Register (Bl. 1–4): die römische Zahl am Zeilenende führt zum Blatt der alten Zählung */
  const RV = { i: 1, j: 1, v: 5, x: 10, l: 50, c: 100 };
  const roman = (s) => { let n = 0; const a = [...s.toLowerCase()].map((c) => RV[c]); a.forEach((x, i) => { n += x < (a[i + 1] || 0) ? -x : x; }); return n; };
  let byOld = new Map();
  const regLink = (h) => h.replace(/([ivxlcj]+)(o?)([\s.:\/]*)$/i, (m, r, o, z) => { const p = byOld.get(roman(r)); return p ? `<a class="reg" href="${href(p)}" title="Altes Blatt ${esc(r)}, heute ${esc(p.l)}">${r}${o}</a>${z}` : m; });

  const SECT = [["1r", "Register"], ["5r", "Vorrede"], ["5v", "Gründung des Klosters"], ["6r", "Weihe der Kirche und Ablässe"], ["8r", "Privilegien der Päpste"], ["17r", "Privilegien der Kaiser und Könige, Schirmbriefe der Herzöge"], ["23r", "Privilegien des Zisterzienserordens"], ["30r", "Urkunden zum Besitz: Schenkungen, Tausch und andere Geschäfte"], ["268v", "Wappenbuch von 1620: Stifter, Äbte, Wohltäter"], ["276r", "Fortsetzung des Urkundenbuchs"], ["285r", "Urkunden, meist Nachträge des 16. Jahrhunderts"]];
  const refBox = (r, i) => `<p class="ref-box"><b>${esc(r.h)}.</b> ${esc(r.t)} <a href="${esc(r.u)}" target="_blank" rel="noopener">${esc(r.a)} ↗</a> · <a href="${href(B.pages[r.z[0]], "z=" + r.z[1])}">${r.z[0] === i ? "Stelle zeigen" : "Anfang auf " + esc(name(B.pages[r.z[0]]))}</a></p>`;
  function docRow(d) { const p = B.pages[d.p]; return `<a class="row drow" href="${href(p, "z=" + d.l)}"><span class="num">${esc(name(p))}</span><span><span class="who">${esc(d.h || "Ohne Überschrift")}</span><span class="reg">${esc(d.t)}</span>${B.refs.some((r) => r.z[0] === d.p && r.z[1] === d.l) ? `<span class="tag">auch in der Königsfelden-Edition</span>` : ""}</span></a>`; }

  function home() {
    nav("buch"); const text = B.pages.filter((p) => p.n), leaf = B.pages.filter((p) => !/ruler|card|Colorchecker/i.test(p.l));
    app.innerHTML = `<section class="intro"><h1>Diplomatarium Wettingense</h1>
      <p>Um 1490 liess Abt Johannes Müller die Rechte und Besitztitel des Zisterzienserklosters Wettingen in einen grossen Band abschreiben. Der Notar Petrus Numagen aus Trier, Kaplan in Zürich, schrieb Hunderte lateinischer und deutscher Urkunden ab, von der Gründungsgeschichte über die Papst- und Königsprivilegien bis zu Käufen, Tauschgeschäften und Schiedssprüchen. Spätere Hände trugen im 16. Jahrhundert weitere Stücke nach, 1620 kam ein Wappenbuch hinzu.</p>
      <p class="note-box">Der Text ist maschinell gelesen (Claude Opus 5.6) und nicht von Hand geprüft. Massgebend ist das Bild. <a href="#/ueber">Wie das gemacht ist</a></p></section>
      <p class="chips stat"><span><b>${text.length}</b> beschriebene Seiten</span><span><b>${B.docs.length.toLocaleString("de-CH")}</b> Stücke und Abschnitte</span></p>
      <form class="jump" id="jump"><label for="jf">Zu Blatt</label><input id="jf" placeholder="z. B. 100v" autocomplete="off"><button>Öffnen</button><span id="je" class="small muted" role="status"></span></form>
      <h2>Aufbau</h2><ul class="secs">${SECT.filter(([l]) => byLabel.has(l)).map(([l, t]) => `<li><span>ab Blatt ${l}</span><a href="${href(byLabel.get(l))}">${esc(t)}</a></li>`).join("")}</ul>
      <h2>Alle Seiten</h2><div class="thumbs">${leaf.map((p) => `<a href="${href(p)}" class="${p.n ? "" : "leer"}"><img loading="lazy" src="${esc(thumb(p, 304))}" alt="" width="152" height="203"><span>${esc(name(p))}${p.n ? "" : " (ohne Text)"}</span></a>`).join("")}</div>`;
    $("jump").addEventListener("submit", (ev) => { ev.preventDefault(); let v = $("jf").value.trim().toLowerCase().replace(/^(bl\.?|blatt|fol\.?|f\.?)\s*/, ""); if (/^\d+$/.test(v)) v += "r"; const p = byLabel.get(v); if (p) location.hash = href(p); else $("je").textContent = "Dieses Blatt gibt es nicht (1r bis 331v)."; });
  }

  async function page(k, P) {
    const p = byKey.get(k); nav("buch"); if (!p) { app.innerHTML = `<p>Diese Seite gibt es nicht. <a href="#/">Zum Buch</a></p>`; return; }
    const i = B.pages.indexOf(p), L = B.pages[i - 1], M = B.pages[i + 1], my = ticket, ab = store.get("ab", true), br = store.get("br", false), fl = store.get("fl", false);
    let rows; try { const r = await fetch(`data/p/${p.k}.json`); if (!r.ok) throw new Error(r.status); rows = await r.json(); } catch (e) { rows = null; }
    if (my !== ticket) return;
    const q = norm(P.get("q") || "").split(" ").filter(Boolean);
    const reg = /^[1-4][rv]$/.test(p.l);
    const line = (r, n) => `<span class="line k-${r[0]}${q.length && q.some((w) => norm(plain(r[1])).includes(w)) ? " hit" : ""}" data-n="${n}">${reg && "hst".includes(r[0]) ? regLink(html(r[1])) : html(r[1])}</span>`;
    const body = !rows ? `<p class="empty">Der Text konnte nicht geladen werden.</p>` : rows.length ? rows.map(line).join(" ") : `<p class="empty">Auf dieser Seite steht kein Text.</p>`;
    app.innerHTML = `<div class="letter"><section class="pane textpane">
        <div class="lnav">${L ? `<a href="${href(L)}">← ${esc(name(L))}</a>` : "<span></span>"}<a href="#/">Alle Seiten</a>${M ? `<a href="${href(M)}">${esc(name(M))} →</a>` : "<span></span>"}</div>
        <h1>${esc(name(p))}</h1><p class="small muted">Staatsarchiv Aargau, AA/3116${p.o ? ` · alte Zählung ${esc(p.o)}` : ""} · <a href="https://www.e-codices.unifr.ch/de/saa/AA3116/${encodeURIComponent(p.l)}" target="_blank" rel="noopener">bei e-codices ↗</a></p>
        ${B.refs.filter((r) => r.p.includes(i)).map((r) => refBox(r, i)).join("")}
        <p class="tools"><label><input type="checkbox" id="ab" ${ab ? "checked" : ""}> aufgelöste Abkürzungen kursiv</label><label><input type="checkbox" id="br" ${br ? "checked" : ""}> in Klammern</label><label><input type="checkbox" id="fl" ${fl ? "checked" : ""}> Fliesstext</label></p>
        <div id="reading" class="${ab ? "ab" : ""} ${br ? "br-on" : ""} ${fl ? "flow" : ""}"><div class="text">${body}</div></div></section>
      <section class="pane imgpane"><div id="osd" role="img" aria-label="Bild von ${esc(name(p))}"></div><p class="small muted imgcap">Auf eine Zeile oder ins Bild zeigen verbindet Text und Bild. Bild: e-codices, über IIIF.</p></section></div>`;
    [["ab", "ab"], ["br", "br-on"], ["fl", "flow"]].forEach(([id, c]) => $(id).addEventListener("change", (ev) => { store.set(id, ev.target.checked); $("reading").classList.toggle(c, ev.target.checked); }));
    cur = { rows: rows || [], prev: L && href(L), next: M && href(M) };
    const z = P.get("z") !== null ? app.querySelector(`.line[data-n="${CSS.escape(P.get("z"))}"]`) : app.querySelector(".line.hit");
    image(p, z);
    $("reading").addEventListener("mouseover", (ev) => { const l = ev.target.closest(".line"); l && light(l); });
    $("reading").addEventListener("click", (ev) => { const l = ev.target.closest(".line"); if (l && !ev.target.closest("a")) { light(l); zoomTo(l); } });
    scrollTo(0, 0); if (z) z.scrollIntoView({ block: "center" });
  }
  const box = (q) => { const x = q.filter((_, i) => i % 2 === 0), y = q.filter((_, i) => i % 2); return [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)]; };
  function light(l) {
    app.querySelectorAll(".line.hl").forEach((x) => x.classList.remove("hl")); marks.forEach((m) => osd && osd.removeOverlay(m)); marks = []; l.classList.add("hl");
    if (!osd || !osd.world.getItemCount()) return;
    (cur.rows[l.dataset.n]?.[2] || []).forEach((q) => {
      const [a, b, c, d] = box(q), el = document.createElement("div"); el.className = "row-hl"; let pts = ""; for (let i = 0; i < q.length; i += 2) pts += `${q[i] - a},${q[i + 1] - b} `;
      el.innerHTML = `<svg viewBox="0 0 ${c - a} ${d - b}" preserveAspectRatio="none" aria-hidden="true"><polygon points="${pts}"/></svg>`;
      osd.addOverlay({ element: el, location: new OpenSeadragon.Rect(a / 1e4, b / 1e4, (c - a) / 1e4, (d - b) / 1e4) }); marks.push(el);
    });
  }
  function zoomTo(l) {
    const q = (cur.rows[l.dataset.n]?.[2] || []).flat(); if (!q.length || !osd) return;
    const [a, b, c, d] = box(q), w = Math.max(c - a, 2500) * 1.1, h = Math.max((d - b) * 6, w * .4);
    osd.viewport.fitBoundsWithConstraints(new OpenSeadragon.Rect(((a + c) / 2 - w / 2) / 1e4, ((b + d) / 2 - h / 2) / 1e4, w / 1e4, h / 1e4));
  }
  function image(p, z) {
    if (!window.OpenSeadragon) { $("osd").innerHTML = `<p class="noimg">Der Bildbetrachter wurde nicht geladen.</p>`; return; }
    const me = osd = OpenSeadragon({ id: "osd", prefixUrl: "https://cdnjs.cloudflare.com/ajax/libs/openseadragon/4.1.0/images/", tileSources: p.i + "/info.json", showNavigator: false, gestureSettingsMouse: { clickToZoom: false } });
    me.addOnceHandler("open-failed", () => { if (osd === me) { osd.destroy(); osd = null; $("osd").innerHTML = `<p class="noimg">Das Bild konnte nicht von e-codices geladen werden.</p>`; } });
    me.addOnceHandler("open", () => { if (osd === me && z) light(z); });
    new OpenSeadragon.MouseTracker({ element: me.canvas, moveHandler: (ev) => {
      if (osd !== me || !me.world.getItemCount()) return;
      const o = me.viewport.pointFromPixel(ev.position), x = o.x * 1e4, y = o.y * 1e4; let best = null;
      cur.rows.forEach((r, n) => r[2].forEach((q) => { const [a, b, c, d] = box(q); if (x >= a && x <= c && y >= b && y <= d) { const e = Math.abs((b + d) / 2 - y); if (!best || e < best[0]) best = [e, n]; } }));
      if (best) { const l = app.querySelector(`.line[data-n="${best[1]}"]`); if (l && !l.classList.contains("hl")) light(l); }
    } });
    me.addHandler("canvas-click", (ev) => { if (ev.quick) app.querySelector(".line.hl")?.scrollIntoView({ block: "center", behavior: "smooth" }); });
  }

  function paged(R, row, none) {
    let n = 100; const draw = () => { $("l").innerHTML = R.slice(0, n).map(row).join("") || `<p class="empty">${none}</p>`; $("mo").innerHTML = R.length > n ? `<button id="more">Weitere anzeigen (${R.length - n})</button>` : ""; $("more")?.addEventListener("click", () => { n += 200; draw(); }); }; draw();
  }
  function pieces(P) {
    nav("stuecke"); B.docs.forEach((d) => { d._s ??= norm(d.h + " " + d.t); });
    app.innerHTML = `<h1>Stücke</h1><p class="small muted">Jede Überschrift im Band beginnt hier ein Stück, dazu Abschnitte ohne Überschrift. Die Gliederung ist maschinell und nicht geprüft.</p>
      <div class="filters"><input id="q" type="search" value="${esc(P.get("q") || "")}" placeholder="Wort in Überschrift oder Anfang" aria-label="Suchwort"><span id="c" class="muted small" role="status"></span></div><div class="list" id="l"></div><div id="mo"></div>`;
    const draw = () => { const v = $("q").value.trim(), q = norm(v).split(" ").filter(Boolean), R = B.docs.filter((d) => q.every((w) => d._s.includes(w))); history.replaceState(null, "", "#/stuecke" + (v ? "?q=" + encodeURIComponent(v) : "")); $("c").textContent = plural(R.length, "Stück", "Stücke"); paged(R, docRow, "Kein Stück passt."); };
    $("q").addEventListener("input", draw); draw();
  }

  /* Suche: gefalteter Text mit Rückweg zur Stelle im Original */
  function index(s) { let f = "", m = []; for (let i = 0; i < s.length; i++) { const c = fold(s[i]); for (const x of c) { if (/[a-z0-9]/.test(x)) { if (f.endsWith(x) && /[abdefghklnopqrstuwz]/.test(x)) { m[m.length - 1] = i; continue; } f += x; m.push(i); } else if (f && !f.endsWith(" ")) { f += " "; m.push(i); } } } return { f, m }; }
  async function search(P) {
    nav("suche"); const my = ticket;
    app.innerHTML = `<h1>Suche</h1><div class="filters"><input id="q" type="search" value="${esc(P.get("q") || "")}" placeholder="z. B. Wettingen decima, oder &quot;vogty ze Höng&quot;" aria-label="Suchwort" autofocus><span id="c" class="muted small" role="status"></span></div>
      <p class="small muted">Mehrere Wörter müssen auf derselben Seite stehen, Wendungen in Anführungszeichen beieinander. Die Suche gleicht i, j und y, u und v sowie doppelte Buchstaben aus und findet Wortteile.</p><div class="list" id="l"></div><div id="mo"></div>`;
    if (!T) { $("c").textContent = "Text wird geladen …"; try { const r = await fetch("data/text.json"); if (!r.ok) throw new Error(r.status); T = await r.json(); N = T.map(index); } catch { if (my === ticket) $("c").textContent = "Der Text konnte nicht geladen werden."; return; } if (my !== ticket) return; }
    const draw = () => {
      const v = $("q").value.trim(); history.replaceState(null, "", "#/suche" + (v ? "?q=" + encodeURIComponent(v) : ""));
      const q = [...v.matchAll(/["«„]([^"»“]+)["»“]|(\S+)/g)].map((m) => norm(m[1] || m[2])).filter((w) => w.length > 1);
      if (!q.length) { $("c").textContent = ""; $("l").innerHTML = ""; $("mo").innerHTML = ""; return; }
      let hits = 0; const R = [];
      N.forEach((x, i) => { if (!q.every((w) => x.f.includes(w))) return; const at = []; q.forEach((w) => { for (let a = x.f.indexOf(w); a >= 0; a = x.f.indexOf(w, a + w.length)) at.push([x.m[a], x.m[a + w.length - 1] + 1]); }); at.sort((a, b) => a[0] - b[0]); hits += at.length; R.push({ i, at }); });
      $("c").textContent = `${plural(hits, "Stelle", "Stellen")} auf ${plural(R.length, "Seite", "Seiten")}`;
      paged(R, ({ i, at }) => { const p = B.pages[i], s = T[i]; let out = "", n = 0, end = -1;
        for (const [a, b] of at) { if (a < end) continue; if (++n > 3) break; const x = Math.max(end, a - 60, 0), y = Math.min(s.length, b + 60); out += (x > end && x > 0 ? " … " : "") + esc(s.slice(x, a)) + `<mark>${esc(s.slice(a, b))}</mark>` + esc(s.slice(b, y)); end = y; }
        return `<a class="row drow" href="${href(p, "q=" + encodeURIComponent(v.replace(/["«»„“]/g, "")))}"><span class="num">${esc(name(p))}</span><span>${out}${at.length > 3 ? ` <span class="muted small">(${at.length} Stellen)</span>` : ""}</span></a>`; }, "Keine Seite passt. Ein kürzerer Wortteil findet mehr Schreibungen.");
    };
    let t; $("q").addEventListener("input", () => { clearTimeout(t); t = setTimeout(draw, 120); }); draw(); $("q").focus();
  }
  async function about() { nav("ueber"); const my = ticket, r = await fetch("ueber.html"), t = await r.text(); if (my === ticket) app.innerHTML = `<section class="about">${t}</section>`; }
  function route() {
    clean(); const [path, qs] = location.hash.replace(/^#\/?/, "").split("?"), a = path.split("/").map(decodeURIComponent), P = new URLSearchParams(qs);
    if (a[0] === "b") page(a[1], P); else if (a[0] === "stuecke") pieces(P); else if (a[0] === "suche") search(P); else if (a[0] === "ueber") about(); else home();
    if (a[0] !== "b") scrollTo(0, 0);
  }
  addEventListener("keydown", (ev) => { if (!cur || ev.target.closest("input,select,#osd") || ev.metaKey || ev.ctrlKey || ev.altKey) return; const h = ev.key === "ArrowLeft" ? cur.prev : ev.key === "ArrowRight" ? cur.next : null; if (h) location.hash = h; });
  fetch("data/book.json").then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((j) => { B = j; B.pages.forEach((p) => { byKey.set(p.k, p); byLabel.set(p.l, p); if (/r$/.test(p.l) && /^[ivxlcj]+$/i.test(p.o)) { const n = roman(p.o); if (!byOld.has(n)) byOld.set(n, p); } }); addEventListener("hashchange", route); route(); })
    .catch((e) => { app.innerHTML = `<p>Die Daten konnten nicht geladen werden (${esc(e.message)}).</p>`; });
})();
