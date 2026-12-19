(async () => {
  const me = await init("dashboard.html");
  const labels = { state_code: "State code", mandal_code: "Mandal code", humsafar_code: "Humsafar code" };
  const codes = Object.entries(me.codes).map(([k, v]) => `<div class="code"><small>${labels[k]}</small><strong>${esc(v)}</strong></div>`).join("");
  const st = await api("/api/stock");
  document.getElementById("who").innerHTML =
    `<h2>${esc(me.name)}</h2><p>${LEVELS[me.level]}${me.mandal ? " | " + esc(me.mandal) : ""} | ${esc(me.mobile)}</p><div class="codes">${codes}</div><p style="margin-top:14px">Batteries in stock: <b>${st.total}</b></p>`;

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
