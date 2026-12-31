"use strict";

// Every text of the page comes from lang/<language>.json. A new language needs its file and a choice in index.html.
let texts = {};
// Who answers in the chat, as chosen behind the gear, and whose plan pays for it.
const AIS = { claude: { ai: "Claude", plan: "Claude" }, codex: { ai: "Codex", plan: "ChatGPT" } };
let ai = "claude";
function t(key, given = {}) {
  const values = { ...AIS[ai], ...given };
  let text = key.split(".").reduce((part, name) => part && part[name], texts);
  if (text && text.other) text = text[new Intl.PluralRules(texts.locale).select(values.count)] || text.other;
  return typeof text === "string" ? text.replace(/\{(\w+)\}/g, (_, name) => (typeof values[name] === "number" ? decimal(values[name]) : show(values[name]))) : key;
}
// Names for keys from the server. What the page doesn't know stays as the game wrote it.
const term = (group, key) => texts[group][key] || key;
const together = (names) => new Intl.ListFormat(texts.locale, { type: "conjunction" }).format(names);

// Texts from the game only ever go in as text nodes, never as HTML.
function el(tag, attributes, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined));
  return node;
}

function svg(tag, attributes, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

const view = document.getElementById("view");
const connection = document.getElementById("connection");
const EMPTY = "–";
const show = (value, suffix = "") => (value === null || value === undefined || value === "" ? EMPTY : `${value}${suffix}`);
const decimal = (value) => (typeof value === "number" ? value.toLocaleString(texts.locale, { maximumFractionDigits: 2 }) : EMPTY);
const day = (value) => (value ? new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString(texts.locale, { day: "numeric", month: "numeric", year: "numeric" }) : EMPTY);
const weekday = (value, length = "long") => (value ? new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString(texts.locale, { weekday: length }) : EMPTY);
const card = (title, ...children) => el("section", { class: "card" }, title ? el("h2", {}, title) : null, children);

// Every table sorts by a click on a column: once, the other way round, back to the page's own order.
// Cells sort by what they say, or by the value given here, when that reads differently than it sorts.
const by = (value, content) => ({ value, content });
const dated = (value) => by(value ? Date.parse(value.slice(0, 10)) : null, day(value));
// Amounts come written out in the game's language, e.g. "34,5K €/W." or "£1.2M".
function worth(text) {
  const [, digits, unit = ""] = /([\d.,]+)\s*(K|M|B)?/i.exec(text || "") || [];
  if (!digits) return by(null, EMPTY);
  const factor = { "": 1, K: 1e3, M: 1e6, B: 1e9 }[unit.toUpperCase()];
  return by(factor === 1 ? Number(digits.replace(/[.,]/g, "")) : Number(digits.replace(",", ".")) * factor, text);
}
const sortings = new Map(); // kept while a table is drawn again
function table(heads, rows) {
  const name = heads.join();
  const lines = rows.map((cells) => {
    const parts = cells.map((cell) => (cell !== null && typeof cell === "object" && "content" in cell && !(cell instanceof Node) ? cell : { content: cell }));
    const node = el("tr", {}, parts.map(({ content }, i) => el(i ? "td" : "th", i ? {} : { scope: "row" }, content)));
    const values = parts.map((part, i) => ("value" in part ? part.value : [EMPTY, ""].includes(node.children[i].textContent) ? null : node.children[i].textContent));
    return { node, values };
  });
  const body = el("tbody", {});
  const compare = new Intl.Collator(texts.locale, { numeric: true }).compare;
  const draw = () => {
    const { column, down } = sortings.get(name) || {};
    const missing = (line) => line.values[column] === null || line.values[column] === undefined;
    body.append(...(column === undefined ? lines : [...lines].sort((a, b) => {
      if (missing(a) || missing(b)) return missing(a) - missing(b);
      const [one, other] = [a.values[column], b.values[column]];
      return (down ? -1 : 1) * (typeof one === "number" && typeof other === "number" ? one - other : compare(one, other));
    })).map((line) => line.node));
    columns.forEach((head, i) => (i === column ? head.setAttribute("aria-sort", down ? "descending" : "ascending") : head.removeAttribute("aria-sort")));
  };
  const columns = heads.map((head, column) => el("th", { scope: "col" }, el("button", { type: "button", class: "sort", onclick: () => {
    // Of numbers one wants the highest first.
    const first = lines.some((line) => typeof line.values[column] === "number");
    const now = sortings.get(name);
    if (!now || now.column !== column) sortings.set(name, { column, down: first });
    else if (now.down === first) sortings.set(name, { column, down: !first });
    else sortings.delete(name);
    draw();
  } }, head)));
  draw();
  return el("div", { class: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, columns)), body));
}

// Answers live only in this page, and only while its section is open: every section shows the game as it is now.
let answers = new Map();
const answered = new WeakSet();
// Questions still on their way stay, so clicking around doesn't pile them up in the game.
// Today's attributes need recording only once per game day.
function outdate(only) {
  for (const [name, answer] of answers) if ((only ? name === only : name !== "record") && answered.has(answer)) answers.delete(name);
}
function read(name) {
  if (!answers.has(name)) {
    const answer = fetch(`/api/${name}`).then(async (response) => {
      const body = await response.json();
      if (!response.ok) throw Object.assign(new Error(body.error), { status: response.status });
      return body;
    });
    answers.set(name, answer);
    answer.then(() => answered.add(answer), () => answers.delete(name));
  }
  return answers.get(name);
}

// Only bold text, lists and paragraphs, built as nodes: an answer is never read as HTML.
function formatted(text) {
  const inline = (line) => line.split(/\*\*(.+?)\*\*/).map((part, i) => (i % 2 ? el("strong", {}, part) : part));
  const blocks = [];
  let items = null;
  for (const line of text.split("\n")) {
    const item = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)/);
    if (item) {
      if (!items) blocks.push(items = el("ul", {}));
      items.append(el("li", {}, inline(item[1])));
    } else if (line.trim()) {
      items = null;
      blocks.push(el("p", {}, inline(line.replace(/^#+\s*/, ""))));
    }
  }
  return blocks;
}

const send = (path, body = {}) => fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

// The conversation with the chosen AI, over the page. It goes on where it was left until a new one is started.
let talking = null;
async function openChat(first) {
  if (talking) return talking.focus(first);
  const said = el("div", { class: "said", role: "log" });
  const input = el("input", { type: "text", autocomplete: "off", "aria-label": t("ask.title"), placeholder: t("ask.example") });
  const submit = el("button", { class: "strong" }, t("chat.send"));
  const again = el("button", { type: "button" }, t("chat.new"));
  const form = el("form", { class: "field" }, input, submit);
  const panel = el("dialog", { class: "panel chat", "aria-label": t("chat.title") },
    el("div", { class: "top" }, el("h2", {}, t("chat.title")), again, el("button", { type: "button", onclick: () => panel.close() }, t("common.close"))), said, form,
    el("small", {}, t("chat.basis")));
  let busy = false;
  const waiting = (state) => { busy = state; submit.disabled = again.disabled = state; };
  const say = (from, text) => {
    const bubble = el("div", { class: from }, formatted(text));
    said.append(bubble);
    bubble.scrollIntoView({ block: "nearest" });
    return bubble;
  };
  const trouble = (code, detail, text) => {
    const known = ["missing", "signed_out", "no_plan", "version", "limit", "tools", "strayed", "busy"].includes(code);
    const retry = () => { note.remove(); ask(text, true); };
    const signIn = async () => { const answer = await send("/api/chat/sign-in", { ai }); if (answer.ok) note.prepend(el("p", {}, t("chat.signing_in"))); };
    const note = el("div", { class: "trouble" }, el("p", {}, t(code === "missing" ? `chat.missing.${ai}` : `chat.${known ? code : "failed"}`)),
      !known && detail ? el("p", { class: "soft" }, t("common.technical", { error: detail })) : null,
      el("p", {}, code === "signed_out" ? el("button", { type: "button", class: "strong", onclick: signIn }, t("chat.sign_in")) : null, " ",
        el("button", { type: "button", onclick: retry }, t("chat.retry")), " ",
        code === "missing" ? el("button", { type: "button", onclick: openSetup }, t("settings.setup")) : null, " ",
        code === "missing" && ai === "claude" ? el("button", { type: "button", onclick: () => openApp(`claude://claude.ai/new?q=${encodeURIComponent(t("ask.opening", { question: text }))}`) }, t("chat.app")) : null));
    said.append(note);
    note.scrollIntoView({ block: "nearest" });
  };
  const ask = async (text, repeated) => {
    if (busy) return;
    waiting(true);
    if (!repeated) say("user", text);
    const bubble = say(ai, "");
    const state = el("p", { class: "soft" }, t("chat.thinking"));
    bubble.append(state);
    let answer = "";
    let failed = { code: "failed", error: "" };
    const take = (event) => {
      if (event.text) { answer += event.text; bubble.replaceChildren(...formatted(answer)); }
      if (event.reading) { state.textContent = t("chat.reading"); bubble.append(state); }
      if (event.done) failed = null;
      if (event.code) failed = event;
      bubble.scrollIntoView({ block: "end" });
    };
    try {
      const reader = (await send("/api/chat", { ai, question: text })).body.pipeThrough(new TextDecoderStream()).getReader();
      let rest = "";
      for (let part = await reader.read(); !part.done; part = await reader.read()) {
        const lines = (rest + part.value).split("\n");
        rest = lines.pop();
        for (const line of lines) if (line) take(JSON.parse(line));
      }
    } catch (error) {
      failed = { code: "failed", error: error.message };
    }
    state.remove();
    if (failed) {
      if (!answer) bubble.remove();
      trouble(failed.code, failed.error, text);
    }
    waiting(false);
  };
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || busy) return;
    input.value = "";
    ask(text);
  });
  again.addEventListener("click", async () => { if ((await send("/api/chat/new", { ai })).ok) said.replaceChildren(); });
  panel.addEventListener("click", (event) => { if (event.target === panel) panel.close(); });
  document.body.append(panel);
  // Closing only hides it, so an answer on its way still arrives.
  talking = { focus: (text) => { panel.showModal(); input.focus(); if (text && busy) input.value = text; else if (text) ask(text); },
    forget: () => { panel.remove(); talking = null; } };
  waiting(true);
  panel.showModal();
  const earlier = await fetch(`/api/chat?ai=${ai}`).then((response) => response.json()).catch(() => ({ messages: [] }));
  for (const message of earlier.messages) say(message.from, message.text);
  waiting(false);
  input.focus();
  if (first) ask(first);
}

// A window of its own passes only links for a new window on to the system, a browser also this one.
let windowed = false;
function openApp(address) {
  if (windowed) el("a", { href: address, target: "_blank" }).click();
  else window.location.href = address;
}

// What has to be set where, for each AI, with this computer's own paths to copy.
async function openSetup() {
  document.getElementById("settings").hidePopover();
  const { found, command, args } = await fetch("/api/setup").then((response) => response.json());
  const line = [command, ...args].map((part) => (/^[\w./:\\-]+$/.test(part) ? part : `"${part}"`)).join(" ");
  const steps = (key, values) => el("ol", {}, texts.setup[key].map((_, i) => el("li", {}, t(`setup.${key}.${i}`, values))));
  const copied = (text) => {
    const button = el("button", { type: "button", onclick: async () => { await navigator.clipboard.writeText(text); button.textContent = t("setup.copied"); } }, t("setup.copy"));
    return el("div", { class: "code" }, el("pre", {}, text), button);
  };
  const here = (name) => el("p", { class: "soft" }, t(found[name] ? "setup.found" : "setup.not_found", { program: name === "claude" ? "Claude Code" : "Codex" }));
  const panel = el("dialog", { class: "panel setup", "aria-label": t("setup.title") },
    el("div", { class: "top" }, el("h2", {}, t("setup.title")), el("button", { type: "button", onclick: () => panel.close() }, t("common.close"))),
    el("p", {}, t("setup.basis")),
    el("h3", {}, t("setup.page_claude")), here("claude"), steps("page_claude_steps"),
    el("h3", {}, t("setup.page_codex")), here("codex"), steps("page_codex_steps"),
    el("h3", {}, t("setup.claude_app")), steps("claude_app_steps"), copied(JSON.stringify({ mcpServers: { "fm-cotrainer": { command, args } } }, null, 2)),
    el("h3", {}, t("setup.chatgpt_app")), steps("chatgpt_app_steps", { command }), copied(args.join("\n")),
    el("h3", {}, t("setup.terminal")), el("p", {}, t("setup.terminal_text")),
    copied(`claude mcp add fm-cotrainer -- ${line}`), copied(`codex mcp add fm-cotrainer -- ${line}`),
    el("p", { class: "soft" }, t("setup.web")));
  panel.addEventListener("click", (event) => { if (event.target === panel) panel.close(); });
  panel.addEventListener("close", () => panel.remove());
  document.body.append(panel);
  panel.showModal();
}
const openQuestion = (text) => openChat(text);
const askButton = (label, text) => el("p", {}, el("button", { type: "button", onclick: () => openQuestion(text) }, label));

// The page's security rules forbid style attributes; setting properties from here is allowed.
function styled(node, properties) {
  for (const [name, value] of Object.entries(properties)) node.style.setProperty(name, value);
  return node;
}

const level = (value, good, fair) => (value >= good ? "good" : value >= fair ? "fair" : "low");
function meter(value) {
  if (typeof value !== "number") return EMPTY;
  return el("span", { class: `meter ${level(value, 90, 70)}` }, styled(el("i", {}), { "--part": `${value}%` }), t("common.percent", { value }));
}

// A part of the page that loads by itself, so the rest is there at once and stays if this one fails.
// The game answers one question at a time: a slow one can wait for the answers named in "after".
function later(title, name, build, after = [], waiting = t("common.loading")) {
  const body = el("div", {}, el("p", { class: "soft", role: "status" }, waiting));
  Promise.allSettled(after.map(read)).then(() => read(name)).then((data) => body.replaceChildren(...[build(data)].flat()), (error) => body.replaceChildren(el("p", { class: "soft" }, t("common.unreadable", { error: error.message }))));
  return card(title, body);
}

const loanedOut = (player, club) => player.on_loan && player.contract_club === club;

// On trial, away with the national team or not allowed to play for another reason: [colour, words], null for all others.
function barred(player) {
  if (player.trialist) return ["fair", t("squad.trial")];
  if (player.not_eligible === "international") return ["low", player.away_until ? t("squad.international_until", { date: day(player.away_until) }) : t("squad.international")];
  return player.not_eligible ? ["low", t(`squad.${player.not_eligible}`)] : null;
}

async function start() {
  const status = await read("status");
  const [squad, condition, matches] = [await read("squad"), await read("condition"), await read("matches")];
  const away = new Set(squad.players.filter((player) => loanedOut(player, status.club)).map((player) => player.id));
  const here = condition.players.filter((player) => !away.has(player.id));
  const injured = here.filter((player) => player.injury);
  const banned = here.filter((player) => player.bans.length);
  const others = here.filter((player) => player.not_eligible && !player.injury && !player.bans.length);
  const rusty = here.filter((player) => !player.injury && typeof player.sharpness === "number" && player.sharpness < 70).sort((a, b) => a.sharpness - b.sharpness);
  const next = matches.upcoming[0];
  const recent = matches.played.slice(-5).reverse();
  return [
    el("section", { class: "hero" },
      el("h1", {}, next ? t(next.venue === "home" ? "start.home" : "start.away", next) : t("start.no_match")),
      el("p", {}, next ? t("start.when", { when: countdown(status.game_date, next.date), competition: next.competition }) : t("start.no_match_why"))),
    later(t("today.title"), "today", todayList),
    el("div", { class: "grid three" },
      later(t("start.eleven"), "tactic", (tactic) => [
        ...pitch(tactic, new Map(here.map((player) => [player.id, player]))),
        askButton(t("start.ask_eleven"), t("start.question_eleven"))]),
      later(t("start.better"), "planning", suggestionList, ["today", "tactic", "training"]),
      el("div", {},
        card(t("start.out"), injured.length || banned.length || others.length ? el("ul", { class: "people" },
          injured.map((player) => el("li", {}, nameLink(player), el("span", {}, show(player.injury.expected_absence)), el("small", {}, show(player.injury.description)))),
          banned.flatMap((player) => player.bans.map((ban) => el("li", {}, nameLink(player), el("span", {}, t("start.ban_matches", { count: ban.matches_remaining })), el("small", {}, t("start.ban", ban))))),
          others.map((player) => el("li", {}, nameLink(player), el("small", {}, barred(player)[1])))) : el("p", {}, t("start.nobody_out"))),
        rusty.length ? card(t("start.rusty"), el("ul", { class: "people" }, rusty.map((player) => el("li", {}, nameLink(player), meter(player.sharpness))))) : null,
        recent.length ? card(t("start.recent"), el("ul", { class: "people" }, recent.map((match) => el("li", {}, el("span", {}, show(match.opponent)), score(match), el("small", {}, match.friendly ? t("common.friendly") : show(match.competition)))))) : null)),
    later(t("start.week"), "training", (training) => (training.weeks.length ? week(training.weeks[0]) : el("p", {}, t("start.no_week")))),
  ];
}

// What to look after now, as the server ranks it. Each topic leads to the screen with all of it, offers to the player's contract.
const URGENCIES = { now: "low", soon: "fair", later: "soft" };
const TOPICS = { eleven: "#tactics", load: "#training", mood: "#squad", contracts: "#squad/contracts", plan: "#training" };
const TOPIC_PLAYERS = 3;
function todayList({ topics, less_urgent: rest, unreadable }) {
  const about = {
    eleven: (one) => (one.reason === "injured" ? t(one.expected_absence ? "today.injured" : "today.injured_only", { time: one.expected_absence }) : one.reason === "international" && one.until ? t("today.international_until", { date: day(one.until) }) : t(`today.${one.reason}`, one)),
    offers: (one) => t("today.offer", { count: one.offers }),
    load: loadReasons,
    mood: (one) => [t("today.morale", one), ...one.bothered_by].join(". "),
    contracts: (one) => t("today.until", { date: day(one.until), count: one.days }),
  };
  const line = (topic) => (one) => el("li", {}, one.id ? nameLink(one) : el("strong", {}, position(one.position)),
    el("small", {}, about[topic](one), one.starts ? `. ${t("today.starts")}` : null));
  const problem = (one) => el("li", {}, el("strong", {}, weekday(one.date)), el("small", {}, `${t(`workload.problems.${one.problem}`)} ${t(`workload.remedies.${one.problem}`)}`));
  const box = ({ topic, urgency, players, problems = [] }) => el("li", { class: URGENCIES[urgency] },
    el("span", { class: "tag" }, t(`today.urgency.${urgency}`)), el("h3", {}, t(`today.topics.${topic}`, { count: players.length })),
    el("ul", { class: "people" }, players.slice(0, TOPIC_PLAYERS).map(line(topic)), problems.slice(0, TOPIC_PLAYERS).map(problem)),
    players.length > TOPIC_PLAYERS ? el("small", {}, t("today.more", { count: players.length - TOPIC_PLAYERS })) : null,
    el("p", {}, t(`today.advice.${topic}`), " ", el("a", { href: TOPICS[topic] || `#player/${players[0].id}/contract` }, t(`today.open.${topic}`))));
  return [
    topics.length ? el("ul", { class: "topical" }, topics.map(box)) : unreadable.length ? null : el("p", {}, t("today.nothing")),
    unreadable.length ? el("p", {}, t("today.unreadable")) : null,
    rest.length ? el("p", {}, t("today.less_urgent", { topics: together(rest.map((topic) => t(`today.short.${topic}`))) })) : null,
    topics.length ? el("p", { class: "soft" }, t("today.basis")) : null,
  ].filter(Boolean);
}

function countdown(today, date) {
  if (!today || !date) return day(date);
  const days = Math.round((new Date(date.slice(0, 10)) - new Date(today.slice(0, 10))) / 86400000);
  return days === 0 ? t("start.today") : days === 1 ? t("start.tomorrow") : days > 1 ? t("start.in_days", { days }) : day(date);
}

function score(match) {
  const difference = match.goals_for - match.goals_against;
  const [kind, name] = difference > 0 ? ["good", t("start.win")] : difference < 0 ? ["low", t("start.loss")] : ["fair", t("start.draw")];
  return el("span", { class: `score ${kind}`, title: name }, `${show(match.goals_for)}:${show(match.goals_against)}`);
}

