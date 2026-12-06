// The blind labelling page (ADR 0009). It only knows positions, moves and answers: the file it loads holds
// nothing else, and it never asks for anything else. Every answer is saved to the local helper at once.
"use strict";

const QUESTIONS = [
  { key: "hangingPiece", box: "q1", keys: ["1", "2", "3"] },
  { key: "knightFork", box: "q2", keys: ["4", "5", "6"] },
];
const ANSWERS = ["yes", "no", "unsure"];
const REASONS = [
  ["mate", "The line ends in mate"],
  ["laterInForcingLine", "It happens later, in a forcing line (check, sacrifice, attraction)"],
  ["beyondCap", "The line is longer than 8 half-moves"],
  ["smallLoss", "The loss is smaller than 2 points"],
  ["other", "Other (say it in the note)"],
];
const GLYPHS = { K: "♔", Q: "♕", R: "♖", B: "♗", N: "♘", P: "♙", k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟" };
const BACKUP = "blindspot-labels-progress";

let positions = [];
let labels = {};
let index = 0;
let tryFen = null;
let history = [];
let selected = null;

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) throw new Error(`${path}: ${response.status} ${await response.text()}`);
  return response.json();
}

function parseFen(fen) {
  const [placement, turn] = fen.split(" ");
  const squares = {};
  placement.split("/").forEach((row, r) => {
    let file = 0;
    for (const ch of row) {
      if (/\d/.test(ch)) file += Number(ch);
      else { squares["abcdefgh"[file] + (8 - r)] = ch; file += 1; }
    }
  });
  return { squares, turn };
}

function current() { return positions[index]; }

function render() {
  const p = current();
  const fen = tryFen ?? p.fen;
  const { squares } = parseFen(fen);
  const moverWhite = p.fen.split(" ")[1] === "w";
  const files = moverWhite ? "abcdefgh" : "hgfedcba";
  const ranks = moverWhite ? "87654321" : "12345678";
  const board = document.getElementById("board");
  board.replaceChildren();
  for (const rank of ranks) {
    for (const file of files) {
      const square = file + rank;
      const cell = document.createElement("div");
      const light = ("abcdefgh".indexOf(file) + Number(rank)) % 2 === 1;
      cell.className = `square ${light ? "light" : "dark"}`;
      if (tryFen === null && (square === p.moveUci.slice(0, 2) || square === p.moveUci.slice(2, 4))) {
        cell.classList.add("played");
      }
      if (square === selected) cell.classList.add("selected");
      cell.setAttribute("role", "gridcell");
      cell.setAttribute("aria-label", square + (squares[square] ? ` ${squares[square]}` : ""));
      cell.textContent = squares[square] ? GLYPHS[squares[square]] : "";
      cell.addEventListener("click", () => clickSquare(square));
      board.appendChild(cell);
    }
  }
  const side = moverWhite ? "White" : "Black";
  document.getElementById("position-title").textContent =
    `Position ${index + 1} of ${positions.length}: ${side} to move plays ${p.moveSan}`;
  document.getElementById("caption").textContent = tryFen === null
    ? `Before the move. The move played, ${p.moveSan}, is marked in orange.`
    : `Try-out line: ${history.map((h) => h.san).join(" ")}`;
  renderAnswers();
  const done = Object.values(labels).filter(complete).length;
  document.getElementById("progress").textContent = `${done} of ${positions.length} labelled`;
}

function complete(label) {
  return label && QUESTIONS.every((q) => ANSWERS.includes(label.answers?.[q.key]));
}

function renderAnswers() {
  const p = current();
  const label = labels[p.id] ?? { answers: {}, reasons: {}, note: "" };
  for (const q of QUESTIONS) {
    const box = document.getElementById(q.box);
    box.querySelectorAll(".answers, .reasons").forEach((el) => el.remove());
    const answers = document.createElement("div");
    answers.className = "answers";
    ANSWERS.forEach((answer, i) => {
      const id = `${q.key}-${answer}`;
      const wrap = document.createElement("label");
      const input = document.createElement("input");
      Object.assign(input, { type: "radio", name: q.key, id, value: answer, checked: label.answers[q.key] === answer });
      input.addEventListener("change", () => answer && setAnswer(q.key, answer));
      wrap.append(input, ` ${answer} (${q.keys[i]})`);
      answers.appendChild(wrap);
    });
    box.appendChild(answers);
    const reasons = document.createElement("div");
    reasons.className = "reasons";
    if (!["no", "unsure"].includes(label.answers[q.key])) reasons.classList.add("hidden");
    for (const [tag, text] of REASONS) {
      const wrap = document.createElement("label");
      const input = document.createElement("input");
      Object.assign(input, { type: "checkbox", checked: (label.reasons?.[q.key] ?? []).includes(tag) });
      input.addEventListener("change", () => toggleReason(q.key, tag, input.checked));
      wrap.append(input, ` ${text}`);
      reasons.appendChild(wrap);
    }
    box.appendChild(reasons);
  }
  document.getElementById("note").value = label.note ?? "";
}

