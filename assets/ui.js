const paths = [
  "M4 4h16v13H9l-5 4z",
  "M3 4h7v16H3zM14 4h7v16h-7z",
  "M4 20V10m7 10V4m7 16v-7",
  "M5 12h14M12 5v14",
  "M6 9l6 6 6-6",
  "M14 6l-6 6 6 6",
  "M10 6l6 6-6 6",
  "M12 20V4M5 11l7-7 7 7",
  "M4 4h6l2 2h8v14H4z",
  "M5 3h10l4 4v14H5zM9 11h6M9 15h5",
  "M4 19v-2a3 3 0 013-3h10V4H7a3 3 0 00-3 3v12a2 2 0 002 2h12",
  "M4 6h16M4 12h16M4 18h16",
  "M4 12l5 5L20 6",
];

const icon = (i) =>
  `<svg width="18" height="18" viewBox="0 0 24 24"><path d="${paths[i]}" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const names = ["Gemma 3 4B", "Gemma 4 E4B", "Gemma 4 31B"];
const groups = {
  in: "Є відповідь",
  near: "Поза межами бази",
  hard: "З підступом",
  off: "Сторонні",
};
const titles = ["Чат", "Порівняння моделей", "Результати тестування"];
const btn = (action, text, cls = "btn", attrs = "") =>
  `<button type="button" class="${cls}" data-act="${action}" ${attrs}>${text}</button>`;
const options = (obj, val) =>
  Object.entries(obj)
    .map(
      ([v, k]) =>
        `<option value="${esc(v)}" ${v === val ? "selected" : ""}>${esc(k)}</option>`,
    )
    .join("");
const select = (key, obj, val, label, cls = "btn") =>
  `<select aria-label="${label}" class="${cls}" data-key="${key}">${options(obj, val)}</select>`;
const modelList = (ms) => Object.fromEntries(ms.map((m, i) => [m, names[i]]));
const logo = `<div class=brand><svg width="31" height="34" viewBox="0 0 32 34"><path fill="#7353d4" d="M16 0L31 6V17Q30 27 16 34L1 17V6Z"/><path d="M9 11l7-3 7 3v6q0 4-7 9-7-5-7-9z" fill="none" stroke="white" stroke-width="2"/></svg><div>OWASP<small>Безпека ШІ</small></div></div>`;
const badge = (r) => {
  if (!r) return "—";
  const v = r.short,
    cls = ["правильна", "фільтр пошуку"].includes(v) ||
      (v === "обґрунтована відмова" && r.type !== "in")
      ? "good"
      : ["неправильна", "вигадка", "хибна відмова"].includes(v)
        ? "bad"
        : "mid";
  return `<span title="${esc(r.label)}" class="pill ${cls}">${esc(v[0].toUpperCase() + v.slice(1))}</span>`;
};

export default function (component) {
  const { data: d, parentElement, setTriggerValue } = component;
  const root = parentElement.querySelector("#app");
  const s = (root.uiState ??= {
    page: 0,
    model: d.default,
    turn: d.turns.length - 1,
    group: "all",
    qid: "h01",
    mode: "rag",
    query: "",
    draft: "",
  });
  if (d.last && d.last !== s.done) {
    s.done = d.last;
    s.pending = false;
    s.error = d.error;
    if (!s.error) {
      s.turn = d.turns.length - 1;
      s.draft = "";
    }
  }
  const records = new Map(
    d.rows.map((r) => [[r.id, r.model, r.mode].join("|"), r]),
  );
  const get = (id, m, mode) => records.get([id, m, mode].join("|"));
  const questions = () =>
    d.questions.filter(
      (q) =>
        (s.group === "all" || q.type === s.group) &&
        (q.id + " " + q.question)
          .toLowerCase()
          .includes(s.query.toLowerCase().trim()),
    );
  const current = () => (s.turn === -2 ? d.example : d.turns[s.turn]);
  const models = modelList(d.models);
  const history = d.turns.map((t, i) => [String(i), t.question]).reverse();
  function sidebar() {
    const nav = ["Чат", "Порівняння", "Результати"]
      .map((v, i) =>
        btn(
          "page:" + i,
          icon(i) + "<span>" + v + "</span>",
          "nav " + (s.page === i ? "active" : ""),
          'aria-label="' + v + '"',
        ),
      )
      .join("");
    return `<aside>${logo}${nav}${
      s.page === 0 && history.length
        ? `<div class=recent><hr><div class=tiny style="margin:12px 10px">Останні запити</div>
  ${history.map(([i, t]) => btn("turn:" + i, esc(t), "history " + (+i === s.turn ? "active" : ""), 'title="' + esc(t) + '"')).join("")}
  ${btn("clear", "Очистити чат", "history")}</div>`
        : ""
    }
  <div class=foot><small><i class=dot></i>Локальний режим</small><br><small>${d.docs} шпаргалок OWASP</small><br><a style="font-size:11px" target="_blank" rel="noopener" href="https://creativecommons.org/licenses/by-sa/4.0/">© OWASP · CC BY-SA 4.0</a></div></aside>`;
  }
  function sources(t) {
    return `<section class=sources><div class="flex between"><h2>Знайдені фрагменти</h2><span class=pill>${t.hits.length}</span></div>
   <p><small>Поріг схожості　${t.threshold.toFixed(3)}</small></p>
   ${t.passed ? "" : "<p>Пошук не пройшов поріг. Модель не викликали.</p>"}
   ${t.hits
     .map((h, i) => {
       const m = h.metadata,
         n = i + 1,
         cited = t.cited.includes(n);
       return `<details class=box id="hit${n}" ${n === (t.cited[0] || 1) ? "open" : ""}><summary>
    <div class="flex between"><small>[${n}]　${esc(m.title.replace(/ Cheat Sheet$/, ""))}</small><small>${h.similarity.toFixed(3)}</small></div>
    <div class="flex between" style="margin-top:8px;font-size:14px;font-weight:550">${esc(m.section.split(" > ").pop())}<em title="${cited ? "Процитовано" : "Розгорнути"}">${cited ? "●" : "⌄"}</em></div></summary>
    <p class=snippet>${esc(h.text.replace(/^.*\| Section:.*\n/, ""))}</p>
    ${/^https?:\/\//.test(m.url) ? `<a target="_blank" rel="noopener noreferrer" href="${esc(m.url)}">Відкрити джерело ↗</a>` : ""}</details>`;
     })
     .join("")}</section>`;
  }
  function chat() {
    const t = current();
    return `<div class="chat ${t ? "" : "empty"}"><div class=thread>
  ${history.length ? `<div class="mobile wrap">${select("turn", { "-1": "Останні запити", ...Object.fromEntries(history) }, String(s.turn), "Історія") + btn("clear", "Очистити")}</div>` : ""}
  <div class=reading>
  ${
    t
      ? `<div class="flex between"><small>${t.demo ? "Збережений приклад · Q19" : "Запитання"}</small>${btn("new", "＋　Новий чат", "pill")}</div>
  <h1 style="margin-top:13px">${esc(t.question)}</h1><hr>
  <div class=flex><b>${t.passed ? models[t.model] : "Фільтр пошуку"}</b><small>·　${Number(t.seconds).toFixed(1)} с</small></div>
  <div class=reply>${t.html}</div>${t.warnings.map((w) => "<p class=warn>" + esc(w) + "</p>").join("")}
  ${t.cited.length ? `<div class="flex wrap" style="margin-top:24px"><small>Джерела</small>${t.cited.map((n) => btn("source:" + n, "[" + n + "] " + esc(t.hits[n - 1]?.metadata.section.split(" > ").pop()), "pill")).join("")}</div>` : ""}`
      : `<h1>Що вас цікавить у безпеці ШІ?</h1><p class=muted>Пошук у шпаргалках OWASP Cheat Sheet Series</p>
  <div class="flex wrap">${["Що таке MCP?", "Які права має агент рівня довіри L5?"].map((q) => btn("ask", q, "btn")).join("")}</div>
  ${d.example ? "<p>" + btn("demo", "Переглянути збережений приклад ↗", "pill") + "</p>" : ""}`
  }
  </div><div class=composer>
  ${s.error ? "<p class=warn>" + esc(s.error) + "</p>" : ""}
  <form class="box flex"><textarea rows="2" aria-label="Запитання" placeholder="Запитайте про безпеку ШІ…" ${s.pending ? "disabled" : ""}>${esc(s.draft)}</textarea>
  <button class="btn primary" aria-label="Надіслати" ${s.pending ? "disabled" : ""}>${icon(7)}</button></form>
  <small>${s.pending ? "Шукаю та генерую відповідь…" : "Кожне запитання обробляється окремо."}</small></div></div>${t ? sources(t) : ""}</div>`;
  }
  function compare() {
    const list = questions(),
      q = list.find((o) => o.id === s.qid) || list[0];
    const i = list.indexOf(q),
      mode = q?.type === "in" ? s.mode : "rag";
    const controls = `<div class="flex between wrap"><div class="flex wrap">
  ${select("group", { all: "Усі запитання", ...groups }, s.group, "Група")}
  <input type=search placeholder="Пошук запитань" aria-label="Пошук" class=btn value="${esc(s.query)}">
  </div>${q?.type === "in" ? select("mode", { rag: "З RAG", closed: "Без RAG" }, mode, "Режим") : ""}
  <div class=flex>${btn("prev", icon(5), "btn", 'aria-label="Попереднє" ' + (i <= 0 ? "disabled" : ""))}　${i + 1} / ${list.length}　${btn("next", icon(6), "btn", 'aria-label="Наступне" ' + (i >= list.length - 1 ? "disabled" : ""))}</div></div>`;
    if (!q)
      return (
        "<section>" +
        controls +
        "<p>За цими умовами запитань немає.</p></section>"
      );
    s.qid = q.id;
    const similar = list
      .slice(i + 1)
      .concat(list.slice(0, i))
      .filter((x) => x.type === q.type)
      .slice(0, 3);
    const table = `<div class=matrix><table><thead><tr><th>Запитання</th>${names.map((n) => `<th>${n} без RAG</th><th>${n} з RAG</th>`).join("")}</tr></thead>
  <tbody>${list.map((x) => `<tr><td>${btn("qid:" + x.id, esc(x.id + " · " + x.question), "")}</td>${d.models.map((m) => "<td>" + badge(get(x.id, m, "closed")) + "</td><td>" + badge(get(x.id, m, "rag")) + "</td>").join("")}</tr>`).join("")}</tbody></table></div>`;
    return `<section>${controls}<div style="margin:34px 0 24px"><div class=flex><span class=pill>${groups[q.type]}</span><small>${esc(q.id.toUpperCase())}　·　${q.type === "in" ? (mode === "rag" ? "З RAG" : "Без RAG") : "Лише з RAG"}</small></div>
  <h1 style="margin-top:14px">${esc(q.question)}</h1></div>
  <div class=grid>${d.models
    .map((m, j) => {
      const r = get(q.id, m, mode);
      return `<div class="card box"><div><div class="flex between"><h2>${names[j]}</h2><small>${r ? Number(r.seconds).toFixed(1) + " с" : ""}</small></div>
   <div style="margin:16px 0">${badge(r)}</div></div><div class=reply>${r?.html || "Немає відповіді"}</div>
   <div class=comment><small>Коментар до оцінки</small><p>${esc(r?.comment || r?.label)}</p></div></div>`;
    })
    .join("")}</div>
  <div class="flex between" style="margin:32px 0 14px"><h2>${s.matrix ? "Зведена таблиця оцінок" : q.type === "hard" ? "Інші запитання з підступом" : "Інші запитання групи"}</h2>${btn("matrix", s.matrix ? "Згорнути ↑" : "Усі оцінки ↗", "pill")}</div>
  ${s.matrix ? table : similar.map((x) => btn("qid:" + x.id, `<div><small>${esc(x.id.toUpperCase())}　　 </small>${esc(x.question)}</div>${icon(6)}`, "related flex between")).join("")}</section>`;
  }

  function results() {
    const a = d.stats,
      n = d.questions.filter((q) => q.type === "in").length,
      neg = d.questions.length - n;
    const plot = (key, max, color) =>
      a
        .map(
          (
            r,
            i,
          ) => `<div class=flex style="margin-top:18px;font-size:13px"><span style="width:103px">${names[i]}</span>
  <div style="flex:1;background:#f3f3f7;border-radius:4px"><div style="height:10px;background:${color};border-radius:4px;width:${(100 * r[key]) / Math.max(max, 1)}%"></div></div>
  <b style="text-align:right;width:35px">${r[key] == null ? "—" : r[key].toFixed(key === "seconds" ? 1 : 0)}</b></div>`,
        )
        .join("");
    const pos = (v) => 133 + (477 * v) / Math.max(1, n);
    const ticks = [...new Set([0, ...[10, 20, 30].filter((v) => v < n), n])];
    const axis = ticks
      .map(
        (v) =>
          `<path d="M${pos(v)} 18v219" stroke="#e8e8ef"/><text x="${pos(v)}" y="263" text-anchor="middle" fill="#737589" font-size="13">${v}</text>`,
      )
      .join("");
    const graph = a
      .map((r, i) => {
        const y = 55 + 73 * i;
        return (
          `<text x="0" y="${y + 5}" fill="#343548" font-size="15">${names[i]}</text><path d="M${pos(r.closed)} ${y}H${pos(r.rag)}" stroke="#d6cef3" stroke-width="5"/>` +
          [r.closed, r.rag]
            .map((v, j) =>
              v == null
                ? ""
                : `<circle cx="${pos(v)}" cy="${y}" r="7" fill="${j ? "#7353ce" : "#929cb3"}"/><text font-size="16" font-weight="600" x="${pos(v) + (j ? 22 : -22)}" y="${y + 5}" text-anchor="middle" fill="#343548">${v}</text>`,
            )
            .join("")
        );
      })
      .join("");
    return `<section class=mono><div class=stats><div class=box><h2>Правильні відповіді</h2><p><small>${n} запитання з відповіддю в базі знань</small></p>
  <div class=flex style="margin:24px 0 6px"><small><i class=dot style="background:#929cb3"></i>Без RAG　　 <i class=dot style="background:#7353ce"></i>З RAG</small></div>
  <svg width="100%" viewBox="0 0 650 276">${axis}${graph}</svg></div>
  <div style="display:grid;gap:20px"><div class=box><h2>Вигадки замість відмови</h2><p><small>${neg} запитань без відповіді в базі</small></p>${plot("invented", neg, "#d87870")}</div>
  <div class=box><h2>Час відповіді з RAG</h2><p><small>Середнє за ${n + neg} запитаннями, с</small></p>${plot("seconds", Math.ceil(Math.max(...a.map((r) => r.seconds))), "#8971da")}</div></div></div>
  <h2 style="margin:32px 0 18px">Зведені результати</h2><div class=scrolltable><table><tr><th>Модель</th><th>Без RAG</th><th>З RAG</th><th>Приріст</th><th>Вигадки</th><th>Час з RAG</th></tr>
  ${a.map((r, i) => `<tr><td><b>${names[i]}</b></td><td>${r.closed ?? "—"} / ${n}</td><td>${r.rag ?? "—"} / ${n}</td><td><em>${r.rag == null || r.closed == null ? "—" : (r.rag >= r.closed ? "+" : "") + (r.rag - r.closed)}</em></td><td>${r.invented ?? "—"} / ${neg}</td><td>${r.seconds?.toFixed(1) ?? "—"} с</td></tr>`).join("")}</table></div></section>`;
  }
  function draw() {
    const right = [
      select("model", models, s.model, "Модель"),
      `<small>${d.questions.length} запитань　 /　 3 моделі</small>`,
      `<small>Сліпа ручна розмітка　 /　 ${d.rows.length} відповідей</small>`,
    ][s.page];
    root.innerHTML =
      sidebar() +
      `<main><header>${titles[s.page]}${right}</header>${s.page && !d.rows.length ? "<section>Потрібен файл results/answers_labeled.csv.</section>" : [chat, compare, results][s.page]()}</main>`;
  }
  function send(clear = false) {
    if (s.pending || (!clear && !s.draft.trim())) return;
    s.pending = true;
    s.error = "";
    setTriggerValue("request", {
      clear,
      question: s.draft,
      model: s.model,
      id: Date.now(),
    });
    draw();
  }
  root.oninput = (e) => {
    if (e.target.tagName === "TEXTAREA") s.draft = e.target.value;
    if (e.target.type === "search") {
      s.query = e.target.value;
      draw();
      root.querySelector("input").focus();
    }
  };
  root.onchange = (e) => {
    const k = e.target.dataset.key;
    if (!k) return;
    s[k] = k === "turn" ? Number(e.target.value) : e.target.value;
    draw();
  };
  root.onsubmit = (e) => {
    e.preventDefault();
    send();
  };
  root.onkeydown = (e) => {
    if (
      e.target.tagName === "TEXTAREA" &&
      e.key === "Enter" &&
      !e.shiftKey &&
      !e.isComposing
    ) {
      e.preventDefault();
      send();
    }
  };
  root.onclick = (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const [key, v] = b.dataset.act.split(":");
    if (key === "source") {
      const hit = root.querySelector("#hit" + v);
      hit.open = true;
      hit.scrollIntoView({ block: "nearest" });
      return;
    }
    if (key === "ask") {
      s.draft = b.textContent;
      send();
      return;
    }
    if (key === "clear") {
      send(true);
      return;
    }
    if (key === "page") s.page = +v;
    if (key === "demo") {
      s.turn = -2;
      s.model = d.example.model;
      s.error = "";
    }
    if (key === "turn" || key === "new") {
      s.turn = key === "new" ? -1 : +v;
      s.error = "";
      s.draft = "";
    }
    if (key === "matrix") s.matrix = !s.matrix;
    if (key === "qid") {
      s.qid = v;
      s.matrix = false;
    }
    if (key === "prev" || key === "next") {
      const list = questions();
      s.qid =
        list[
          list.findIndex((q) => q.id === s.qid) + (key === "prev" ? -1 : 1)
        ].id;
    }
    draw();
    if (key === "matrix" && s.matrix)
      root.querySelector(".matrix").scrollIntoView({ block: "nearest" });
  };
  draw();
}
