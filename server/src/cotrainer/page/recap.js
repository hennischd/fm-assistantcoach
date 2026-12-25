"use strict";

// The season as one picture to save or copy, drawn here in the browser: nothing is uploaded.
// Loaded before app.js, whose helpers are used here.

const PICTURE = { width: 1600, height: 1200, edge: 48, gap: 24 };
const BEST_OF = ["goals", "assists", "average_rating"];
const RESULTS = { won: "good", drawn: "fair", lost: "low" };
let repaint = null; // draws the picture again when the look changes

const loadImage = (path) => new Promise((resolve) => {
  const image = new Image();
  image.addEventListener("load", () => resolve(image));
  image.addEventListener("error", () => resolve(null)); // the colour of the ground does without it
  image.src = path;
});

// Writes and measures on a canvas in the page's fonts and the colours of the chosen look.
function brush(canvas) {
  const context = canvas.getContext("2d");
  const style = getComputedStyle(document.documentElement);
  const colour = (name) => style.getPropertyValue(`--${name}`).trim();
  const font = (size, weight = 500, family = "text") => `${weight} ${size}px ${colour(family)}`;
  const write = (text, x, y, { size = 24, weight = 500, family = "text", ink = "ink", align = "left", width = Infinity } = {}) => {
    let shown = String(text);
    context.font = font(size, weight, family);
    // A little smaller reads better than cut off.
    const fitting = Math.max(.78, width / context.measureText(shown).width);
    if (fitting < 1) context.font = font(size * fitting, weight, family);
    if (context.measureText(shown).width > width + 1) {
      while (shown.length > 1 && context.measureText(`${shown}…`).width > width + 1) shown = shown.slice(0, -1);
      shown = `${shown.trimEnd()}…`;
    }
    context.fillStyle = colour(ink);
    context.textAlign = align;
    context.fillText(shown, x, y);
    return context.measureText(shown).width;
  };
  // Several lines of at most this width. Returns where the next one would go.
  const paragraph = (text, x, y, width, options = {}) => {
    const { size = 24, weight = 500 } = options;
    context.font = font(size, weight);
    let line = "";
    for (const word of text.split(" ")) {
      const longer = line ? `${line} ${word}` : word;
      if (line && context.measureText(longer).width > width) {
        write(line, x, y, options);
        y += size * 1.35;
        line = word;
        context.font = font(size, weight);
      } else line = longer;
    }
    write(line, x, y, options);
    return y + size * 1.35;
  };
  const box = (x, y, width, height, fill, radius = 0, edge = null) => {
    context.beginPath();
    context.roundRect(x, y, width, height, radius);
    context.fillStyle = colour(fill);
    context.fill();
    if (edge) { context.strokeStyle = colour(edge); context.lineWidth = 1.5; context.stroke(); }
  };
  return { context, colour, font, write, paragraph, box };
}

const seasonName = (season) => (season ? `${season[0]}/${String(season[1]).slice(-2)}` : "");
const recapTitle = (data) => t(data.finished ? "recap.finished" : "recap.so_far", { season: seasonName(data.season), date: day(data.game_date) });
const missing = (data, part) => t(data.unreadable.includes(part) ? "recap.not_read" : `recap.nothing.${part}`);
const xgPair = ({ xg_for: own, xg_against: other }) => (typeof own === "number" && typeof other === "number" ? `${decimal(own)} : ${decimal(other)}` : EMPTY);

function recapTiles({ place, points, record, biggest_win: win }) {
  const won = win && `${win.goals_for}:${win.goals_against}`;
  return [
    [t("recap.place"), place === null ? EMPTY : t("recap.rank", { rank: place }), points === null || place === null ? "" : t("recap.points", { count: points })],
    [t("recap.results"), `${record.won}-${record.drawn}-${record.lost}`, t("recap.matches", { count: record.played })],
    [t("recap.goals"), `${record.goals_for}:${record.goals_against}`, t("recap.all_competitions")],
    [t("recap.xg"), xgPair(record), t("recap.per_match")],
    [t("recap.biggest_win"), won || EMPTY, win ? t("recap.against", { opponent: win.opponent }) : ""],
  ];
}