let search = "";
async function squadView() {
  const status = await read("status");
  const squad = await read("squad");
  const list = el("div", {});
  const state = (player) => {
    if (loanedOut(player, status.club)) return el("span", { class: "tag" }, t("squad.loaned_out", player));
    const kept = barred(player);
    const tags = [player.trialist || !player.injured ? kept : null, player.injured ? ["low", t("squad.injured")] : null].filter(Boolean);
    if (tags.length) return el("span", {}, tags.flatMap(([colour, text], i) => [i ? " " : null, el("span", { class: `tag ${colour}` }, text)]).filter(Boolean));
    return player.on_loan ? el("span", { class: "tag" }, t("squad.borrowed", { club: player.contract_club })) : el("span", { class: "tag good" }, t("squad.available"));
  };
  const draw = () => {
    const wanted = search.trim().toLowerCase();
    const found = squad.players.filter((player) => `${player.name} ${player.positions}`.toLowerCase().includes(wanted));
    list.replaceChildren(found.length ? table(
      [t("common.player"), ...["position", "age", "status", "condition", "sharpness", "morale", "rating"].map((name) => t(`squad.${name}`))],
      found.map((player) => [
        nameLink(player),
        el("span", { class: `spot ${line(player.positions)}` }, show(player.positions)), by(player.age, show(player.age)), state(player), by(player.condition, meter(player.condition)), by(player.sharpness, meter(player.sharpness)),
        show(player.morale), by(player.average_rating, decimal(player.average_rating))])) : el("p", {}, t("squad.nothing")));
  };
  draw();
  return [
    card(null, el("label", {}, t("squad.search"), " ", el("input", { type: "search", value: search, oninput: (event) => { search = event.target.value; draw(); } })), list),
  ];
}

// The game gives attribute names in its own language, the number is the same in all of them.
const skills = new Map();
function skill(item) {
  skills.set(item.name, item.attribute_id);
  return term("player_attributes", item.attribute_id) || show(item.name);
}

function attribute(item) {
  const value = parseInt(item.value, 10);
  const change = Math.sign(item.improvement_level || 0);
  return el("li", { "data-skill": item.attribute_id }, skill(item),
    change ? el("span", { class: change > 0 ? "up" : "down", role: "img", "aria-label": t(change > 0 ? "development.is_better" : "development.is_worse") }) : null,
    el("b", { class: value >= 15 ? "good" : value >= 10 ? "fair" : value < 7 ? "faint" : "" }, show(item.value)));
}

// Keeps today's attributes once per loading of the page; without a snapshot there is only no history.
const remember = () => read("record").catch(() => null);

async function history(player) {
  await remember();
  const { since, changes } = await read(`changes?id=${player.id}`);
  if (!since) return [el("p", {}, t("development.history_none"))];
  if (!changes.length) return [el("p", {}, t("development.history_empty", { since: day(since) }))];
  return [
    el("h3", {}, t("development.history_since", { since: day(since) })),
    el("ul", { class: "history" }, changes.map((change) => {
      const step = change.to - change.from;
      return el("li", {}, el("b", { class: step > 0 ? "good" : "low" }, `${step > 0 ? "+" : "−"}${Math.abs(step)}`), el("strong", {}, skill({ name: change.attribute, attribute_id: skills.get(change.attribute) })), el("span", {}, t("development.step", change)), el("small", {}, t("development.noticed", { date: day(change.date) })));
    }))];
}

const nameLink = (player) => el("a", { href: `#player/${player.id}` }, show(player.name));

const position = (name) => (name ? name.replace(/^\w+/, (key) => term("positions", key)).replace("(left)", t("common.left")).replace("(right)", t("common.right")) : EMPTY);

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

// "D/WB (R), AM (RL)" as places on the pitch, from the game's German or English letters.
const SPOTS = { TW: "GK", GK: "GK", LIB: "SW", SW: "SW", V: "D", D: "D", FV: "WB", WB: "WB", DM: "DM", M: "M", OM: "AM", AM: "AM", ST: "ST" };
function played(positions) {
  return [...new Set(String(positions || "").split(", ").flatMap((part) => {
    const [, names, sides = ""] = /^([A-Z/]+)(?: \(([A-Z]+)\))?$/.exec(part.trim()) || [];
    return (names || "").split("/").flatMap((name) => {
      const key = SPOTS[name];
      return [...(sides || "C")].map((side) => (PLACES[key] ? key : `${key}${side === "Z" ? "C" : side}`));
    });
  }))].filter((key) => PLACES[key]);
}

// A small pitch with every position; those the player plays are named. The game may say how well he knows each, from 1 to 6.
function positionField(player, known) {
  const levels = new Map(known?.length ? known.flatMap(({ name, level: step }) => played(name).map((key) => [key, step || 1])) : played(player.positions).map((key) => [key, 6]));
  if (!levels.size) return null;
  const own = [...levels].filter(([, step]) => step >= 4).map(([key]) => key);
  const field = svg("svg", { class: "field", viewBox: "0 0 300 176", role: "img", "aria-label": together(own.map((key) => term("positions", key))) },
    svg("rect", { class: "turf", x: 1, y: 1, width: 298, height: 174, rx: 6 }),
    svg("path", { class: "marks", d: "M150 1V175M1 46H44V130H1M299 46H256V130H299M1 68H16V108H1M299 68H284V108H299" }), svg("circle", { class: "marks", cx: 150, cy: 88, r: 24 }),
    ...Object.entries(PLACES).filter(([key]) => key !== "SW" || own.includes(key)).map(([key, [x, y]]) => {
      // The full-backs stand a little deeper here, or their labels would cover the wing-backs'.
      const [cx, cy, step] = [300 - (/^D[LR]$/.test(key) ? 74 : y) * 3, x * 1.76, levels.get(key) || 1];
      if (!own.includes(key)) return svg("circle", { class: `step-${step}`, cx, cy, r: 6 });
      return svg("g", { class: `step-${step}` }, svg("rect", { x: cx - 17, y: cy - 10, width: 34, height: 20, rx: 6 }), svg("text", { x: cx, y: cy + 4 }, term("positions", key)));
    }));
  const steps = known?.length ? [6, 5, 4, 3, 2].filter((step) => [...levels.values()].includes(step)) : [];
  return el("section", {}, el("h3", {}, t("player.positions")), field,
    steps.length ? el("p", { class: "steps" }, steps.map((step) => el("span", { class: `step-${step}` }, t(`player.steps.${step}`)))) : null);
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
    const missing = state && (state.injury ? "injured" : state.bans.length ? "banned" : state.not_eligible);
    return el("li", { class: missing ? "missing" : "" }, el("b", {}), el(player.id ? "a" : "span", player.id ? { href: `#player/${player.id}` } : {}, surname(player)), missing ? el("small", {}, t(`common.${missing}`)) : null);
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
    el("div", { class: "bar" }, el("div", { class: "switch", role: "group", "aria-label": t("common.phase") }, option(t("common.in_possession"), "in_possession", true), option(t("common.out_of_possession"), "out_of_possession", false)), formation),
    el("div", { class: "pitch" }, drawing, el("ul", {}, spots)),
  ];
}

async function tacticView() {
  const tactic = await read("tactic");
  return [
    el("div", { class: "grid wide-first" },
      card(t("matches.tactic", tactic),
        el("div", { class: "columns" },
          el("div", {}, pitch(tactic)),
          el("div", {},
            el("p", {}, t("matches.style", tactic)),
            table([t("common.player"), t("common.in_possession"), t("common.out_of_possession")], tactic.lineup.map((player) => [player.id ? nameLink(player) : EMPTY, ...[player.position_in_possession, player.position_out_of_possession].map((name) => el("span", { class: `spot ${line(name)}` }, position(name)))])),
            askButton(t("matches.ask"), t("matches.question"))))),
      el("div", {},
        later(t("matches.better"), "planning", suggestionList),
        later(t("matches.penalties"), "penalty-takers", (takers) => (takers.order.length ? el("ol", { class: "ranked" }, takers.order.map((name) => el("li", {}, show(name)))) : el("p", {}, t("common.nothing"))), ["planning"]))),
    later(t("instructions.title"), "instructions", instructed, ["planning", "penalty-takers"]),
  ];
}

const styleName = (style) => t(`styles.names.${style}`);

function styleFits({ styles, current, recommended_by_game: advised }) {
  const known = styles.filter((entry) => entry.average !== null);
  if (!known.length) return el("p", {}, t("styles.unknown"));
  const better = known.filter((entry) => entry.clearly_better);
  const valued = (items) => el("span", {}, together(items.map((item) => t("styles.value", { name: skill(item), value: item.average }))) || EMPTY);
  return [
    el("p", { class: "hint" }, !current ? t("styles.unclear", { style: styleName(known[0].style) })
      : better.length ? t("styles.others", { style: styleName(current), styles: together(better.map((entry) => styleName(entry.style))) })
        : t("styles.fits", { style: styleName(current) })),
    advised.length ? el("p", {}, t("styles.game", { styles: together(advised.map((style) => term("styles", "game_names")[style] || style)) })) : null,
    table([t("styles.style"), t("styles.average"), t("styles.strong"), t("styles.gaps")], known.map((entry) => [
      by(styleName(entry.style), el("span", { class: "who" }, styleName(entry.style),
        entry.style === current ? el("small", {}, t("styles.now")) : entry.clearly_better ? el("small", { class: "good" }, t("styles.better")) : null)),
      by(entry.average, el("b", {}, decimal(entry.average))), valued(entry.strengths), valued(entry.gaps)])),
    el("h3", {}, t("styles.how")),
    ...known.map((entry) => el("details", { class: "verdict" }, el("summary", {}, styleName(entry.style)),
      el("p", {}, t(`styles.ways.${entry.style}`), " ", t("styles.fits_least", { players: together(entry.fits_least.map((player) => t("styles.value", { name: player.name, value: player.average }))) })))),
    el("p", { class: "soft" }, t("styles.basis")),
  ].filter(Boolean);
}

function weakSpot(area) {
  return el("li", {}, el("strong", {}, sessionName(area.session)), el("span", { class: `tag ${area.hardly_used ? "fair" : "low"}` }, `Ø ${decimal(area.average)}`),
    ...area.held_back_by.map((player) => el("small", {}, nameLink(player), ", ", t("styles.held_back", { value: player.value, position: position(player.position), attribute: skill({ name: player.attribute, attribute_id: player.attribute_id }) }),
      player.better_role ? ` ${t("styles.role", { role: player.better_role.role, stars: player.better_role.stars, now: player.better_role.stars_now, phase: t(`common.${area.phase}`) })}` : null)),
    el("small", {}, [area.learned === null ? null : t("styles.learned", { value: area.learned }), area.hardly_used ? t("styles.hardly_used") : null].filter(Boolean).join(" ")));
}

async function stylesView() {
  const found = await read("styles");
  const { areas } = found;
  return [
    card(t("styles.title"), ...[styleFits(found)].flat()),
    card(t("styles.weak"),
      areas.length ? el("ul", { class: "people" }, areas.map(weakSpot)) : el("p", {}, t("styles.no_weak")),
      areas.length ? el("h3", {}, t("styles.help")) : null,
      areas.length ? el("ul", {},
        el("li", {}, el("a", { href: "#training/plan" }, t("styles.train", { session: sessionName(areas[0].session) }))),
        el("li", {}, el("a", { href: "#tactics" }, t("styles.line_up"))),
        el("li", {}, el("a", { href: "#recruitment/search" }, t("styles.sign")))) : null,
      el("p", { class: "soft" }, t("styles.weak_basis"))),
  ];
}

async function matchesView() {
  const matches = await read("matches");
  const counted = matches.played.filter((match) => !match.friendly);
  const mean = (field) => decimal(counted.reduce((sum, match) => sum + (match[field] ?? 0), 0) / counted.length);
  const points = counted.reduce((sum, match) => sum + (match.goals_for > match.goals_against ? 3 : match.goals_for === match.goals_against ? 1 : 0), 0);
  return [
    card(t("matches.competitive"),
      el("p", {}, counted.length
        ? [t("matches.summary", { count: counted.length, points: points / counted.length, xg_for: mean("xg_for"), xg_against: mean("xg_against") }), ...(counted.length < 8 ? [t("matches.few")] : [])].join(" ")
        : t("matches.none_competitive"))),
    later(t("review.title"), "review", ({ matches: latest }) => {
      const shown = latest.filter((match) => match.key_findings.length);
      return shown.length ? shown.map((match, i) => el("details", { class: "verdict", ...(i ? {} : { open: "" }) },
        el("summary", {}, t(match.venue === "home" ? "matches.home" : "matches.away", match), " ", score(match), match.friendly ? `, ${t("common.friendly")}` : ""),
        el("ul", {}, match.key_findings.map((point) => el("li", {}, point))),
        match.player_of_the_match ? el("p", {}, t("review.best", { name: match.player_of_the_match, rating: match.player_of_the_match_rating })) : null)) : el("p", {}, t("review.none"));
    }),
    card(t("matches.all"), matches.played.length ? table([t("matches.opponent"), t("matches.date"), t("matches.competition"), t("matches.result"), "xG", t("matches.shots")],
      [...matches.played].reverse().map((match) => [
        t(match.venue === "home" ? "matches.home" : "matches.away", match), dated(match.date), match.friendly ? t("common.friendly") : show(match.competition),
        by(match.goals_for - match.goals_against, score(match)), by(match.xg_for, `${decimal(match.xg_for)} : ${decimal(match.xg_against)}`), by(match.shots_for, `${show(match.shots_for)} : ${show(match.shots_against)}`)])) : el("p", {}, t("matches.none"))),
  ];
}

function instructed({ players }) {
  const told = players.map((player) => ({ player, all: [...player.in_possession, ...player.out_of_possession] })).filter(({ all }) => all.length);
  const said = (all, byRole) => {
    const found = all.filter((item) => Boolean(item.set_by_role) === byRole).map((item) => texts.instructions.options[item.instruction] || item.instruction);
    return by(found.length, found.length ? el("div", { class: "verdict" }, together(found)) : EMPTY);
  };
  return [
    told.some(({ all }) => all.some((item) => !item.set_by_role)) ? null : el("p", {}, t("instructions.none")),
    told.length ? table([t("common.player"), t("instructions.own"), t("instructions.role")], told.map(({ player, all }) => [
      by(show(player.name), el("span", { class: "who" }, player.id ? nameLink(player) : EMPTY, el("small", {}, position(player.position_in_possession)))), said(all, false), said(all, true)])) : null,
    el("p", { class: "soft" }, t("instructions.basis")),
  ].filter(Boolean);
}

// Who comes on later and for whom, planned before the match. No reasons on a change: it is about the one who comes on.
function changePlan({ changes, without_cover: without, next_match: next, condition_counts: today }, changedEleven) {
  const reason = ({ code, ...given }) => t(["condition", "minutes"].includes(code) ? `workload.reasons.${code}` : `substitutes.reasons.${code}`, given);
  const because = (off, reasons) => t("live.because", { name: off.name, reasons: together(reasons.map(reason)) });
  const change = ({ off, on, reasons }) => el("li", {}, el("strong", {}, t("live.swap", { on: on.name, off: off.name })), ` (${position(off.position)})`, el("br", {}),
    reasons.length ? because(off, reasons) : t("substitutes.to_spare", off), " ",
    on.needs_practice ? t("substitutes.practice", on) : null, " ", on.game_risk ? t("substitutes.risk", on) : null, el("br", {}),
    el("small", {}, off.points === null ? t("substitutes.points_on", { name: on.name, points: Math.round(on.points) }) : t("substitutes.points", { on: on.name, off: off.name, points: Math.round(on.points), instead: Math.round(off.points) })));
  const at = (minute) => {
    const now = changes.filter((one) => one.minute === minute);
    return now.length ? el("div", {}, el("h4", {}, t("substitutes.around", { minute })), el("ul", {}, now.map(change))) : null;
  };
  return [
    el("h3", {}, t("substitutes.title")),
    el("p", {}, next ? t(next.short ? "substitutes.next_short" : "substitutes.next", { opponent: next.opponent, date: day(next.date), count: next.days }) : t("substitutes.next_unknown")),
    changes.length ? el("div", { class: "grid two changeplan" }, at(60), at(75)) : el("p", {}, t("substitutes.nothing")),
    without.length ? el("ul", {}, without.map(({ off, reasons }) => el("li", {}, because(off, reasons), " ", t("substitutes.nobody")))) : null,
    changedEleven && changes.length ? el("p", {}, t("substitutes.from_eleven")) : null,
    el("p", { class: "soft" }, today ? null : [t("substitutes.condition_later"), " "], t("substitutes.basis")),
  ];
}

// The eleven against the next opponent: what the scouts' report asks for, who should play, and why.
function matchup(found) {
  const points = (value) => (typeof value === "number" ? Math.round(value) : null);
  const reason = ({ kind, topic, attributes, ...given }) => (kind !== "topic" ? t(`matchup.${kind}`, given)
    : [t(`matchup.topics.${topic}.finding`).replace(/\.$/, ""), ": ", ...attributes.flatMap((one, i) => [i ? ", " : null, skill(one), ` ${"instead" in one ? t("matchup.better", one) : one.value}`]), "."]);
  const why = (place) => {
    const { instead_of: before, moved_from: from } = place;
    const lines = [
      before?.out ? t(`matchup.out_${before.out}`, before) : null,
      from ? t("matchup.moved", { position: position(from) }) : null,
      ...place.reasons.map(reason)].filter(Boolean);
    if (!lines.length) lines.push(t(!place.id ? "matchup.nobody" : place.changed ? "matchup.together" : "matchup.stays"));
    return el("ul", { class: "why" }, lines.map((line) => el("li", {}, line)));
  };
  const other = (player) => (player?.id ? by(player.total, el("span", { class: "who" }, nameLink(player), el("small", {}, player.total === null ? t("matchup.not_here") : t("matchup.points", { points: points(player.total) })))) : EMPTY);
  const changed = found.lineup.filter((place) => place.changed);
  const swaps = changed.map((place) => t("matchup.swap", { player: place.name, position: position(place.position_in_possession), instead: place.instead_of.name || t("common.vacant") }));
  const shapes = found.formations_against_them;
  const topics = found.topics.map(({ topic, evidence }) => el("li", {}, el("strong", {}, t(`matchup.topics.${topic}.finding`)), " ", t(`matchup.topics.${topic}.answer`),
    el("details", {}, el("summary", {}, t("matchup.evidence")), evidence.map(({ kind, text }) => el("p", { class: "soft" }, kind === "style" ? t("opponent.style", { style: text }) : kind === "formation" ? t("opponent.formation", { formation: text }) : text)))));
  return [
    el("p", {}, el("strong", {}, changed.length ? t("matchup.changes", { count: changed.length, opponent: found.opponent }) : t("matchup.fits", found))),
    changed.length ? el("ul", {}, swaps.map((swap) => el("li", {}, swap))) : null,
    changed.length && found.average !== null ? el("p", {}, t("matchup.average", { then: found.average, now: found.average_now })) : null,
    el("div", { class: "columns" },
      el("div", {}, pitch(found)),
      el("div", {}, el("h3", {}, t("matchup.matters")), topics.length ? el("ul", { class: "topics" }, topics) : el("p", {}, t("matchup.no_topics")))),
    el("h3", {}, t("matchup.who_and_why")),
    table([t("squad.position"), t("common.player"), t("matchup.value"), t("matchup.why"), ...(changed.length ? [t("matchup.before")] : []), t("matchup.next")], found.lineup.map((place) => [
      el("span", { class: `spot ${line(place.position_in_possession)}` }, position(place.position_in_possession)),
      place.id ? el("span", { class: "who" }, nameLink(place), place.changed ? el("small", { class: "good" }, t("matchup.new")) : null) : t("eleven.nobody"),
      by(place.total, show(points(place.total))), why(place), ...(changed.length ? [place.changed ? other(place.instead_of) : EMPTY] : []), other(place.next_in_line)])),
    ...changePlan(found.substitutions, changed.length > 0),
    found.left_out.length ? el("p", {}, t("matchup.left_out", { players: together(found.left_out.map((player) => `${player.name} (${t(`common.${player.reason}`)})`)) })) : null,
    shapes ? el("p", {}, shapes.own ? t("matchup.own_shape", shapes.own) : null, " ", shapes.best.formation === shapes.own?.formation ? null : t("matchup.best_shape", shapes.best)) : null,
    el("p", { class: "soft" }, t("matchup.basis")),
  ].filter(Boolean);
}

