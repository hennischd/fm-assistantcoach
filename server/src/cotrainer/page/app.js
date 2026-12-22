"use strict";

const looks = document.getElementById("looks");
const LOOKS = [...looks.querySelectorAll("input")].map((input) => input.value);
function wear(look) {
  document.documentElement.dataset.look = look;
  looks.querySelector(`[value=${look}]`).checked = true;
}
// Private windows may refuse to store anything; the choice then lasts until the page closes.
try { wear(LOOKS.find((look) => look === localStorage.getItem("look")) || LOOKS[0]); } catch { wear(LOOKS[0]); }
looks.addEventListener("change", (event) => {
  wear(event.target.value);
  try { localStorage.setItem("look", event.target.value); } catch { /* see above */ }
});

// Texts from the game only ever go in as text nodes, never as HTML.
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return node;
}

const view = document.getElementById("view");
const connection = document.getElementById("connection");
const question = document.getElementById("question");
const EMPTY = "–";
const show = (value, suffix = "") => (value === null || value === undefined || value === "" ? EMPTY : `${value}${suffix}`);
const decimal = (value) => (typeof value === "number" ? value.toLocaleString("de-DE", { maximumFractionDigits: 2 }) : EMPTY);
const day = (value) => (value ? new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { day: "numeric", month: "numeric", year: "numeric" }) : EMPTY);
const weekday = (value, length = "long") => (value ? new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { weekday: length }) : EMPTY);
const card = (title, ...children) => el("section", { class: "card" }, title ? el("h2", {}, title) : null, children);

function table(heads, rows) {
  return el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, heads.map((head) => el("th", { scope: "col" }, head)))),
    el("tbody", {}, rows.map((cells) => el("tr", {}, cells.map((cell, i) => el(i ? "td" : "th", i ? {} : { scope: "row" }, cell)))))));
}

// Answers are kept until "Neu aus dem Spiel laden", so changing the section doesn't ask the game again.
let answers = new Map();
function read(name) {
  if (!answers.has(name)) {
    const answer = fetch(`/api/${name}`).then(async (response) => {
      const body = await response.json();
      if (!response.ok) throw Object.assign(new Error(body.error), { status: response.status });
      return body;
    });
    answers.set(name, answer);
    answer.catch(() => answers.delete(name));
  }
  return answers.get(name);
}

function openQuestion(text) {
  window.location.href = "claude://claude.ai/new?q=" + encodeURIComponent(`Nutze die Werkzeuge von fm-cotrainer für meine laufende FM27-Karriere. ${text}`);
}
const askButton = (label, text) => el("p", {}, el("button", { type: "button", onclick: () => openQuestion(text) }, label));

// The page's security rules forbid style attributes; setting properties from here is allowed.
function styled(node, properties) {
  for (const [name, value] of Object.entries(properties)) node.style.setProperty(name, value);
  return node;
}

const level = (value, good, fair) => (value >= good ? "good" : value >= fair ? "fair" : "low");
function meter(value) {
  if (typeof value !== "number") return EMPTY;
  return el("span", { class: `meter ${level(value, 90, 70)}` }, styled(el("i", {}), { "--part": `${value}%` }), `${value} %`);
}

// A part of the page that loads by itself, so the rest is there at once and stays if this one fails.
// The game answers one question at a time: a slow one can wait for the answers named in "after".
function later(title, name, build, after = []) {
  const body = el("div", {}, el("p", { class: "soft" }, "Lade Daten aus dem Spiel …"));
  Promise.allSettled(after.map(read)).then(() => read(name)).then((data) => body.replaceChildren(...[build(data)].flat()), (error) => body.replaceChildren(el("p", { class: "soft" }, `Nicht lesbar: ${error.message}`)));
  return card(title, body);
}

const loanedOut = (player, club) => player.on_loan && player.contract_club === club;

async function start() {
  const status = await read("status");
  const [squad, condition, matches] = [await read("squad"), await read("condition"), await read("matches")];
  const away = new Set(squad.players.filter((player) => loanedOut(player, status.club)).map((player) => player.id));
  const here = condition.players.filter((player) => !away.has(player.id));
  const injured = here.filter((player) => player.injury);
  const banned = here.filter((player) => player.bans.length);
  const rusty = here.filter((player) => !player.injury && typeof player.sharpness === "number" && player.sharpness < 70).sort((a, b) => a.sharpness - b.sharpness);
  const next = matches.upcoming[0];
  const recent = matches.played.slice(-5).reverse();
  return [
    el("section", { class: "hero" },
      el("h1", {}, next ? `${next.venue === "home" ? "Zu Hause" : "Auswärts"} gegen ${show(next.opponent)}` : "Kein Spiel angesetzt"),
      el("p", {}, next ? `${countdown(status.game_date, next.date)} im Wettbewerb ${show(next.competition)}` : "Das Spiel nennt gerade keinen nächsten Gegner.")),
    el("div", { class: "columns" },
      el("div", {}, later("Deine Startelf", "tactic", (tactic) => [
        ...pitch(tactic, new Map(here.map((player) => [player.id, player]))),
        askButton("Aufstellung in Claude fragen", "Welche Startelf empfiehlst du für mein nächstes Spiel und warum?")]),
        recent.length ? card("Letzte Spiele", el("ul", { class: "results" }, recent.map((match) => el("li", {}, score(match), el("strong", {}, show(match.opponent)), el("small", {}, match.friendly ? "Testspiel" : show(match.competition)))))) : null),
      el("div", {},
        later("Besser aufstellen", "planning", suggestionList, ["tactic", "training"]),
        later("Schonen", "workload", spareList, ["tactic", "training"]),
        card("Fällt aus", injured.length || banned.length ? el("ul", { class: "people" },
          injured.map((player) => el("li", {}, el("strong", {}, player.name), el("span", {}, show(player.injury.expected_absence)), el("small", {}, show(player.injury.description)))),
          banned.flatMap((player) => player.bans.map((ban) => el("li", {}, el("strong", {}, player.name), el("span", {}, `${show(ban.matches_remaining)} Spiele`), el("small", {}, `Gesperrt: ${show(ban.scope)}`))))) : el("p", {}, "Keine Verletzten und keine Sperren.")),
        rusty.length ? card("Wenig Spielpraxis", el("ul", { class: "people" }, rusty.map((player) => el("li", {}, el("strong", {}, player.name), meter(player.sharpness))))) : null)),
    later("Diese Woche", "training", (training) => (training.weeks.length ? week(training.weeks[0]) : el("p", {}, "Das Spiel zeigt gerade keinen Wochenplan."))),
  ];
}

