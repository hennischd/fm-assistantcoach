"use strict";

// The index per role: the squad as a table, the best eleven and bench, and the scouts' players against the user's own.
// Loaded before app.js, whose helpers are used here.

const GROUPS = { keeper: ["GK"], centre: ["DC"], full: ["DR", "DL", "WBR", "WBL"], holding: ["DM"], midfield: ["MC"], wing: ["MR", "ML", "AMR", "AML"], attack: ["AMC"], striker: ["ST"] };
const picked = { phase: "in_possession", group: "all", role: "", youth: false, extra: 0, oldest: null, nation: "", skill: "", least: 12, potential: "", ends: "" };
const BENCH = 9;
// Below this a difference between two players says little, so whoever holds a place keeps it.
const NOISE = 2;
// What a sale could add to the transfer budget, in the user's currency.
const EXTRAS = [0, 5e5, 1e6, 2e6, 5e6, 1e7];
const STEP = 5e5;
const POTENTIAL = [2, 2.5, 3, 3.5, 4, 4.5, 5];
const LEAST = Array.from({ length: 13 }, (_, i) => 8 + i);
const AGES = Array.from({ length: 19 }, (_, i) => 17 + i);
const EVEN = 5; // from here on an arrow points straight up or down

const roleKey = (entry) => `${entry.phase}|${entry.position}|${entry.role}`;
const points = (value) => el("b", { class: `index ${level(value, 65, 55)}` }, show(value));
const signed = (value) => (value > 0 ? `+${value}` : value < 0 ? `−${-value}` : "0");
const difference = (value) => (typeof value === "number" ? by(value, el("b", { class: value > 0 ? "good" : value < 0 ? "low" : "" }, signed(Math.round(value * 100) / 100).replace(".", (1.1).toLocaleString(texts.locale)[1]))) : by(null, EMPTY));
const teamOf = (player) => player.team || t(player.first_team_squad ? "roles.first" : "roles.second");
const oneDecimal = (value) => by(value, typeof value === "number" ? value.toLocaleString(texts.locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : EMPTY);

function movement(change) {
  if (!change) return by(null, EMPTY);
  const value = change.change;
  const arrow = value >= EVEN ? "↑" : value > 0 ? "↗" : value <= -EVEN ? "↓" : value < 0 ? "↘" : "→";
  return by(value, el("b", { class: value > 0 ? "good" : value < 0 ? "low" : "faint", title: t("roles.between", { since: day(change.since), until: day(change.until) }) }, `${arrow} ${signed(value)}`));
}

// The best of a player's roles that the choices above the table leave.
function matching(player, { phase, group, role }) {
  return player.roles.filter((entry) => entry.phase === phase && (group === "all" || GROUPS[group].includes(entry.position)) && (!role || entry.role === role)).sort((a, b) => b.index - a.index);
}

function options(select, entries, chosen) {
  select.replaceChildren(...entries.map(([value, label]) => el("option", { value, ...(value === chosen ? { selected: "" } : {}) }, label)));
  return select;
}

// Phase, position and role. Redraws by itself which roles there are to choose from.
function roleFilter(roles, changed) {
  const name = `filter-${Math.random()}`;
  const radios = (field, values, label) => el("div", { class: "switch", role: "group", "aria-label": label }, values.map(([value, text]) =>
    el("label", {}, el("input", { type: "radio", name: `${name}-${field}`, ...(picked[field] === value ? { checked: "" } : {}), onchange: () => { picked[field] = value; fill(); changed(); } }), el("span", {}, text))));
  const select = el("select", { "aria-label": t("roles.role"), onchange: () => { picked.role = select.value; changed(); } });
  const fill = () => {
    const known = new Map(roles.filter((role) => role.phase === picked.phase && (picked.group === "all" || GROUPS[picked.group].includes(role.position))).map((role) => [role.role, role.name]));
    if (!known.has(picked.role)) picked.role = "";
    options(select, [["", t("roles.any")], ...[...known].sort((a, b) => a[1].localeCompare(b[1], texts.locale))], picked.role);
  };
  fill();
  return el("div", { class: "bar filter" },
    radios("phase", [["in_possession", t("common.in_possession")], ["out_of_possession", t("common.out_of_possession")]], t("common.phase")),
    radios("group", ["all", ...Object.keys(GROUPS)].map((group) => [group, t(`roles.groups.${group}`)]), t("squad.position")), select);
}

const inShort = (value, currency) => `${value.toLocaleString(texts.locale, { notation: "compact", maximumFractionDigits: 2 })} ${currency}`;

// Only players the transfer budget pays for, if need be with some money on top, and those who soon cost no fee. null if the game gives no budget.
function budgetFilter({ transfer_budget: budget, currency }, on, changed) {
  if (typeof budget !== "number") return null;
  const name = `extra-${Math.random()}`;
  const money = (value) => inShort(value, currency);
  const only = el("input", { type: "checkbox", ...(on ? { checked: "" } : {}), onchange: () => changed() });
  const total = el("output", {});
  const presets = EXTRAS.map((value) => el("input", { type: "radio", name, onchange: () => add(value) }));
  const less = el("button", { type: "button", class: "pick", "aria-label": t("roles.extra_less"), onclick: () => add(Math.max(0, extra - STEP)) }, "−");
  const more = el("button", { type: "button", class: "pick", "aria-label": t("roles.extra_more"), onclick: () => add(extra + STEP) }, "+");
  const refresh = () => {
    EXTRAS.forEach((value, i) => { presets[i].checked = value === extra; });
    less.disabled = !extra;
    amount.textContent = `+ ${money(extra)}`;
    total.textContent = t("roles.up_to", { amount: money(budget + extra) });
  };
  let extra = picked.extra;
  const amount = el("b", { class: "amount" });
  const add = (value) => { extra = picked.extra = value; only.checked = true; refresh(); changed(); };
  refresh();
  return {
    fits: (player) => !only.checked || Boolean(player.free_from) || (typeof player.value_up_to === "number" && player.value_up_to <= Math.max(0, budget + extra)),
    node: el("div", { class: "budget" }, el("label", { class: "check" }, only, t("roles.budget_only", { amount: money(budget) })),
      el("div", { class: "bar filter" }, el("span", {}, t("roles.extra")),
        el("div", { class: "switch", role: "group", "aria-label": t("roles.extra") }, EXTRAS.map((value, i) => el("label", {}, presets[i], el("span", {}, value ? money(value) : t("roles.extra_none"))))),
        el("span", { class: "steps" }, less, amount, more), total, el("a", { href: "#recruitment/sales" }, t("roles.to_sales")))),
  };
}

// Only players up to an age; one whose age isn't known stays. Whoever uses it sets changed, so a new choice shows without reading the game again.
function ageFilter() {
  const filter = {
    changed: () => {},
    fits: (player) => picked.oldest === null || !(player.age > picked.oldest),
  };
  filter.node = options(el("select", { "aria-label": t("replace.oldest"), onchange: () => { picked.oldest = Number(filter.node.value) || null; filter.changed(); } }),
    [["", t("replace.any_age")], ...AGES.map((age) => [String(age), t("replace.up_to_age", { age })])], String(picked.oldest ?? ""));
  return filter;
}

// The choices above a list of players that follow from who is in it. Each check says true, false, or null if that isn't known of
// a player. The last choices stay for the next search as long as they are offered there.
function listFilter({ players, names, first }, changed) {
  const checks = [];
  const nodes = [];
  const add = (label, field, entries, check) => {
    if (!entries.some(([value]) => String(value) === String(picked[field]))) picked[field] = "";
    const select = options(el("select", { "aria-label": label, onchange: () => { picked[field] = select.value; changed(); } }), entries.map(([value, text]) => [String(value), text]), String(picked[field]));
    nodes.push(select);
    checks.push((player) => (picked[field] === "" ? true : check(player)));
    return select;
  };
  const compare = new Intl.Collator(texts.locale).compare;
  const nations = [...new Set(players.map((player) => player.nation).filter(Boolean))].sort(compare);
  if (nations.length) add(t("replace.nation"), "nation", [["", t("replace.any_nation")], ...nations.map((name) => [name, name])], (player) => (player.nation ? player.nation === picked.nation : null));

  const known = [...new Set(players.flatMap((player) => Object.keys(player.attributes)))].filter((id) => names[id]);
  if (known.length) {
    // What counts for the place comes first.
    const rank = (id) => { const at = first.indexOf(Number(id)); return at < 0 ? first.length : at; };
    known.sort((a, b) => rank(a) - rank(b) || compare(names[a], names[b]));
    const least = options(el("select", { "aria-label": t("replace.least"), onchange: () => { picked.least = Number(least.value); changed(); } }), LEAST.map((value) => [String(value), t("replace.from", { value })]), String(picked.least));
    const which = add(t("replace.attribute"), "skill", [["", t("replace.any_attribute")], ...known.map((id) => [id, names[id]])], (player) => {
      const value = amount(player.attributes[picked.skill]);
      return typeof value === "number" ? value >= picked.least : null;
    });
    const refresh = () => { least.disabled = !which.value; };
    which.addEventListener("change", refresh);
    refresh();
    nodes.push(least);
  }
  if (players.some((player) => typeof player.potential_stars === "number")) {
    add(t("player.potential"), "potential", [["", t("replace.any_potential")], ...POTENTIAL.map((value) => [value, t("replace.potential_from", { value: decimal(value) })])],
      (player) => (typeof player.potential_stars === "number" ? player.potential_stars >= Number(picked.potential) : null));
  }
  const years = [...new Set(players.map((player) => player.contract_until?.slice(0, 4)).filter(Boolean))].sort();
  if (years.length) {
    // Whoever has no club has no contract left to wait for.
    add(t("contracts.until"), "ends", [["", t("replace.any_end")], ...(players.some((player) => player.free_from) ? [["free", t("replace.free_soon")]] : []), ...years.map((year) => [year, t("replace.ends_by", { year })])], (player) => {
      if (!player.club) return true;
      if (!player.contract_until) return null;
      return picked.ends === "free" ? Boolean(player.free_from) : player.contract_until.slice(0, 4) <= picked.ends;
    });
  }
  const answers = (player) => checks.map((check) => check(player));
  return {
    node: nodes.length ? el("div", { class: "bar filter" }, nodes) : null,
    fits: (player) => answers(player).every((answer) => answer === true),
    skill: () => names[picked.skill],
    // Nothing speaks against the player, but something chosen isn't known.
    unknown: (player) => { const given = answers(player); return !given.includes(false) && given.includes(null); },
  };
}

const freeFrom = (player) => (player.free_from ? el("small", { class: "good" }, t("roles.free_from", { date: day(player.free_from) })) : null);
const INJURY = /verletz|injur/i; // The game gives the scouts' remarks only as text.
// The upper end of what the scouts expect a player to ask for.
const wageDemand = (player) => { const wage = player.wage_demand?.findLast(Boolean); return wage ? el("small", {}, t("replace.wage", { wage })) : null; };
function concerns({ cons = [] }) {
  if (!cons.length) return null;
  const risk = cons.some((text) => INJURY.test(text));
  return el("details", { class: "verdict" }, el("summary", {}, t("replace.concerns", { count: cons.length }), risk ? " " : null, risk ? el("span", { class: "tag low" }, t("replace.injury")) : null),
    el("ul", {}, cons.map((text) => el("li", {}, text))));
}
const roleCell = (entry, roles) => by(`${entry.position} ${entry.role}`, el("span", { class: "role" }, el("span", { class: `spot ${line(entry.position)}` }, position(entry.position)), ` ${roles.get(roleKey(entry)).name}`));
const alsoGood = (entries, roles) => {
  const seen = new Set([entries[0].role]);
  const others = entries.filter((entry) => !seen.has(entry.role) && seen.add(entry.role)).slice(0, 2);
  return by(others.length ? others[0].index : null, el("span", { class: "soft" }, others.map((entry) => `${roles.get(roleKey(entry)).short} ${entry.index}`).join(" · ") || EMPTY));
};
const starPair = (player) => by(player.stars, typeof player.stars === "number" ? el("span", { title: t("roles.star_pair") }, `${decimal(player.stars)} / ${decimal(player.potential_stars)} ★`) : EMPTY);

// A table without the columns nobody has a value in, such as match ratings before the first match.
function filled(columns, players) {
  const cells = players.map((player) => columns.map(([, cell]) => cell(player)));
  const used = columns.map(([, , optional], i) => !optional || cells.some((row) => row[i] && row[i].value !== null && row[i].value !== undefined));
  return table(columns.filter((_, i) => used[i]).map(([head]) => head), cells.map((row) => row.filter((_, i) => used[i])));
}

const PER_90 = ["goals", "xg", "assists", "xa", "shots_on_target", "key_passes", "chances_created", "passes_completed", "progressive_passes", "crosses_completed", "dribbles", "tackles_won", "interceptions", "headers_won", "clearances", "possession_won", "pressures_completed", "saves", "conceded", "clean_sheets", "goals_prevented"];
const KEEPER = ["saves", "conceded", "clean_sheets", "goals_prevented"];
const FEW_MINUTES = 270; // three matches
const amount = (value) => (typeof value === "string" ? value.split("-").reduce((sum, part) => sum + Number(part), 0) / value.split("-").length : value);

// Two players side by side in one role. basis is the figure both have been rated by.
function versus(one, other, roles, names, basis, close) {
  const shared = one.roles.filter((entry) => entry.phase === picked.phase && other.roles.some((theirs) => roleKey(theirs) === roleKey(entry))).sort((a, b) => b.index - a.index);
  const body = el("div", {});
  const head = el("div", { class: "bar" }, el("h2", {}, t("roles.versus", { one: one.name, other: other.name })));
  const wanted = shared.find((entry) => entry.role === picked.role) || shared[0];
  const select = !wanted ? null : options(el("select", { "aria-label": t("roles.role"), onchange: () => draw() }), shared.map((entry) => [roleKey(entry), `${position(entry.position)}, ${roles.get(roleKey(entry)).name}`]), roleKey(wanted));
  if (select) head.append(select);
  const draw = () => {
    const role = select && roles.get(select.value);
    const [mine, theirs] = [one, other].map((player) => (select ? player.roles.find((entry) => roleKey(entry) === select.value) : {}));
    const row = (label, a, b, plain = false, fewer = false) => {
      const [first, second] = [amount(a), amount(b)];
      if (typeof first !== "number" && typeof second !== "number") return null;
      return [label, by(first ?? null, typeof a === "string" ? a : decimal(a)), by(second ?? null, typeof b === "string" ? b : decimal(b)), typeof first === "number" && typeof second === "number" ? (plain ? by(first - second, signed(first - second)) : by(first - second, el("span", { class: fewer ? "fewer" : "" }, difference(first - second).content))) : by(null, EMPTY)];
    };
    const heads = [one.name, other.name, t("roles.difference")];
    const skillRow = (kind) => (id) => row(el("span", { class: kind }, skill({ attribute_id: id, name: names[id] })), one.attributes[id], other.attributes[id]);
    const own = (entry) => (basis === "attributes" ? entry.attributes : entry[basis] ?? entry.index);
    const keepers = [one, other].some((player) => player.roles.some((entry) => entry.position === "GK"));
    const figures = PER_90.filter((name) => keepers === KEEPER.includes(name)).map((name) => row(t(`roles.per_90.${name}`), one.per_90?.[name], other.per_90?.[name], false, name === "conceded")).filter(Boolean);
    const early = [one, other].filter((player) => player.per_90 && player.minutes < FEW_MINUTES).map((player) => player.name);
    const attributes = !role ? el("p", {}, t("roles.nothing_shared")) : el("div", {},
      table([t("roles.role_attributes"), ...heads], [...role.key.map(skillRow("key")), ...role.useful.map(skillRow("useful"))].filter(Boolean)),
      el("p", { class: "legend soft" }, el("span", { class: "key" }, t("training.key")), el("span", { class: "useful" }, t("training.useful"))));
    const overall = table([t("roles.overall"), ...heads], [
      row(t("roles.index"), own(mine), own(theirs)), row(t("roles.attributes"), mine.attributes, theirs.attributes), row(t("roles.stars_here"), mine.stars, theirs.stars),
      row(t("player.potential"), one.potential_stars, other.potential_stars), row(t("squad.age"), one.age, other.age, true),
      row(t("roles.performance"), one.average_rating, other.average_rating), row(t("roles.form"), one.last_five_average, other.last_five_average),
      row(t("nav.training"), one.training_rating, other.training_rating), row(t("roles.minutes"), one.minutes, other.minutes, true),
      row(t("roles.development"), one.development?.this_season?.change, other.development?.this_season?.change)].filter(Boolean));
    body.replaceChildren(el("div", { class: "grid two versus" }, ...(figures.length
      ? [el("div", {}, attributes, overall), el("div", {}, table([t("roles.per_90_title"), ...heads], figures), early.length ? el("p", { class: "soft" }, t("roles.few_minutes", { players: together(early), least: FEW_MINUTES })) : null)]
      : [attributes, el("div", {}, overall)])));
  };
  draw();
  head.append(el("button", { type: "button", onclick: close }, t("common.close")));
  return el("section", { class: "card" }, head, body);
}

const unknownRoles = ({ roles_without_attributes: missing }) => (missing.length ? el("p", { class: "hint" }, t("roles.no_marks", { count: missing.length })) : null);
const missingFigures = ({ unread }) => (unread?.length ? el("p", { class: "hint" }, t("roles.old_plugin")) : null);

// The other teams of the club, only read when asked for: they take the game as long again.
function youthSwitch(redraw) {
  const note = el("span", { class: "soft", role: "status" });
  const input = el("input", { type: "checkbox", ...(picked.youth ? { checked: "" } : {}), onchange: async () => {
    picked.youth = input.checked;
    note.textContent = picked.youth ? t("roles.youth_loading") : "";
    try { await redraw(); note.textContent = ""; } catch (error) { note.textContent = t("common.unreadable", { error: error.message }); }
  } });
  return el("label", { class: "check" }, input, t("roles.youth"), note);
}

// Every role is a question of its own to the game, so say why it takes longer than elsewhere.
function rated() {
  const note = view.querySelector(".loading");
  if (note) note.textContent = t("roles.loading");
  return read("ratings");
}

async function withYouth(data) {
  if (!picked.youth) return data;
  const youth = await read("ratings-youth");
  const roles = new Map([...data.roles, ...youth.roles].map((role) => [roleKey(role), role]));
  return { ...data, roles: [...roles.values()], players: [...data.players, ...youth.players], unread: [...data.unread, ...youth.unread] };
}

async function rolesView() {
  const squad = await rated();
  const chosen = [];
  const [filter, list, duel, notes] = [el("div", {}), el("div", {}), el("div", {}), el("div", { class: "notes" })];
  let data = squad;
  const draw = () => {
    const roles = new Map(data.roles.map((role) => [roleKey(role), role]));
    const best = new Map(data.players.map((player) => [player, matching(player, picked)]).filter(([, entries]) => entries.length));
    const players = [...best.keys()].sort((a, b) => best.get(b)[0].index - best.get(a)[0].index);
    const pick = (player) => {
      const at = chosen.indexOf(player.id);
      if (at >= 0) chosen.splice(at, 1);
      else chosen.splice(0, Math.max(0, chosen.length - 1), player.id);
      draw();
    };
    list.replaceChildren(players.length ? filled([
      [t("roles.compare"), (player) => by(chosen.includes(player.id) ? 1 : 0, el("button", { type: "button", class: "pick", "aria-pressed": String(chosen.includes(player.id)), "aria-label": t("roles.compare_with", { player: player.name }), onclick: () => pick(player) }, chosen.includes(player.id) ? "✓" : "+"))],
      [t("common.player"), (player) => by(player.name, el("span", { class: "who" }, player.team ? show(player.name) : nameLink(player), player.available === false ? el("small", { class: "low" }, t(player.loaned_out ? "roles.away" : player.injured ? "common.injured" : `common.${player.out || "banned"}`)) : null))],
      [t("roles.team"), (player) => teamOf(player)],
      [t("squad.age"), (player) => by(player.age, show(player.age))],
      [t("roles.role"), (player) => roleCell(best.get(player)[0], roles)],
      [t("roles.index"), (player) => by(best.get(player)[0].index, points(best.get(player)[0].index))],
      [t("roles.also"), (player) => alsoGood(best.get(player), roles)],
      [t("roles.stars"), starPair, true],
      [t("roles.attributes"), (player) => by(best.get(player)[0].attributes, show(best.get(player)[0].attributes)), true],
      [t("roles.development"), (player) => movement(player.development?.this_season), true],
      [t("roles.performance"), (player) => by(player.average_rating ?? null, decimal(player.average_rating)), true],
      [t("nav.training"), (player) => oneDecimal(player.training_rating), true],
      [t("roles.form"), (player) => by(player.last_five_average ?? null, decimal(player.last_five_average)), true],
      [t("roles.minutes"), (player) => by(player.minutes || null, show(player.minutes)), true],
      [t("roles.last_season"), (player) => by(player.last_season?.average_rating ?? null, player.last_season ? `${decimal(player.last_season.average_rating)} (${player.last_season.appearances})` : EMPTY), true],
      [t("roles.development_before"), (player) => movement(player.development?.last_season), true],
      [t("roles.now"), (player) => by(player.rising + player.falling ? player.rising - player.falling : null, player.rising + player.falling ? el("span", {}, el("span", { class: "good" }, `▲ ${player.rising}`), " ", el("span", { class: "low" }, `▼ ${player.falling}`)) : EMPTY), true],
    ], players) : el("p", {}, t("roles.nobody")));
    const pair = chosen.map((id) => data.players.find((player) => player.id === id)).filter(Boolean);
    duel.replaceChildren(...(pair.length === 2 ? [versus(...pair, roles, data.attribute_names, "index", () => { chosen.length = 0; draw(); })] : pair.length ? [el("p", { class: "hint" }, t("roles.one_more", { player: pair[0].name }))] : []));
    const since = data.players.map((player) => player.development?.this_season?.since).filter(Boolean).sort()[0];
    notes.replaceChildren(...[unknownRoles(data), missingFigures(data), el("p", { class: "soft" }, since ? t("roles.since", { since: day(since) }) : t("roles.no_development")),
      !data.unread.includes("last_season") && data.players.every((player) => !player.last_season) ? el("p", { class: "soft" }, t("roles.no_last_season")) : null, el("p", { class: "soft" }, t("roles.basis"))].filter(Boolean));
  };
  const redraw = async () => {
    data = await withYouth(squad);
    filter.replaceChildren(roleFilter(data.roles, draw));
    draw();
  };
  await redraw();
  return [duel, card(t("roles.title"), el("p", {}, t("roles.intro")), filter, youthSwitch(redraw), list, notes)];
}

// Gives each seat a player so that the sum is highest: every seat filled comes first. worth(player, seat) is null for a no.
function seat(players, count, worth) {
  const full = 1 << count;
  let best = new Float64Array(full).fill(-Infinity);
  best[0] = 0;
  const taken = players.map((player) => {
    const values = Array.from({ length: count }, (_, i) => worth(player, i));
    const [next, by] = [best.slice(), new Int8Array(full).fill(-1)];
    for (let mask = 0; mask < full; mask++) {
      if (best[mask] === -Infinity) continue;
      for (let i = 0; i < count; i++) {
        const filled = mask | (1 << i);
        if (values[i] === null || filled === mask) continue;
        const sum = best[mask] + 1000 + values[i];
        if (sum > next[filled]) { next[filled] = sum; by[filled] = i; }
      }
    }
    best = next;
    return by;
  });
  let mask = best.reduce((top, value, i) => (value > best[top] ? i : top), 0);
  const result = Array(count).fill(null);
  for (let p = players.length - 1; p >= 0; p--) {
    const i = taken[p][mask];
    if (i >= 0) { result[i] = players[p]; mask ^= 1 << i; }
  }
  return result;
}

async function elevenView() {
  const squad = await rated();
  const PHASES = ["in_possession", "out_of_possession"];
  // Remembered per formation, because another one has other places.
  const store = `eleven ${squad.formation_in_possession} ${squad.formation_out_of_possession}`;
  let choices = { places: {}, bench: {} };
  try { choices = { ...choices, ...JSON.parse(localStorage.getItem(store)) }; } catch { /* nothing kept, or not allowed to */ }
  const keep = () => { try { localStorage.setItem(store, JSON.stringify(choices)); } catch { /* lasts until the page closes */ } };
  const [starting, bench, drawing, summary, notes] = [el("div", {}), el("div", {}), el("div", {}), el("div", {}), el("div", { class: "notes" })];
  let data = squad;

  const draw = () => {
    const places = data.lineup.map((slot, i) => ({ slot, wanted: PHASES.map((phase) => ({ phase, position: (slot[`position_${phase}`] || "").split(" ")[0], role: choices.places[i]?.[phase] || slot[`role_${phase}`] })).filter((part) => part.position) }));
    const lookup = new Map(data.players.map((player) => [player, new Map(player.roles.map((entry) => [roleKey(entry), entry]))]));
    const at = (player, { phase, position: spot, role }) => {
      if (role !== "best") return lookup.get(player).get(`${phase}|${spot}|${role}`) || null;
      return player.roles.filter((entry) => entry.phase === phase && entry.position === spot).sort((a, b) => b.index - a.index)[0] || null;
    };
    const rate = (player, wanted) => {
      const found = wanted.map((part) => at(player, part));
      return !found.length || found.includes(null) ? null : found.reduce((sum, entry) => sum + entry.index, 0) / found.length;
    };
    const fit = data.players.filter((player) => player.available !== false);
    const eleven = seat(fit, places.length, (player, i) => {
      const value = rate(player, places[i].wanted);
      return value === null ? null : value + (player.id === places[i].slot.id ? NOISE : 0);
    });

    const names = new Map(data.roles.map((role) => [roleKey(role), role]));
    const known = (phase, spot) => data.roles.filter((role) => role.phase === phase && role.position === spot).sort((a, b) => a.name.localeCompare(b.name, texts.locale));
    const now = places.map(({ slot, wanted }) => { const player = data.players.find((one) => one.id === slot.id); return player ? rate(player, wanted) : null; });
    const then = eleven.map((player, i) => (player ? rate(player, places[i].wanted) : null));
    const roleSelect = (i, phase) => {
      const { slot, wanted } = places[i];
      const part = wanted.find((one) => one.phase === phase);
      if (!part) return EMPTY;
      const own = names.get(`${phase}|${part.position}|${slot[`role_${phase}`]}`);
      const auto = eleven[i] && part.role === "best" ? names.get(roleKey(at(eleven[i], part))).name : null;
      return options(el("select", { "aria-label": `${position(slot.position_in_possession)}, ${t(`common.${phase}`)}`, onchange: (event) => {
        choices.places[i] = { ...choices.places[i], [phase]: event.target.value };
        if (!event.target.value) delete choices.places[i][phase];
        keep(); draw();
      } }), [["", t("eleven.as_set", { role: own ? own.name : show(slot[`role_${phase}`]) })], ["best", auto ? t("eleven.best_is", { role: auto }) : t("eleven.best")], ...known(phase, part.position).map((role) => [role.role, role.name])], choices.places[i]?.[phase] || "");
    };
    const rest = (player) => [player ? teamOf(player) : EMPTY, by(player?.average_rating ?? null, decimal(player?.average_rating)), oneDecimal(player?.training_rating)];
    const person = (player) => (!player ? t("eleven.nobody") : player.team ? player.name : nameLink(player));
    starting.replaceChildren(table([t("squad.position"), t("common.player"), t("roles.index"), t("eleven.instead"), t("common.in_possession"), t("common.out_of_possession"), t("roles.team"), t("roles.performance"), t("nav.training")], eleven.map((player, i) => [
      el("span", { class: `spot ${line(places[i].slot.position_in_possession)}` }, position(places[i].slot.position_in_possession)), person(player), by(then[i], then[i] === null ? EMPTY : points(Math.round(then[i]))),
      player && player.id === places[i].slot.id ? EMPTY : by(show(places[i].slot.name), el("span", { class: "who" }, show(places[i].slot.name), el("small", {}, now[i] === null ? "" : t("eleven.has", { index: Math.round(now[i]) })))),
      by(null, roleSelect(i, PHASES[0])), by(null, roleSelect(i, PHASES[1])), ...rest(player)])));

    // On the bench first a keeper and one for each position of the eleven, then seconds where there are most places.
    const spots = places.map(({ wanted }) => wanted[0]?.position).filter(Boolean);
    const order = [...new Set(["GK", ...spots])];
    const seconds = [...spots].filter((spot) => spot !== "GK" && spots.filter((one) => one === spot).length > 1);
    const seats = [...order, ...seconds, ...order.slice(1)].slice(0, BENCH).map((spot, i) => {
      const chosen = choices.bench[i]?.split("|");
      if (chosen) return { wanted: [{ phase: PHASES[0], position: chosen[0], role: chosen[1] }], spot: chosen[0] };
      return { wanted: places.find((one) => one.wanted[0]?.position === spot)?.wanted || [], spot };
    });
    const left = fit.filter((player) => !eleven.includes(player));
    const second = seat(left, seats.length, (player, i) => rate(player, seats[i].wanted));
    const everyRole = Object.keys(PLACES).flatMap((spot) => known(PHASES[0], spot));
    bench.replaceChildren(table([t("eleven.seat"), t("common.player"), t("roles.index"), t("eleven.stands_for"), t("roles.team"), t("roles.performance"), t("nav.training")], second.map((player, i) => {
      const value = player ? rate(player, seats[i].wanted) : null;
      return [String(i + 1), person(player), by(value, value === null ? EMPTY : points(Math.round(value))),
        by(null, options(el("select", { "aria-label": t("eleven.seat_role", { count: i + 1 }), onchange: (event) => { if (event.target.value) choices.bench[i] = event.target.value; else delete choices.bench[i]; keep(); draw(); } }),
          [["", t("eleven.cover", { position: position(seats[i].spot) })], ...everyRole.map((role) => [`${role.position}|${role.role}`, `${position(role.position)}, ${role.name}`])], choices.bench[i] || "")), ...rest(player)];
    })));

    drawing.replaceChildren(...pitch({ ...data, lineup: data.lineup.map((slot, i) => ({ ...slot, id: eleven[i]?.team ? null : eleven[i]?.id, name: eleven[i]?.name })) }));
    const changed = eleven.filter((player, i) => player && player.id !== places[i].slot.id).length;
    const newcomers = eleven.filter((player) => player && !data.lineup.some((slot) => slot.id === player.id)).map((player) => player.name);
    const mean = (values) => Math.round(values.reduce((sum, value) => sum + value, 0) / values.length);
    const own = Object.keys(choices.places).some((i) => Object.keys(choices.places[i]).length) || Object.keys(choices.bench).length;
    summary.replaceChildren(...[
      el("p", {}, !changed ? t("eleven.fits") : newcomers.length ? t("eleven.new", { players: together(newcomers) }) : t("eleven.moved")),
      changed && !now.includes(null) && !then.includes(null) ? el("p", {}, t("eleven.mean", { then: mean(then), now: mean(now) })) : null,
      own ? el("p", {}, el("button", { type: "button", onclick: () => { choices = { places: {}, bench: {} }; keep(); draw(); } }, t("eleven.reset"))) : null].filter(Boolean));
    notes.replaceChildren(...[unknownRoles(data), missingFigures(data), el("p", { class: "soft" }, t("eleven.basis", { noise: NOISE })), picked.youth ? el("p", { class: "soft" }, t("eleven.youth_basis")) : null].filter(Boolean));
  };
  const redraw = async () => { data = await withYouth(squad); draw(); };
  await redraw();
  return [
    card(t("eleven.title"), el("p", {}, t("eleven.intro")), summary, youthSwitch(redraw), starting),
    el("div", { class: "grid wide-first" }, card(t("eleven.bench"), el("p", {}, t("eleven.bench_intro")), bench, notes), card(show(squad.tactic), drawing))];
}

const SHOWN = 60;
// The scouts' or the league's players, each against the best of the user's own in the same role.
function outsiders(found) {
  const roles = new Map(found.roles.map((role) => [roleKey(role), role]));
  const own = new Map(found.own.map((player) => [player.id, player]));
  const basis = found.basis === "attributes" ? "attributes" : "base";
  const [list, duel] = [el("div", {}), el("div", { class: "duel" })];
  // A whole league is mostly beyond any budget, while the scouts were sent for a reason.
  const budget = budgetFilter(found, basis === "attributes", () => draw());
  const open = (player, entry) => {
    const before = picked.role;
    picked.role = entry.role;
    duel.replaceChildren(versus({ ...player, roles: player.roles.filter((one) => one.position === entry.position || one.role !== entry.role) }, own.get(entry.own_best.id), roles, found.attribute_names, basis, () => duel.replaceChildren()));
    picked.role = before;
    duel.scrollIntoView();
  };
  const draw = () => {
    duel.replaceChildren();
    const best = new Map(found.players.map((player) => [player, matching(player, picked)[0]]).filter(([, entry]) => entry));
    const all = [...best.keys()];
    const players = all.filter((player) => !budget || budget.fits(player)).sort((a, b) => (best.get(b).difference ?? 100) - (best.get(a).difference ?? 100) || best.get(b).index - best.get(a).index);
    list.replaceChildren(...(players.length ? [filled([
      [t("roles.compare"), (player) => (best.get(player).own_best ? by(null, el("button", { type: "button", class: "pick", "aria-label": t("roles.compare_with", { player: player.name }), onclick: () => open(player, best.get(player)) }, "+")) : EMPTY)],
      [t("common.player"), (player) => by(player.name, candidate(player))],
      [t("player.club"), (player) => player.club || t("coaching.free")],
      [t("roles.role"), (player) => roleCell(best.get(player), roles)],
      [t("roles.index"), (player) => by(best.get(player).index, points(best.get(player).index))],
      [t("roles.own_best"), (player) => { const mine = best.get(player).own_best; return by(mine ? mine.name : null, mine ? el("span", { class: "who" }, el("span", {}, nameLink(mine), ` ${mine.index}`), own.get(mine.id).injured ? el("small", { class: "low" }, t("common.injured")) : null) : t("roles.no_own")); }],
      [t("roles.difference"), (player) => difference(best.get(player).difference)],
      [t("roles.stars"), starPair, true],
      [t("roles.attributes"), (player) => by(best.get(player).attributes, show(best.get(player).attributes))],
      [t("roles.performance"), (player) => by(player.average_rating ?? null, decimal(player.average_rating)), true],
      [t("roles.minutes"), (player) => by(player.minutes || null, show(player.minutes)), true],
      [t("contracts.value"), (player) => { const { value } = worth(player.value); return by(value, el("span", { class: "who" }, show(player.value), freeFrom(player) || (player.within_transfer_budget === false ? el("small", {}, t("scouting.over_budget")) : null))); }],
    ], players.slice(0, SHOWN)), players.length > SHOWN ? el("p", { class: "soft" }, t("roles.more", { shown: SHOWN, count: players.length })) : null].filter(Boolean) : [el("p", {}, t("roles.nobody"))]),
      ...(all.length > players.length ? [el("p", { class: "soft" }, t("roles.too_expensive", { count: all.length - players.length }))] : []));
  };
  const filter = roleFilter(found.roles, draw);
  draw();
  const unmarked = found.roles_without_attributes;
  const left = found.looked_at - found.players.length;
  return [filter, budget?.node, duel, list, el("div", { class: "notes" }, unmarked.length ? el("p", { class: "hint" }, t("roles.no_marks_outside", { count: unmarked.length })) : null, missingFigures(found), left > 0 && !unmarked.length ? el("p", { class: "soft" }, t("roles.left_out", { count: left })) : null,
    el("p", { class: "soft" }, t(`roles.outside_${basis}`)))].filter(Boolean);
}

// Who'd do better at one place of the tactic than whoever holds it now, out of everybody the co-trainer can see.
const SOURCES = [["rated-scouted", "scouting.scouts"], ["rated-league", "scouting.league"]];

function betterAt(slot, found, source) {
  const wanted = ["in_possession", "out_of_possession"].map((phase) => `${phase}|${(slot[`position_${phase}`] || "").split(" ")[0]}|${slot[`role_${phase}`]}`);
  const own = found.basis === "attributes" ? "attributes" : "base";
  const mine = found.own.find((player) => player.id === slot.id);
  const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
  return found.players.flatMap((player) => {
    // Without the ball he may stand where the game doesn't rate him; with it he has to fit.
    const entries = wanted.map((key) => player.roles.find((entry) => roleKey(entry) === key)).filter(Boolean);
    if (!entries.length || roleKey(entries[0]) !== wanted[0]) return [];
    const theirs = mine ? entries.map((entry) => mine.roles.find((one) => roleKey(one) === roleKey(entry))?.[own]) : [];
    const index = Math.round(mean(entries.map((entry) => entry.index)));
    const now = theirs.length && theirs.every((value) => typeof value === "number") ? Math.round(mean(theirs)) : null;
    return [{ player, found, source, index, now, better: now === null ? null : index - now, half: entries.length < 2 }];
  });
}

async function everywhere(slot) {
  const response = await send("/api/search-players", { position: slot.position_in_possession.split(" ")[0] });
  const body = await response.json();
  if (!response.ok) throw Object.assign(new Error(body.error), { matchOn: body.match_on });
  return body;
}

async function replacements(slot, world, age, tell) {
  const results = [];
  const failed = [];
  let matchOn = false;
  const here = `in_possession|${slot.position_in_possession.split(" ")[0]}|${slot.role_in_possession}`;
  // Without the role's attributes nobody can be rated, and searching would cost the user the filter for nothing.
  const unmarked = () => results.some(([found]) => found.roles.some((role) => roleKey(role) === here && !role.key.length));
  // One after the other: the game answers one question at a time.
  for (const [name, source] of [...SOURCES, ...(world ? [["", "replace.world"]] : [])]) {
    if (!name && unmarked()) break;
    tell(t(name ? "replace.loading" : "replace.loading_world", { source: t(source) }));
    try { results.push([await (name ? read(name) : everywhere(slot)), source]); } catch (error) { matchOn = Boolean(error.matchOn); failed.push(matchOn ? el("p", { class: "hint" }, t("replace.match_on")) : el("p", { class: "soft" }, `${t(source)}: ${t("common.unreadable", { error: error.message })}`)); }
  }
  const searched = results.find(([, source]) => source === "replace.world")?.[0];
  // The game refuses during a match before it touches the filter. How far any other failed search got isn't known here.
  if (world && !searched && !unmarked() && !matchOn) failed.push(el("p", {}, t("replace.filter_maybe_gone")));
  if (!results.length) return failed;
  if (unmarked()) return [el("p", { class: "hint" }, t("replace.unmarked"), world ? ` ${t("replace.not_searched")}` : ""), ...failed];
  const seen = new Set();
  const rated = results.flatMap(([found, source]) => betterAt(slot, found, source)).filter(({ player }) => !seen.has(player.id) && seen.add(player.id));
  rated.sort((a, b) => (b.better ?? 0) - (a.better ?? 0) || b.index - a.index);
  const better = rated.filter((one) => one.better === null || one.better > 0);
  const [list, duel] = [el("div", {}), el("div", { class: "duel" })];
  const budget = budgetFilter(results[0][0], true, () => draw());
  const filter = listFilter({
    players: better.map((one) => one.player), names: Object.assign({}, ...results.map(([found]) => found.attribute_names)),
    first: results[0][0].roles.find((role) => roleKey(role) === here)?.key || [],
  }, () => draw());
  const open = ({ player, found }) => {
    const before = { ...picked };
    Object.assign(picked, { phase: "in_possession", role: slot.role_in_possession });
    duel.replaceChildren(versus(player, found.own.find((one) => one.id === slot.id), new Map(found.roles.map((role) => [roleKey(role), role])), found.attribute_names, found.basis === "attributes" ? "attributes" : "base", () => duel.replaceChildren()));
    Object.assign(picked, before);
    duel.scrollIntoView();
  };
  const draw = () => {
    duel.replaceChildren();
    const affordable = ({ player }) => !budget || budget.fits(player);
    const young = better.filter(({ player }) => age.fits(player));
    const tooOld = better.length - young.length;
    const theirs = young.filter(({ player }) => filter.fits(player));
    const unknown = young.filter(({ player }) => filter.unknown(player)).length;
    const shown = theirs.filter(affordable);
    const close = shown.length ? [] : rated.filter((one) => !better.includes(one) && age.fits(one.player) && filter.fits(one.player) && affordable(one)).slice(0, 5);
    const reason = theirs.length ? "replace.too_expensive" : young.length ? "replace.nobody_fits" : tooOld ? "replace.too_old" : rated.length ? "replace.nobody" : "replace.unrated";
    const rows = (players) => filled([
      [t("roles.compare"), (one) => (one.now === null ? EMPTY : by(null, el("button", { type: "button", class: "pick", "aria-label": t("roles.compare_with", { player: one.player.name }), onclick: () => open(one) }, "+")))],
      [t("common.player"), ({ player }) => by(player.name, candidate(player))],
      [t("player.club"), ({ player }) => by(player.club || t("coaching.free"), el("span", { class: "who" }, player.club || t("coaching.free"), player.contract_until ? el("small", {}, t("replace.until", { date: day(player.contract_until) })) : null))],
      [t("scouting.source"), ({ source, player }) => by(t(source), el("span", { class: "who" }, t(source), player.interest?.in_a_transfer ? el("small", {}, player.interest.in_a_transfer) : null, concerns(player)))],
      [t("roles.index"), ({ index, half, player }) => by(index, el("span", { class: "who" }, points(index), half ? el("small", {}, t("replace.half")) : null, player.knowledge ? el("small", {}, player.knowledge) : null))],
      [t("roles.difference"), ({ better: value }) => difference(value), true],
      ...(picked.skill ? [[filter.skill(), ({ player }) => { const value = player.attributes[picked.skill]; return by(amount(value) ?? null, show(value)); }]] : []),
      [t("roles.stars"), ({ player }) => starPair(player), true],
      [t("contracts.value"), ({ player }) => by(player.value_up_to ?? null, el("span", { class: "who" }, show(player.value), freeFrom(player), wageDemand(player)))],
    ], players);
    list.replaceChildren(...(shown.length ? [rows(shown.slice(0, SHOWN)), shown.length > SHOWN ? el("p", { class: "soft" }, t("replace.more", { shown: SHOWN, count: shown.length })) : null].filter(Boolean)
      : [el("p", {}, t(reason, { count: theirs.length || young.length || tooOld, player: show(slot.name), age: picked.oldest })), ...(close.length ? [el("p", {}, t("replace.close")), rows(close)] : [])]),
    ...(shown.length && theirs.length > shown.length ? [el("p", { class: "soft" }, t("roles.too_expensive", { count: theirs.length - shown.length }))] : []),
    ...(unknown ? [el("p", { class: "soft" }, t("replace.not_known", { count: unknown }))] : []),
    ...(young.length && tooOld ? [el("p", { class: "soft" }, t("replace.older_too", { count: tooOld, age: picked.oldest }))] : []));
  };
  age.changed = draw;
  draw();
  const notes = !searched ? [] : [
    el("p", { class: "soft" }, t("replace.searched", { count: searched.found }), searched.interest.length ? ` ${t("replace.interest", { setting: searched.interest.join(", ") })}` : ""),
    el("p", {}, t("replace.filter_gone"))];
  return [filter.node, budget?.node, duel, list, ...failed, ...notes, el("p", { class: "soft" }, t("replace.basis", { count: rated.length }))].filter(Boolean);
}

async function replacementCard() {
  const { lineup } = await read("tactic");
  const places = lineup.filter((slot) => slot.position_in_possession);
  const label = (slot) => `${position(slot.position_in_possession)}${slot.name ? `, ${t("planning.search_now", { player: slot.name })}` : ""}`;
  const select = options(el("select", { "aria-label": t("replace.place") }), places.map((slot, i) => [String(i), label(slot)]), "0");
  const age = ageFilter();
  const result = el("div", {});
  // Asked for anew for every search, because each one costs the user the filter in the game.
  const world = el("input", { type: "checkbox" });
  const start = el("button", { type: "button", class: "strong", onclick: async () => {
    start.disabled = true;
    const wide = world.checked;
    world.checked = false;
    const slot = places[Number(select.value)];
    try {
      const found = await replacements(slot, wide, age, (text) => result.replaceChildren(el("p", { class: "soft" }, text)));
      result.replaceChildren(el("h3", {}, t("replace.found", { place: label(slot) })), ...found);
    } finally { start.disabled = false; }
  } }, t("replace.start"));
  return card(t("replace.title"), el("p", {}, t("replace.intro")), el("div", { class: "bar filter" }, select, age.node, start),
    el("label", { class: "check" }, world, el("span", { class: "who" }, t("replace.everywhere"), el("small", { class: "fair" }, t("replace.warning")))), result);
}

async function outsideView() {
  return [
    card(t("roles.scouted"), el("p", {}, t("roles.scouted_intro")), onDemand(t("roles.scouted_load"), t("roles.scouted_loading"), "rated-scouted", outsiders)),
    card(t("roles.league"), el("p", {}, t("roles.league_intro")), onDemand(t("roles.league_load"), t("roles.scouted_loading"), "rated-league", outsiders))];
}