const OUT = ["injured", "banned", "international", "trial", "ineligible"];
const PLAN_TAGS = { start: "good", early: "fair", rest: "low", comes_on: "good" };
// Who plays and who rests over the next matches: first everything at a glance, then each match with its reasons.
function rotationPlan({ matches, players, calm, unreadable, guide }) {
  const names = (people) => together(people.map((player) => player.name));
  const because = (reasons) => together(reasons.map(({ code, ...given }) => t(`rotation.reasons.${code}`, given)));
  const talent = (player) => (player.talent ? ` (${t("rotation.talent")})` : "");
  const forced = (match) => match.rests.filter((one) => one.reasons.every(({ code }) => code !== "talent"));
  const wish = (one) => one.reasons.some(({ code }) => code === "talent");
  const short = (value) => new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString(texts.locale, { day: "numeric", month: "numeric" });
  const summary = (match) => el("li", {}, el("strong", {}, t("rotation.summary", { date: day(match.date), opponent: match.opponent })), " ",
    forced(match).length ? t("rotation.rest_now", { players: names(forced(match)) }) : calm ? null : t("rotation.nobody"), " ",
    match.early.length ? [t("rotation.early_now", { players: names(match.early) }), " "] : null, match.avoid.length ? t("rotation.avoid_now", { players: names(match.avoid) }) : null);
  const cell = ({ plan, minutes_before: minutes }) => by(["start", "early", "comes_on", "rest", "bench"].indexOf(plan), el("span", { class: "who" },
    el("span", { class: PLAN_TAGS[plan] ? `tag ${PLAN_TAGS[plan]}` : "soft" }, t(`rotation.plans.${plan}`)), el("small", {}, t("rotation.minutes", { count: minutes }))));
  const swap = ({ instead: on, reasons, ...off }) => el("li", {}, on ? [el("strong", {}, t("rotation.swap", { on: on.name, off: off.name })), talent(on)] : el("strong", {}, off.name), ` (${position(off.position)})`, el("br", {}),
    wish({ reasons }) ? t("rotation.for_talent", { reasons: because(reasons) }) : t("rotation.because", { name: off.name, reasons: because(reasons) }),
    on && on.points !== null && off.points !== null ? [el("br", {}), el("small", {}, t("rotation.points", { on: on.name, points: on.points, off: off.name, instead: off.points }))] : null);
  const relieved = (one) => el("li", {}, el("strong", {}, one.name), ` (${position(one.position)}), `,
    one.minute === null ? t("rotation.no_cover") : one.on ? t("rotation.early_for", { minute: one.minute, on: one.on.name }) : t("rotation.early", { minute: one.minute }), el("br", {}), t("rotation.because", { name: one.name, reasons: because(one.reasons) }));
  const absent = (match, ...kinds) => match.out.filter((one) => kinds.includes(one.reason));
  const one = (match, i) => card(t("rotation.match", { date: day(match.date), opponent: match.opponent }),
    el("p", {}, [t(match.venue === "home" ? "rotation.home" : "rotation.away"), match.competition, match.days === null ? null : t("rotation.days", { count: match.days })].filter(Boolean).join(", "), el("br", {}),
      el("small", {}, t(`rotation.importance.${match.importance.why}`))),
    i ? null : el("p", {}, t("rotation.first"), " ", el("a", { href: "#tactics/opponent" }, t("rotation.to_opponent"))),
    match.rests.length ? el("ul", { class: "swaps" }, match.rests.map(swap)) : el("p", {}, t("rotation.nobody")),
    match.early.length ? [el("h3", {}, t("rotation.early_title")), el("ul", { class: "swaps" }, match.early.map(relieved))] : null,
    match.avoid.length ? [el("h3", {}, t("rotation.avoid")), el("ul", { class: "swaps" }, match.avoid.map((player) => el("li", {}, t("rotation.because", { name: player.name, reasons: because(player.reasons) }))))] : null,
    match.worn_too.length ? el("p", {}, t("rotation.worn_too", { players: names(match.worn_too) })) : null,
    match.back.length ? el("p", {}, t("rotation.back", { players: names(match.back) })) : null,
    absent(match, "maybe_back").length ? el("p", {}, t("rotation.maybe_back", { players: names(absent(match, "maybe_back")) })) : null,
    absent(match, ...OUT).length ? el("p", { class: "soft" }, t("rotation.out", { players: together(absent(match, ...OUT).map((player) => `${player.name} (${t(`common.${player.reason}`)})`)) })) : null,
    el("details", {}, el("summary", {}, t("rotation.lineup")), table([t("squad.position"), t("common.player"), t("rotation.points_head")], match.lineup.map((place) => [
      el("span", { class: `spot ${line(place.position)}` }, position(place.position)), place.id ? el("span", {}, nameLink(place), talent(place)) : t("eleven.nobody"), show(place.points)]))));
  const waiting = players.filter((player) => player.talent && !player.plans.some(({ plan }) => ["start", "early", "comes_on"].includes(plan)));
  return [
    card(t("rotation.title"),
      matches.length > 1 ? null : el("p", {}, t("rotation.only_next")),
      calm ? el("p", {}, el("strong", {}, `${t("rotation.calm")}.`), " ", t("rotation.calm_why", calm), " ", matches.some((match) => match.rests.length) ? null : t("rotation.calm_same")) : null,
      el("ul", { class: "brief" }, matches.filter((match) => !calm || match.early.length || match.avoid.length).map(summary)),
      unreadable.map((what) => el("p", {}, t(`rotation.unreadable.${what}`))),
      table([t("common.player"), ...matches.map((match) => `${short(match.date)} ${match.opponent}`)], players.map((player) => [
        by(player.name, el("span", { class: "who" }, nameLink(player), player.talent ? el("small", {}, t("rotation.talent")) : null)), ...player.plans.map(cell)])),
      el("p", { class: "soft" }, t("rotation.minutes_note")),
      waiting.length ? el("p", {}, t("rotation.waiting", { players: names(waiting) })) : null),
    el("div", { class: "grid two" }, matches.map(one)),
    card(null, el("p", { class: "soft" }, t("rotation.basis", guide)), el("p", { class: "soft" }, t("rotation.limits")), askButton(t("rotation.ask"), t("rotation.question"))),
  ];
}

// Works out a lot, so it says meanwhile what it is doing.
function rotationView() {
  const body = el("div", {}, el("p", { class: "loading", role: "status" }, t("rotation.loading")));
  read("rotation").then((found) => body.replaceChildren(...rotationPlan(found)), (error) => body.replaceChildren(card(t("rotation.title"), el("p", {}, t("common.unreadable", { error: error.message })))));
  return [body];
}

async function opponentView() {
  const report = await read("opponent");
  const points = (texts) => el("ul", {}, texts.map((text) => el("li", {}, text)));
  const list = (key) => (report[key].length ? card(t(`opponent.${key}`), points(report[key].slice(0, 8)),
    report[key].length > 8 ? el("details", { class: "verdict" }, el("summary", {}, t("opponent.more", { count: report[key].length - 8 })), points(report[key].slice(8))) : null) : null);
  const used = (phase) => [el("h3", {}, t(`common.${phase}`)), table([t("opponent.formation_head"), t("opponent.minutes"), t("opponent.share"), t("opponent.chances")],
    report.formations.used[phase].map((line) => [show(line.formation), line.minutes, by(line.share, t("common.percent", { value: decimal(line.share) })), line.chances]))];
  return [
    card(t(`opponent.title_${report.venue}`, report),
      el("p", {}, t("opponent.when", { date: day(report.date), competition: show(report.competition) })),
      report.assessment ? el("p", {}, report.assessment) : null,
      report.key_player ? el("p", {}, t("opponent.key_player", { name: report.key_player })) : null,
      askButton(t("opponent.ask"), t("opponent.question"))),
    later(t("matchup.title"), "matchup", matchup, [], t("matchup.loading")),
    el("div", { class: "grid two" },
      card(t("opponent.expects"),
        report.expected_formation ? el("p", {}, t("opponent.formation", { formation: report.expected_formation })) : null,
        report.expected_style ? el("p", {}, t("opponent.style", { style: report.expected_style })) : null,
        report.expected_style_means ? el("p", {}, report.expected_style_means) : null,
        report.expected_approach ? el("p", {}, report.expected_approach) : null),
      card(t("opponent.used"), ...["in_possession", "out_of_possession"].filter((phase) => report.formations.used[phase].length).flatMap(used))),
    report.weaknesses.length || report.strengths.length ? el("div", { class: "grid two" }, list("weaknesses"), list("strengths")) : el("p", {}, t("opponent.no_points")),
    el("p", { class: "soft" }, report.report_by ? t("opponent.by", { name: report.report_by }) : t("opponent.basis")),
  ];
}

const LIVE_STATS = ["xg", "shots", "shots_on_target", "long_shots", "possession", "pass_completion", "final_third_passes", "corners", "crosses", "crosses_completed", "tackles_won_percent", "headers_won_percent", "fouls", "yellow_cards", "red_cards"];
const PERCENT = new Set(["possession", "pass_completion", "tackles_won_percent", "headers_won_percent"]);
// The co-trainer's own rules of thumb. The server says what and why in keys and numbers, the words are the page's.
function liveSuggestions(found) {
  const quote = (staff) => t("live.staff_said", { minute: staff.minute, text: staff.suggestion });
  const line = (...parts) => [el("br", {}), el("small", {}, parts.filter(Boolean).join(" "))];
  const player = ({ off, on, reasons, staff, as_planned }) => el("li", {},
    el("strong", {}, on ? t("live.swap", { on: on.name, off: off.name }) : t("live.take_off", { off: off.name })), ` (${position(off.position_in_possession)})`, el("br", {}),
    t("live.because", { name: off.name, reasons: together(reasons.map((reason) => t(`live.why.${reason}`, off))) }), " ",
    on ? t(on.stars === null ? "live.fresh" : "live.fresh_stars", on) : t("live.nobody"), as_planned ? ` ${t("live.as_planned")}` : null,
    staff ? line(quote(staff), staff.instead ? t(`live.why_not.${staff.why}`, { name: staff.instead, on: on ? on.name : null }) : null) : null);
  const option = (menu, key) => (menu === "mentality" ? key : t(`live.menus.${menu}.${key}`));
  const change = ({ menu, phase, now, to }) => el("li", {}, el("strong", {}, `${t(`live.menus.${menu}.name`)}: `),
    menu === "mentality" ? t(`live.menus.mentality.${to}`, { now }) : `${option(menu, now)} → ${option(menu, to)}`, phase ? el("small", {}, ` ${t(`live.${phase}`)}`) : null);
  const situation = ({ reason, numbers, changes, staff }) => el("div", { class: "notes" }, el("p", {}, t(`live.situations.${reason}`, numbers)),
    el("ul", {}, changes.map(change)), staff ? el("p", { class: "soft" }, quote(staff), " ", staff.opposite ? t("live.opposite") : "") : null);
  const nothing = !found.substitutions.length && !found.instructions.length;
  return card(t("live.suggestions"),
    nothing ? el("p", {}, t(`live.states.${found.state}`)) : null,
    found.state === "over" ? el("p", {}, el("a", { href: "#matchday/analysis" }, t("live.to_analysis"))) : null,
    found.substitutions.length ? [el("h3", {}, t("live.substitutions")), el("ul", {}, found.substitutions.map(player))] : null,
    found.instructions.length ? [el("h3", {}, t("live.instructions")), found.instructions.map(situation)] : null,
    found.no_changes && found.state === "ready" ? el("p", { class: "soft" }, t(`live.no_changes_left.${found.no_changes}`, found)) : null,
    found.unread.map((part) => el("p", { class: "soft" }, t(`live.unread.${part}`))),
    el("p", { class: "soft notes" }, t("live.suggestions_basis")));
}

function liveSections(now) {
  if (!now.running) return { score: [el("h2", {}, t("nav.live")), el("p", {}, t("live.none"))] };
  const stat = (key, value) => (PERCENT.has(key) ? t("common.percent", { value: decimal(value) }) : decimal(value));
  // Under 70 the legs get heavy; the staff starts to speak up around there.
  const condition = (value) => by(value, el("span", value === null ? {} : { class: value < 70 ? "tag low" : value < 80 ? "tag fair" : "" }, value === null ? EMPTY : t("common.percent", { value })));
  const minutes = (player) => [player.came_on ? t("live.on", { minute: player.came_on }) : null, player.came_off ? t("live.off", { minute: player.came_off }) : null, player.yellow_card ? t("live.yellow") : null, player.red_card ? t("live.red") : null].filter(Boolean).join(", ");
  const people = (players) => table([t("common.player"), t("live.condition"), t("live.rating"), t("live.goals"), t("live.assists"), "xG", t("live.shots_on"), t("live.key_passes"), t("live.passes"), t("live.tackles")], players.map((player) => [
    by(show(player.name), el("span", { class: "who" }, el("span", {}, show(player.name)), el("small", {}, [player.position_in_possession ? position(player.position_in_possession) : null, minutes(player)].filter(Boolean).join(", ")))),
    condition(player.condition), by(player.rating, decimal(player.rating)), player.goals, player.assists, by(player.xg, decimal(player.xg)), by(player.shots, `${show(player.shots)} (${show(player.shots_on_target)})`), player.key_passes,
    by(player.pass_completion, player.passes_attempted ? t("common.percent", { value: player.pass_completion }) : EMPTY), by(player.tackles_completed, `${show(player.tackles_completed)}/${show(player.tackles_attempted)}`)]));
  return {
    score: [el("h2", {}, t(`live.title_${now.venue}`, now)),
      el("p", {}, score(now), " ", t(`live.${now.period === "HalfTime" ? "half_time" : "minute"}`, { time: now.time }), ", ", show(now.competition)),
      now.events.length ? el("ul", { class: "people" }, now.events.map((event) => el("li", {}, el("strong", {}, show(event.player)), el("span", {}, show(event.minute)),
        el("small", {}, [t(`live.events.${event.event}`), event.assist ? t("live.assist", { name: event.assist }) : null, event.own_player ? null : show(now.opponent)].filter(Boolean).join(", "))))) : null,
      now.summary ? el("p", {}, now.summary) : null],
    advice: now.advice.length ? card(t("live.advice"), el("ul", {}, now.advice.map((one) => el("li", {}, el("strong", {}, one.suggestion), el("br", {}), t("live.said", { minute: one.minute, text: show(one.text) }))))) : null,
    suggestions: liveSuggestions(now.suggestions),
    numbers: card(t("live.numbers"), table([t("live.number"), show(now.team), show(now.opponent)], LIVE_STATS.map((key) => [t(`live.stats.${key}`), stat(key, now.team_stats[key]), stat(key, now.opponent_stats[key])]))),
    players: card(t("live.players"), now.formations.in_possession ? el("p", { class: "soft" }, t("live.formations", { with: now.formations.in_possession, without: show(now.formations.out_of_possession) })) : null, people(now.players)),
    bench: card(t("live.bench"), table([t("common.player"), t("live.condition")], now.bench.map((player) => [show(player.name), condition(player.condition)])), now.taken_off.length ? [el("h3", {}, t("live.taken_off")), people(now.taken_off)] : null),
  };
}

async function analysisView() {
  const place = el("div", {});
  const pick = el("select", { onchange: () => fill(pick.value) });
  const fill = async (index) => {
    place.replaceChildren(el("p", { class: "loading" }, t("common.loading")));
    const found = await read(`analysis?match=${index}`).catch((error) => ({ error }));
    if (pick.value === String(index)) place.replaceChildren(...(found.error ? [card(null, el("p", {}, t("common.unreadable", { error: found.error.message })))] : analysisCards(found)));
  };
  const latest = await read("analysis");
  if (!latest.match) return [card(t("nav.analysis"), el("p", {}, t("analysis.none")))];
  pick.append(...latest.played.map((match) => el("option", { value: match.match_index },
    `${t(match.venue === "home" ? "matches.home" : "matches.away", match)} ${match.goals_for}:${match.goals_against}, ${day(match.date)}`)));
  place.replaceChildren(...analysisCards(latest));
  return [card(null, el("div", { class: "choices" }, el("label", {}, t("analysis.pick"), pick))), place];
}

function analysisCards(found) {
  const { match, advice, tally } = found;
  const points = (kind) => card(t(`analysis.${kind}`), found[kind].length ? el("ul", {}, found[kind].map(({ topic, numbers }) => el("li", {}, t(`analysis.topics.${topic}`, numbers))))
    : el("p", {}, t(`analysis.nothing_${kind}`)));
  const number = (name, value) => by(value, value === null ? EMPTY : PERCENT.has(name) ? t("common.percent", { value: decimal(value) }) : decimal(value));
  const heads = [t("live.number"), t("analysis.you"), show(match.opponent)];
  const numbers = found.usual_matches
    ? table([...heads, ...[t("analysis.you"), t("matches.opponent")].map((name) => t("analysis.usual", { name }))], found.numbers.map((one) => [t(`live.stats.${one.number}`), ...["for", "against", "usual_for", "usual_against"].map((key) => number(one.number, one[key]))]))
    : table(heads, found.numbers.map((one) => [t(`live.stats.${one.number}`), number(one.number, one.for), number(one.number, one.against)]));
  const people = (kind) => (found.players[kind].length ? el("div", {}, el("h3", {}, t(`analysis.${kind}`)), el("ul", { class: "people" }, found.players[kind].map((player) => el("li", {},
    el("strong", {}, show(player.name)), el("span", {}, decimal(player.rating)), el("small", {}, [player.goals ? `${t("live.goals")}: ${player.goals}` : null, player.assists ? `${t("live.assists")}: ${player.assists}` : null].filter(Boolean).join(", ")))))) : null);
  return [
    card(t(match.venue === "home" ? "matches.home" : "matches.away", match), el("p", {}, score(match), " ", day(match.date), ", ", match.friendly ? t("common.friendly") : show(match.competition)),
      found.deserved ? el("p", {}, t(`analysis.deserved.${found.deserved}`)) : null,
      match.player_of_the_match ? el("p", {}, t("analysis.best_player", { name: match.player_of_the_match, rating: match.player_of_the_match_rating })) : null,
      match.key_findings.length ? el("details", {}, el("summary", {}, t("review.title")), el("ul", {}, match.key_findings.map((point) => el("li", {}, point)))) : null,
      el("p", { class: "soft notes" }, t("analysis.basis"))),
    el("div", { class: "grid two" }, points("worked"), points("failed")),
    card(t("analysis.advice"), advice ? [el("p", { class: "soft" }, t("analysis.watched", advice)), advice.items.length ? adviceTable(advice.items) : el("p", {}, t("analysis.no_advice"))] : el("p", {}, t("analysis.not_watched")),
      el("p", { class: "soft notes" }, t("analysis.advice_basis"))),
    tally.matches ? card(t("analysis.tally"), el("p", {}, t("analysis.tally_matches", { count: tally.matches }), " ", tally.matches < 10 ? t("analysis.tally_few") : ""),
      table([t("analysis.what"), ...["better", "same", "worse"].map((key) => t(`analysis.${key}`))], ["staff", "own"].flatMap((from) => ["followed", "ignored"].map((way) => [
        t(`analysis.tally_${way}`, { by: t(`analysis.by.${from}`) }), ...["better", "same", "worse"].map((key) => by(tally[from][way][key], show(tally[from][way][key])))])))) : null,
    card(t("analysis.numbers"), numbers, el("p", { class: "soft" }, found.usual_matches ? t("analysis.usual_basis", { count: found.usual_matches }) : t("analysis.no_usual"))),
    card(t("analysis.players"), el("div", { class: "grid two" }, people("best"), people("weak"), people("substitutes"))),
  ].filter(Boolean);
}

function adviceTable(items) {
  const wanted = ({ menu, from, to, on, off }) => (menu === "mentality" ? `${t("live.menus.mentality.name")}: ${t(`live.menus.mentality.${to}`, { now: from })}`
    : menu ? `${t(`live.menus.${menu}.name`)}: ${t(`live.menus.${menu}.${from}`)} → ${t(`live.menus.${menu}.${to}`)}` : t("analysis.swap", { on, off }));
  const span = (part) => by(part ? part.per_half_hour : null, part ? t("analysis.span", part) : EMPTY);
  const colour = { better: "good", worse: "low" };
  return table(["minute", "who", "what", "done", "before", "after", "result"].map((key) => t(`analysis.${key}`)), items.map((one) => [
    by(one.minute, show(one.minute)), t(`analysis.by.${one.by}`), el("div", { class: "verdict" }, one.text || wanted(one.detail)),
    t(`analysis.followed.${one.followed === null ? "unknown" : one.followed ? "yes" : "no"}`), span(one.effect?.before), span(one.effect?.after),
    el("div", { class: `verdict ${colour[one.verdict] || ""}` }, one.verdict === "unknown" ? t("analysis.verdicts.unknown") : t(`analysis.verdicts.${one.aim}.${one.followed ? "followed" : "ignored"}.${one.verdict}`))]));
}

