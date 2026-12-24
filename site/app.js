"use strict";
let DATA = null;
let arm = "Right";
let board = "open"; // "open" or a weight class like "95"
let sex = "men";    // women's toggle only appears if data includes them

function currentPool() {
  if (sex === "women") return DATA.women.pools[arm].open;
  if (board === "open") return DATA.pools[arm].open;
  return DATA.pools[arm].classes[board].athletes;
}

function coverageNote() {
  if (sex === "women") {
    return "Women's board — ratings computed from matches in the database.";
  }
  if (board === "open") {
    return "Open (master) list: every rated men's supermatch, any weight. " +
      "Order is by conservative rank score — provisional records " +
      "(<10 matches) are docked up to 50 points; the Rating column is undocked.";
  }
  const n = DATA.pools[arm].classes[board].matches;
  if (n === 0) {
    return `No documented ${board} kg ${arm.toLowerCase()}-arm matches are ` +
      "tagged in the database yet, so there is no class ranking to show. " +
      "Class tags are only added where a source states the class.";
  }
  return `${board} kg ${arm.toLowerCase()} arm: class rating from the ` +
    `${n} documented class match${n === 1 ? "" : "es"} tagged in the ` +
    "database. Coverage is thin — treat this as provisional until more " +
    "class-tagged matches accumulate.";
}

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const hideProv = document.getElementById("hide-provisional").checked;
  const rows = currentPool().filter(e =>
    (!q || e.athlete.toLowerCase().includes(q)) &&
    (!hideProv || !e.provisional));
  document.getElementById("coverage").textContent = coverageNote();
  const tbody = document.getElementById("rows");
  tbody.innerHTML = "";
  for (const e of rows) {
    const flags = [
      e.provisional ? "provisional" : "",
      e.main_component ? "" : "separate pool",
      e.sex === "unknown" ? "sex unclassified" : "",
    ].filter(Boolean).join(", ");
    const tr = document.createElement("tr");
    if (!e.main_component) tr.className = "separate";
    tr.innerHTML =
      `<td>${e.rank ?? "—"}</td><td class="name"></td>` +
      `<td class="num"><strong>${e.rating.toFixed(0)}</strong></td>` +
      `<td class="num">${e.peak.toFixed(0)}</td>` +
      `<td class="num">${e.matches}</td>` +
      `<td class="num">${e.wins}–${e.losses}</td>` +
      `<td>${e.last_active ?? ""}</td><td class="flags">${flags}</td>`;
    tr.querySelector(".name").textContent = e.athlete;
    tbody.appendChild(tr);
  }
  document.getElementById("empty").hidden = rows.length > 0;
}

function setArm(next) {
  arm = next;
  document.getElementById("btn-right").classList.toggle("active", arm === "Right");
  document.getElementById("btn-left").classList.toggle("active", arm === "Left");
  render();
}

function setBoard(next) {
  board = next;
  document.querySelectorAll("#class-tabs button").forEach(b =>
    b.classList.toggle("active", b.dataset.board === board));
  render();
}

function setSex(next) {
  sex = next;
  document.getElementById("btn-men").classList.toggle("active", sex === "men");
  document.getElementById("btn-women").classList.toggle("active", sex === "women");
  document.getElementById("class-tabs").hidden = sex === "women";
  if (sex === "women") board = "open";
  render();
}

fetch("data.json")
  .then(r => r.json())
  .then(data => {
    DATA = data;
    const promos = Object.entries(data.by_promotion)
      .map(([k, v]) => `${k} ${v}`).join(" · ");
    document.getElementById("meta").textContent =
      `${data.rated_match_count} rated supermatches (${promos}), ` +
      `${data.date_range[0]} to ${data.date_range[1]}. ` +
      `Round-share Elo v2 — see methodology below.`;
    if (data.women && data.women.shown && data.women.pools) {
      document.getElementById("sex-toggle").hidden = false;
    }
    render();
  })
  .catch(() => {
    document.getElementById("meta").textContent =
      "Could not load data.json — run scripts/build.py and serve this folder over HTTP.";
  });

document.getElementById("btn-right").addEventListener("click", () => setArm("Right"));
document.getElementById("btn-left").addEventListener("click", () => setArm("Left"));
document.getElementById("btn-men").addEventListener("click", () => setSex("men"));
document.getElementById("btn-women").addEventListener("click", () => setSex("women"));
document.querySelectorAll("#class-tabs button").forEach(b =>
  b.addEventListener("click", () => setBoard(b.dataset.board)));
document.getElementById("search").addEventListener("input", render);
document.getElementById("hide-provisional").addEventListener("change", render);
