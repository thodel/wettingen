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

  /* Namen im Text: Zeichen aus dem privaten Bereich halten die Stellen fest, bis die Umschrift in HTML steht */
  const KIND = { p: ["person", "Person"], l: ["ort", "Ort"], o: ["koerperschaft", "Körperschaft"] };
  function named(t, N) {
    if (!N) return html(t); let s = "", e = 0;
    N.forEach(([a, b], i) => { s += t.slice(e, a) + String.fromCharCode(0xE100 + i) + t.slice(a, b) + "\uE000"; e = b; });
    const open = []; return html(s + t.slice(e)).replace(/[\uE000\uE100-\uE4FF]/g, (c) => { if (c === "\uE000") return open.pop() || ""; const n = N[c.charCodeAt(0) - 0xE100], k = KIND[n[2]]; open.push(n[3] ? "</a>" : "</span>"); return n[3] ? `<a class="nm nm-${n[2]}" title="${k[1]}" href="#/${k[0]}/${n[3]}">` : `<span class="nm nm-${n[2]}" title="${k[1]}">`; });
  }

  /* Register (Bl. 1–4): die römische Zahl am Zeilenende führt zum Blatt der alten Zählung */
  const RV = { i: 1, j: 1, v: 5, x: 10, l: 50, c: 100 };
  const roman = (s) => { let n = 0; const a = [...s.toLowerCase()].map((c) => RV[c]); a.forEach((x, i) => { n += x < (a[i + 1] || 0) ? -x : x; }); return n; };
  let byOld = new Map();
  const regLink = (h) => h.replace(/([ivxlcj]+)(o?)([\s.:\/]*)$/i, (m, r, o, z) => { const p = byOld.get(roman(r)); return p ? `<a class="reg" href="${href(p)}" title="Altes Blatt ${esc(r)}, heute ${esc(p.l)}">${r}${o}</a>${z}` : m; });

  const SECT = [["1r", "Register"], ["5r", "Vorrede"], ["5v", "Gründung des Klosters"], ["6r", "Weihe der Kirche und Ablässe"], ["8r", "Privilegien der Päpste"], ["17r", "Privilegien der Kaiser und Könige, Schirmbriefe der Herzöge"], ["23r", "Privilegien des Zisterzienserordens"], ["30r", "Urkunden zum Besitz: Schenkungen, Tausch und andere Geschäfte"], ["268v", "Wappenbuch von 1620: Stifter, Äbte, Wohltäter"], ["276r", "Fortsetzung des Urkundenbuchs"], ["285r", "Urkunden, meist Nachträge des 16. Jahrhunderts"]];
  const refBox = (r, i) => `<p class="ref-box"><b>${esc(r.h)}.</b> ${esc(r.t)} <a href="${esc(r.u)}" target="_blank" rel="noopener">${esc(r.a)} ↗</a> · <a href="${href(B.pages[r.z[0]], "z=" + r.z[1])}">${r.z[0] === i ? "Stelle zeigen" : "Anfang auf " + esc(name(B.pages[r.z[0]]))}</a></p>`;
  function docRow(d) { const p = B.pages[d.p]; return `<a class="row drow" href="${href(p, "z=" + d.l)}"><span class="num">${esc(name(p))}${d.y ? `<br><span class="muted">${d.y}</span>` : ""}</span><span><span class="who">${esc(d.h || "Ohne Überschrift")}</span><span class="reg">${esc(d.t)}</span>${B.refs.some((r) => r.z[0] === d.p && r.z[1] === d.l) ? `<span class="tag">auch in der Königsfelden-Edition</span>` : ""}</span></a>`; }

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
    const i = B.pages.indexOf(p), L = B.pages[i - 1], M = B.pages[i + 1], my = ticket, ab = store.get("ab", true), br = store.get("br", false), fl = store.get("fl", false), nm = store.get("nm", true);
    let rows; try { const r = await fetch(`data/p/${p.k}.json`); if (!r.ok) throw new Error(r.status); rows = await r.json(); } catch (e) { rows = null; }
    if (my !== ticket) return;
    const q = norm(P.get("q") || "").split(" ").filter(Boolean);
    const reg = /^[1-4][rv]$/.test(p.l);
    const line = (r, n) => `<span class="line k-${r[0]}${q.length && q.some((w) => norm(plain(r[1])).includes(w)) ? " hit" : ""}" data-n="${n}">${reg && "hst".includes(r[0]) ? regLink(named(r[1], r[3])) : named(r[1], r[3])}</span>`;
    const body = !rows ? `<p class="empty">Der Text konnte nicht geladen werden.</p>` : rows.length ? rows.map(line).join(" ") : `<p class="empty">Auf dieser Seite steht kein Text.</p>`;
    app.innerHTML = `<div class="letter"><section class="pane textpane">
        <div class="lnav">${L ? `<a href="${href(L)}">← ${esc(name(L))}</a>` : "<span></span>"}<a href="#/">Alle Seiten</a>${M ? `<a href="${href(M)}">${esc(name(M))} →</a>` : "<span></span>"}</div>
        <h1>${esc(name(p))}</h1><p class="small muted">Staatsarchiv Aargau, AA/3116${p.o ? ` · alte Zählung ${esc(p.o)}` : ""} · <a href="https://www.e-codices.unifr.ch/de/saa/AA3116/${encodeURIComponent(p.l)}" target="_blank" rel="noopener">bei e-codices ↗</a></p>
        ${B.refs.filter((r) => r.p.includes(i)).map((r) => refBox(r, i)).join("")}
        <p class="tools"><label><input type="checkbox" id="ab" ${ab ? "checked" : ""}> aufgelöste Abkürzungen kursiv</label><label><input type="checkbox" id="br" ${br ? "checked" : ""}> in Klammern</label><label><input type="checkbox" id="fl" ${fl ? "checked" : ""}> Fliesstext</label><label><input type="checkbox" id="nm" ${nm ? "checked" : ""}> Namen</label></p>
        <div id="reading" class="${ab ? "ab" : ""} ${br ? "br-on" : ""} ${fl ? "flow" : ""} ${nm ? "names" : ""}"><div class="text">${body}</div></div></section>
      <section class="pane imgpane"><div id="osd" role="img" aria-label="Bild von ${esc(name(p))}"></div><p class="small muted imgcap">Auf eine Zeile oder ins Bild zeigen verbindet Text und Bild. Bild: e-codices, über IIIF.</p></section></div>`;
    [["ab", "ab"], ["br", "br-on"], ["fl", "flow"], ["nm", "names"]].forEach(([id, c]) => $(id).addEventListener("change", (ev) => { store.set(id, ev.target.checked); $("reading").classList.toggle(c, ev.target.checked); }));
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
    nav("stuecke"); B.docs.forEach((d) => { d._s ??= norm(d.h + " " + d.t + " " + (d.y || "")); });
    app.innerHTML = `<h1>Stücke</h1><p class="small muted">Jede Überschrift im Band beginnt hier ein Stück, dazu Abschnitte ohne Überschrift. Die Gliederung ist maschinell und nicht geprüft.</p>
      <div class="filters"><input id="q" type="search" value="${esc(P.get("q") || "")}" placeholder="Wort in Überschrift oder Anfang, Jahr" aria-label="Suchwort"><span id="c" class="muted small" role="status"></span></div><div class="list" id="l"></div><div id="mo"></div>`;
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
  /* Register der Personen, Orte und Körperschaften */
  const RK = { personen: ["persons", "Personen", "person"], orte: ["places", "Orte", "ort"], koerperschaften: ["orgs", "Körperschaften", "koerperschaft"] };
  let G = null; const yr = (y) => !y ? "" : y[0] === y[1] ? String(y[0]) : `${y[0]}–${y[1]}`;
  async function reg() { if (!G) { const r = await fetch("data/register.json"); if (!r.ok) throw new Error(r.status); G = await r.json(); G.by = new Map(); ["persons", "places", "orgs"].forEach((k) => G[k].forEach((x) => { G.by.set(x.id, x); x._s = norm([x.name, ...(x.f || []), ...(x.roles || []), ...(x.homes || []), x.gde || ""].join(" ")); })); } return G; }
  const sub = (x) => [(x.roles || []).slice(0, 2).join(", "), (x.homes || []).slice(0, 2).join(", "), x.kind && x.kind !== "Siedlung" ? x.kind : "", x.gde && x.gde !== x.name ? x.gde : "", x.land || "", yr(x.y)].filter(Boolean).join(" · ");
  async function register(kind, P) {
    const [k, title, one] = RK[kind] || RK.personen, my = ticket; nav("register"); app.innerHTML = `<p class="muted">Register wird geladen …</p>`;
    try { await reg(); } catch { app.innerHTML = `<p>Das Register konnte nicht geladen werden.</p>`; return; } if (my !== ticket) return;
    app.innerHTML = `<h1>${title}</h1><p class="regtabs">${Object.entries(RK).map(([a, b]) => `<a href="#/register/${a}" class="${b[0] === k ? "on" : ""}">${b[1]} (${G[b[0]].length.toLocaleString("de-CH")})</a>`).join("")}</p>
      <p class="small muted">Maschinell erkannt und zusammengestellt, nicht geprüft. ${k === "persons" ? "Ein Eintrag kann mehrere Namensvettern umfassen, und eine Person kann mehrere Einträge haben." : ""} <a href="#/ueber">Wie das gemacht ist</a></p>
      <div class="filters"><input id="q" type="search" value="${esc(P.get("q") || "")}" placeholder="Name, Schreibweise${k === "persons" ? ", Amt, Ort" : ""}" aria-label="Suchwort">${k === "orgs" ? "" : `<label><input type="checkbox" id="vo" ${P.get("vv") ? "checked" : ""}> nur mit Bezug zu Vernetzte Vormoderne</label>`}<select id="so" aria-label="Ordnung"><option value="a">alphabetisch</option><option value="n">nach Nennungen</option><option value="y">nach Zeit</option></select><span id="c" class="muted small" role="status"></span></div><div class="list" id="l"></div><div id="mo"></div>`;
    $("so").value = P.get("s") || "a";
    const draw = () => {
      const v = $("q").value.trim(), q = norm(v).split(" ").filter(Boolean), o = $("so").value, vo = $("vo")?.checked; let R = G[k].filter((x) => q.every((w) => x._s.includes(w)) && (!vo || x.vv));
      if (o === "n") R = [...R].sort((a, b) => b.n - a.n); if (o === "y") R = [...R].sort((a, b) => (a.y?.[0] || 9999) - (b.y?.[0] || 9999));
      const u = new URLSearchParams(); if (v) u.set("q", v); if (vo) u.set("vv", "1"); if (o !== "a") u.set("s", o); history.replaceState(null, "", `#/register/${kind}${String(u) ? "?" + u : ""}`);
      $("c").textContent = plural(R.length, "Eintrag", "Einträge");
      paged(R, (x) => `<a class="row drow" href="#/${one}/${x.id}"><span class="num">${plural(x.n, "Nennung", "Nennungen")}</span><span><span class="who">${esc(x.name)}</span><span class="reg">${esc(sub(x))}</span>${x.vv ? `<span class="tag">Vernetzte Vormoderne</span>` : ""}</span></a>`, "Kein Eintrag passt.");
    };
    ["input", "change"].forEach((e) => app.querySelector(".filters").addEventListener(e, draw)); draw();
  }
  const GR = { wahrscheinlich: "wahrscheinlich dieselbe Person", "möglich": "möglicherweise dieselbe Person" };
  async function entry(one, id) {
    const my = ticket; nav("register"); try { await reg(); } catch { app.innerHTML = `<p>Das Register konnte nicht geladen werden.</p>`; return; } if (my !== ticket) return;
    const x = G.by.get(id), [slug, , ] = Object.entries(RK).find(([, b]) => b[2] === one) || ["personen"]; if (!x) { app.innerHTML = `<p>Diesen Eintrag gibt es nicht. <a href="#/register/${slug}">Zum Register</a></p>`; return; }
    const row = (a, b) => b ? `<tr><th>${a}</th><td>${b}</td></tr>` : "", li = (a) => esc((a || []).join("; "));
    const piece = (p, l) => { let d = null; for (const e of B.docs) { if (e.p < p || (e.p === p && e.l <= l)) d = e; else break; } return d; };
    app.innerHTML = `<p class="small"><a href="#/register/${slug}">← Register</a></p><h1>${esc(x.name)}</h1><table class="facts">${row("Schreibweisen", li(x.f))}${row("Belege", `${plural(x.n, "Nennung", "Nennungen")}${x.y ? ", " + yr(x.y) : ""}`)}${row("Amt, Stand", li(x.roles))}${row("Ort", li(x.homes))}${row("Verwandtschaft", li(x.kin))}${row("In den Urkunden", li(x.part))}${row("Art", esc(x.kind || ""))}${row("Gemeinde", esc([x.gde, x.land].filter(Boolean).join(", ")))}${row("Bestimmung", esc(x.grade || ""))}${row("Lage", x.lat ? `<a href="https://map.geo.admin.ch/#/map?swisssearch=${x.lat},${x.lon}" target="_blank" rel="noopener">${x.lat}, ${x.lon} ↗</a>` : "")}</table>
      ${x.vv ? `<h2>Vernetzte Vormoderne</h2><p class="small muted">Vorschläge nach Name, Zeit und Ort, nicht geprüft.</p><ul class="vv">${x.vv.map((v) => `<li><a href="${esc(v.u)}" target="_blank" rel="noopener">${esc(v.l)} ↗</a> <span class="muted small">${esc([yr(v.y), v.s.join(", "), one === "ort" ? v.g : GR[v.g] || v.g].filter(Boolean).join(" · "))}</span></li>`).join("")}</ul>` : ""}
      <h2>Nennungen</h2><div class="list" id="l"></div><div id="mo"></div>`;
    paged(x.at, ([p, l]) => { const d = piece(p, l); return `<a class="row drow" href="${href(B.pages[p], "z=" + l)}"><span class="num">${esc(name(B.pages[p]))}</span><span><span class="who">${esc(d ? d.h || "Ohne Überschrift" : "")}</span>${d?.y ? `<span class="reg">${d.y}</span>` : ""}</span></a>`; }, "");
  }
  async function about() { nav("ueber"); const my = ticket, r = await fetch("ueber.html"), t = await r.text(); if (my === ticket) app.innerHTML = `<section class="about">${t}</section>`; }
  function route() {
    clean(); const [path, qs] = location.hash.replace(/^#\/?/, "").split("?"), a = path.split("/").map(decodeURIComponent), P = new URLSearchParams(qs);
    if (a[0] === "b") page(a[1], P); else if (a[0] === "stuecke") pieces(P); else if (a[0] === "suche") search(P); else if (a[0] === "register") register(a[1] || "personen", P); else if (["person", "ort", "koerperschaft"].includes(a[0])) entry(a[0], a[1]); else if (a[0] === "ueber") about(); else home();
    if (a[0] !== "b") scrollTo(0, 0);
  }
  addEventListener("keydown", (ev) => { if (!cur || ev.target.closest("input,select,#osd") || ev.metaKey || ev.ctrlKey || ev.altKey) return; const h = ev.key === "ArrowLeft" ? cur.prev : ev.key === "ArrowRight" ? cur.next : null; if (h) location.hash = h; });
  fetch("data/book.json").then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((j) => { B = j; B.pages.forEach((p) => { byKey.set(p.k, p); byLabel.set(p.l, p); if (/r$/.test(p.l) && /^[ivxlcj]+$/i.test(p.o)) { const n = roman(p.o); if (!byOld.has(n)) byOld.set(n, p); } }); addEventListener("hashchange", route); route(); })
    .catch((e) => { app.innerHTML = `<p>Die Daten konnten nicht geladen werden (${esc(e.message)}).</p>`; });
})();