// Puts new content in place of the old without moving what one looks at: what says the same stays untouched, and the
// focused button and sideways scrolling carry over.
function renew(box, content) {
  const next = el("div", {}, content);
  if ([...next.childNodes].map((node) => node.outerHTML).join() === [...box.childNodes].map((node) => node.outerHTML).join()) return;
  const focused = [...box.querySelectorAll("button")].indexOf(document.activeElement);
  const aside = [...box.querySelectorAll(".scroll")].map((node) => node.scrollLeft);
  box.replaceChildren(...next.childNodes);
  box.querySelectorAll(".scroll").forEach((node, i) => { node.scrollLeft = aside[i] || 0; });
  if (focused >= 0) box.querySelectorAll("button")[focused]?.focus({ preventScroll: true });
}

// One reading asks the game about fifteen things in turn. The pause after it is at least this long, and twice as long as
// the reading took, so the match gets most of the time to itself.
const LIVE_PAUSE = 15_000;
let liveAgain = null; // reads again if that is wanted and the page can be seen
document.addEventListener("visibilitychange", () => liveAgain?.());
async function liveView() {
  const mine = drawing;
  const first = await read("live");
  const boxes = Object.fromEntries(["score", "suggestions", "advice", "numbers", "players", "bench"].map((name) => [name, el("div", {})]));
  const fill = (now) => {
    const sections = liveSections(now);
    // The section at the top of the window stays where it is, whatever grows or shrinks above it.
    const anchor = Object.values(boxes).find((box) => box.getBoundingClientRect().bottom > 0);
    const before = anchor?.getBoundingClientRect().top;
    for (const [name, box] of Object.entries(boxes)) renew(box, sections[name]);
    if (anchor && scrollY > 0) scrollBy({ top: anchor.getBoundingClientRect().top - before, behavior: "instant" });
  };
  const note = el("small", {});
  const say = (key) => { note.textContent = t(key, { time: new Date().toLocaleTimeString(texts.locale) }); };
  let timer, due = Date.now() + LIVE_PAUSE, reading = false;
  // Only while this very view is on the page: any other drawing ends it.
  const plan = () => {
    clearTimeout(timer);
    if (mine === drawing && auto.checked && !reading && !document.hidden) timer = setTimeout(renewAll, Math.max(0, due - Date.now()));
  };
  const renewAll = async () => {
    if (mine !== drawing || reading) return;
    reading = true;
    clearTimeout(timer);
    note.textContent = t("live.reading");
    const start = Date.now();
    outdate("live");
    // After a failure the last numbers stay, with a word that they are old.
    const now = await read("live").catch(() => null);
    reading = false;
    if (mine !== drawing) return;
    if (now) fill(now);
    say(now ? "live.read_at" : "live.failed");
    due = Date.now() + Math.max(LIVE_PAUSE, 2 * (Date.now() - start));
    plan();
  };
  const auto = el("input", { type: "checkbox", onchange: () => {
    try { localStorage.setItem("live-auto", auto.checked); } catch { /* then it lasts until the section is left */ }
    if (auto.checked) due = Date.now();
    plan();
  } });
  try { auto.checked = localStorage.getItem("live-auto") === "true"; } catch { /* see above */ }
  fill(first);
  say("live.read_at");
  if (mine === drawing) { liveAgain = plan; plan(); }
  return [el("section", { class: "card" }, boxes.score, el("div", { class: "renew" }, el("button", { type: "button", onclick: renewAll }, t("live.again")),
    el("label", { class: "check" }, auto, t("live.auto")), note)), boxes.suggestions, boxes.advice, boxes.numbers, boxes.players, boxes.bench];
}

const patchesView = async () => [later(t("matches.patches"), "patches", patchView)];

function week(plan) {
  return el("div", { class: "scroll" }, el("ol", { class: "week" }, plan.days.map((entry) => el("li", { class: entry.today ? "today" : entry.passed ? "passed" : "" },
    el("strong", {}, entry.today ? t("training.today") : weekday(entry.date)),
    entry.match ? el("span", { class: "match" }, entry.match.opponent ? t("training.match_against", entry.match) : t("training.match")) : null,
    entry.sessions.map((name) => el("span", { class: ["Pause", "Rest"].includes(name) ? "rest" : "" }, show(name)))))));
}

const LEVELS = { rest: "low", ease: "low", watch: "fair", match_practice: "fair" };
const loadReasons = (player) => player.reasons.map((reason) => t(`workload.reasons.${reason.code}`, reason)).join(". ");
const noticed = (player) => el("li", {}, nameLink(player),
  el("span", { class: `tag ${LEVELS[player.level]}` }, term("levels", player.level)),
  el("small", {}, `${loadReasons(player)}. ${t(`workload.advice.${player.half_intensity ? "half_intensity" : player.level}`)}`));

function workloadView(check) {
  const { many_minutes: minutes, tired, rusty, short_break_days: days } = check.limits;
  const short = check.breaks.filter((entry) => entry.short);
  return [
    check.players.length ? el("ul", { class: "people" }, check.players.map(noticed)) : el("p", {}, t("workload.nobody")),
    el("h3", {}, t("workload.breaks")),
    el("p", {}, short.length ? short.map((entry) => t("workload.short_break", { opponent: entry.opponent, date: day(entry.to), count: entry.days })).join(" ") : t("workload.enough")),
    el("h3", {}, t("workload.plan")),
    check.plan === null ? el("p", {}, t("workload.plan_unknown"))
      : check.plan.length ? el("ul", { class: "people" }, check.plan.map((entry) => el("li", {}, el("strong", {}, t(`workload.problems.${entry.problem}`)), el("span", {}, day(entry.date)), el("small", {}, `${t("workload.planned", { sessions: entry.sessions.join(", ") })} ${t(`workload.remedies.${entry.problem}`)}`))))
        : el("p", {}, t("workload.plan_fine")),
    el("p", { class: "soft" }, t("workload.limits", { minutes, tired, rusty, days })),
  ];
}

const touched = ({ instruction, name, position: place }) => (instruction ? t(`patches.instructions.${instruction}`) : `${name || t("common.vacant")} (${position(place)})`);

function patchView(check) {
  const latest = check.checked[0];
  // These texts come from the server, which may not have the page's language yet.
  const own = (words) => words[document.documentElement.lang] || words.en;
  const item = (entry) => el("li", {},
    el("strong", {}, own(entry.change)), el("span", {}, t("patches.patch", entry)),
    el("small", {}, t("patches.touches", { what: entry.touches.map(touched).join(", ") })),
    el("small", {}, t("patches.view", { text: own(entry.check) })));
  const [open, fine] = ["check", "helps"].map((effect) => check.changes.filter((entry) => entry.effect === effect));
  return [
    check.newer_than_known ? el("p", {}, t("patches.unknown", { version: check.game_version, latest: latest.version })) : null,
    open.length ? el("h3", {}, t("patches.check")) : null, open.length ? el("ul", { class: "people" }, open.map(item)) : null,
    fine.length ? el("h3", {}, t("patches.helps")) : null, fine.length ? el("ul", { class: "people" }, fine.map(item)) : null,
    check.changes.length ? null : el("p", {}, t("patches.none")),
    el("p", { class: "soft" }, t("patches.sources"),
      check.checked.flatMap((entry, i) => [i ? ", " : "", el("a", { href: entry.source, target: "_blank", rel: "noopener noreferrer" }, t("patches.source", { version: entry.version, date: day(entry.date) }))]), "."),
  ].filter(Boolean);
}

async function trainingView() {
  const training = await read("training");
  return [
    training.weeks.map((entry, i) => card(t(i ? "training.next_week" : "training.this_week"), week(entry))),
    later(t("training.check"), "workload", workloadView),
  ];
}

const SESSION_KINDS = {
  tactical: ["in_possession_shape", "passing_style", "build_up", "chance_creation", "out_of_possession_shape", "line_of_engagement", "pressing_intensity", "pressing_trap"],
  preparation: ["ball_progression", "final_third", "defensive_block", "defensive_positioning", "corners", "free_kicks", "penalties"],
  development: ["individual_development", "attacking_ball_work", "defensive_ball_work", "possession_ball_work"],
  physical: ["rest", "recovery", "light_conditioning", "conditioning"],
  together: ["team_bonding"],
};
const kindOf = (session) => Object.keys(SESSION_KINDS).find((kind) => SESSION_KINDS[kind].includes(session));
const sessionName = (session) => term("sessions", session);
const shortDay = (value) => new Date(`${value}T12:00:00`).toLocaleDateString(texts.locale, { day: "numeric", month: "numeric" });

function plannedDay({ date, match, sessions }) {
  return el("li", {}, el("strong", {}, weekday(date, "short"), " ", el("small", {}, shortDay(date))),
    match ? el("span", { class: "session match" }, match.opponent || t("plan.assumed"), match.opponent ? el("small", {}, t(`plan.${match.venue}`)) : null)
      : sessions.map((session) => el("span", { class: `session ${session === "rest" ? "free" : kindOf(session)}` }, sessionName(session))));
}

function weakArea(area) {
  const held = area.held_back_by.map((player) => t("plan.lowest", player));
  return el("li", {}, el("strong", {}, sessionName(area.session)),
    el("span", { class: `tag ${area.left_out ? "fair" : "low"}` }, area.learned === null ? `Ø ${decimal(area.average)}` : t("plan.learned", { value: area.learned })),
    el("small", {}, `${t(area.left_out ? "plan.left_out" : "plan.more")}${held.length ? ` ${t("plan.held_back", { players: together(held) })}` : ""}`));
}

async function trainingPlanView() {
  const plan = await read("training-plan");
  const weak = plan.areas.filter((area) => area.weak);
  return [
    card(t("plan.title"),
      el("p", { class: "kinds" }, Object.keys(SESSION_KINDS).map((kind) => el("span", { class: `kind ${kind}` }, t(`plan.${kind}`)))),
      ...plan.weeks.flatMap((entry) => [
        el("h3", {}, t("plan.week", { number: entry.number, date: shortDay(entry.starts) }), entry.same_as ? el("small", { class: "soft" }, ` ${t("plan.same", { number: entry.same_as })}`) : null),
        el("div", { class: "scroll" }, el("ol", { class: "week plan" }, entry.days.map(plannedDay))),
        entry.match_assumed ? el("p", { class: "soft" }, t("plan.no_fixture")) : null,
      ]),
      el("p", { class: "soft" }, t("plan.by_hand")),
      el("p", { class: "soft" }, t("plan.greyed_out"))),
    card(t("plan.why"),
      weak.length ? el("ul", { class: "people" }, weak.map(weakArea)) : el("p", {}, t("plan.no_weakness")),
      el("p", {}, t(`plan.${plan.style}`), " ", t(plan.pressing ? "plan.pressing" : "plan.no_pressing")),
      plan.low_stamina ? el("p", {}, t("plan.unfit", { value: decimal(plan.stamina) })) : null,
      el("p", { class: "soft" }, t(plan.basis === "learned" ? "plan.basis_learned" : "plan.basis"))),
  ];
}

async function individualView() {
  const training = await read("training");
  const rated = [...training.players].sort((a, b) => (a.training_rating ?? 99) - (b.training_rating ?? 99));
  return [
    card(t("training.players"),
      table([t("common.player"), ...["rating", "workload", "intensity", "role", "focus"].map((name) => t(`training.${name}`))], rated.map((player) => [
        nameLink(player), by(player.training_rating, trainingMark(player.training_rating)), show(player.workload), show(player.intensity), show(player.role_in_possession), show(player.additional_focus)])),
      askButton(t("training.ask"), t("training.question"))),
  ];
}
const trainingMark = (value) => (typeof value === "number" ? el("b", { class: `mark ${level(value, 7, 6.5)}` }, value.toLocaleString(texts.locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 })) : EMPTY);

const stars = (value) => (typeof value === "number" ? t("lineup.stars", { count: Math.round(value * 10) / 10 }) : t("lineup.no_stars"));
const surname = (player) => show(player && player.name && player.name.replace(/^\S+ /, ""));

// What speaks for a player and against them, compared with who holds the place now.
function compare(option, current) {
  const pro = [], contra = [];
  const weigh = (field, step) => {
    const [ours, theirs] = [option[field], current && current[field]];
    if (typeof ours !== "number" || typeof theirs !== "number" || Math.abs(ours - theirs) < step) return;
    const [mine, yours] = [ours, theirs].map((value) => (field === "stars" ? Math.round(value * 10) / 10 : value));
    (ours > theirs ? pro : contra).push(t(`lineup.than_${field}`, { ours: mine, theirs: yours }));
  };
  weigh("stars", 0.25);
  weigh("sharpness", 10);
  weigh("condition", 5);
  weigh("average_rating", 0.2);
  if (typeof option.morale_value === "number" && current && typeof current.morale_value === "number" && Math.abs(option.morale_value - current.morale_value) >= 4) {
    (option.morale_value > current.morale_value ? pro : contra).push(t("lineup.than_morale", { ours: option.morale, theirs: current.morale }));
  }
  return { pro, contra };
}

const sentence = (text) => text.charAt(0).toLocaleUpperCase(texts.locale) + text.slice(1);

function suggested(place) {
  const [first, ...others] = place.better;
  const { pro, contra } = place.current_available ? compare(first, place.current) : { pro: [t("lineup.unavailable", { player: surname(place.current) }), stars(first.stars)], contra: [] };
  return el("li", {},
    el("span", { class: `spot ${line(place.position)}` }, position(place.position)),
    el("div", {},
      el("strong", {}, t("lineup.instead", { player: first.name, current: place.current && place.current.name })),
      el("small", {}, `${sentence(pro.join(", "))}.${contra.length ? ` ${t("lineup.against", { reasons: contra.join(", ") })}` : ""}`),
      others.length ? el("small", {}, t("lineup.also", { players: others.map((player) => player.name).join(", ") })) : null));
}

function rivals(places) {
  const close = places.filter((place) => !place.better.length && place.on_par.length);
  if (!close.length) return [];
  return [
    el("h3", {}, t("lineup.level")),
    el("ul", { class: "changes" }, close.map((place) => el("li", {},
      el("span", { class: `spot ${line(place.position)}` }, position(place.position)),
      el("div", {},
        el("strong", {}, place.on_par.map((player) => player.name).join(", ")),
        el("small", {}, t("lineup.rotate", { player: place.current.name })))))),
  ];
}

function suggestionList(data) {
  if (data.places.every((place) => !(place.current && place.current.name))) return el("p", {}, t("lineup.no_eleven"));
  const changes = data.places.filter((place) => place.better.length);
  const stuck = data.places.filter((place) => !place.current_available && !place.better.length);
  // The game doesn't rate everyone; saying nothing would look like praise.
  const unrated = data.places.filter((place) => place.current_available && typeof place.current.stars !== "number");
  if (unrated.length === data.places.length) return el("p", {}, t("lineup.no_stars_at_all"));
  const often = new Map();
  for (const place of changes) often.set(place.better[0].name, (often.get(place.better[0].name) || 0) + 1);
  const twice = [...often].filter(([, count]) => count > 1).map(([name]) => name);
  return [
    changes.length ? el("ul", { class: "changes" }, changes.map(suggested)) : stuck.length ? null : el("p", {}, t("lineup.fine")),
    ...rivals(data.places),
    stuck.length ? el("p", {}, t("lineup.stuck", { players: stuck.map((place) => `${show(place.current && place.current.name)} (${position(place.position)})`).join(", ") })) : null,
    unrated.length ? el("p", {}, t("lineup.unrated", { players: unrated.map((place) => place.current.name).join(", ") })) : null,
    twice.length ? el("p", {}, t("lineup.twice", { count: twice.length, players: together(twice) })) : null,
    el("p", { class: "soft" }, t("lineup.basis")),
  ].filter(Boolean);
}

// For answers that keep the game busy for a while: read only when asked for.
function onDemand(label, waiting, name, build, hint = "") {
  const place = el("div", {});
  const load = async () => {
    place.replaceChildren(el("p", { class: "soft" }, waiting));
    try {
      place.replaceChildren(...[build(await read(name))].flat(), button(t("common.again")));
    } catch (error) {
      place.replaceChildren(...(hint ? [el("p", {}, hint)] : []), el("p", { class: hint ? "soft" : "" }, t("common.unreadable", { error: error.message })), button());
    }
  };
  const button = (text = label) => el("p", {}, el("button", { type: "button", onclick: () => { outdate(name); load(); } }, text));
  place.append(button());
  return place;
}

// What to set in the game's own player search for a place in the tactic.
function searchProfiles(found, thin) {
  const missing = Object.keys(found.missing_roles).length ? el("p", {}, t("planning.search_missing")) : null;
  if (!found.profiles.length) return missing || el("p", {}, t("planning.search_none"));
  const key = (name) => (name || "").split(" ")[0];
  const first = Math.max(0, found.profiles.findIndex((profile) => thin.some((entry) => entry.position === key(profile.position_in_possession))));
  const result = el("div", {});
  const wanted = (attribute) => el("li", {},
    attribute.floor === null ? skill(attribute) : t("planning.search_floor", { attribute: skill(attribute), floor: attribute.floor }),
    attribute.phases.length === 1 ? el("small", {}, ` ${t(`planning.search_${attribute.phases[0]}`)}`) : null);
  const draw = () => {
    const profile = found.profiles[Number(select.value)];
    const [keys, useful] = ["key", "useful"].map((kind) => profile.attributes.filter((attribute) => attribute.importance === kind));
    result.replaceChildren(...[
      el("h3", {}, t("planning.search_keys")),
      el("p", {}, t("planning.search_match", { least: profile.match_at_least, count: keys.length })),
      el("ul", { class: "keys" }, keys.map(wanted)),
      useful.length ? el("h3", {}, t("planning.search_useful")) : null,
      useful.length ? el("ul", { class: "keys" }, useful.map(wanted)) : null,
      el("p", { class: "soft" }, profile.based_on.length ? t("planning.search_basis", { players: together(profile.based_on) }) : t("planning.search_no_basis")),
    ].filter(Boolean));
  };
  const select = el("select", { onchange: draw }, found.profiles.map((profile, i) => el("option", { value: i, ...(i === first ? { selected: "" } : {}) },
    `${position(profile.position_in_possession)}, ${t("planning.search_now", { player: show(profile.player) })}`)));
  draw();
  return [missing, el("label", {}, t("planning.search_place"), select), result].filter(Boolean);
}

const thin = (entry) => entry.players.length < entry.wanted;

async function searchView() {
  const depth = await read("planning");
  return [await replacementCard(), card(t("planning.search"), el("p", {}, t("planning.search_intro")), onDemand(t("planning.search_load"), t("planning.search_loading"), "profiles", (found) => searchProfiles(found, depth.positions.filter(thin))))];
}

const starCell = (value) => by(value, typeof value === "number" ? starRow([value, value]) : EMPTY);
const candidate = (player) => el("span", { class: "who" }, show(player.name), el("small", {}, [show(player.positions), player.age ? t("planning.age", { count: player.age }) : null, player.nation].filter(Boolean).join(", ")));

// Below a point the game may quote a whole squad rule.
const firstLine = (text) => show(text && text.split("\n")[0]);

