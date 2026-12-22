"use strict";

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

const loanedOut = (player, club) => player.on_loan && player.contract_club === club;

async function start() {
  const status = await read("status");
  const [squad, condition, matches] = [await read("squad"), await read("condition"), await read("matches")];
  const away = new Set(squad.players.filter((player) => loanedOut(player, status.club)).map((player) => player.id));
  const here = condition.players.filter((player) => !away.has(player.id));
  const hints = [];
  for (const player of here) {
    if (player.injury) hints.push(`${player.name} fehlt verletzt: ${show(player.injury.description)}, Ausfall ${show(player.injury.expected_absence)}.`);
    for (const ban of player.bans) hints.push(`${player.name} ist gesperrt (${show(ban.scope)}), noch ${show(ban.matches_remaining)} Spiele.`);
  }
  const rusty = here.filter((player) => !player.injury && typeof player.sharpness === "number" && player.sharpness < 70);
  if (rusty.length) hints.push(`Wenig Spielpraxis: ${rusty.map((player) => player.name).join(", ")}.`);
  const next = matches.upcoming[0];
  return [
    el("h1", {}, "Was willst du wissen?"),
    el("div", { class: "doors" },
      el("a", { href: "#kader" }, el("strong", {}, "Wer ist einsatzbereit?"), "Kader nach Name oder Position durchsuchen."),
      el("a", { href: "#spiele" }, el("strong", {}, "Wie laufen die Spiele?"), "Deine Taktik und alle Ergebnisse mit Chancenqualität."),
      el("a", { href: "#training" }, el("strong", {}, "Wie läuft das Training?"), "Wochenplan, Trainingsnoten und Schwerpunkte.")),
    card("Vor dem nächsten Spiel",
      el("p", {}, next ? `${day(next.date)}: ${next.venue === "home" ? "zu Hause" : "auswärts"} gegen ${show(next.opponent)}, ${show(next.competition)}.` : "Das Spiel nennt gerade keinen nächsten Gegner."),
      hints.length ? el("ul", {}, hints.map((hint) => el("li", {}, hint))) : el("p", {}, "Keine Verletzten und keine Sperren."),
      askButton("Aufstellung in Claude fragen", "Welche Startelf empfiehlst du für mein nächstes Spiel und warum?")),
  ];
}

let search = "";
async function squadView() {
  const status = await read("status");
  const squad = await read("squad");
  const detail = el("div", {});
  const list = el("div", {});
  const state = (player) => {
    if (loanedOut(player, status.club)) return `Verliehen an ${show(player.club)}`;
    if (player.injured) return "Verletzt";
    return player.on_loan ? `Geliehen von ${show(player.contract_club)}` : "Verfügbar";
  };
  const draw = () => {
    const wanted = search.trim().toLowerCase();
    const found = squad.players.filter((player) => `${player.name} ${player.positions}`.toLowerCase().includes(wanted));
    list.replaceChildren(found.length ? table(
      ["Spieler", "Position", "Alter", "Status", "Kondition", "Spielpraxis", "Moral", "Note"],
      found.map((player) => [
        el("button", { type: "button", class: "plain", onclick: () => develop(player, detail) }, show(player.name)),
        show(player.positions), show(player.age), state(player), show(player.condition, " %"), show(player.sharpness, " %"),
        show(player.morale), decimal(player.average_rating)])) : el("p", {}, "Kein Spieler passt zu dieser Suche."));
  };
  draw();
  return [
    el("h1", {}, "Kader"),
    detail,
    card(null, el("label", {}, "Name oder Position", el("input", { type: "search", value: search, oninput: (event) => { search = event.target.value; draw(); } })), list),
  ];
}

async function develop(player, detail) {
  detail.replaceChildren(card(player.name, el("p", {}, "Lade Entwicklung …")));
  detail.scrollIntoView({ block: "nearest" });
  try {
    const data = await read(`player?id=${player.id}`);
    const better = Object.values(data.attributes).flat().filter((item) => item.improvement_level > 0).map((item) => item.name);
    detail.replaceChildren(card(player.name,
      el("p", {}, show(data.summary)),
      data.observation ? el("p", {}, data.observation) : null,
      el("p", {}, better.length ? `Wird besser: ${better.join(", ")}.` : "Das Spiel zeigt gerade kein Attribut mit Verbesserung."),
      askButton("In Claude fragen", `Wie sollte ich ${player.name} einsetzen und weiterentwickeln?`)));
  } catch (error) {
    detail.replaceChildren(card(player.name, el("p", {}, `Die Entwicklung ließ sich nicht lesen: ${error.message}`)));
  }
}

const POSITIONS = { GK: "TW", SW: "Libero", DR: "VR", DL: "VL", DC: "VZ", WBR: "FVR", WBL: "FVL", DM: "DM", MR: "MR", ML: "ML", MC: "MZ", AMR: "OMR", AML: "OML", AMC: "OMZ", ST: "ST" };
const position = (name) => (name ? name.replace(/^\w+/, (key) => POSITIONS[key] || key).replace("(left)", "links").replace("(right)", "rechts") : EMPTY);