function drawTable(pen, data, x, y, width, height) {
  const { write, paragraph, box } = pen;
  write(data.league || t("nav.table"), x + 24, y + 42, { size: 26, weight: 700, family: "display", width: width - 48 });
  if (!data.table?.length || data.place === null) return paragraph(missing(data, "table"), x + 24, y + 88, width - 48, { ink: "soft" });
  const columns = [["league.played", 236], ["league.goals", 158], ["league.difference", 84], ["league.points", 24]].map(([key, right]) => [t(key), x + width - right]);
  const top = y + 62;
  const step = Math.min(46, (height - 62 - 40 - 12) / data.table.length);
  const size = Math.min(22, step * .56);
  columns.forEach(([name, right]) => write(name, right, top + 24, { size: 17, ink: "soft", align: "right" }));
  data.table.forEach((team, i) => {
    const row = top + 38 + i * step;
    const own = team.team === data.team;
    const ink = own ? "on-accent" : "ink";
    if (own) box(x + 10, row, width - 20, step, "accent", 8);
    else if (i % 2) box(x + 10, row, width - 20, step, "row", 6);
    const base = row + step / 2 + size * .36;
    const weight = own ? 700 : 500;
    write(show(team.position), x + 52, base, { size, weight, ink, align: "right" });
    write(show(team.team), x + 68, base, { size, weight, ink, width: width - 68 - 290 });
    const margin = (team.goals_for ?? 0) - (team.goals_against ?? 0);
    [show(team.played), `${show(team.goals_for)}:${show(team.goals_against)}`, signed(margin), show(team.points)].forEach((value, k) =>
      write(value, columns[k][1], base, { size, weight: own || k === 3 ? 700 : 500, ink, align: "right" }));
  });
}

// The points match by match, and below each point how that match ended, in letters as well as in colour.
function drawCourse(pen, data, x, y, width, height) {
  const { context, colour, write, paragraph, box } = pen;
  write(t("recap.course"), x + 24, y + 42, { size: 26, weight: 700, family: "display" });
  if (!data.course?.length) return paragraph(missing(data, "matches_of_the_league"), x + 24, y + 88, width - 48, { ink: "soft" });
  const [left, right, top, bottom] = [x + 66, x + width - 44, y + 84, y + height - 66];
  const most = Math.max(3, data.course.at(-1).points);
  const step = [1, 2, 5, 10, 20, 50].find((size) => most / size <= 4) || 100;
  const height_of = (value) => bottom - (value / most) * (bottom - top);
  context.lineWidth = 1.5;
  for (let value = 0; value <= most; value += step) {
    context.strokeStyle = colour("line");
    context.beginPath();
    context.moveTo(left, height_of(value));
    context.lineTo(right, height_of(value));
    context.stroke();
    write(value, left - 14, height_of(value) + 6, { size: 17, ink: "soft", align: "right" });
  }
  // With few matches the points stay close together instead of spreading over the whole width.
  const gap = Math.min(70, (right - left - 20) / data.course.length);
  const at = (i) => left + 10 + gap * (i + .5);
  context.strokeStyle = colour("ink");
  context.lineWidth = 3.5;
  context.lineJoin = "round";
  context.beginPath();
  data.course.forEach((match, i) => context[i ? "lineTo" : "moveTo"](at(i), height_of(match.points)));
  context.stroke();
  const wide = Math.min(30, gap - 3);
  data.course.forEach((match, i) => {
    context.fillStyle = colour(RESULTS[match.result]);
    context.beginPath();
    context.arc(at(i), height_of(match.points), Math.min(7, wide / 3), 0, 2 * Math.PI);
    context.fill();
    box(at(i) - wide / 2, bottom + 18, wide, 30, RESULTS[match.result], 5);
    write(t(`recap.short.${match.result}`), at(i), bottom + 39, { size: Math.min(17, wide * .7), weight: 700, ink: "ground", align: "center" });
  });
  const last = data.course.length - 1;
  write(t("recap.points", { count: data.course[last].points }), Math.min(at(last), right - 40), height_of(data.course[last].points) - 16, { size: 20, weight: 700, align: "center" });
}