// For each place of the tactic, whom the scouts or the league offer who'd be no worse.
function recommended({ places, missing_roles: missing }) {
  const better = places.filter((place) => place.from_scouts.length || place.from_league.length);
  const offers = better.flatMap((place) => [...place.from_scouts, ...place.from_league]);
  const allOver = offers.length > 1 && offers.every((player) => player.within_transfer_budget === false);
  const none = places.filter((place) => !better.includes(place)).map((place) => position(place.position_in_possession));
  const line = (player, scouted) => [candidate(player), player.club || t("coaching.free"), t(scouted ? "scouting.scouts" : "scouting.league"),
    starCell(scouted ? player.stars_here : player.stars),
    player.key_attributes_met === null ? EMPTY : by(player.key_attributes_met / player.key_attributes, el("span", { class: "who" }, t("planning.count", { have: player.key_attributes_met, wanted: player.key_attributes }),
      player.below.length ? el("small", {}, t("scouting.below", { names: together(player.below) })) : null)),
    by(show(player.value), el("span", { class: "who" }, show(player.value), player.within_transfer_budget === false && !allOver ? el("small", {}, t("scouting.over_budget")) : null))];
  return [
    allOver ? el("p", {}, t("scouting.all_over_budget")) : null,
    ...better.flatMap((place) => [
      el("h3", { class: "place" }, position(place.position_in_possession), " ", el("small", {}, `${t("planning.search_now", { player: show(place.holder) })}, ${stars(place.holder_stars)}`)),
      el("div", { class: "same" }, table([t("common.player"), t("player.club"), t("scouting.source"), t("scouting.stars"), t("scouting.keys"), t("contracts.value")],
        [...place.from_scouts.map((player) => line(player, true)), ...place.from_league.map((player) => line(player, false))]))]),
    none.length ? el("p", {}, t(better.length ? "scouting.none_for" : "scouting.none", { positions: together([...new Set(none)]) })) : null,
    Object.keys(missing).length ? el("p", {}, t("planning.search_missing")) : null,
    el("p", { class: "soft" }, t("scouting.basis")),
  ].filter(Boolean);
}

function scoutedPlayers({ players, scouted_players: count }) {
  if (!players.length) return el("p", {}, t("common.nothing"));
  const verdict = ({ pros, cons }) => (pros.length || cons.length ? el("details", { class: "verdict" }, el("summary", {}, t("scouting.pros_cons", { pros: pros.length, cons: cons.length })),
    el("ul", { class: "verdict" }, pros.map((text) => el("li", { class: "good" }, firstLine(text))), cons.map((text) => el("li", { class: "low" }, firstLine(text))))) : null);
  return [
    count ? el("p", {}, t("scouting.count", { count: players.length, all: count })) : null,
    table([t("common.player"), t("player.club"), t("player.ability"), t("player.potential"), t("contracts.value"), t("scouting.wage"), t("scouting.interest"), t("scouting.verdict")],
      [...players].sort((a, b) => (b.stars || 0) - (a.stars || 0)).map((player) => [candidate(player), player.club || t("coaching.free"), starCell(player.stars), starCell(player.potential_stars), show(player.value),
        show([...new Set(player.wage_demand.filter(Boolean))].join(" – ")), show(player.interest.in_a_transfer), by(show(player.recommendation), el("div", { class: "verdict" }, show(player.recommendation), verdict(player.report)))])),
    el("p", { class: "soft" }, t("scouting.stars_basis")),
  ].filter(Boolean);
}

function assignments({ focuses }) {
  if (!focuses.length) return el("p", {}, t("scouting.no_focuses"));
  return table([t("scouting.focus"), t("scouting.area"), t("scouting.who"), t("scouting.recommended"), t("scouting.advice")], focuses.map((focus) => [
    show(focus.name), show(focus.areas), by(show(focus.scouts), el("div", { class: "verdict" }, show(focus.scouts))), by(focus.recommended.length, focus.recommended.length ? el("div", { class: "verdict" }, together(focus.recommended.map((player) => show(player.name)))) : EMPTY), by(show(focus.advice), el("div", { class: "verdict" }, show(focus.advice)))]));
}

async function scoutingView() {
  return [
    card(t("scouting.helpful"), el("p", {}, t("scouting.intro")), onDemand(t("scouting.load"), t("scouting.loading"), "recommendations", recommended)),
    later(t("scouting.found"), "scouting", scoutedPlayers),
    later(t("scouting.focuses"), "recruitment-focuses", assignments, ["scouting"]),
  ];
}

const hurt = (player) => (!player.injured ? null : player.expected_absence ? t("planning.injured", { time: player.expected_absence }) : t("common.injured"));

// What becomes of each position within two years, and who of the club could step up.
function outlookCard({ positions, unreadable, guide }) {
  const later = (entry) => entry.covered[entry.covered.length - 1];
  const count = (entry, have) => by(have / entry.wanted, el("span", { class: `tag ${have < entry.places ? "low" : have < entry.wanted ? "fair" : "good"}` }, t("planning.count", { have, wanted: entry.wanted })));
  const people = (players, about) => (players.length ? el("ul", { class: "cover" }, players.map((player) => el("li", {}, nameLink(player), about(player).filter(Boolean).map((text) => el("small", {}, text))))) : null);
  const why = (one) => (one.reason === "loan"
    ? [t(one.date ? "outlook.loan" : "outlook.loan_open", { date: day(one.date), name: one.name }), one.buy_option].filter(Boolean).join(", ") : t(`outlook.${one.reason}`, { date: day(one.date), count: one.age }));
  const rising = (player) => [
    [player.ready ? t("outlook.ready", { stars: player.stars }) : t("outlook.growing", { stars: player.stars, expected: player.expected_stars }), t("planning.age", { count: player.age })].join(", "),
    [player.counts_at ? t("outlook.counts_at", { position: position(player.counts_at) }) : null, player.loaned_out ? t("outlook.loaned_out") : null, ...player.leaving.map(why)].filter(Boolean).join(", "), hurt(player)];
  const links = { renew: "#squad/contracts", sign: "#recruitment/search" };
  const step = (name) => el("li", {}, links[name] ? el("a", { href: links[name] }, t(`outlook.steps.${name}`)) : t(`outlook.steps.${name}`));
  const falling = positions.filter((entry) => later(entry) < entry.places).map((entry) => position(entry.position));
  return card(falling.length ? t("outlook.gaps", { positions: falling.join(", ") }) : t("outlook.title"),
    el("p", {}, t(falling.length ? "outlook.intro" : "outlook.no_gaps")),
    unreadable.map((what) => el("p", {}, t(`outlook.unreadable.${what}`))),
    table([t("planning.position"), t("outlook.now"), t("outlook.one_year"), t("outlook.two_years"), t("outlook.leaving"), t("outlook.successors"), t("outlook.what_to_do")], positions.map((entry) => [
      el("span", { class: `spot ${line(entry.position)}` }, position(entry.position)),
      ...entry.covered.map((have) => count(entry, have)),
      people(entry.leaving, (player) => [...player.leaving.map(why), hurt(player)]) || el("small", { class: "soft" }, t("outlook.nobody_leaves")),
      later(entry) >= entry.wanted ? EMPTY : people(entry.successors, rising) || el("small", { class: "soft" }, t("outlook.no_successor")),
      entry.steps.length ? el("ul", { class: "todo" }, entry.steps.map(step)) : el("small", { class: "soft" }, t("outlook.nothing_to_do"))])),
    el("p", { class: "soft" }, t("outlook.basis", { age: guide.too_old, keeper: guide.too_old_keeper, growth: guide.growth_per_year })),
    askButton(t("outlook.ask"), t("outlook.question")));
}

const TREND_TAGS = { up: "good", up_early: "soft", flat: "fair", down: "low", down_early: "soft", open: "soft", injured: "soft" };
const trendName = ({ trend, first_impression: early }) => (early && ["up", "down"].includes(trend) ? `${trend}_early` : trend);
// How a young player comes along, with the figures behind it.
function trendOf(player) {
  const { record, rising, falling } = player;
  const trend = trendName(player);
  const small = (text) => el("small", {}, text);
  return el("span", { class: "who" }, el("span", { class: `tag ${TREND_TAGS[trend]}` }, t(`talents.trend.${trend}`)),
    record ? small(t("talents.record", { change: signed(record.change), since: day(record.since) })) : null,
    small(t("talents.arrows", { rising, falling })));
}

function matchTime({ playing, loan, loaned_out: lent }, guide, matches) {
  const lines = lent ? (loan ? [t("talents.at_club", { club: show(loan.club) }), t("talents.loan_matches", { count: loan.appearances || 0 })] : [t("talents.lent")])
    : !playing ? [t("talents.minutes_unknown"), t("talents.other_team")]
      : [t("talents.minutes", { count: playing.minutes }), playing.share === null ? null : t("talents.share", { share: playing.share }), matches < guide.enough_matches ? t("talents.too_early") : null];
  const average = (loan || playing)?.average_rating;
  return by(lent || !playing ? null : playing.minutes, el("span", { class: "who" }, lines.filter(Boolean).map((text, i) => (i ? el("small", {}, text) : text)),
    average ? el("small", {}, t("talents.average", { rating: decimal(average) })) : null));
}

async function talentsView() {
  const { players, matches, other_loans: others, unreadable, guide } = await read("talents");
  const basis = [
    el("p", { class: "soft" }, t("talents.basis", guide)),
    others.length ? el("p", { class: "soft" }, t("talents.other_loans", { players: together(others) }), " ", el("a", { href: "#squad/loans" }, t("talents.to_loans"))) : null];
  if (!players.length) return [card(t("talents.title"), el("p", {}, t("talents.none", { age: guide.age })), basis)];
  const links = (player) => ({ play: "#squad/eleven", check_loan: "#squad/loans", train: `#player/${player.id}/development`, renew: "#squad/contracts" });
  const step = (player) => (name) => el("li", {}, links(player)[name] ? el("a", { href: links(player)[name] }, t(`talents.steps.${name}`)) : t(`talents.steps.${name}`));
  const having = (...names) => players.filter((player) => player.steps.some((name) => names.includes(name)));
  const moving = (trend) => players.filter((player) => trendName(player) === trend);
  const groups = [...["up", "flat", "down", "up_early", "down_early"].map((trend) => [trend, moving(trend)]), ["play", having("play")], ["loan", having("loan", "second_team", "check_loan")], ["injured", players.filter((player) => player.injured)]];
  const early = players.filter((player) => player.first_impression).length;
  return [
    card(t("talents.title"),
      facts(groups.map(([name, group]) => [t(name in TREND_TAGS && name !== "injured" ? `talents.trend.${name}` : `talents.groups.${name}`), group.length ? together(group.map((player) => player.name)) : null])),
      early ? el("p", {}, t("talents.early", { count: early, days: guide.enough_days })) : null,
      matches < guide.enough_matches ? el("p", {}, t("talents.few_matches", { count: matches })) : null,
      unreadable.map((what) => el("p", {}, t(`talents.unreadable.${what}`)))),
    card(t("talents.everyone"),
      table([t("common.player"), t("talents.development"), t("talents.playing"), t("talents.room"), t("talents.next_step")], players.map((player) => [
        by(player.name, el("span", { class: "who" }, nameLink(player), el("small", {}, [t("planning.age", { count: player.age }), player.borrowed ? t("planning.borrowed") : null, hurt(player)].filter(Boolean).join(", ")),
          player.loaned_out ? null : el("small", {}, player.counts_at ? t("talents.planned", { position: position(player.counts_at) }) : t("talents.not_planned")),
          player.steps_up.length ? el("small", {}, t("sales.keep.successor", { positions: player.steps_up.map((gap) => position(gap.position)).join(", ") })) : null)),
        by(["down", "injured", "open", "flat", "up"].indexOf(player.trend), trendOf(player)),
        matchTime(player, guide, matches),
        by(player.growth, player.growth === null ? el("small", { class: "soft" }, t("talents.room_unknown")) : el("span", { class: "who" }, t("talents.stars", { now: decimal(player.ability_stars), later: decimal(player.potential_stars) }), el("small", {}, t(player.growth >= guide.room ? "talents.room_left" : "talents.room_none")))),
        player.steps.length ? el("ul", { class: "todo" }, player.steps.map(step(player))) : el("small", { class: "soft" }, t("talents.nothing_to_do"))])),
      basis,
      el("p", {}, el("a", { href: "#training/mentoring" }, t("talents.to_mentoring"))),
      askButton(t("talents.ask"), t("talents.question"))),
  ];
}

async function planningView() {
  const depth = await read("outlook"); // has the cover of today as well, so the game is asked only once
  const rows = [...depth.positions].sort((a, b) => a.players.length / a.wanted - b.players.length / b.wanted);
  const gaps = rows.filter(thin).map((entry) => position(entry.position));
  return [
    card(gaps.length ? t("planning.thin", { positions: gaps.join(", ") }) : t("planning.covered"),
      table([t("planning.position"), t("planning.cover"), t("common.player"), t("planning.elsewhere")], rows.map((entry) => [
        el("span", { class: `spot ${line(entry.position)}` }, position(entry.position)),
        by(entry.players.length / entry.wanted, el("span", { class: `tag ${entry.players.length < entry.places ? "low" : thin(entry) ? "fair" : "good"}` }, t("planning.count", { have: entry.players.length, wanted: entry.wanted }))),
        el("ul", { class: "cover" }, entry.players.map((player) => el("li", {}, nameLink(player),
          el("small", {}, [stars(player.stars), t("planning.age", { count: player.age }), hurt(player), player.borrowed ? t("planning.borrowed") : null].filter(Boolean).join(", "))))),
        entry.elsewhere.length ? el("small", { class: "soft" }, entry.elsewhere.map((player) => player.name).join(", ")) : ""])),
      depth.on_trial.length ? el("p", {}, t("planning.on_trial", { players: together(depth.on_trial) })) : null,
      el("p", { class: "soft" }, t("planning.basis")),
      askButton(t("planning.ask"), t("planning.question"))),
    outlookCard(depth),
  ];
}

const SALE_TAGS = { sell: "good", later: "fair", replace: "low" };
// Who could bring money without the best eleven getting weaker, and who should rather stay.
async function salesView() {
  const { candidates, keep, together: all, borrowed, without_value: unknown, currency, transfer_budget: budget, unreadable, guide } = await read("sales");
  const small = (text) => el("small", {}, text);
  const person = (player) => by(player.name, el("span", { class: "who" }, nameLink(player), small([t("planning.age", { count: player.age }), player.agreed_playing_time].filter(Boolean).join(", ")),
    player.counts_at ? small(t("outlook.counts_at", { position: position(player.counts_at) })) : null, player.injured ? small(hurt(player)) : null));
  const value = (player) => by(player.value_from, el("span", { class: "who" }, show(player.value), player.wage ? small(t("sales.wage", { wage: player.wage })) : null));
  const list = (lines) => (lines.length ? el("ul", { class: "todo" }, lines.map((text) => el("li", {}, text))) : EMPTY);
  const pro = (one) => t(`sales.for.${one.reason === "contract" && one.year > 1 ? "contract_later" : one.reason}`, { date: day(one.date), count: one.count ?? one.age, position: position(one.position) });
  const contra = (one) => [t(`sales.against.${one.moved?.length ? "moved" : one.stand_in ? "stand_in" : one.reason}`, { players: together(one.moved || []), position: position(one.position), have: one.have, wanted: one.wanted, date: day(one.date), name: one.name }), one.buy_option].filter(Boolean).join(", ");
  const next = (player) => (player.takes_over.length ? el("ul", { class: "cover" }, player.takes_over.map((other) => el("li", {}, nameLink(other), small(t(`sales.in.${other.in}`, { position: position(other.position), from: position(other.from) })), other.borrowed ? small(t("planning.borrowed")) : null, other.injured ? small(hurt(other)) : null)))
    : small(t(player.against.some((one) => one.reason === "cover") ? "outlook.no_successor" : player.loaned_out ? "sales.away" : "sales.not_needed")));
  // Whoever the eleven needs anyway needn't be told that it also does while others are away.
  const why = (reasons) => reasons.filter(({ reason }) => !["loans", "injuries"].includes(reason) || !reasons.some((one) => one.reason === "eleven")).map((one) =>
    (one.points === null ? t("sales.keep.empty") : t(`sales.keep.${one.reason}`, { points: decimal(one.points), now: decimal(one.stars), later: decimal(one.potential), positions: (one.positions || []).map(position).join(", ") })));
  const named = (level) => { const found = candidates.filter((player) => player.level === level); return found.length ? together(found.map((player) => player.name)) : null; };
  const range = all.value_from === all.value_to ? inShort(all.value_from, currency) : t("sales.range", { from: inShort(all.value_from, currency), to: inShort(all.value_to, currency) });
  return [
    card(t("sales.title"),
      el("p", {}, t(all.players.length ? "sales.together" : "sales.nobody", { players: together(all.players.map((player) => player.name)), amount: range, count: all.players.length })),
      facts(Object.keys(SALE_TAGS).map((level) => [t(`sales.levels.${level}`), named(level)])),
      typeof budget === "number" && all.players.length ? [
        el("p", {}, el("button", { type: "button", class: "strong", onclick: () => { picked.extra = all.value_from; location.hash = "#recruitment/search"; } }, t("sales.search", { amount: inShort(all.value_from, currency) }))),
        el("p", { class: "soft" }, t("sales.budget", { budget: inShort(budget, currency) }))] : null,
      unreadable.map((what) => el("p", {}, t(`sales.unreadable.${what}`)))),
    candidates.length ? card(t("sales.candidates"),
      table([t("common.player"), t("sales.verdict"), t("contracts.value"), t("contracts.until"), t("sales.takes_over"), t("sales.speaks_for"), t("sales.speaks_against")], candidates.map((player) => [
        person(player), by(Object.keys(SALE_TAGS).indexOf(player.level), el("span", { class: `tag ${SALE_TAGS[player.level]}` }, t(`sales.levels.${player.level}`))), value(player), dated(player.contract_until),
        next(player), list(player.for.map(pro)), list(player.against.map(contra))]))) : null,
    card(t("sales.stay"),
      keep.length ? table([t("common.player"), t("contracts.value"), t("contracts.until"), t("sales.why")], keep.map((player) => [person(player), value(player), dated(player.contract_until), list(why(player.keep))])) : el("p", {}, t("sales.nobody_stays")),
      el("div", { class: "notes" },
        borrowed.length ? el("p", { class: "soft" }, t("sales.borrowed", { players: together(borrowed) })) : null,
        unknown.length ? el("p", { class: "soft" }, t("sales.without_value", { players: together(unknown) })) : null,
        el("p", { class: "soft" }, t("sales.basis", guide)),
        askButton(t("sales.ask"), t("sales.question")))),
  ];
}

// Jobs nobody at the club has come with an English name.
const jobName = (job) => term("jobs", job.job);
let chosenJob = null;

async function staffView() {
  const people = (await read("staff")).staff;
  return [
    later(t("staff.job_title"), "key-attributes", (keys) => {
      const jobs = keys.jobs.filter((job) => job.attributes.length).sort((a, b) => jobName(a).localeCompare(jobName(b), texts.locale));
      if (!jobs.length) return el("p", {}, t("staff.no_keys"));
      const result = el("div", {});
      const draw = () => {
        const job = jobs.find((entry) => entry.job_type === chosenJob) || jobs[0];
        result.replaceChildren(...jobView(job, people));
      };
      const select = el("select", { onchange: (event) => { chosenJob = Number(event.target.value); draw(); } },
        jobs.map((job) => el("option", { value: job.job_type, ...(job.job_type === chosenJob ? { selected: "" } : {}) }, jobName(job))));
      draw();
      return [el("label", {}, t("staff.job"), select), result];
    }),
  ];
}

const coachesView = async () => [later(t("staff.assignment"), "best-assignment", assignment)];

async function hiringView() {
  const people = (await read("staff")).staff;
  return [later(t("staff.new_coach"), "training-stars", (training) => newCoach(training, people))];
}

const areaName = (key) => term("areas", key);
const COACHING = ["attacking", "defending", "possession", "tactical", "technical", "tactical_knowledge", "goalkeeping", "fitness", "set_pieces", "determination", "authority", "motivating"];

// The numbers behind the game's words for staff attributes.
const RATINGS = { unsuited: [1, 3], poor: [4, 6], fair: [7, 9], average: [10, 11], good: [12, 14], very_good: [15, 17], outstanding: [18, 19], elite: [20, 20] };
const rating = (name, value) => `${term("ratings", name)} (${value})`;

