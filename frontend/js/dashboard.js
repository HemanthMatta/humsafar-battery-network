(async () => {
  const me = await init("dashboard.html");
  const $ = (id) => document.getElementById(id);
  const labels = { state_code: "State code", mandal_code: "Mandal code", humsafar_code: "Humsafar code" };
  const codes = Object.entries(me.codes).map(([k, v]) => `<div class="code"><small>${labels[k]}</small><strong>${esc(v)}</strong></div>`).join("");
  const st = await api("/api/stock");
  const pts = me.level === "ADMIN" ? null : await api("/api/points");
  const tier = me.level === "ADMIN" ? null : await api("/api/programme/me");
  $("who").innerHTML = `<h2>${esc(me.name)}</h2><p>${LEVELS[me.level]}${me.mandal ? " | " + esc(me.mandal) : ""} | ${esc(me.mobile)}${me.owner_name ? " | Owner: " + esc(me.owner_name) : ""}</p>
    ${me.address ? `<p>${esc([me.address, me.pincode].filter(Boolean).join(", "))}${me.latitude ? ` | <a class="link" target="_blank" rel="noopener" href="https://www.google.com/maps?q=${me.latitude},${me.longitude}">View on map</a>` : ""}</p>` : ""}<div class="codes">${codes}</div>
    <p style="margin-top:14px">Batteries in stock: <b>${st.total}</b>${pts ? ` &nbsp;|&nbsp; Reward points: <b>${pts.balance}</b>` : ""}${tier ? ` &nbsp;|&nbsp; Tier: <b>${esc(tier.tier.name)}</b> (FY ${tier.fy}, ${tier.sales} sold)` : ""}</p>`;

  const titles = { ADMIN: "State dealers", STATE: "Mandal dealers", MANDAL: "Sub dealers", SUB: "" };
  const hasShops = me.level === "MANDAL" || me.level === "SUB";
  $("secDealers").hidden = !titles[me.level];
  $("secShops").hidden = !hasShops;
  $("dealersTitle").textContent = titles[me.level];

  async function renderNetwork() {
    const net = await api("/api/network");
    $("dealers").innerHTML = table(net.dealers, [["Name", "name"], ["Code", "code", "num"], ["Mobile", "mobile", "num"],
      ["Status", "activated", "", (r) => r.activated ? '<span class="tag ok-tag">Active</span>' : '<span class="tag bad-tag">Not activated</span>']]);
    $("shops").innerHTML = table(net.shops, [["Shop", "name"], ["Owner", "owner_name"], ["Mobile", "mobile", "num"]]);
  }
  await renderNetwork();

  const CHILD = { ADMIN: "State dealer", STATE: "Mandal dealer", MANDAL: "Sub dealer" };
  const field = (id, label, extra = "") => `<div><label for="${id}">${label}</label><input id="${id}" ${extra}></div>`;
  let html = "";
  if (CHILD[me.level]) {
    html += `<div class="panel"><h3>Add ${CHILD[me.level]}</h3>
      <p class="sub">They activate their own account with <b>First time? Activate dealer account</b> on the login page, where they confirm the shop address and pin the map location, using this mobile number.</p>
      <div class="row">${field("dName", me.level === "ADMIN" ? "Name" : "Shop name")}${field("dOwner", "Owner name (optional)")}${field("dMobile", "Mobile number", 'type="tel" inputmode="numeric" maxlength="10"')}
      ${me.level === "ADMIN" ? field("dState", "State short code (TS, AP...)", 'maxlength="2"') : field("dMandal", "Mandal / area")}</div>
      <div class="row" style="margin-top:12px">${field("dDistrict", "District")}${field("dGstin", "GSTIN (optional)", 'maxlength="15"')}</div>
      <div class="msg" id="dMsg" role="alert"></div>
      <p><button class="btn" id="dAdd" type="button" style="margin-top:16px">Add ${CHILD[me.level]}</button></p></div>`;
  }
  if (hasShops) {
    html += `<div class="panel"><h3>Add shop</h3><p class="sub">Shops have no login. Their bills are tracked under your account.</p>
      <div class="row">${field("sName", "Shop name")}${field("sOwner", "Owner")}${field("sMobile", "Mobile (optional)", 'type="tel" inputmode="numeric" maxlength="10"')}</div>
      <div class="msg" id="sMsg" role="alert"></div><p><button class="btn" id="sAdd" type="button" style="margin-top:16px">Add shop</button></p></div>`;
  }
  $("addArea").innerHTML = html;

  if ($("dAdd")) $("dAdd").onclick = async () => {
    try {
      const r = await api("/api/members/dealers", { method: "POST", body: JSON.stringify({
        name: $("dName").value, owner_name: $("dOwner").value, mobile: $("dMobile").value.trim(), state_short: $("dState") ? $("dState").value : "",
        mandal: $("dMandal") ? $("dMandal").value : "", district: $("dDistrict").value, gstin: $("dGstin").value }) });
      notice($("dMsg"), `${r.name} added with code ${r.code}. Ask them to activate the account with ${r.mobile}.`, true);
      ["dName", "dOwner", "dMobile", "dState", "dMandal", "dDistrict", "dGstin"].forEach((i) => $(i) && ($(i).value = ""));
      renderNetwork();
    } catch (e) { notice($("dMsg"), e.message); }
  };
  if ($("sAdd")) $("sAdd").onclick = async () => {
    try {
      const r = await api("/api/members/shops", { method: "POST", body: JSON.stringify({ name: $("sName").value, owner_name: $("sOwner").value, mobile: $("sMobile").value.trim() }) });
      notice($("sMsg"), `${r.name} added.`, true);
      ["sName", "sOwner", "sMobile"].forEach((i) => ($(i).value = ""));
      renderNetwork();
    } catch (e) { notice($("sMsg"), e.message); }
  };
})();