const bestNote = (player) => (player.league_rank ? t("recap.league_rank", { rank: player.league_rank }) : t("recap.appearances", { count: player.appearances ?? 0 }));

function drawBest(pen, data, x, y, width) {
  const { write, paragraph } = pen;
  const wide = (width - 48 - 2 * 28) / 3;
  BEST_OF.forEach((stat, i) => {
    const left = x + 24 + i * (wide + 28);
    write(t(`leaders.kinds.${stat}`), left, y + 42, { size: 26, weight: 700, family: "display", width: wide });
    const players = data.best?.[stat];
    if (!players?.length) return paragraph(players ? t(`recap.nothing.${stat}`) : t("recap.not_read"), left, y + 84, wide, { size: 20, ink: "soft" });
    players.forEach((player, k) => {
      const base = y + 96 + k * 64;
      const value = stat === "average_rating" ? player.value.toLocaleString(texts.locale, { minimumFractionDigits: 2 }) : show(player.value);
      const taken = write(value, left + wide, base + 8, { size: 34, weight: 700, family: "display", align: "right" });
      write(show(player.name), left, base, { size: 22, weight: 600, width: wide - taken - 14 });
      write(bestNote(player), left, base + 24, { size: 17, ink: "soft", width: wide - taken - 14 });
    });
  });
}

const tooEarly = ({ days }, { enough_days: enough }) => t("recap.too_early", { days, enough });

function drawDevelopment(pen, { development, guide }, x, y, width) {
  const { write, paragraph } = pen;
  write(t("recap.development"), x + 24, y + 42, { size: 26, weight: 700, family: "display" });
  if (!development.judged) return paragraph(tooEarly(development, guide), x + 24, y + 86, width - 48, { size: 22, ink: "soft" });
  write(t("recap.balance", development), x + width - 24, y + 41, { size: 18, ink: "soft", align: "right" });
  if (!development.improved.length) return paragraph(t("recap.nothing.development"), x + 24, y + 86, width - 48, { size: 22, ink: "soft" });
  const wide = (width - 48 - 2 * 28) / 3;
  development.improved.forEach((player, i) => {
    const left = x + 24 + (i % 3) * (wide + 28);
    const base = y + 94 + Math.floor(i / 3) * 66;
    const taken = write(signed(player.change), left + wide, base + 8, { size: 32, weight: 700, family: "display", ink: "good", align: "right" });
    write(show(player.name), left, base, { size: 22, weight: 600, width: wide - taken - 14 });
    write(t("recap.since", { age: player.age, date: shortDay(player.since) }), left, base + 24, { size: 17, ink: "soft", width: wide - taken - 14 });
  });
}

