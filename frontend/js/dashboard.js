const token = localStorage.getItem("token");
if (!token) location.href = "index.html";

const LEVELS = { ADMIN: "Exide admin", STATE: "State dealer", MANDAL: "Mandal dealer", SUB: "Sub dealer" };
const CODE_LABELS = { state_code: "State code", mandal_code: "Mandal code", humsafar_code: "Humsafar code" };

async function api(path) {
  const res = await fetch(path, { headers: { Authorization: "Bearer " + token } });
  if (res.status === 401) { localStorage.removeItem("token"); location.href = "index.html"; }
  return res.json();
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function table(rows, cols) {
  if (!rows.length) return '<div class="empty">Nothing here yet.</div>';
  const head = cols.map((c) => `<th>${c[0]}</th>`).join("");
  const body = rows.map((r) => "<tr>" + cols.map((c) => `<td class="${c[2] || ""}">${esc(r[c[1]])}</td>`).join("") + "</tr>").join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

(async () => {
  const me = await api("/api/me");
  const codes = Object.entries(me.codes)
    .map(([k, v]) => `<div class="code"><small>${CODE_LABELS[k]}</small><strong>${esc(v)}</strong></div>`).join("");
  document.getElementById("who").innerHTML =
    `<h2>${esc(me.name)}</h2><p>${LEVELS[me.level]}${me.mandal ? " | " + esc(me.mandal) : ""} | ${esc(me.mobile)}</p><div class="codes">${codes}</div>`;

  const net = await api("/api/network");
  const titles = { ADMIN: "State dealers", STATE: "Mandal dealers", MANDAL: "Sub dealers", SUB: "" };
  const dealersSection = document.getElementById("dealersTitle").parentElement;
  if (titles[me.level]) {
    document.getElementById("dealersTitle").textContent = titles[me.level];
    document.getElementById("dealers").innerHTML = table(net.dealers, [["Name", "name"], ["Code", "code", "num"], ["Mobile", "mobile", "num"]]);
  } else dealersSection.remove();

  const shopsSection = document.getElementById("shops").parentElement;
  if (me.level === "MANDAL" || me.level === "SUB") {
    document.getElementById("shops").innerHTML = table(net.shops, [["Shop", "name"], ["Owner", "owner_name"], ["Mobile", "mobile", "num"]]);
  } else shopsSection.remove();
})();

document.getElementById("logout").onclick = () => { localStorage.removeItem("token"); location.href = "index.html"; };