function countdown(today, date) {
  if (!today || !date) return day(date);
  const days = Math.round((new Date(date.slice(0, 10)) - new Date(today.slice(0, 10))) / 86400000);
  return days === 0 ? "Heute" : days === 1 ? "Morgen" : days > 1 ? `In ${days} Tagen` : day(date);
}

function score(match) {
  const difference = match.goals_for - match.goals_against;
  const [kind, name] = difference > 0 ? ["good", "Sieg"] : difference < 0 ? ["low", "Niederlage"] : ["fair", "Unentschieden"];
  return el("span", { class: `score ${kind}`, title: name }, `${show(match.goals_for)}:${show(match.goals_against)}`);
}

let search = "";
async function squadView() {
  const status = await read("status");
  const squad = await read("squad");
  const list = el("div", {});
  const state = (player) => {
    if (loanedOut(player, status.club)) return el("span", { class: "tag" }, `Verliehen an ${show(player.club)}`);
    if (player.injured) return el("span", { class: "tag low" }, "Verletzt");
    return player.on_loan ? el("span", { class: "tag" }, `Geliehen von ${show(player.contract_club)}`) : el("span", { class: "tag good" }, "Verfügbar");
  };
  const draw = () => {
    const wanted = search.trim().toLowerCase();
    const found = squad.players.filter((player) => `${player.name} ${player.positions}`.toLowerCase().includes(wanted));
    list.replaceChildren(found.length ? table(
      ["Spieler", "Position", "Alter", "Status", "Kondition", "Spielpraxis", "Moral", "Note"],
      found.map((player) => [
        nameButton(player),
        el("span", { class: `spot ${line(player.positions)}` }, show(player.positions)), show(player.age), state(player), meter(player.condition), meter(player.sharpness),
        show(player.morale), decimal(player.average_rating)])) : el("p", {}, "Kein Spieler passt zu dieser Suche."));
  };
  draw();
  return [
    el("h1", {}, "Kader"),
    card(null, el("label", {}, "Name oder Position", el("input", { type: "search", value: search, oninput: (event) => { search = event.target.value; draw(); } })), list),
  ];
}

const GROUPS = { goalkeeping: "Torwart", technical: "Technisch", set_pieces: "Standards", mental: "Mental", physical: "Athletik" };
function attribute(item) {
  const value = parseInt(item.value, 10);
  const change = Math.sign(item.improvement_level || 0);
  return el("li", {}, show(item.name),
    change ? el("span", { class: change > 0 ? "up" : "down", role: "img", "aria-label": change > 0 ? "wird besser" : "lässt nach" }) : null,
    el("b", { class: value >= 15 ? "good" : value >= 10 ? "fair" : value < 7 ? "faint" : "" }, show(item.value)));
}

// Keeps today's attributes once per loading of the page; without a snapshot there is only no history.
const remember = () => read("record").catch(() => null);

async function history(player) {
  await remember();
  const { since, changes } = await read(`changes?id=${player.id}`);
  if (!since) return [el("p", {}, "Für diesen Spieler ist noch kein Stand gespeichert.")];
  if (!changes.length) return [el("p", {}, `Der Co-Trainer merkt sich die Werte seit dem ${day(since)} (Spieldatum). Bisher hat sich nichts verändert. Spiele ein paar Tage weiter und lade die Seite neu, dann stehen Änderungen hier.`)];
  return [
    el("h3", {}, `Verändert seit ${day(since)}`),
    el("ul", { class: "changes" }, changes.map((change) => {
      const step = change.to - change.from;
      return el("li", {}, el("b", { class: step > 0 ? "good" : "low" }, `${step > 0 ? "+" : "−"}${Math.abs(step)}`), el("strong", {}, change.attribute), el("span", {}, `von ${change.from} auf ${change.to}`), el("small", {}, `bemerkt am ${day(change.date)}`));
    }))];
}

const nameButton = (player) => el("button", { type: "button", class: "plain", onclick: () => develop(player) }, show(player.name));

// Opens over the page, so the list behind keeps its place.
async function develop(player) {
  const body = el("div", {}, el("p", {}, "Lade Entwicklung …"));
  const panel = el("dialog", { class: "panel", "aria-label": show(player.name) },
    el("button", { type: "button", class: "close", onclick: () => panel.close() }, "Schließen"), el("h2", {}, show(player.name)), body);
  panel.addEventListener("click", (event) => { if (event.target === panel) panel.close(); });
  panel.addEventListener("close", () => panel.remove());
  document.body.append(panel);
  panel.showModal();
  try {
    const data = await read(`player?id=${player.id}`);
    const all = Object.values(data.attributes).flat();
    const trend = (title, kind, items) => (items.length ? el("section", { class: `trend ${kind}` }, el("h3", {}, title), el("ul", {}, items.map(attribute))) : null);
    const past = el("section", { class: "past" }, el("p", { class: "soft" }, "Lade den Verlauf …"));
    history(player).then((parts) => past.replaceChildren(...parts), (error) => past.replaceChildren(el("p", { class: "soft" }, `Der Verlauf ließ sich nicht lesen: ${error.message}`)));
    const better = all.filter((item) => item.improvement_level > 0);
    const worse = all.filter((item) => item.improvement_level < 0);
    body.replaceChildren(...[
      el("p", {}, show(data.summary)),
      data.observation ? el("p", {}, data.observation) : null,
      past,
      better.length || worse.length
        ? el("div", { class: "trends" }, trend("Wird besser", "good", better), trend("Lässt nach", "low", worse))
        : el("p", {}, "Das Spiel zeigt gerade bei keinem Attribut eine Veränderung."),
      el("div", { class: "attributes" }, Object.entries(data.attributes).map(([group, items]) => el("section", {}, el("h3", {}, GROUPS[group] || group), el("ul", {}, items.map(attribute))))),
      askButton("In Claude fragen", `Wie sollte ich ${player.name} einsetzen und weiterentwickeln?`)].filter(Boolean));
  } catch (error) {
    body.replaceChildren(el("p", {}, `Die Entwicklung ließ sich nicht lesen: ${error.message}`));
  }
}

