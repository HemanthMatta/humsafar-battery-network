(async () => {
  const me = await init("points.html");
  if (me.level === "ADMIN") { document.querySelector("main").innerHTML = '<div class="msg show bad">Points apply to dealers only.</div>'; return; }
  const p = await api("/api/points");
  const names = { PURCHASE: "Purchase points", REGISTRATION: "Registration points", BONUS: "Tier bonus", REDEEM: "Redeemed", ADJUST: "Adjustments" };
  document.getElementById("balance").textContent = p.balance;
  document.getElementById("split").innerHTML = p.by_event.map((e) => `<div><small>${names[e.event]} (${e.entries} batteries)</small><b>${e.points}</b></div>`).join("") || "";
  document.getElementById("ledger").innerHTML = table(p.ledger, [["Date", "created_at", "", (r) => day(r.created_at)], ["Type", "event", "", (r) => names[r.event]],
    ["Details", "serial_no", "", (r) => esc(r.serial_no || r.note || "")], ["Model", "model_name"], ["Points", "points", "r", (r) => (r.points > 0 ? "+" : "") + r.points]]);
})();