async function paintRecap(canvas, data) {
  const { width, height, edge, gap } = PICTURE;
  const pen = brush(canvas);
  const { context, colour, font, write, box } = pen;
  const flood = document.documentElement.dataset.look === "flutlicht";
  // A canvas doesn't wait for fonts. The letters say which files are needed.
  const letters = JSON.stringify(data) + JSON.stringify(texts.recap);
  const [stadium] = await Promise.all([flood ? loadImage("/stadium.webp") : null,
    ...[500, 600, 700].map((weight) => document.fonts.load(font(24, weight), letters)), document.fonts.load(font(24, 700, "display"), letters)]);

  context.fillStyle = colour("ground");
  context.fillRect(0, 0, width, height);
  if (stadium) {
    const scale = Math.max(width / stadium.width, height / stadium.height);
    context.drawImage(stadium, (width - stadium.width * scale) / 2, 0, stadium.width * scale, stadium.height * scale);
    const shade = context.createLinearGradient(0, 0, 0, height * .7);
    shade.addColorStop(0, "#0e1338b3");
    shade.addColorStop(1, "#0e1338d9");
    context.fillStyle = shade;
    context.fillRect(0, 0, width, height);
  }

  write(show(data.club), edge, 104, { size: 68, weight: 700, family: "display", width: width - 2 * edge });
  write(recapTitle(data), edge, 152, { size: 28, weight: 500, ink: "soft" });
  if (data.competitions.length) {
    const cups = data.competitions.map((one) => `${one.competition}: ${Object.keys(RESULTS).map((result) => `${one[result]} ${t(`recap.short.${result}`)}`).join(", ")}`).join("   ");
    write(cups, width - edge, 152, { size: 22, ink: "soft", align: "right", width: 760 });
  }

  const panel = (x, y, w, h) => box(x, y, w, h, "card", 18, "edge");
  const tiles = recapTiles(data);
  const wide = (width - 2 * edge - (tiles.length - 1) * 16) / tiles.length;
  tiles.forEach(([name, value, note], i) => {
    const x = edge + i * (wide + 16);
    panel(x, 182, wide, 138);
    write(name, x + 20, 214, { size: 18, ink: "soft", width: wide - 40 });
    write(value, x + 20, 266, { size: 44, weight: 700, family: "display", width: wide - 40 });
    write(note, x + 20, 300, { size: 18, ink: "soft", width: wide - 40 });
  });

  const top = 320 + gap;
  const bottom = height - 64;
  const left = 592;
  const [x, w] = [edge + left + gap, width - 2 * edge - left - gap];
  panel(edge, top, left, bottom - top);
  drawTable(pen, data, edge, top, left, bottom - top);
  const [best, growth] = [258, 200];
  const course = bottom - top - best - growth - 2 * gap;
  panel(x, top, w, course);
  drawCourse(pen, data, x, top, w, course);
  panel(x, top + course + gap, w, best);
  drawBest(pen, data, x, top + course + gap, w);
  panel(x, bottom - growth, w, growth);
  drawDevelopment(pen, data, x, bottom - growth, w);
  write(t("recap.origin", { date: day(data.game_date) }), edge, height - 24, { size: 18, ink: "soft" });
  write("Co-Trainer", width - edge, height - 24, { size: 20, weight: 700, family: "display", align: "right" });
}

const fileName = (data) => `${[t("nav.recap"), data.club, (data.game_date || "").slice(0, 10)].join("-").toLowerCase().replace(/[äöüß]/g, (letter) => ({ ä: "ae", ö: "oe", ü: "ue", ß: "ss" })[letter]).normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[^\w-]+/g, "-")}.png`;

async function recapView() {
  const data = await read("recap");
  const canvas = el("canvas", { class: "picture", width: PICTURE.width, height: PICTURE.height, role: "img" });
  const said = el("p", { class: "soft", role: "status" });
  const picture = () => new Promise((resolve, reject) => { canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("no picture"))), "image/png"); });
  const save = async () => {
    const address = URL.createObjectURL(await picture());
    const link = el("a", { href: address, download: fileName(data) });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(address), 60_000);
    said.textContent = t("recap.saved");
  };
  const copy = async () => {
    try {
      // Safari only allows this during the click, so the picture is handed over as a promise.
      await navigator.clipboard.write([new ClipboardItem({ "image/png": picture() })]);
      said.textContent = t("recap.copied");
    } catch {
      said.textContent = t("recap.not_copied");
    }
  };
  // One drawing after the other: a second one could otherwise overtake the first while it waits for its fonts.
  let painting = Promise.resolve();
  repaint = () => { painting = painting.then(() => paintRecap(canvas, data)); return painting; };
  await repaint();
  canvas.setAttribute("aria-label", [data.club, recapTitle(data), ...recapTiles(data).map((tile) => tile.filter(Boolean).join(" "))].join(". "));
  return [
    card(t("recap.title"),
      el("p", {}, t("recap.intro")),
      el("div", { class: "bar" }, el("button", { type: "button", class: "strong", onclick: save }, t("recap.save")), el("button", { type: "button", onclick: copy }, t("recap.copy")), said),
      canvas,
      data.unreadable.map((what) => el("p", {}, t(`recap.unreadable.${what}`))),
      el("p", { class: "soft" }, t("recap.basis", data.guide)),
      el("p", { class: "soft" }, t("recap.keep")),
      askButton(t("recap.ask"), t("recap.question"))),
  ];
}