const POSITIONS = { GK: "TW", SW: "Libero", DR: "VR", DL: "VL", DC: "VZ", WBR: "FVR", WBL: "FVL", DM: "DM", MR: "MR", ML: "ML", MC: "MZ", AMR: "OMR", AML: "OML", AMC: "OMZ", ST: "ST" };
const position = (name) => (name ? name.replace(/^\w+/, (key) => POSITIONS[key] || key).replace("(left)", "links").replace("(right)", "rechts") : EMPTY);

// Where a position stands on a pitch of 100 by 100, attacking upwards.
const PLACES = { GK: [50, 92], SW: [50, 83], DR: [89, 70], DC: [50, 76], DL: [11, 70], WBR: [88, 61], WBL: [12, 61], DM: [50, 60], MR: [86, 44], MC: [50, 45], ML: [14, 44], AMR: [84, 25], AMC: [50, 28], AML: [16, 25], ST: [50, 11] };
// The line a position belongs to, for its colour. Takes the game's German names and our keys.
function line(name) {
  const key = String(name || "").match(/^[A-Z]*/)[0];
  if (["TW", "GK"].includes(key)) return "keeper";
  if (key === "DM") return "holding";
  if (/^(V|FV|D|WB|SW)/.test(key)) return "defence";
  if (/^M/.test(key)) return "midfield";
  return /^(OM|AM)/.test(key) ? "attack" : key === "ST" ? "striker" : "";
}

// Seen from behind our own goal: the far end is narrower and flatter. In percent of the drawing.
function project(x, y) {
  const depth = 1 / (1 + (100 - y) * 0.0062);
  const far = 1 / 1.62;
  return [50 + (x - 50) * depth * 0.98, 4 + ((depth - far) / (1 - far)) * 92];
}

function shape(kind, points) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", "path");
  node.setAttribute("class", kind);
  node.setAttribute("d", `M${points.map(([x, y]) => project(x, y).map((part) => part.toFixed(2)).join(" ")).join("L")}`);
  return node;
}

function pitch(tactic, players) {
  const drawing = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  drawing.setAttribute("viewBox", "0 0 100 100");
  drawing.setAttribute("preserveAspectRatio", "none");
  drawing.setAttribute("aria-hidden", "true");
  const box = (left, top, right, bottom) => [[left, top], [right, top], [right, bottom], [left, bottom], [left, top]];
  const arc = (x, y, from, to) => Array.from({ length: 41 }, (_, i) => from + ((to - from) * i) / 40).map((turn) => [x + 13.5 * Math.cos(turn), y + 8.7 * Math.sin(turn)]);
  drawing.append(shape("grass", box(0, 0, 100, 100)));
  for (let i = 0; i < 10; i += 2) drawing.append(shape("stripe", box(0, i * 10, 100, i * 10 + 10)));
  drawing.append(...[box(0, 0, 100, 100), [[0, 50], [100, 50]], arc(50, 50, 0, 2 * Math.PI), box(20, 0, 80, 16), box(36, 0, 64, 5.5), box(20, 84, 80, 100), box(36, 94.5, 64, 100), arc(50, 10.5, 0.69, Math.PI - 0.69), arc(50, 89.5, Math.PI + 0.69, 2 * Math.PI - 0.69)].map((points) => shape("chalk", points)));

  const spots = tactic.lineup.map((player) => {
    const state = players && players.get(player.id);
    const missing = state && (state.injury || state.bans.length);
    return el("li", { class: missing ? "missing" : "" }, el("b", {}), el("span", {}, show(player.name && player.name.replace(/^\S+ /, ""))), missing ? el("small", {}, state.injury ? "verletzt" : "gesperrt") : null);
  });
  const formation = el("strong", {});
  const place = (phase) => {
    const names = tactic.lineup.map((player) => player[`position_${phase}`]);
    formation.textContent = show(tactic[`formation_${phase}`]);
    spots.forEach((spot, i) => {
      const [, key, side] = /^(\w+)(?: \((left|right)\))?/.exec(names[i] || "") || [];
      const [x, y] = PLACES[key] || [50, 50];
      const gap = names.includes(key) ? 24 : 14;
      const [left, top] = project(x + (side === "right" ? gap : side === "left" ? -gap : 0), y);
      styled(spot, { left: `${left}%`, top: `${top}%`, "z-index": Math.round(top) });
      spot.firstChild.className = line(key);
      spot.firstChild.textContent = position(names[i]).split(" ")[0];
    });
  };
  const choice = `phase-${Math.random()}`;
  const option = (label, phase, checked) => el("label", {}, el("input", { type: "radio", name: choice, onchange: () => place(phase), ...(checked ? { checked: "" } : {}) }), el("span", {}, label));
  place("in_possession");
  return [
    el("div", { class: "bar" }, el("div", { class: "switch", role: "group", "aria-label": "Spielphase" }, option("Mit Ball", "in_possession", true), option("Ohne Ball", "out_of_possession", false)), formation),
    el("div", { class: "pitch" }, drawing, el("ul", {}, spots)),
  ];
}