// The game has no preview for this, so the server estimates it from the coach's attributes.
function newCoach(training, people) {
  const coaches = new Map(training.areas.flatMap((area) => area.coaches.map((coach) => [coach.id, coach.name])));
  const result = el("div", {}, coachTable(training.areas));
  const option = (value, text) => el("option", { value }, text);
  const areas = () => Object.entries(texts.areas).map(([key, name]) => option(key, name));
  const numbers = Object.fromEntries(COACHING.map((key) => [key, el("select", { required: "" }, option("", EMPTY), Object.entries(RATINGS).map(([name, [low, high]]) => option(Math.round((low + high) / 2), low === high ? rating(name, low) : t("coaching.level_range", { level: term("ratings", name), low, high }))))]));
  const known = people.filter((person) => !coaches.has(person.id) && COACHING.every((key) => typeof person.attributes[key] === "number"))
    .sort((a, b) => a.name.localeCompare(b.name, texts.locale));
  const typed = el("div", { class: "numbers", hidden: "" }, COACHING.map((key) => el("label", {}, term("attributes", key), numbers[key])));
  let asked = 0;
  const compare = async () => {
    const mine = ++asked;
    if (!chosen || (chosen === "typed" && !COACHING.every((key) => numbers[key].value))) return result.replaceChildren(coachTable(training.areas));
    const person = chosen === "typed" ? null : chosen;
    const values = COACHING.map((key) => [key, person ? person.attributes[key] : numbers[key].value]);
    const query = new URLSearchParams([...values, ...[...new FormData(form)].filter(([, value]) => value)]);
    result.replaceChildren(el("p", { class: "soft" }, t("coaching.calculating")));
    let content;
    try {
      const response = await fetch(`/api/new-coach?${query}`);
      const body = await response.json();
      if (!response.ok) throw new Error(body.error);
      content = estimated(body, person ? person.name : t("coaching.newcomer"));
    } catch (error) {
      content = [el("p", {}, t("coaching.failed", { error: error.message }))];
    }
    // A later choice may have overtaken this answer.
    if (mine === asked) result.replaceChildren(...content);
  };
  // Finds people at the club at once, and everyone else once the game's own search has been read.
  let chosen = null;
  let everyone = [];
  const pick = (choice, name) => {
    chosen = choice;
    newcomer.value = name;
    typed.hidden = choice !== "typed";
    picks.hidden = true;
    compare();
  };
  const row = (text, detail, onclick) => el("li", {}, el("button", { type: "button", onclick }, text, detail ? el("small", {}, detail) : null));
  const suggest = () => {
    const name = chosen ? "" : newcomer.value.trim().toLocaleLowerCase(texts.locale);
    const own = new Set(known.map((person) => person.id));
    const others = name ? everyone.filter((person) => !own.has(person.id) && !coaches.has(person.id)) : [];
    const found = [...known, ...others].filter((person) => show(person.name).toLocaleLowerCase(texts.locale).includes(name))
      .slice(0, !name ? known.length : everyone.length ? 20 : 4); // a few, so that the wider search below them is in sight
    picks.replaceChildren(
      ...found.map((person) => row(person.name, [person.job, own.has(person.id) ? t("coaching.own") : person.free ? t("coaching.free") : person.club].filter(Boolean).join(", "), () => pick(person, person.name))),
      ...(found.length ? [] : [el("li", { class: "soft" }, t("coaching.nobody_found"))]),
      ...(everyone.length ? [] : [row(t("coaching.search_all"), t("coaching.search_all_time"), searchAll)]),
      row(t("coaching.typed"), null, () => pick("typed", t("coaching.typed"))));
    picks.hidden = false;
  };
  const searchAll = async () => {
    picks.replaceChildren(el("li", { class: "soft" }, t("coaching.rivals_loading")));
    try {
      everyone = (await read("market")).staff;
      if (!chosen) suggest();
    } catch {
      picks.replaceChildren(el("li", {}, t("coaching.search_failed")), row(t("common.again"), null, searchAll));
    }
  };
  const newcomer = el("input", { type: "search", autocomplete: "off", placeholder: t("coaching.choose"), onfocus: () => { newcomer.select(); suggest(); }, oninput: () => { chosen = null; typed.hidden = true; suggest(); },
    onkeydown: (event) => {
      if (event.key === "Escape") picks.hidden = true;
      if (event.key === "Enter") picks.querySelector("button")?.click();
    } });
  // Pressing the mouse keeps the focus in the field; otherwise the list would be gone before the click arrives.
  const picks = el("ul", { class: "picks", hidden: "", onmousedown: (event) => event.preventDefault() });
  const finder = el("div", { class: "finder", onfocusout: (event) => { if (!finder.contains(event.relatedTarget)) picks.hidden = true; } }, el("label", {}, t("coaching.newcomer"), newcomer), picks);
  const choose = (person) => {
    pick(person, person.name);
    form.scrollIntoView({ behavior: "smooth" });
  };
  const form = el("form", { class: "newcoach", onchange: compare, onsubmit: (event) => event.preventDefault() },
    el("p", {}, t("coaching.intro")),
    el("div", { class: "choices" },
      finder,
      el("label", {}, t("coaching.leaving"), el("select", { name: "leaving" }, option("", t("coaching.nobody")), [...coaches].map(([id, name]) => option(id, name)))),
      el("label", {}, t("coaching.area"), el("select", { name: "area" }, option("", t("coaching.best_area")), areas())),
      el("label", {}, t("coaching.second_area"), el("select", { name: "area" }, option("", t("coaching.no_area")), areas()))),
    typed);
  return [form, result, market(training, choose)];
}

// Reading all the other clubs takes the game about ten seconds, so only on request.
// The search in the game lists thousands of people and takes about a minute, so it only runs when asked for.
function market(training, choose) {
  const now = new Map(training.areas.map((area) => [area.category, area.stars]));
  return el("div", {}, el("h3", {}, t("coaching.rivals")), onDemand(t("coaching.rivals_load"), t("coaching.rivals_loading"), "market", ({ staff, needed, looked_at: read }) => {
    const list = el("div", {});
    const draw = () => {
      const [wanted, present] = [select.value, now.get(select.value)];
      const least = Number(goal.value);
      const name = search.value.trim().toLocaleLowerCase(texts.locale);
      const ranked = staff.filter((person) => (!free.checked || person.free) && (!name || show(person.name).toLocaleLowerCase(texts.locale).includes(name)))
        .sort((a, b) => b.ranks[wanted] - a.ranks[wanted]);
      const fitting = ranked.filter((person) => person.stars[wanted] >= least);
      const best = (fitting.length && !name ? fitting : ranked).slice(0, 10);
      const outcome = !ranked.length ? t("coaching.nobody_found")
        : name ? null
        : present >= 5 ? t("coaching.goal_top")
        : present !== null && present >= least ? t("coaching.goal_reached")
        : fitting.length ? t("coaching.goal_found", { count: fitting.length, stars: stars(least) }) : t("coaching.goal_none", { stars: stars(least) });
      list.replaceChildren(
        el("p", {}, present === null ? t("coaching.area_vacant") : t("coaching.area_now", { stars: stars(present) }), " ", least || !ranked.length ? outcome : null),
        el("p", {}, t("coaching.goal_needs", { attributes: together(needed[wanted].map((key) => term("attributes", key))) })),
        // Unfiltered, the search lists more than 5,000 people. We only get what the user's filter leaves.
        el("p", { class: read.staff_search < 2000 ? "hint" : "soft" }, t(read.staff_search < 2000 ? "coaching.search_filtered" : "coaching.search_read", { count: read.staff_search })),
        table([...["name", "stars", "job", "club", "contract"].map((name) => t(`coaching.rival_${name}`)), ...needed[wanted].map((key) => term("attributes", key))], best.map((person) => [
          el("button", { type: "button", class: "plain", onclick: () => choose(person) }, person.name),
          by(person.ranks[wanted], el("span", person.stars[wanted] > (present ?? 0) ? { class: "tag good" } : {}, stars(person.stars[wanted]))),
          show(person.job), show(person.club), by(person.free ? Infinity : person.contract_ends ? Date.parse(person.contract_ends.slice(0, 10)) : null, person.free ? el("span", { class: "tag good" }, t("coaching.free")) : day(person.contract_ends)),
          ...needed[wanted].map((key) => by(person.attributes[key], rating(person.levels[key], person.attributes[key])))])),
        el("p", { class: "soft" }, t("coaching.rivals_basis", { total: staff.length })));
    };
    // The weakest area first: that's where a new coach helps most.
    const weakest = [...training.areas].sort((a, b) => (a.stars ?? 0) - (b.stars ?? 0))[0].category;
    const select = el("select", { onchange: () => { aim(); draw(); } }, Object.entries(texts.areas).map(([key, name]) => el("option", { value: key, ...(key === weakest ? { selected: "" } : {}) }, name)));
    const goal = el("select", { onchange: draw }, el("option", { value: 0 }, t("coaching.goal_any")), [5, 4.5, 4, 3.5, 3, 2.5, 2, 1.5, 1, 0.5].map((value) => el("option", { value }, stars(value))));
    const free = el("input", { type: "checkbox", onchange: draw });
    const search = el("input", { type: "search", oninput: draw });
    // Half a star more than now is the next step up.
    const aim = () => { goal.value = Math.min((now.get(select.value) ?? 0) + 0.5, 5); };
    aim();
    draw();
    return [el("div", { class: "choices" }, el("label", {}, t("coaching.rivals_area"), select), el("label", {}, t("coaching.goal"), goal), el("label", {}, t("coaching.by_name"), search)), el("label", { class: "check" }, free, t("coaching.only_free")), list];
  }, t("coaching.search_failed")));
}

const areaNames = (areas) => together(areas.map(areaName));

function assignment(best) {
  if (!best.changes.length) return el("p", {}, t("coaching.best_already"));
  const total = (field) => best.areas.reduce((sum, area) => sum + (area[field] ?? 0), 0);
  return [
    el("p", {}, t("coaching.total", { count: best.changes.length, after: total("stars"), before: total("stars_before") })),
    el("ul", { class: "people" }, best.changes.map((change) => el("li", {},
      el("strong", {}, change.name),
      el("small", {}, t(`coaching.now_${change.to.length ? "trains" : "nothing"}${change.from.length ? "_before" : ""}`, { areas: areaNames(change.to), before: areaNames(change.from) }))))),
    coachTable(best.areas),
    el("p", { class: "soft" }, t("coaching.assignment_basis")),
  ];
}

function coachTable(areas, newcomer) {
  const change = (area) => (area.stars ?? 0) - (area.stars_before ?? 0);
  const rating = (value) => (value === null ? t("coaching.vacant") : stars(value));
  const workload = (key) => (key ? term("workloads", key) : EMPTY);
  const compared = areas.some((area) => "stars_before" in area);
  return table(["area", "now", ...(compared ? ["after"] : []), "workload", "coaches"].map((name) => t(`coaching.column_${name}`)), areas.map((area) => [
    areaName(area.category),
    ...(compared ? [by(area.stars_before, rating(area.stars_before))] : []),
    by(area.stars, el("span", compared && change(area) ? { class: `tag ${change(area) > 0 ? "good" : "low"}` } : {}, rating(area.stars))),
    "workload_before" in area && area.workload_before !== area.workload ? t("coaching.workload_before", { now: workload(area.workload), before: area.workload_before ? workload(area.workload_before) : t("coaching.vacant") }) : workload(area.workload),
    area.coaches.map((coach) => `${coach.id === null ? newcomer : coach.name} (${coach.stars === null ? EMPTY : decimal(coach.stars)})`).join(", ") || EMPTY]));
}

function estimated(answer, name) {
  const names = (areas) => areas.map((area) => areaName(area.category)).join(", ");
  const gains = answer.areas.filter((area) => (area.stars ?? 0) > (area.stars_before ?? 0));
  const losses = answer.areas.filter((area) => (area.stars ?? 0) < (area.stars_before ?? 0));
  return [
    el("h3", {}, t("coaching.estimated", { name, areas: areaNames(answer.new_coach.areas) })),
    el("p", {}, [gains.length ? t("coaching.gains", { areas: names(gains) }) : t("coaching.no_gains"), losses.length ? t("coaching.losses", { areas: names(losses) }) : null].filter(Boolean).join(" ")),
    coachTable(answer.areas, name),
    el("p", { class: "soft" }, t("coaching.estimate_basis")),
  ];
}

function jobView(job, people) {
  const names = job.attributes.map((key) => term("attributes", key));
  const rated = people.map((person) => {
    const known = job.attributes.map((key) => person.attributes[key]).filter((value) => typeof value === "number");
    return { person, holds: person.job === job.job || String(person.job).endsWith(`-${job.job}`), mean: known.length === job.attributes.length ? known.reduce((sum, value) => sum + value, 0) / known.length : null, weakest: known.length ? Math.min(...known) : 0 };
  });
  // By the weakest value: a mean would praise a motivator who knows nothing about goalkeeping as a goalkeeping coach.
  const order = (a, b) => b.weakest - a.weakest || (b.mean ?? 0) - (a.mean ?? 0);
  const listed = [...rated.filter((entry) => entry.holds).sort(order), ...rated.filter((entry) => !entry.holds && entry.mean !== null).sort(order).slice(0, 8)];
  return [
    el("h3", {}, t("staff.keys")),
    el("ul", { class: "keys" }, names.map((name) => el("li", {}, name))),
    el("h3", {}, t("staff.ranking")),
    listed.length ? table([t("staff.person"), t("staff.job"), t("staff.mean"), ...names], listed.map(({ person, holds, mean }) => [
      show(person.name), holds ? el("span", { class: "tag good" }, show(person.job)) : show(person.job),
      by(mean, el("strong", {}, mean === null ? EMPTY : mean.toLocaleString(texts.locale, { maximumFractionDigits: 1 }))),
      ...job.attributes.map((key) => by(person.attributes[key], typeof person.attributes[key] === "number" ? el("span", { class: `tag ${level(person.attributes[key], 15, 10)}` }, rating(person.levels[key], person.attributes[key])) : EMPTY))])) : el("p", {}, t("staff.no_values")),
    el("p", { class: "soft" }, t("staff.basis")),
    askButton(t("staff.ask"), t("staff.question", { job: jobName(job) })),
  ];
}

// Labels with their values; what the game doesn't say is left out.
function facts(rows) {
  const known = rows.filter(([, value]) => value !== null && value !== undefined && value !== "" && value !== false);
  return known.length ? el("dl", { class: "facts" }, known.map(([label, value]) => el("div", {}, el("dt", {}, label), el("dd", {}, typeof value === "number" ? decimal(value) : value)))) : el("p", { class: "soft" }, t("common.nothing"));
}
const bullets = (items) => el("ul", { class: "people" }, items.map((item) => el("li", {}, item)));

// Everything the co-trainer knows about one player: the first tab shows it at a glance, the others in full.
const PLAYER_TABS = { overview: playerGlance, development: playerGrowth, contract: playerContract, career: playerCareer };
async function playerView(id, tab) {
  const status = await read("status");
  const player = (await read("squad")).players.find((entry) => entry.id === id);
  if (!player) return [card(null, el("p", {}, t("player.unknown")))];
  const state = (await read("condition")).players.find((entry) => entry.id === id) || {};
  const lent = loanedOut(player, status.club);
  const badge = lent ? ["fair", t("squad.loaned_out", player)] : state.injury ? ["low", t("squad.injured")] : state.bans?.length ? ["low", t("common.banned")] : barred(player) ? barred(player)
    : player.on_loan ? ["good", t("squad.borrowed", { club: player.contract_club })] : ["good", t("squad.available")];
  if (place().player === id) {
    document.getElementById("submenu").replaceChildren(el("strong", {}, player.name), el("ul", {}, Object.keys(PLAYER_TABS).map((key) =>
      el("li", {}, el("a", { href: `#player/${id}${key === "overview" ? "" : `/${key}`}`, ...(key === tab ? { "aria-current": "page" } : {}) }, t(`player.tabs.${key}`))))));
  }
  return [
    el("section", { class: "person" },
      el("div", {}, el("h1", {}, show(player.name)),
        el("p", {}, el("span", { class: `spot ${line(player.positions)}` }, show(player.positions)), ` ${[t("planning.age", { count: player.age }), player.nation, player.best_role].filter(Boolean).join(", ")}`)),
      abilities(player),
      el("strong", { class: badge[0] }, badge[1]),
      askButton(t("ask.button"), t("development.question", { player: player.name }))),
    PLAYER_TABS[tab](player, state, lent),
  ];
}
// Stars as the game's coaches see them. Between the sure and the possible ones the last stay pale.
function starRow([least, most]) {
  const part = (kind, count) => styled(el("i", { class: kind }, "★★★★★"), { width: `${count * 20}%` });
  const label = least === most ? t("lineup.stars", { count: least }) : t("player.star_range", { least: decimal(least), most: decimal(most) });
  return el("span", { class: "stars", role: "img", "aria-label": label }, "★★★★★", part("possible", most), part("sure", least));
}

function abilities(player) {
  const row = el("dl", { class: "abilities" });
  read(development(player)).then(({ ability_stars: now, potential_stars: later }) => {
    for (const [name, range] of [["ability", now], ["potential", later]]) if (range) row.append(el("div", {}, el("dt", {}, t(`player.${name}`)), el("dd", {}, starRow(range))));
  }, () => null);
  return row;
}

function feetAndTraits({ feet, traits }) {
  const foot = (side) => feet?.[side]?.level && el("div", { class: "foot" }, el("span", {}, t(`player.${side}_foot`)), el("b", {}, show(feet[side].text)),
    el("span", { class: `steps-bar ${level(feet[side].level, 5, 3)}`, "aria-hidden": "true" }, [1, 2, 3, 4, 5, 6].map((step) => el("i", { class: step <= feet[side].level ? "on" : "" }))));
  return [el("div", { class: "feet" }, foot("left"), foot("right")), el("h3", {}, t("player.traits")),
    traits?.length ? el("ul", { class: "traits" }, traits.map((name) => el("li", {}, name))) : el("p", { class: "soft" }, t("player.no_traits"))];
}
const development = (player) => `player?id=${player.id}`;
const contractCard = (player, build) => (player.first_team_squad
  ? later(t("player.contract"), "contracts", ({ players }) => build(players.find((entry) => entry.id === player.id)), [development(player)])
  : card(t("player.contract"), el("p", { class: "soft" }, t("player.not_in_squad"))));

// Players outside the first team come without feet, so the card only shows up once there are any.
function feetCard(player) {
  const shell = el("section", { class: "card", hidden: "" });
  read(development(player)).then((data) => {
    if (!data.feet) return;
    shell.append(el("h2", {}, t("player.feet")), ...feetAndTraits(data));
    shell.hidden = false;
  }, () => null);
  return shell;
}

function playerGlance(player, state, lent) {
  const own = development(player);
  const { injury, bans = [], status: notes = [] } = state;
  return [
    el("div", { class: "grid glance" },
      el("div", {},
        later(t("player.attributes"), own, (data) => profileOf(player, data)),
        el("div", { class: "grid three" },
          later(t("player.tabs.development"), own, (data) => growth(player, data)),
          card(t("player.state"), facts([
            [t("squad.condition"), meter(player.condition)], [t("squad.sharpness"), meter(player.sharpness)], [t("squad.morale"), player.morale],
            [t("player.average_rating"), player.average_rating], [t("player.load"), state.match_load], [t("player.risk"), state.injury_risk_reason],
            [t("squad.injured"), injury && [injury.description, injury.expected_absence].filter(Boolean).join(", ")],
            ...bans.map((ban) => [t("start.ban", ban), t("start.ban_matches", { count: ban.matches_remaining })])]),
          notes.length ? el("ul", { class: "people" }, notes.map((note) => el("li", {}, el("strong", {}, show(note.title)), el("small", {}, show(note.reason))))) : null),
          el("div", {},
            feetCard(player), lent ? null : later(t("player.place"), "planning", (depth) => places(depth, player.id), [own])))),
      el("div", {},
        later(t("player.web"), own, (data) => {
          const drawn = web(Object.values(data.attributes).flat(), line(player.positions) === "keeper");
          return drawn ? [drawn, el("small", { class: "soft" }, t("player.web_basis"))] : el("p", { class: "soft" }, t("common.nothing"));
        }),
        later(t("nav.training"), own, (data) => trainingNow(player, data)),
        contractCard(player, (contract) => (contract ? facts([
          [t("contracts.until"), contract.contract_until && day(contract.contract_until)], [t("contracts.wage"), contract.wage], [t("contracts.value"), contract.value],
          [t("contracts.playing_time"), contract.agreed_playing_time], [t("contracts.interested"), contract.interested_clubs]]) : el("p", { class: "soft" }, t("player.not_in_squad"))))))];
}

function playerContract(player) {
  return [contractCard(player, contractFacts)];
}
function playerCareer(player) {
  return [player.first_team_squad ? later(t("player.tabs.career"), `career?id=${player.id}`, careerView, [development(player)])
    : card(t("player.tabs.career"), el("p", { class: "soft" }, t("player.not_in_squad")))];
}