async function matchesView() {
  const tactic = await read("tactic");
  const matches = await read("matches");
  const counted = matches.played.filter((match) => !match.friendly);
  const mean = (field) => decimal(counted.reduce((sum, match) => sum + (match[field] ?? 0), 0) / counted.length);
  const points = counted.reduce((sum, match) => sum + (match.goals_for > match.goals_against ? 3 : match.goals_for === match.goals_against ? 1 : 0), 0);
  return [
    el("h1", {}, "Taktik und Spiele"),
    card(`Deine Taktik: ${show(tactic.name)}`,
      el("p", {}, `Mit Ball ${show(tactic.formation_in_possession)}, ohne Ball ${show(tactic.formation_out_of_possession)}. Mentalität: ${show(tactic.mentality)}. Stil: ${show(tactic.style)}.`),
      table(["Spieler", "Mit Ball", "Ohne Ball"], tactic.lineup.map((player) => [show(player.name), position(player.position_in_possession), position(player.position_out_of_possession)]))),
    card("Pflichtspiele",
      el("p", {}, counted.length
        ? `${counted.length} Spiele, ${decimal(points / counted.length)} Punkte pro Spiel. Erwartete Tore (xG) pro Spiel: ${mean("xg_for")} für dich, ${mean("xg_against")} für den Gegner.${counted.length < 8 ? " Bei so wenigen Spielen ist das nur eine Tendenz." : ""}`
        : "In dieser Saison noch kein Pflichtspiel. Testspiele sagen wenig über deine Taktik."),
      askButton("In Claude fragen, was du ändern kannst", "Wie effektiv ist meine Taktik bisher und was sollte ich ändern?")),
    card("Alle Ergebnisse", matches.played.length ? table(["Gegner", "Datum", "Wettbewerb", "Ergebnis", "xG", "Schüsse"],
      [...matches.played].reverse().map((match) => [
        `${show(match.opponent)} (${match.venue === "home" ? "H" : "A"})`, day(match.date), match.friendly ? "Testspiel" : show(match.competition),
        `${show(match.goals_for)}:${show(match.goals_against)}`, `${decimal(match.xg_for)} : ${decimal(match.xg_against)}`, `${show(match.shots_for)} : ${show(match.shots_against)}`])) : el("p", {}, "Noch keine Spiele.")),
  ];
}

async function trainingView() {
  const training = await read("training");
  const rated = [...training.players].sort((a, b) => (a.training_rating ?? 99) - (b.training_rating ?? 99));
  return [
    el("h1", {}, "Training"),
    training.weeks.map((week, i) => card(i ? "Nächste Woche" : "Diese Woche", table(["Tag", "Einheiten"], week.days.map((entry) => [
      `${entry.date ? new Date(`${entry.date.slice(0, 10)}T12:00:00`).toLocaleDateString("de-DE", { weekday: "long" }) : EMPTY}${entry.today ? " (heute)" : ""}`,
      [...(entry.match ? [entry.match.opponent ? `Spiel gegen ${entry.match.opponent}` : "Spiel"] : []), ...entry.sessions.map((name) => show(name))].join(", ") || EMPTY])))),
    card("Spieler, schwächste Trainingsnote zuerst",
      askButton("In Claude fragen, wo du nachsteuern solltest", "Wie gut ist mein Training und wo muss ich nachsteuern?"),
      table(["Spieler", "Note", "Belastung", "Intensität", "Rolle im Training", "Zusätzlicher Schwerpunkt"], rated.map((player) => [
        show(player.name), decimal(player.training_rating), show(player.workload), show(player.intensity), show(player.role_in_possession), show(player.additional_focus)]))),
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

const SECTIONS = { start, kader: squadView, spiele: matchesView, training: trainingView };
let drawing = 0;
async function draw() {
  const mine = ++drawing;
  const section = SECTIONS[location.hash.slice(1)] ? location.hash.slice(1) : "start";
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === `#${section}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  view.replaceChildren(el("p", {}, "Lade Daten aus dem Spiel …"));
  let content;
  try {
    const status = await read("status");
    if (mine === drawing) connection.textContent = status.career_loaded ? `${status.club}, ${day(status.game_date)}` : "Keine Karriere geladen";
    if (status.career_loaded) content = await SECTIONS[section]();
    else {
      answers.delete("status");
      content = [el("h1", {}, "Lade deine Karriere"), card(null, el("p", {}, "FM27 läuft, aber es ist kein Spielstand offen. Lade deine Karriere und klicke dann auf „Neu aus dem Spiel laden“."))];
    }
  } catch (error) {
    if (mine === drawing && !answers.has("status")) connection.textContent = "Nicht verbunden";
    content = problem(error);
  }
  // Someone may have moved on to another section meanwhile.
  if (mine === drawing) view.replaceChildren(...content.flat());
}

document.getElementById("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  openQuestion(question.value.trim() || question.placeholder);
});
document.getElementById("refresh").addEventListener("click", () => { answers = new Map(); draw(); });
window.addEventListener("hashchange", draw);
draw();
