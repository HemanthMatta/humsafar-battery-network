(async () => {
  const me = await init("programme.html");
  const $ = (id) => document.getElementById(id);
  if (me.level !== "ADMIN") { document.querySelector("main").innerHTML = '<div class="msg show bad">Only Exide HQ can open this page.</div>'; return; }
  const LV = { STATE: "State", MANDAL: "Mandal", SUB: "Sub dealer" };
  const onoff = (r, kind) => `${r.active ? '<span class="tag ok-tag">On</span>' : '<span class="tag bad-tag">Off</span>'} <button class="btn alt sm" data-kind="${kind}" data-id="${r.id}">${r.active ? "Turn off" : "Turn on"}</button>`;

  async function load() {
    const p = await api("/api/programme/admin");
    $("schemes").innerHTML = table(p.schemes, [["Level", "dealer_level", "", (r) => LV[r.dealer_level]], ["Scheme", "name"], ["Rule", "buy_qty", "", (r) => `Buy ${r.buy_qty}, get ${r.free_qty} free`], ["Status", "active", "", (r) => onoff(r, "schemes")]]);
    $("rewards").innerHTML = table(p.rewards, [["Reward", "title"], ["Type", "reward_type"], ["Points", "points_required", "num"], ["Minimum tier", "min_tier"], ["Status", "active", "", (r) => onoff(r, "rewards")]]);
    $("tiers").innerHTML = table(p.tiers, [["Level", "dealer_level", "", (r) => LV[r.dealer_level]], ["Tier", "name"], ["Batteries sold per year", "min_yearly_sales", "num"], ["Bonus points", "bonus_percent", "", (r) => r.bonus_percent + "%"], ["Benefits", "benefits"]]);
    $("rules").innerHTML = table(p.rules, [["Level", "dealer_level", "", (r) => LV[r.dealer_level]], ["When", "event", "", (r) => (r.event === "PURCHASE" ? "Dealer buys" : "Battery registered to customer")], ["Battery", "battery_type"], ["Points each", "points_per_unit", "num"]]);
  }
  document.querySelector("main").onclick = async (e) => {
    if (!e.target.dataset.kind) return;
    try { await api(`/api/programme/admin/${e.target.dataset.kind}/${e.target.dataset.id}/toggle`, { method: "POST" }); await load(); } catch (err) { notice($("msg"), err.message); }
  };
  $("sAdd").onclick = async () => {
    try { await api("/api/programme/admin/schemes", { method: "POST", body: JSON.stringify({ dealer_level: $("sLevel").value, name: $("sName").value, buy_qty: +$("sBuy").value, free_qty: +$("sFree").value }) });
      notice($("msg"), "Scheme added.", true); $("sName").value = ""; await load(); } catch (err) { notice($("msg"), err.message); }
  };
  $("rAdd").onclick = async () => {
    try { await api("/api/programme/admin/rewards", { method: "POST", body: JSON.stringify({ title: $("rTitle").value, reward_type: $("rType").value, points_required: +$("rPoints").value, min_tier: $("rTier").value }) });
      notice($("msg"), "Reward added.", true); $("rTitle").value = ""; await load(); } catch (err) { notice($("msg"), err.message); }
  };
  await load();
})();