// The attributes as in the game's profile: what counts for the position is marked by colour.
function profileOf(player, { attributes, positions, focus = [] }) {
  const column = (groups) => el("div", {}, groups.map(([group, items]) => el("section", {}, el("h3", {}, term("groups", group)), el("ul", {}, items.map(attribute)))));
  const [side, main] = [["mental", "physical"], Object.entries(attributes).filter(([group]) => !["mental", "physical"].includes(group))];
  const columns = el("div", { class: "attributes" }, column(main), side.filter((group) => attributes[group]).map((group) => column([[group, attributes[group]]])));
  // Under the shortest list there is room to spare.
  columns.lastChild.append(...[positionField(player, positions)].filter(Boolean));
  const legend = el("p", { class: "legend soft" }, t("player.arrows"));
  const mark = (name, ids) => { for (const id of ids) columns.querySelector(`[data-skill="${id}"]`)?.classList.add(name); };
  mark("focus", focus);
  const chips = el("b", {}, focus.length ? el("span", { class: "focus" }, t("training.focused")) : null);
  legend.prepend(chips);
  read(`important?id=${player.id}`).then(({ position: spot, in_lineup: plays, key, useful }) => {
    mark("key", key);
    mark("useful", useful);
    if (!key.length) return;
    chips.prepend(el("span", { class: "key" }, t("training.key")), el("span", { class: "useful" }, t("training.useful")));
    chips.after(`${t(plays ? "training.basis_tactic" : "training.basis_position", { position: position(spot) })} `);
  }, () => null);
  return [columns, legend];
}

function trainingNow(player, { training }) {
  if (!training) return el("p", { class: "soft" }, t("training.elsewhere"));
  const mismatch = el("p", { class: "hint", hidden: "" });
  read(`important?id=${player.id}`).then(({ position: spot, in_lineup: plays }) => {
    if (!plays || !training.position || !spot || training.position.split(" ")[0] === spot.split(" ")[0]) return;
    mismatch.textContent = t("training.mismatch", { trained: position(training.position), played: position(spot) });
    mismatch.hidden = false;
  }, () => null);
  return [facts([
    [t("training.focus"), training.additional_focus || t("training.no_focus")], [t("training.position"), training.position && position(training.position)],
    [t("common.in_possession"), training.role_in_possession], [t("common.out_of_possession"), training.role_out_of_possession],
    [t("training.intensity"), training.intensity], [t("training.workload"), training.workload], [t("training.rating"), training.training_rating && trainingMark(training.training_rating)]]), mismatch];
}

const moving = (items, way) => items.filter((item) => Math.sign(item.improvement_level || 0) === way);

// The short version: what the game says, and how the attributes that count are doing.
function growth(player, data) {
  const { summary, observation, attributes } = data;
  const items = Object.values(attributes).flat();
  const balance = el("p", { hidden: "" });
  read(`important?id=${player.id}`).then(({ key }) => {
    const keys = items.filter((item) => key.includes(item.attribute_id));
    balance.textContent = t("training.balance", { count: keys.length, rising: moving(keys, 1).length, falling: moving(keys, -1).length });
    balance.hidden = !keys.length;
  }, () => null);
  return [el("p", {}, [summary, observation].filter(Boolean).join(" ") || t("development.no_trend")), balance, remedies(player, data)];
}

// How much a focus would help: attributes that count and are declining first, then the weak ones among them.
const WEAK = 10;
function rateFocus(option, items, { key, useful }) {
  const helped = items.filter((item) => option.attributes.includes(item.attribute_id)).map((item) => {
    const [counts, falls, weak] = [key.includes(item.attribute_id), item.improvement_level < 0, parseInt(item.value, 10) < WEAK];
    return { item, falls, weight: counts ? (falls ? 3 : 0) + (weak ? 1 : 0) : useful.includes(item.attribute_id) && falls ? 1 : 0 };
  }).filter(({ weight }) => weight).sort((a, b) => b.weight - a.weight);
  return { ...option, helped, score: helped.reduce((sum, { weight }) => sum + weight, 0) };
}
const names = (items) => together(items.map(skill));

// What to change in training, worked out from the arrows, the position's attributes and the load.
function remedies(player, { attributes, training, focus_options: options = [] }) {
  const box = el("div", {});
  if (!training) return box;
  const items = Object.values(attributes).flat();
  Promise.all([read(`important?id=${player.id}`), read("workload").catch(() => null)]).then(([marks, load]) => {
    const advice = [];
    const tip = (title, text) => advice.push(el("li", {}, el("strong", {}, title), el("small", {}, text)));
    const strain = load?.players.find((entry) => entry.id === player.id);
    if (strain) tip(t(`levels.${strain.level}`), `${strain.reasons.map((reason) => t(`workload.reasons.${reason.code}`, reason)).join(". ")}. ${t(`workload.advice.${strain.half_intensity ? "half_intensity" : strain.level}`)}`);
    if (marks.in_lineup && training.position && marks.position && training.position.split(" ")[0] !== marks.position.split(" ")[0]) {
      tip(t("remedy.position", { position: position(marks.position) }), t("training.mismatch", { trained: position(training.position), played: position(marks.position) }));
    }
    const falling = moving(items.filter((item) => marks.key.includes(item.attribute_id)), -1);
    const rated = options.map((option) => rateFocus(option, items, marks)).sort((a, b) => b.score - a.score);
    const [best, now] = [rated[0], rated.find((option) => option.name === training.additional_focus)];
    if (best?.score && best.score > (now?.score || 0)) {
      const [losing, weak] = [best.helped.filter(({ falls }) => falls), best.helped.filter(({ falls }) => !falls)].map((list) => list.map(({ item }) => item));
      tip(t("remedy.focus", { focus: best.name }), [losing.length ? t("remedy.helps_falling", { names: names(losing) }) : "", weak.length ? t("remedy.helps_weak", { names: names(weak) }) : ""].filter(Boolean).join(" "));
    } else if (now?.score) tip(t("remedy.keep", { focus: now.name }), t("remedy.keep_why"));
    else if (!options.length && falling.length) tip(t("remedy.choose"), names(falling));
    if (!advice.length && marks.key.length) advice.push(el("li", {}, t("remedy.nothing")));
    // The game may well recommend what he does already; that is worth knowing before changing it.
    const game = options.filter((option) => option.recommended && !(option === now ? !best?.score || best.score <= now.score : option.name === best?.name)).map((option) => option.name);
    if (game.length) tip(t(game.includes(now?.name) ? "remedy.game_now" : "remedy.game"), together(game));
    if (advice.length) box.append(el("h3", {}, t("remedy.title")), el("ul", { class: "people" }, advice));
  }, () => null);
  return box;
}

// All the focuses the game offers him, the most helpful first.
function focusCard(player) {
  const shell = el("section", { class: "card", hidden: "" });
  Promise.all([read(development(player)), read(`important?id=${player.id}`)]).then(([{ attributes, training, focus_options: options = [] }, marks]) => {
    if (!options.length || !training) return;
    const items = Object.values(attributes).flat();
    const rated = options.map((option) => rateFocus(option, items, marks)).sort((a, b) => b.score - a.score);
    shell.append(el("h2", {}, t("remedy.compare")), table([t("training.focus"), t("remedy.helps"), t("remedy.trains")], rated.map((option) => [
      by(option.name, el("div", { class: "who" }, option.name, [option.name === training.additional_focus ? "remedy.current" : null, option.recommended ? "remedy.recommended" : null].filter(Boolean).map((key) => el("small", { class: "good" }, t(key))))),
      by(option.score, option.helped.length ? el("div", { class: "verdict" }, names(option.helped.map(({ item }) => item))) : EMPTY),
      by(names(items.filter((item) => option.attributes.includes(item.attribute_id))), el("div", { class: "verdict" }, names(items.filter((item) => option.attributes.includes(item.attribute_id)))))])), el("p", { class: "soft" }, t("remedy.basis")));
    shell.hidden = false;
  }, () => null);
  return shell;
}

function playerGrowth(player) {
  const own = development(player);
  const list = (way) => ({ attributes }) => {
    const found = moving(Object.values(attributes).flat(), way);
    return found.length ? el("ul", { class: "attributes" }, found.map(attribute)) : el("p", {}, t("training.none"));
  };
  return [
    el("div", { class: "grid two" },
      el("div", {},
        later(t("training.effect"), own, (data) => [...growth(player, data), el("p", { class: "soft" }, t("training.effect_basis"))]),
        later(t("nav.training"), own, (data) => trainingNow(player, data))),
      later(t("development.changes"), own, () => {
        const past = el("div", {}, el("p", { class: "soft" }, t("development.history_loading")));
        history(player).then((parts) => past.replaceChildren(...parts), (error) => past.replaceChildren(el("p", { class: "soft" }, t("development.history_unreadable", { error: error.message }))));
        return past;
      })),
    el("div", { class: "grid two" }, later(t("training.rising"), own, list(1)), later(t("training.falling"), own, list(-1))),
    focusCard(player)];
}

// The corners of the web, as the attributes' numbers in the game.
const WEB = { defending: [17, 21, 34], physical: [40, 41, 43, 44], speed: [39, 42], vision: [18, 28, 31], attacking: [13, 33, 37], technical: [12, 22, 23], aerial: [14, 45], mental: [26, 27, 29, 30, 35, 38] };
const KEEPER_WEB = { shot_stopping: [6, 10], physical: [40, 41, 43, 44], speed: [39, 42], mental: [26, 27, 29, 30, 35, 38], communication: [1, 2], eccentricity: [3], distribution: [5, 9, 18, 23], aerial: [0, 4] };
function web(items, keeper) {
  const values = new Map(items.map((item) => [item.attribute_id, parseInt(item.value, 10)]));
  const corners = Object.entries(keeper ? KEEPER_WEB : WEB).map(([key, ids]) => {
    const known = ids.map((id) => values.get(id)).filter((value) => value > 0);
    return { name: t(`web.${key}`), value: known.length ? known.reduce((sum, value) => sum + value, 0) / known.length : null };
  });
  if (corners.some((corner) => corner.value === null)) return null;
  const at = (i, part) => [180 + 88 * part * Math.sin((i * Math.PI) / 4), 118 - 88 * part * Math.cos((i * Math.PI) / 4)];
  const ring = (part) => corners.map((corner, i) => at(i, part(corner)).join()).join(" ");
  const summary = corners.map((corner) => `${corner.name} ${decimal(Math.round(corner.value))}`).join(", ");
  return svg("svg", { class: "web", viewBox: "0 0 360 236", role: "img", "aria-label": summary },
    ...[1, 0.75, 0.5, 0.25].map((part) => svg("polygon", { class: "ring", points: ring(() => part) })),
    ...corners.map((corner, i) => { const [x2, y2] = at(i, 1); return svg("line", { class: "ring", x1: 180, y1: 118, x2, y2 }); }),
    svg("polygon", { class: "worth", points: ring((corner) => corner.value / 20) }),
    ...corners.map((corner, i) => {
      const [x, y] = at(i, 1.12);
      return svg("text", { x, y: y + 4, "text-anchor": i % 4 === 0 ? "middle" : i < 4 ? "start" : "end" }, `${corner.name} `, svg("tspan", {}, decimal(Math.round(corner.value))));
    }));
}

function places(depth, id) {
  const inside = (list) => list.find((option) => option.id === id);
  const notes = depth.places.flatMap((spot) => {
    const at = position(spot.position);
    const other = spot.current && spot.current.name;
    if (spot.current?.id === id) return [t("player.starts", { position: at })];
    if (inside(spot.better)) return [t("player.better_than", { position: at, player: other })];
    return inside(spot.on_par) ? [t("player.level_with", { position: at, player: other })] : [];
  });
  const rated = depth.positions.flatMap((entry) => {
    const option = inside(entry.players) || inside(entry.elsewhere);
    return option ? [[position(entry.position), `${stars(option.stars)}${inside(entry.players) ? "" : `, ${t("player.reserve")}`}`]] : [];
  });
  return [notes.length ? bullets(notes) : null, rated.length || !notes.length ? facts(rated) : null].filter(Boolean);
}

function contractFacts(contract) {
  if (!contract) return el("p", { class: "soft" }, t("player.not_in_squad"));
  const extras = [...contract.bonuses, ...contract.clauses, ...(contract.loan ? contract.loan.options : [])];
  return [
    facts([
      [t("contracts.until"), contract.contract_until && day(contract.contract_until)], [t("contracts.wage"), contract.wage], [t("contracts.value"), contract.value],
      ...Object.entries(contract.wage_changes).map(([key, change]) => [t(`contracts.${key}`), change]),
      [t("contracts.playing_time"), contract.agreed_playing_time], [t("contracts.future_playing_time"), contract.future_agreed_playing_time],
      [t("contracts.transfer_status"), contract.transfer_status], [t("contracts.interested"), contract.interested_clubs], [t("contracts.offers"), contract.offers],
      [t("contracts.home_grown"), contract.home_grown], [t("contracts.call_up"), contract.international_call_up],
      ...(contract.loan ? [[t("contracts.loan_until"), contract.loan.until && day(contract.loan.until)], [t("contracts.loan_wage"), contract.loan.wage_paid_by_loan_club], [t("contracts.loan_fee"), contract.loan.monthly_fee]] : [])]),
    extras.length ? el("h3", {}, t("contracts.extras")) : null,
    extras.length ? facts(extras.map((extra) => [show(extra.name), show(extra.value)])) : null,
  ].filter(Boolean);
}

function careerView(career) {
  const part = (title, items, build) => (items.length ? [el("h3", {}, title), build(items)] : []);
  const parts = [
    ...part(t("player.matches"), career.matches, (items) => table([t("matches.date"), t("matches.competition"), t("squad.position"), t("squad.rating"), t("player.goals"), t("player.assists")],
      items.map((match) => [dated(match.date), show(match.competition), position(match.position), by(match.rating, decimal(match.rating)), by(match.goals, show(match.goals)), by(match.assists, show(match.assists))]))),
    ...part(t("player.seasons"), career.seasons, (items) => table([t("player.season"), t("player.club"), t("player.league"), t("player.appearances"), t("player.goals"), t("player.assists")],
      items.map((season) => [show(season.season), show(season.team), show(season.league), ...["appearances", "goals", "assists"].map((key) => by(season[key], show(season[key])))]))),
    ...part(t("player.interest"), career.interest, (items) => table([t("player.club"), t("player.kind"), t("matches.date"), t("player.fee")],
      items.map((entry) => [show(entry.club), show(entry.type || entry.kind), show(entry.date), worth(entry.fee)]))),
  ];
  const { appearances, goals, international_appearances: caps } = career.career;
  return [facts([[t("player.last_five"), career.last_five_average], [t("player.career_appearances"), appearances], [t("player.career_goals"), goals], [t("player.caps"), caps]]), ...parts];
}

async function scheduleView() {
  const ahead = await read("upcoming");
  const { next_match_rules: rules } = ahead;
  const lines = (value) => [value].flat().filter(Boolean);
  const demands = [...lines(rules.substitutes), ...lines(rules.eligibility)];
  return [
    card(t("start.week"), el("div", { class: "scroll" }, el("ol", { class: "week" }, ahead.week.map((entry) => el("li", { class: entry.today ? "today" : "" },
      el("strong", {}, entry.today ? t("training.today") : weekday(entry.date)), entry.events.map((event) => el("span", {}, show(event)))))))),
    el("div", { class: "grid three" },
      card(t("schedule.next"), ahead.next_matches.length ? el("ul", { class: "people" }, ahead.next_matches.map((match) => el("li", {},
        el("strong", {}, `${show(match.home)} – ${show(match.away)}`), el("span", {}, day(match.date)), el("small", {}, show(match.competition))))) : el("p", {}, t("start.no_match"))),
      card(t("schedule.rules"), demands.length ? bullets(demands) : el("p", { class: "soft" }, t("common.nothing"))),
      el("div", {},
        card(t("schedule.squad_rules"), ahead.league_squad_rules.length ? bullets(ahead.league_squad_rules) : el("p", { class: "soft" }, t("common.nothing"))),
        ahead.expecting_international_call_up.length ? card(t("schedule.call_ups"), el("p", {}, together(ahead.expecting_international_call_up))) : null)),
  ];
}

async function inboxView() {
  const { messages } = await read("messages");
  return [card(t("inbox.latest"), onDemand(t("inbox.load"), t("inbox.loading"), "inbox", ({ messages: latest }) => el("div", {}, latest.map((message) => el("details", { class: "verdict" },
    el("summary", {}, `${day(message.date)}: ${show(message.title)}`),
    el("p", {}, message.read ? show(message.text) : t("inbox.unread")), el("p", { class: "soft" }, show(message.sender)))), el("p", { class: "soft" }, t("inbox.basis"))), t("inbox.failed"))), card(t("inbox.title"), messages.length ? table([t("inbox.subject"), t("inbox.sender"), t("matches.date")], messages.map((message) => [show(message.title), show(message.sender), dated(message.date)])) : el("p", {}, t("inbox.none")))];
}

async function contractsView() {
  const { players } = await read("contracts");
  const rows = [...players].sort((a, b) => (a.contract_until || "9").localeCompare(b.contract_until || "9"));
  return [card(t("contracts.title"), table(
    [t("common.player"), ...["until", "wage", "value", "playing_time", "transfer_status", "interested", "loan_until"].map((name) => t(`contracts.${name}`))],
    rows.map((player) => [nameLink(player), dated(player.contract_until), worth(player.wage), worth(player.value), show(player.agreed_playing_time), show(player.transfer_status), by(player.interested_clubs, show(player.interested_clubs)), dated(player.loan && player.loan.until)])))];
}

async function loansView() {
  const { players } = await read("out-on-loan");
  return [card(t("loans.title"), players.length ? table(
    [t("common.player"), t("player.club"), ...["until", "wage", "fee"].map((name) => t(`loans.${name}`)), t("player.appearances"), t("squad.rating")],
    players.map((player) => [show(player.name), show(player.club), dated(player.until), show(player.wage_paid_by_loan_club), worth(player.monthly_fee), by(player.appearances, show(player.appearances)), by(player.average_rating, decimal(player.average_rating))])) : el("p", {}, t("loans.none")))];
}

async function clubView() {
  return [el("div", { class: "grid two" },
    later(t("club.board"), "board", (board) => {
      const said = Object.entries(board.opinions).filter(([, text]) => text);
      return said.length ? el("ul", { class: "people" }, said.map(([key, text]) => el("li", {}, el("strong", {}, t(`club.${key}`)), el("small", {}, text)))) : el("p", { class: "soft" }, t("common.nothing"));
    }),
    el("div", {},
      later(t("club.goals"), "board", (board) => [
        facts([[t("club.this_season"), board.goals.this_season], [t("club.final_year"), board.goals.last_year_of_the_plan]]),
        ...(board.club_culture.length ? [el("h3", {}, t("club.culture")), bullets(board.club_culture)] : []),
        ...(board.promises_to_the_board.length ? [el("h3", {}, t("club.promises")), facts(board.promises_to_the_board.map((promise) => [show(promise.title), show(promise.status)]))] : [])]),
      later(t("club.facilities"), "facilities", (place) => facts([
        [t("club.stadium"), place.stadium.name], [t("club.capacity"), place.stadium.capacity], [t("club.built"), place.stadium.built && String(place.stadium.built)],
        [t("club.works"), place.stadium.planned_works.join(", ")], [t("club.training_ground"), place.training_ground], [t("club.training"), place.training],
        [t("club.youth"), place.youth], [t("club.corporate"), place.corporate], [t("club.youth_intake"), place.in_charge_of_youth_intake],
        [t("club.teams"), place.teams.map((team) => team.name).join(", ")]]), ["board"])))];
}