function edit(change) {
  const p = current();
  const label = labels[p.id] ?? { answers: {}, reasons: {}, note: "" };
  change(label);
  label.labelledAt = new Date().toISOString();
  labels[p.id] = label;
  save();
  render();
}

function setAnswer(question, answer) {
  edit((label) => {
    label.answers[question] = answer;
    if (answer === "yes") delete label.reasons[question];
  });
}

function toggleReason(question, tag, on) {
  edit((label) => {
    const tags = new Set(label.reasons[question] ?? []);
    if (on) tags.add(tag); else tags.delete(tag);
    label.reasons[question] = [...tags];
  });
}

async function save() {
  const body = JSON.stringify({ labels, current: index });
  try { localStorage.setItem(BACKUP, body); } catch { /* the helper's file is the record */ }
  try {
    await api("/api/progress", { method: "PUT", headers: { "Content-Type": "application/json" }, body });
    document.getElementById("status").textContent = "Saved.";
  } catch (error) {
    document.getElementById("status").textContent = `Not saved to disk (${error.message}); kept in the browser.`;
  }
}

function go(to) {
  index = Math.max(0, Math.min(positions.length - 1, to));
  tryFen = null; history = []; selected = null;
  save();
  render();
}

async function playMove(uci) {
  const fen = tryFen ?? current().fen;
  const result = await api("/api/move", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fen, uci }) });
  if (!result.legal) return false;
  history.push({ fen, san: result.san });
  tryFen = result.fen;
  return true;
}

async function clickSquare(square) {
  if (selected === null) { selected = square; render(); return; }
  const from = selected;
  selected = null;
  if (from !== square) await playMove(from + square);
  render();
}

async function init() {
  const blind = await api("/api/positions");
  positions = blind.positions.sort((a, b) => a.order - b.order);
  let progress = await api("/api/progress");
  if (!progress.labels || Object.keys(progress.labels).length === 0) {
    try { progress = JSON.parse(localStorage.getItem(BACKUP)) ?? progress; } catch { /* nothing kept */ }
  }
  labels = progress.labels ?? {};
  index = Math.min(progress.current ?? 0, positions.length - 1);
  document.getElementById("before").addEventListener("click", () => { tryFen = null; history = []; selected = null; render(); });
  document.getElementById("play").addEventListener("click", async () => {
    tryFen = null; history = []; selected = null;
    await playMove(current().moveUci);
    render();
  });
  document.getElementById("undo").addEventListener("click", () => {
    const last = history.pop();
    if (last) tryFen = history.length ? last.fen : null;
    if (last && history.length === 0) tryFen = null;
    render();
  });
  document.getElementById("prev").addEventListener("click", () => go(index - 1));
  document.getElementById("next").addEventListener("click", () => go(index + 1));
  document.getElementById("first-open").addEventListener("click", () => {
    const open = positions.findIndex((p) => !complete(labels[p.id]));
    go(open === -1 ? index : open);
  });
  document.getElementById("note").addEventListener("change", (e) => edit((label) => { label.note = e.target.value; }));
  document.getElementById("export").addEventListener("click", async () => {
    try {
      const result = await api("/api/export", { method: "POST" });
      document.getElementById("status").textContent = `Exported ${result.labels} of ${result.of} labels to ${result.written}.`;
    } catch (error) {
      document.getElementById("status").textContent = `Export failed: ${error.message}`;
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.target instanceof HTMLTextAreaElement) return;
    for (const q of QUESTIONS) {
      const i = q.keys.indexOf(event.key);
      if (i !== -1) { setAnswer(q.key, ANSWERS[i]); return; }
    }
    if (event.key === "ArrowRight" || event.key === "Enter") go(index + 1);
    if (event.key === "ArrowLeft") go(index - 1);
  });
  render();
}

init().catch((error) => { document.getElementById("status").textContent = `Could not start: ${error.message}`; });