async function matchesView() {
  const tactic = await read("tactic");
  const matches = await read("matches");
  const counted = matches.played.filter((match) => !match.friendly);
  const mean = (field) => decimal(counted.reduce((sum, match) => sum + (match[field] ?? 0), 0) / counted.length);
  const points = counted.reduce((sum, match) => sum + (match.goals_for > match.goals_against ? 3 : match.goals_for === match.goals_against ? 1 : 0), 0);
  return [
    el("h1", {}, "Taktik und Spiele"),
    card(`Deine Taktik: ${show(tactic.name)}`,
      el("div", { class: "columns" },
        el("div", {}, pitch(tactic)),
        el("div", {},
          el("p", {}, `Mentalität: ${show(tactic.mentality)}. Stil: ${show(tactic.style)}.`),
          table(["Spieler", "Mit Ball", "Ohne Ball"], tactic.lineup.map((player) => [show(player.name), ...[player.position_in_possession, player.position_out_of_possession].map((name) => el("span", { class: `spot ${line(name)}` }, position(name)))]))))),
    later("Wen du besser aufstellen könntest", "planning", suggestionList),
    card("Pflichtspiele",
      el("p", {}, counted.length
        ? `${counted.length} Spiele, ${decimal(points / counted.length)} Punkte pro Spiel. Erwartete Tore (xG) pro Spiel: ${mean("xg_for")} für dich, ${mean("xg_against")} für den Gegner.${counted.length < 8 ? " Bei so wenigen Spielen ist das nur eine Tendenz." : ""}`
        : "In dieser Saison noch kein Pflichtspiel. Testspiele sagen wenig über deine Taktik."),
      askButton("In Claude fragen, was du ändern kannst", "Wie effektiv ist meine Taktik bisher und was sollte ich ändern?")),
    later("Was die Patches für deine Taktik bedeuten", "patches", patchView),
    card("Alle Ergebnisse", matches.played.length ? table(["Gegner", "Datum", "Wettbewerb", "Ergebnis", "xG", "Schüsse"],
      [...matches.played].reverse().map((match) => [
        `${show(match.opponent)} (${match.venue === "home" ? "H" : "A"})`, day(match.date), match.friendly ? "Testspiel" : show(match.competition),
        score(match), `${decimal(match.xg_for)} : ${decimal(match.xg_against)}`, `${show(match.shots_for)} : ${show(match.shots_against)}`])) : el("p", {}, "Noch keine Spiele.")),
  ];
}

function week(plan) {
  return el("div", { class: "scroll" }, el("ol", { class: "week" }, plan.days.map((entry) => el("li", { class: entry.today ? "today" : entry.passed ? "passed" : "" },
    el("strong", {}, entry.today ? "Heute" : weekday(entry.date)),
    entry.match ? el("span", { class: "match" }, entry.match.opponent ? `Spiel gegen ${entry.match.opponent}` : "Spiel") : null,
    entry.sessions.map((name) => el("span", { class: name === "Pause" ? "rest" : "" }, show(name)))))));
}

const LEVELS = { rest: ["Pause", "low"], ease: ["Schonen", "low"], watch: ["Beobachten", "fair"], match_practice: ["Spielpraxis", "fair"] };
const urgent = (check) => check.players.filter((player) => ["rest", "ease"].includes(player.level));
const noticed = (player) => el("li", {}, nameButton(player),
  el("span", { class: `tag ${LEVELS[player.level][1]}` }, LEVELS[player.level][0]),
  el("small", {}, `${player.reasons.join(". ")}. ${player.advice}`));

function spareList(check) {
  const players = urgent(check);
  return players.length ? el("ul", { class: "people" }, players.map(noticed)) : el("p", {}, "Niemand ist gerade überlastet.");
}

function workloadView(check) {
  const { many_minutes: many, tired, rusty, short_break_days: days } = check.limits;
  const short = check.breaks.filter((entry) => entry.short);
  return [
    check.players.length ? el("ul", { class: "people" }, check.players.map(noticed)) : el("p", {}, "Kein Spieler fällt auf."),
    el("h3", {}, "Pausen zwischen den Spielen"),
    el("p", {}, short.length ? short.map((entry) => `Vor dem Spiel gegen ${show(entry.opponent)} am ${day(entry.to)} liegen nur ${entry.days} Tage.`).join(" ") : "Zwischen den nächsten Spielen liegt genug Zeit."),
    el("h3", {}, "Trainingsplan"),
    check.plan === null ? el("p", {}, "Die Einheiten in deinem Plan versteht der Co-Trainer in dieser Spielsprache nicht.")
      : check.plan.length ? el("ul", { class: "people" }, check.plan.map((entry) => el("li", {}, el("strong", {}, show(entry.problem)), el("span", {}, day(entry.date)), el("small", {}, `${entry.sessions && entry.sessions.length ? `Geplant: ${[entry.sessions].flat().join(", ")}. ` : ""}${show(entry.advice)}`))))
        : el("p", {}, "Am Plan ist nichts auffällig."),
    el("p", { class: "soft" }, `Die Grenzen sind Richtwerte des Co-Trainers, nicht des Spiels: ab ${many} Minuten in 14 Tagen, unter ${tired} % Kondition, unter ${rusty} % Spielpraxis ohne Einsatz oder weniger als ${days} Tage zwischen zwei Spielen.`),
  ];
}

// Names a player with a position in the game's keys, e.g. "Anna Muster (DR)" or "Anna Muster (DC (left))".
const touched = (text) => text.replace(/ \(([A-Z]+(?: \(\w+\))?)\)$/, (_, key) => ` (${position(key)})`);

function patchView(check) {
  const latest = check.checked[0];
  const item = (entry) => el("li", {},
    el("strong", {}, entry.change), el("span", {}, `Patch ${entry.version}`),
    el("small", {}, `Betrifft bei dir: ${entry.touches.map(touched).join(", ")}.`),
    el("small", {}, `Einschätzung des Co-Trainers: ${entry.check}`));
  const [open, fine] = ["check", "helps"].map((effect) => check.changes.filter((entry) => entry.effect === effect));
  return [
    check.newer_than_known ? el("p", {}, `Dein Spiel läuft mit ${show(check.game_version)}. Diese Version kennt der Co-Trainer noch nicht, ausgewertet ist nur bis ${latest.version}.`) : null,
    open.length ? el("h3", {}, "Das solltest du prüfen") : null, open.length ? el("ul", { class: "people" }, open.map(item)) : null,
    fine.length ? el("h3", {}, "Das hilft deiner Taktik") : null, fine.length ? el("ul", { class: "people" }, fine.map(item)) : null,
    check.changes.length ? null : el("p", {}, "Keine der bekannten Änderungen betrifft deine Taktik."),
    el("p", { class: "soft" }, "Die Änderungen stammen aus den Ankündigungen von Sports Interactive, hier in eigenen Worten. Quellen: ",
      check.checked.flatMap((entry, i) => [i ? ", " : "", el("a", { href: entry.source, target: "_blank", rel: "noopener noreferrer" }, `${entry.version} vom ${day(entry.date)}`)]), "."),
  ].filter(Boolean);
}

