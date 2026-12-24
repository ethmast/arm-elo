"use strict";
let DATA = null;
let arm = "Right";

function render() {
  const q = document.getElementById("search").value.trim().toLowerCase();
  const hideProv = document.getElementById("hide-provisional").checked;
  const rows = DATA.pools[arm].filter(e =>
    (!q || e.athlete.toLowerCase().includes(q)) &&
    (!hideProv || !e.provisional));
  const tbody = document.getElementById("rows");
  tbody.innerHTML = "";
  for (const e of rows) {
    const flags = [
      e.provisional ? "provisional" : "",
      e.main_component ? "" : "separate pool",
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

fetch("data.json")
  .then(r => r.json())
  .then(data => {
    DATA = data;
    const promos = Object.entries(data.by_promotion)
      .map(([k, v]) => `${k} ${v}`).join(" · ");
    document.getElementById("meta").textContent =
      `${data.rated_match_count} rated supermatches (${promos}), ` +
      `${data.date_range[0]} to ${data.date_range[1]}. ` +
      `Round-share Elo v1 — see methodology below.`;
    render();
  })
  .catch(() => {
    document.getElementById("meta").textContent =
      "Could not load data.json — run scripts/build.py and serve this folder over HTTP.";
  });

document.getElementById("btn-right").addEventListener("click", () => setArm("Right"));
document.getElementById("btn-left").addEventListener("click", () => setArm("Left"));
document.getElementById("search").addEventListener("input", render);
document.getElementById("hide-provisional").addEventListener("change", render);