async function financesView() {
  const data = await read("finances");
  const money = (value) => (typeof value === "number" ? `${value.toLocaleString(texts.locale)} ${data.currency}` : null);
  const lines = ({ total, lines: parts }) => facts([...Object.entries(parts).map(([name, value]) => [name, money(value)]), [t("finances.total"), money(total)]]);
  return [
    data.not_shown_to_the_manager ? el("p", { class: "soft" }, t("finances.hidden")) : null,
    el("div", { class: "grid three" },
      card(t("finances.budgets"), facts(["balance", "transfer_budget", "transfer_spending_this_season", "wage_budget_per_week", "wages_per_week", "wages_committed_per_week", "wage_budget_left_per_week"].map((key) => [t(`finances.${key}`), money(data[key])]))),
      card(t("finances.income"), lines(data.income_this_season)),
      card(t("finances.expenditure"), lines(data.expenditure_this_season)),
      card(t("finances.projection"), ...["balance", "transfer_budget"].flatMap((key) => [el("h3", {}, t(`finances.${key}`)), facts(Object.entries(data.projections[key]).map(([season, value]) => [season, money(value)]))])),
      card(t("finances.wages"), data.wages_by_squad_status.length ? table([t("finances.status"), t("finances.players"), t("finances.average"), t("finances.advised")],
        data.wages_by_squad_status.map((group) => [show(group.status), by(group.players, show(group.players)), by(worth(group.average).value, el("span", { class: group.too_high ? "low" : "" }, show(group.average))), worth(group.advised_maximum)])) : el("p", { class: "soft" }, t("common.nothing"))),
      card(t("finances.debts"), data.debts.length ? table([t("finances.kind"), t("finances.left"), t("finances.per_month"), t("finances.ends")],
        data.debts.map((debt) => [show(debt.kind), worth(debt.left), worth(debt.per_month), dated(debt.ends)])) : el("p", {}, t("finances.no_debts")))),
    later(t("finances.clauses"), "transfer-clauses", ({ clauses }) => (clauses.length ? table([t("common.player"), t("finances.clause"), t("finances.amount"), t("finances.direction"), t("finances.payments_left"), t("finances.ends")],
      clauses.map((clause) => [show(clause.player), show(clause.kind), worth(clause.value), t(clause.user_is_buyer ? "finances.we_pay" : "finances.we_get"), by(clause.payments_left, show(clause.payments_left)), dated(clause.expires)])) : el("p", {}, t("common.nothing")))),
  ];
}

async function tableView() {
  const status = await read("status");
  const { stage, table: teams } = await read("table");
  const place = el("div", {});
  const visit = (team) => {
    place.replaceChildren(later(t("league.squad", { team }), `rival?team=${encodeURIComponent(team)}`, ({ players }) => table(
      [t("common.player"), ...["position", "age", "rating"].map((name) => t(`squad.${name}`)), t("contracts.value"), t("league.knowledge")],
      players.map((player) => [show(player.name), el("span", { class: `spot ${line(player.positions)}` }, show(player.positions)), by(player.age, show(player.age)), by(player.average_rating, decimal(player.average_rating)), worth(player.value), show(player.scouting_knowledge)]))));
    place.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  const count = (value) => by(value, show(value));
  return [
    el("div", { class: "grid two" },
      card(stage, table(["#", t("league.team"), ...["played", "won", "drawn", "lost"].map((key) => t(`league.${key}`)), t("league.goals"), t("league.points")],
        teams.map((team) => [count(team.position), team.team === status.club ? el("strong", { class: "good" }, team.team) : el("button", { type: "button", class: "plain", onclick: () => visit(team.team) }, show(team.team)),
          ...["played", "won", "drawn", "lost"].map((key) => count(team[key])), by((team.goals_for ?? 0) - (team.goals_against ?? 0), `${show(team.goals_for)}:${show(team.goals_against)}`), by(team.points, el("strong", {}, show(team.points)))])),
        el("p", { class: "soft" }, t("league.hint"))),
      place),
  ];
}

async function leadersView() {
  const { team, rankings } = await read("leaders");
  const kinds = Object.keys(rankings);
  const own = new Map();
  for (const kind of kinds) for (const one of rankings[kind].own) if (one.rank <= 10) own.set(one.name, [...(own.get(one.name) || []), t("leaders.place", { kind: t(`leaders.kinds.${kind}`), rank: one.rank, value: one.value })]);
  const place = el("div", {});
  const pick = el("select", { onchange: () => fill(pick.value) }, kinds.map((kind) => el("option", { value: kind }, t(`leaders.kinds.${kind}`))));
  const fill = (kind) => {
    const { best, own: ours, listed } = rankings[kind];
    const rows = [...best, ...ours.filter((one) => !best.includes(one) && one.rank > best.at(-1).rank)];
    place.replaceChildren(listed ? table(["#", t("common.player"), t("league.team"), t("squad.position"), t("squad.age"), t(`leaders.kinds.${kind}`)], rows.map((one) => [
      by(one.rank, show(one.rank)), one.team === team ? el("strong", { class: "good" }, show(one.name)) : show(one.name), show(one.team),
      el("span", { class: `spot ${line(one.positions)}` }, show(one.positions)), by(one.age, show(one.age)), by(one.value, decimal(one.value))])) : el("p", {}, t("leaders.none")));
  };
  fill(kinds[0]);
  return [
    card(t("leaders.own"), own.size ? el("ul", { class: "people" }, [...own].map(([name, places]) => el("li", {}, el("strong", {}, name), el("small", {}, places.join(", "))))) : el("p", {}, t("leaders.no_own"))),
    card(t("nav.leaders"), el("div", { class: "choices" }, el("label", {}, t("leaders.pick"), pick)), place, el("p", { class: "soft" }, t("leaders.basis"))),
  ];
}

// The game can take another club's team for the manager's; the server then refuses to read anything.
function wrongTeam(status) {
  return [
    el("h1", {}, t("problem.wrong_team")),
    card(null,
      el("p", {}, t("problem.wrong_team_why", status)),
      el("p", {}, t("problem.wrong_team_help")),
      el("p", { class: "soft" }, t("common.technical", { error: status.warning }))),
  ];
}

function problem(error) {
  const missing = error.status === 503 || error.status === undefined;
  return [
    el("h1", {}, t(missing ? "problem.unreachable" : "problem.unexpected")),
    card(null,
      el("p", {}, t(missing ? "problem.unreachable_help" : "problem.unexpected_help")),
      el("p", { class: "soft" }, t("common.technical", { error: error.message }))),
  ];
}

const example = (player) => (player.example === null ? show(player.personality) : el("span", { class: `tag ${level(player.example, 4, 2)}` }, show(player.personality)));

// Who pulls whom up or down, one line for each young player.
function mentoringGroup({ name, players, influences, score, exists, must_leave: leaving }, i) {
  const said = [...new Set(influences.map(({ to }) => to))].flatMap((to) => ["better", "worse"].map((effect) => {
    const from = players.filter((player) => influences.some((influence) => influence.from === player.name && influence.to === to && influence.effect === effect));
    return from.length ? el("li", { class: effect === "better" ? "good" : "low" }, t(`mentoring.${effect}`, { from: together(from.map((player) => player.name)), to, count: from.length })) : null;
  }).filter(Boolean));
  return card(name || t("mentoring.group", { number: i + 1 }),
    el("ul", { class: "people" }, players.map((player) => el("li", {}, nameLink(player), example(player),
      el("small", {}, [t("planning.age", { count: player.age }), player.standing ? t(`mentoring.standing.${player.standing}`) : null, player.social_group ? t(`mentoring.social.${player.social_group}`) : null, player.borrowed ? t("planning.borrowed") : null, player.group_now && !exists ? t("mentoring.group_now", { group: player.group_now }) : null].filter(Boolean).join(", "))))),
    exists ? el("p", {}, t("mentoring.exists")) : null,
    leaving ? el("p", {}, leaving.length ? t("mentoring.must_leave", { players: together(leaving) }) : t("mentoring.can_stay")) : null,
    said.length ? el("ul", { class: "verdict" }, said) : el("p", {}, t("mentoring.no_effect")),
    el("p", { class: "soft" }, t("mentoring.score", { score: decimal(score) })));
}

async function mentoringView() {
  const found = await read("mentoring");
  const note = (key, names) => (names.length ? el("p", {}, t(`mentoring.${key}`, { players: together(names) })) : null);
  const here = found.players.filter((player) => player.standing);
  return [
    card(t("mentoring.title"), el("p", {}, t(found.suggested.length ? "mentoring.compare" : "mentoring.none", { suggested: decimal(found.score_suggested), present: decimal(found.score_present) })),
      found.present.some((group) => group.must_leave.length) ? el("p", {}, t("mentoring.one_group")) : null,
      ...[note("without", found.young_without_group), note("already", found.good_example_already), note("unknown", found.unknown_personalities)].filter(Boolean), el("p", { class: "soft" }, t("mentoring.basis"))),
    el("div", { class: "grid two" }, found.suggested.map(mentoringGroup)),
    el("h2", { class: "between" }, t("mentoring.present")),
    found.present.length ? el("div", { class: "grid two" }, found.present.map(mentoringGroup)) : card(null, el("p", {}, t("mentoring.no_present"))),
    card(t("mentoring.everyone"), table([t("common.player"), t("squad.age"), t("mentoring.personality"), t("mentoring.example"), t("mentoring.hierarchy"), t("mentoring.social_group"), t("mentoring.effect_now")],
      here.map((player) => [nameLink(player), player.age, example(player), by(player.example, player.example === null ? EMPTY : t("mentoring.of_five", { value: player.example })),
        by(["other", "influential", "highly influential", "team leader"].indexOf(player.standing), t(`mentoring.standing.${player.standing}`)), t(`mentoring.social.${player.social_group}`),
        by(["none", "minor", "average", "significant"].indexOf(player.effect_now), player.effect_now ? t(`mentoring.effects.${player.effect_now}`) : EMPTY)]))),
  ];
}

// The game's own menu, with the screens the co-trainer has something for.
const MENU = {
  portal: { overview: start, schedule: scheduleView, inbox: inboxView },
  squad: { overview: squadView, roles: rolesView, talents: talentsView, contracts: contractsView, loans: loansView },
  tactics: { overview: tacticView, eleven: elevenView, styles: stylesView, matches: matchesView, opponent: opponentView, rotation: rotationView, patches: patchesView },
  matchday: { live: liveView, analysis: analysisView },
  recruitment: { overview: planningView, scouting: scoutingView, outside: outsideView, search: searchView, sales: salesView, hiring: hiringView },
  training: { overview: trainingView, plan: trainingPlanView, individual: individualView, mentoring: mentoringView, coaches: coachesView },
  club: { overview: clubView, finances: financesView, table: tableView, leaders: leadersView, recap: recapView, staff: staffView },
};
// Where the two screens stood before 1.20.0. Bookmarks still find them.
const MOVED = { "tactics/live": "matchday/live", "tactics/analysis": "matchday/analysis" };
const first = (menu) => Object.keys(MENU[menu])[0];
const address = (menu, screen) => (screen === first(menu) ? `#${menu}` : `#${menu}/${screen}`);
const screens = (menu, chosen) => el("ul", {}, Object.keys(MENU[menu]).map((screen) =>
  el("li", {}, el("a", { href: address(menu, screen), ...(screen === chosen ? { "aria-current": "page" } : {}) }, t(`nav.${screen}`)))));

function place() {
  const hash = location.hash.slice(1);
  const [menu, screen = MENU[hash] ? first(hash) : "overview", tab = "overview"] = (MOVED[hash] || hash).split("/");
  if (menu === "player" && /^\d+$/.test(screen)) return { menu: "squad", player: Number(screen), view: () => playerView(Number(screen), PLAYER_TABS[tab] ? tab : "overview") };
  return MENU[menu]?.[screen] ? { menu, screen, view: MENU[menu][screen] } : { menu: "portal", screen: "overview", view: start };
}

function drawMenu({ menu, screen }) {
  document.getElementById("menu").replaceChildren(el("ul", {}, Object.keys(MENU).map((key) => el("li", {},
    el("a", { href: `#${key}`, ...(key === menu ? { "aria-current": screen === first(menu) ? "page" : "true" } : {}) }, t(`nav.${key}`)), screens(key)))));
  document.getElementById("submenu").replaceChildren(el("strong", {}, t(`nav.${menu}`)), screens(menu, screen));
}

// Which version runs here. Known without the game, so it stands there even when nothing else does.
const REPOSITORY = "https://github.com/hennischd/fm-assistantcoach";
const own = fetch("/api/version").then((response) => (response.ok ? response.json() : {})).catch(() => ({}));
async function showVersion() {
  const { version, tested_game: game } = await own;
  const link = (text, path = "", site = REPOSITORY) => el("a", { href: site + path, target: "_blank", rel: "noopener noreferrer" }, text);
  document.getElementById("about").replaceChildren(el("span", {}, t("version.by", { name: "Hennisch" })), link("GitHub"), link(t("version.license"), "/blob/HEAD/LICENSE"),
    link(t("version.adapted", { name: "Kaderkompass" }), "", "https://github.com/grimmok/Kaderkompass"),
    ...(version ? [el("span", { class: "end" }, t("version.tested", { game })), link(t("version.own", { version }), "/blob/HEAD/CHANGELOG.md")] : []));
}
// After half an update the plugin in the game and this page don't belong together, and answers may be wrong or missing.
function compareVersions({ bridge, bridge_needed: needed }) {
  const box = document.getElementById("mismatch");
  box.hidden = !bridge || !needed || bridge === needed;
  if (!box.hidden) box.replaceChildren(el("h2", {}, t("version.mismatch")), el("p", {}, t("version.mismatch_help", { plugin: bridge, needed })),
    el("p", {}, el("a", { href: `${REPOSITORY}#aktualisieren`, target: "_blank", rel: "noopener noreferrer" }, t("version.how"))));
}

const state = (status) => `${status.club} ${status.game_date} ${status.warning} ${status.bridge}`;
let drawing = 0;
async function draw() {
  const mine = ++drawing;
  const here = place();
  drawMenu(here);
  document.body.dataset.section = here.view === start ? "start" : "other";
  view.replaceChildren(el("p", { class: "loading" }, t("common.loading")));
  let content;
  try {
    const status = await read("status");
    if (mine === drawing) connect(status.career_loaded ? [status.club, day(status.game_date)] : [t("connection.no_career")]);
    if (mine === drawing) compareVersions(status);
    shown = state(status);
    if (status.warning) {
      answers = new Map();
      content = wrongTeam(status);
    } else if (status.career_loaded) content = await here.view();
    else {
      answers.delete("status");
      content = [el("h1", {}, t("problem.no_career")), card(null, el("p", {}, t("problem.no_career_help")))];
    }
  } catch (error) {
    if (mine === drawing && !answers.has("status")) connect([t("connection.none")]);
    // The team can change while the page is open. A kept status wouldn't know.
    if (error.status === 503) answers.delete("status");
    const status = error.status === 503 ? await read("status").catch(() => ({})) : {};
    content = status.warning ? wrongTeam(status) : problem(error);
  }
  // Someone may have moved on to another section meanwhile.
  if (mine !== drawing) return;
  view.replaceChildren(...content.flat().filter(Boolean));
  // The menu already says where one is; only readers that can't see it need a heading.
  if (!view.querySelector("h1")) view.prepend(el("h1", { class: "unseen" }, `${t(`nav.${here.menu}`)}: ${t(`nav.${here.screen}`)}`));
  if (kept?.hash === location.hash) scrollTo(0, kept.top);
  if (!here.player) kept = null;
  announce();
  if (answers.has("squad")) remember();
}

document.getElementById("chat").addEventListener("click", () => openChat());
document.getElementById("setup").addEventListener("click", openSetup);
document.getElementById("refresh").addEventListener("click", () => { answers = new Map(); draw(); });
// Back from a player's page, a list stands where it was left.
let kept = null;
window.addEventListener("hashchange", (event) => {
  if (place().player && !event.oldURL.includes("#player/")) kept = { hash: new URL(event.oldURL).hash, top: scrollY };
  scrollTo(0, 0);
  outdate();
  draw();
});

const connect = (parts) => connection.replaceChildren(el("strong", {}, parts[0]), ...(parts[1] ? [el("span", {}, parts[1])] : []));
// The next match stands in the head as in the game; it only changes with the day.
let announced = {};
async function announce() {
  if (!answers.has("status")) return;
  const status = await read("status");
  if (!status.career_loaded || status.warning) return;
  const key = `${status.club} ${status.game_date}`;
  if (announced.key !== key) {
    const next = await read("matches").then((matches) => matches.upcoming[0], () => undefined);
    if (next === undefined) return;
    announced = { key, next };
  }
  if (announced.next) connect([`${status.club}, ${day(status.game_date)}`, `${show(announced.next.opponent)}, ${countdown(status.game_date, announced.next.date)}`]);
}

// Finds a player from everywhere.
const find = document.getElementById("find");
const hits = document.getElementById("hits");
async function look() {
  const name = find.value.trim().toLocaleLowerCase(texts.locale);
  const players = name ? await read("squad").then((squad) => squad.players, () => []) : [];
  if (name !== find.value.trim().toLocaleLowerCase(texts.locale)) return;
  const found = players.filter((player) => show(player.name).toLocaleLowerCase(texts.locale).includes(name)).slice(0, 8);
  hits.replaceChildren(...(found.length ? found.map((player) => el("li", {}, el("a", { href: `#player/${player.id}` }, player.name, el("small", {}, show(player.positions))))) : [el("li", { class: "soft" }, t("squad.nothing"))]));
  hits.hidden = !name;
}
const forget = () => { hits.hidden = true; };
find.addEventListener("input", look);
find.addEventListener("focus", look);
find.addEventListener("keydown", (event) => {
  if (event.key === "Escape") forget();
  if (event.key === "Enter") hits.querySelector("a")?.click();
});
hits.addEventListener("mousedown", (event) => event.preventDefault());
hits.addEventListener("click", () => { find.value = ""; find.blur(); forget(); });
find.parentElement.addEventListener("focusout", (event) => { if (!find.parentElement.contains(event.relatedTarget)) forget(); });
// Coming back from the game: the day may have moved on, or the career may be open by now.
let shown = null;
document.addEventListener("visibilitychange", async () => {
  if (document.visibilityState !== "visible") return;
  const during = drawing;
  answers.delete("status");
  const status = await read("status").catch(() => ({}));
  const now = state(status);
  if (during !== drawing || now === shown) return;
  answers = new Map([["status", Promise.resolve(status)]]);
  if (!status.club) answers.delete("status");
  draw();
});

// The choices behind the gear. Private windows may refuse to store anything; a choice then lasts until the page closes.
function choice(name, preferred, apply) {
  const options = [...document.querySelectorAll(`#settings [name=${name}]`)];
  const pick = (value) => { options.find((option) => option.value === value).checked = true; return apply(value); };
  const known = (value) => options.some((option) => option.value === value);
  let kept = null;
  try { kept = localStorage.getItem(name); } catch { /* see above */ }
  for (const option of options) {
    option.addEventListener("change", () => {
      pick(option.value);
      try { localStorage.setItem(name, option.value); } catch { /* see above */ }
    });
  }
  pick([kept, ...preferred].find(known));
}

const label = () => { for (const node of document.querySelectorAll("[data-t]")) node.textContent = t(node.dataset.t); };
let wanted;
async function speak(language) {
  wanted = language;
  const loaded = await (await fetch(`/lang/${language}.json`)).json();
  if (wanted !== language) return;
  texts = loaded;
  talking?.forget(); // it is still in the old language; the next one loads the conversation again
  document.documentElement.lang = language;
  label();
  for (const node of document.querySelectorAll("[data-t-label]")) node.setAttribute("aria-label", t(node.dataset.tLabel));
  connect([t("connection.connecting")]);
  showVersion();
  find.placeholder = t("nav.find");
  await draw();
}

choice("look", ["flutlicht"], (look) => { document.documentElement.dataset.look = look; repaint?.(); });
choice("ai", ["claude"], (chosen) => {
  ai = chosen;
  if (!texts.locale) return; // the language is still to come and writes everything
  talking?.forget(); // each AI has a conversation of its own
  label();
  draw();
});
// Where the page opens isn't kept here but in the co-trainer's own file, because it counts before there is a page.
(async () => {
  const options = [...document.querySelectorAll("#settings [name=open_in]")];
  const mark = (settings) => { for (const option of options) option.checked = option.value === settings.open_in; };
  const load = async () => {
    const settings = await (await fetch("/api/settings")).json();
    windowed = settings.window;
    mark(settings);
  };
  for (const option of options) {
    option.addEventListener("change", async () => {
      const saved = await send("/api/settings", { open_in: option.value }).catch(() => ({ ok: false }));
      document.getElementById("next-start").textContent = t(saved.ok ? "settings.next_start" : "settings.not_saved");
      if (!saved.ok) await load();
    });
  }
  await load();
})().catch(() => {});
choice("language", [...navigator.languages.map((language) => language.slice(0, 2)), "en"], speak);