async function trainingView() {
  const training = await read("training");
  const rated = [...training.players].sort((a, b) => (a.training_rating ?? 99) - (b.training_rating ?? 99));
  return [
    el("h1", {}, "Training"),
    later("Belastung prüfen", "workload", workloadView),
    training.weeks.map((entry, i) => card(i ? "Nächste Woche" : "Diese Woche", week(entry))),
    card("Spieler, schwächste Trainingsnote zuerst",
      askButton("In Claude fragen, wo du nachsteuern solltest", "Wie gut ist mein Training und wo muss ich nachsteuern?"),
      table(["Spieler", "Note", "Belastung", "Intensität", "Rolle im Training", "Zusätzlicher Schwerpunkt"], rated.map((player) => [
        nameButton(player), typeof player.training_rating === "number" ? el("b", { class: `mark ${level(player.training_rating, 7, 6.5)}` }, player.training_rating.toLocaleString("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 })) : EMPTY, show(player.workload), show(player.intensity), show(player.role_in_possession), show(player.additional_focus)]))),
  ];
}

const stars = (value) => (typeof value === "number" ? `${value.toLocaleString("de-DE", { maximumFractionDigits: 1 })} ${value === 1 ? "Stern" : "Sterne"}` : "keine Sterne bekannt");
const surname = (player) => show(player && player.name && player.name.replace(/^\S+ /, ""));

// What speaks for a player and against them, compared with who holds the place now.
function compare(option, current) {
  const pro = [], contra = [];
  const weigh = (field, step, name, unit) => {
    const [ours, theirs] = [option[field], current && current[field]];
    if (typeof ours !== "number" || typeof theirs !== "number" || Math.abs(ours - theirs) < step) return;
    const text = (value) => value.toLocaleString("de-DE", { maximumFractionDigits: field === "stars" ? 1 : 2 });
    (ours > theirs ? pro : contra).push(`${name} ${text(ours)} statt ${text(theirs)}${unit}`);
  };
  weigh("stars", 0.25, "Eignung", " Sterne");
  weigh("sharpness", 10, "Spielpraxis", " %");
  weigh("condition", 5, "Kondition", " %");
  weigh("average_rating", 0.2, "Note", "");
  if (typeof option.morale_value === "number" && current && typeof current.morale_value === "number" && Math.abs(option.morale_value - current.morale_value) >= 4) {
    (option.morale_value > current.morale_value ? pro : contra).push(`Moral ${show(option.morale)} statt ${show(current.morale)}`);
  }
  return { pro, contra };
}

function suggested(place) {
  const [first, ...others] = place.better;
  const { pro, contra } = place.current_available ? compare(first, place.current) : { pro: [`${surname(place.current)} kann nicht spielen`, stars(first.stars)], contra: [] };
  return el("li", {},
    el("span", { class: `spot ${line(place.position)}` }, position(place.position)),
    el("div", {},
      el("strong", {}, `${first.name} statt ${show(place.current && place.current.name)}`),
      el("small", {}, `${pro.join(", ")}.${contra.length ? ` Dagegen: ${contra.join(", ")}.` : ""}`),
      others.length ? el("small", {}, `Auch möglich: ${others.map((player) => player.name).join(", ")}.`) : null));
}

function rivals(places) {
  const close = places.filter((place) => !place.better.length && place.on_par.length);
  if (!close.length) return [];
  return [
    el("h3", {}, "Fast gleichauf"),
    el("ul", { class: "changes" }, close.map((place) => el("li", {},
      el("span", { class: `spot ${line(place.position)}` }, position(place.position)),
      el("div", {},
        el("strong", {}, place.on_par.map((player) => player.name).join(", ")),
        el("small", {}, `Gute Kandidaten neben ${place.current.name}, etwa zum Rotieren.`))))),
  ];
}

function suggestionList(data) {
  const changes = data.places.filter((place) => place.better.length);
  const stuck = data.places.filter((place) => !place.current_available && !place.better.length);
  // The game doesn't rate everyone; saying nothing would look like praise.
  const unrated = data.places.filter((place) => place.current_available && typeof place.current.stars !== "number");
  if (unrated.length === data.places.length) return el("p", {}, "Das Spiel zeigt für deine Startelf gerade keine Sterne, deshalb gibt es keinen Vorschlag.");
  const often = new Map();
  for (const place of changes) often.set(place.better[0].name, (often.get(place.better[0].name) || 0) + 1);
  const twice = [...often].filter(([, count]) => count > 1).map(([name]) => name);
  return [
    changes.length ? el("ul", { class: "changes" }, changes.map(suggested)) : el("p", {}, "Deine Startelf passt. Niemand aus deinem Kader wäre klar besser."),
    ...rivals(data.places),
    stuck.length ? el("p", {}, `Kein Ersatz gefunden für: ${stuck.map((place) => `${show(place.current && place.current.name)} (${position(place.position)})`).join(", ")}.`) : null,
    unrated.length ? el("p", {}, `Ohne Sterne im Spiel und deshalb nicht verglichen: ${unrated.map((place) => place.current.name).join(", ")}.`) : null,
    twice.length ? el("p", {}, `${twice.join(", ")} steht mehrfach in der Liste, kann aber nur einen Platz übernehmen.`) : null,
    el("p", { class: "soft" }, "Ein berechneter Vorschlag aus Sternen, Kondition, Spielpraxis, Note und Moral. Verletzte, gesperrte und verliehene Spieler sind ausgenommen."),
  ].filter(Boolean);
}

async function planningView() {
  const depth = await read("planning");
  const thin = (entry) => entry.players.length < entry.wanted;
  const rows = [...depth.positions].sort((a, b) => a.players.length / a.wanted - b.players.length / b.wanted);
  const gaps = rows.filter(thin).map((entry) => position(entry.position));
  return [
    el("h1", {}, "Kaderplanung"),
    card(gaps.length ? `Dünn besetzt: ${gaps.join(", ")}` : "Jede Position ist doppelt besetzt",
      table(["Position", "Besetzung", "Spieler", "Auch einsetzbar"], rows.map((entry) => [
        el("span", { class: `spot ${line(entry.position)}` }, position(entry.position)),
        el("span", { class: `tag ${entry.players.length < entry.places ? "low" : thin(entry) ? "fair" : "good"}` }, `${entry.players.length} von ${entry.wanted}`),
        el("ul", { class: "cover" }, entry.players.map((player) => el("li", {}, nameButton(player),
          el("small", {}, [stars(player.stars), `${show(player.age)} Jahre`, player.injured ? "verletzt" : null, player.borrowed ? "nur geliehen" : null].filter(Boolean).join(", "))))),
        entry.elsewhere.length ? el("small", { class: "soft" }, entry.elsewhere.map((player) => player.name).join(", ")) : ""])),
      el("p", { class: "soft" }, "Gewünscht sind zwei Spieler pro Platz in deiner Taktik. Gezählt wird, wer höchstens einen halben Stern hinter den Besten auf der Position liegt. Jeder Spieler zählt nur einmal, auch wenn er mehrere Positionen kann."),
      askButton("In Claude fragen, wo du verstärken solltest", "Auf welchen Positionen ist mein Kader zu dünn besetzt und worauf sollte ich bei Verstärkungen achten?")),
    card("Kandidaten von anderen Vereinen", el("p", {}, "Neue Spieler und Mitarbeiter kann der Co-Trainer noch nicht vorschlagen. Dafür fehlt ein Weg, der deine Suche im Spiel nicht verändert.")),
  ];
}

// As the German game names them.
const ATTRIBUTES = {
  adaptability: "Anpassungsfähigkeit", analysing_data: "Datenanalyse", attacking: "Offensive", authority: "Autorität",
  defending: "Defensive", determination: "Zielstrebigkeit", fitness: "Athletik", goalkeeping: "Torhüter",
  judging_ability: "Spielerfähigkeiten beurteilen", judging_potential: "Spielerpotenzial beurteilen",
  judging_staff: "Mitarbeiterbeurteilung", motivating: "Motivationsfähigkeit", negotiating: "Verhandlungsgeschick",
  people_management: "Führungsqualitäten", physiotherapy: "Physiotherapie", possession: "Ballbesitz", set_pieces: "Standards",
  sports_science: "Sportwissenschaft", tactical: "Taktik", tactical_knowledge: "Taktische Kenntnisse", technical: "Techniken",
  working_with_youngsters: "Nachwuchsarbeit",
};
// Jobs nobody at the club has come with an English name.
const JOBS = {
  "Manager": "Trainer", "Assistant Manager": "Co-Trainer", "Coach": "Assistenztrainer", "Goalkeeping Coach": "Torwarttrainer",
  "Fitness Coach": "Athletiktrainer", "Set Piece Coach": "Standardtrainer", "Head of Youth Development": "Jugendabteilungsleiter",
  "Loan Manager": "Leihkoordinator", "Director of Football": "Sportdirektor", "Technical Director": "Technischer Leiter",
  "Chief Scout": "Chefscout", "Head Performance Analyst": "Chefleistungsanalyst", "Performance Analyst": "Leistungsanalyst",
  "Recruitment Analyst": "Spieleranalyst", "Head Physio": "Chefphysiotherapeut", "Physio": "Physiotherapeut",
  "Head of Sports Science": "Chefsportwissenschaftler", "Sports Scientist": "Sportwissenschaftler",
};
const jobName = (job) => JOBS[job.job] || job.job;
let chosenJob = null;

async function staffView() {
  const people = (await read("staff")).staff;
  return [
    el("h1", {}, "Mitarbeiter"),
    later("Worauf es bei einem Job ankommt", "key-attributes", (keys) => {
      const jobs = keys.jobs.filter((job) => job.attributes.length).sort((a, b) => jobName(a).localeCompare(jobName(b), "de"));
      if (!jobs.length) return el("p", {}, "Das Spiel zeigt gerade keine Schlüsselattribute.");
      const result = el("div", {});
      const draw = () => {
        const job = jobs.find((entry) => entry.job_type === chosenJob) || jobs[0];
        result.replaceChildren(...jobView(job, people));
      };
      const select = el("select", { onchange: (event) => { chosenJob = Number(event.target.value); draw(); } },
        jobs.map((job) => el("option", { value: job.job_type, ...(job.job_type === chosenJob ? { selected: "" } : {}) }, jobName(job))));
      draw();
      return [el("label", {}, "Job", select), result];
    }),
    later("Wer am besten was trainiert", "best-assignment", assignment),
    later("Was ein neuer Trainer bringt", "training-stars", (training) => newCoach(training, people)),
  ];
}

const AREAS = {
  attacking_tactical: "Offensive taktisch", attacking_technical: "Offensive technisch", defending_tactical: "Defensive taktisch",
  defending_technical: "Defensive technisch", possession_tactical: "Ballbesitz taktisch", possession_technical: "Ballbesitz technisch",
  goalkeeping: "Torhüter", fitness: "Athletik", set_pieces: "Standards",
};
const WORKLOADS = { low: "gering", normal: "normal" };
const COACHING = ["attacking", "defending", "possession", "tactical", "technical", "tactical_knowledge", "goalkeeping", "fitness", "set_pieces", "determination", "authority", "motivating"];

// The game has no preview for this, so the server estimates it from the coach's attributes.
function newCoach(training, people) {
  const coaches = new Map(training.areas.flatMap((area) => area.coaches.map((coach) => [coach.id, coach.name])));
  const result = el("div", {}, coachTable(training.areas));
  const option = (value, text) => el("option", { value }, text);
  const areas = () => Object.entries(AREAS).map(([key, name]) => option(key, name));
  const numbers = Object.fromEntries(COACHING.map((key) => [key, el("input", { type: "number", name: key, min: 1, max: 20, required: "", inputmode: "numeric" })]));
  const known = people.filter((person) => !coaches.has(person.id) && COACHING.every((key) => typeof person.attributes[key] === "number"))
    .sort((a, b) => a.name.localeCompare(b.name, "de"));
  const typed = el("div", { class: "numbers", hidden: "" }, COACHING.map((key) => el("label", {}, ATTRIBUTES[key], numbers[key])));
  let asked = 0;
  const compare = async () => {
    const mine = ++asked;
    if (!form.checkValidity()) return result.replaceChildren(coachTable(training.areas));
    const query = new URLSearchParams([...new FormData(form)].filter(([, value]) => value));
    result.replaceChildren(el("p", { class: "soft" }, "Rechne …"));
    let content;
    try {
      const response = await fetch(`/api/new-coach?${query}`);
      const body = await response.json();
      if (!response.ok) throw new Error(body.error);
      content = estimated(body);
    } catch (error) {
      content = [el("p", {}, `Das ließ sich nicht berechnen: ${error.message}`)];
    }
    // A later choice may have overtaken this answer.
    if (mine === asked) result.replaceChildren(...content);
  };
  const newcomer = el("select", { onchange: () => {
    const person = known.find((entry) => String(entry.id) === newcomer.value);
    for (const key of COACHING) numbers[key].value = person ? person.attributes[key] : "";
    typed.hidden = newcomer.value !== "typed";
  } }, option("", "Bitte wählen"), el("optgroup", { label: "Aus deinem Verein" }, known.map((person) => option(person.id, `${person.name}, ${show(person.job)}`))), option("typed", "Anderer Verein: Werte selbst eintragen"));
  const form = el("form", { class: "newcoach", onchange: compare, onsubmit: (event) => event.preventDefault() },
    el("p", {}, "Wähl einen Trainer aus. Seine Werte holt der Co-Trainer aus dem Spiel. Trainer anderer Vereine kann er noch nicht lesen."),
    el("div", { class: "choices" },
      el("label", {}, "Neuer Trainer", newcomer),
      el("label", {}, "Dafür geht", el("select", { name: "leaving" }, option("", "Niemand"), [...coaches].map(([id, name]) => option(id, name)))),
      el("label", {}, "Trainiert", el("select", { name: "area" }, option("", "Wo es am meisten bringt"), areas())),
      el("label", {}, "Zweiter Bereich", el("select", { name: "area" }, option("", "Keiner"), areas()))),
    typed);
  return [form, result];
}

const areaNames = (areas) => areas.map((area) => AREAS[area] || area).join(" und ");

function assignment(best) {
  if (!best.changes.length) return el("p", {}, "Deine Trainer sind schon so eingeteilt, wie es am meisten Sterne bringt.");
  const total = (field) => best.areas.reduce((sum, area) => sum + (area[field] ?? 0), 0);
  return [
    el("p", {}, `Mit ${best.changes.length === 1 ? "dieser Änderung" : "diesen Änderungen"} kämst du auf ${decimal(total("stars"))} statt ${decimal(total("stars_before"))} Sterne über alle Bereiche:`),
    el("ul", { class: "people" }, best.changes.map((change) => el("li", {},
      el("strong", {}, change.name),
      el("small", {}, `${change.to.length ? `Trainiert künftig ${areaNames(change.to)}` : "Trainiert keinen Bereich mehr"}${change.from.length ? `, bisher ${areaNames(change.from)}` : ""}.`)))),
    coachTable(best.areas),
    el("p", { class: "soft" }, "Das ist eine Schätzung. Je Bereich zählt der beste Trainer, und mehrere Bereiche kosten einen Trainer Sterne. Ändern musst du die Einteilung selbst im Spiel."),
  ];
}

function coachTable(areas) {
  const change = (area) => (area.stars ?? 0) - (area.stars_before ?? 0);
  const compared = areas.some((area) => "stars_before" in area);
  return table(["Trainingsbereich", ...(compared ? ["Jetzt", "Nachher"] : ["Jetzt"]), "Arbeitsbelastung", "Trainer"], areas.map((area) => [
    AREAS[area.category] || area.category,
    ...(compared ? [area.stars_before === null ? "nicht besetzt" : stars(area.stars_before)] : []),
    el("span", compared && change(area) ? { class: `tag ${change(area) > 0 ? "good" : "low"}` } : {}, area.stars === null ? "nicht besetzt" : stars(area.stars)),
    `${WORKLOADS[area.workload] || EMPTY}${"workload_before" in area && area.workload_before !== area.workload ? `, bisher ${WORKLOADS[area.workload_before] || "nicht besetzt"}` : ""}`,
    area.coaches.map((coach) => `${coach.id === null ? "Neuer Trainer" : coach.name} (${coach.stars === null ? EMPTY : decimal(coach.stars)})`).join(", ") || EMPTY]));
}

function estimated(answer) {
  const names = (areas) => areas.map((area) => AREAS[area.category]).join(", ");
  const gains = answer.areas.filter((area) => (area.stars ?? 0) > (area.stars_before ?? 0));
  const losses = answer.areas.filter((area) => (area.stars ?? 0) < (area.stars_before ?? 0));
  const place = answer.new_coach.areas.map((area) => AREAS[area]).join(" und ");
  return [
    el("h3", {}, `Geschätzt mit dem neuen Trainer für ${place}`),
    el("p", {}, [gains.length ? `Besser wird: ${names(gains)}.` : "Kein Bereich bekommt mehr Sterne.", losses.length ? `Schlechter wird: ${names(losses)}.` : null].filter(Boolean).join(" ")),
    coachTable(answer.areas),
    el("p", { class: "soft" }, "Das ist eine Schätzung, das Spiel zeigt dafür keine Vorschau. An 14 Trainern geprüft, lag sie 13-mal genau richtig und einmal einen halben Stern zu hoch. Je Bereich zählt der beste Trainer. Ein zweiter Bereich kostet einen Trainer in beiden Bereichen einen Stern."),
  ];
}

function jobView(job, people) {
  const names = job.attributes.map((key) => ATTRIBUTES[key] || key);
  const rated = people.map((person) => {
    const known = job.attributes.map((key) => person.attributes[key]).filter((value) => typeof value === "number");
    return { person, holds: person.job === job.job || String(person.job).endsWith(`-${job.job}`), mean: known.length === job.attributes.length ? known.reduce((sum, value) => sum + value, 0) / known.length : null, weakest: known.length ? Math.min(...known) : 0 };
  });
  // By the weakest value: a mean would praise a motivator who knows nothing about goalkeeping as a goalkeeping coach.
  const order = (a, b) => b.weakest - a.weakest || (b.mean ?? 0) - (a.mean ?? 0);
  const listed = [...rated.filter((entry) => entry.holds).sort(order), ...rated.filter((entry) => !entry.holds && entry.mean !== null).sort(order).slice(0, 8)];
  return [
    el("h3", {}, "Wichtigste Attribute"),
    el("ul", { class: "keys" }, names.map((name) => el("li", {}, name))),
    el("h3", {}, "So schneiden deine Mitarbeiter darin ab"),
    listed.length ? table(["Mitarbeiter", "Job", "Schnitt", ...names], listed.map(({ person, holds, mean }) => [
      show(person.name), holds ? el("span", { class: "tag good" }, show(person.job)) : show(person.job),
      el("strong", {}, mean === null ? EMPTY : mean.toLocaleString("de-DE", { maximumFractionDigits: 1 })),
      ...job.attributes.map((key) => (typeof person.attributes[key] === "number" ? el("span", { class: `tag ${level(person.attributes[key], 15, 10)}` }, `${person.attributes[key]}`) : EMPTY))])) : el("p", {}, "Für diese Attribute zeigt das Spiel bei deinen Mitarbeitern keine Werte."),
    el("p", { class: "soft" }, "Die Schlüsselattribute markiert das Spiel selbst im Mitarbeiterprofil. Oben stehen in Grün die Mitarbeiter, die den Job schon haben. Danach folgen die anderen, sortiert nach ihrem schwächsten Wert."),
    askButton("In Claude fragen, wen du brauchst", `Wie gut bin ich beim Job ${jobName(job)} aufgestellt und welche Werte sollte ein neuer Mitarbeiter dort mitbringen?`),
  ];
}

// The game can take another club's team for the manager's; the server then refuses to read anything.
function wrongTeam(status) {
  return [
    el("h1", {}, "Das Spiel nennt gerade ein fremdes Team"),
    card(null,
      el("p", {}, `Als deine Mannschaft meldet das Spiel ${show(status.team)}, dein Verein ist aber ${show(status.club)}. Damit hier keine falschen Werte stehen, liest der Co-Trainer nichts mehr aus.`),
      el("p", {}, "Prüfe im Spiel, ob deine eigene Mannschaft angezeigt wird, und klicke danach auf „Neu aus dem Spiel laden“."),
      el("p", { class: "soft" }, `Technische Meldung: ${status.warning}`)),
  ];
}

function problem(error) {
  const missing = error.status === 503 || error.status === undefined;
  return [
    el("h1", {}, missing ? "Der Co-Trainer erreicht dein Spiel nicht" : "Das Spiel hat unerwartet geantwortet"),
    card(null,
      el("p", {}, missing ? "Starte FM27 über Steam, lade deine Karriere und klicke dann auf „Neu aus dem Spiel laden“." : "Das kann nach einem Spielupdate passieren. Andere Bereiche funktionieren vielleicht trotzdem."),
      el("p", { class: "soft" }, `Technische Meldung: ${error.message}`)),
  ];
}

const SECTIONS = { start, kader: squadView, spiele: matchesView, training: trainingView, planung: planningView, mitarbeiter: staffView };
const ask = document.getElementById("ask");
let drawing = 0;
async function draw() {
  const mine = ++drawing;
  const section = SECTIONS[location.hash.slice(1)] ? location.hash.slice(1) : "start";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === `#${section}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.body.dataset.section = section;
  view.parentElement.before(ask);
  view.replaceChildren(el("p", { class: "loading" }, "Lade Daten aus dem Spiel …"));
  let content;
  try {
    const status = await read("status");
    if (mine === drawing) connection.textContent = status.career_loaded ? `${status.club}, ${day(status.game_date)}` : "Keine Karriere geladen";
    if (status.warning) {
      answers = new Map();
      content = wrongTeam(status);
    } else if (status.career_loaded) content = await SECTIONS[section]();
    else {
      answers.delete("status");
      content = [el("h1", {}, "Lade deine Karriere"), card(null, el("p", {}, "FM27 läuft, aber es ist kein Spielstand offen. Lade deine Karriere und klicke dann auf „Neu aus dem Spiel laden“."))];
    }
  } catch (error) {
    if (mine === drawing && !answers.has("status")) connection.textContent = "Nicht verbunden";
    // The team can change while the page is open. A kept status wouldn't know.
    if (error.status === 503) answers.delete("status");
    const status = error.status === 503 ? await read("status").catch(() => ({})) : {};
    content = status.warning ? wrongTeam(status) : problem(error);
  }
  // Someone may have moved on to another section meanwhile.
  if (mine !== drawing) return;
  view.replaceChildren(...content.flat().filter(Boolean));
  const hero = view.querySelector(".hero");
  if (hero) hero.append(ask);
  if (answers.has("squad")) remember();
}

ask.addEventListener("submit", (event) => {
  event.preventDefault();
  openQuestion(question.value.trim() || question.placeholder);
});
document.getElementById("refresh").addEventListener("click", () => { answers = new Map(); draw(); });
window.addEventListener("hashchange", draw);
draw();
