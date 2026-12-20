(async () => {
  const me = await init("rewards.html");
  const $ = (id) => document.getElementById(id);
  if (me.level === "ADMIN") { document.querySelector("main").innerHTML = '<div class="msg show bad">Rewards apply to dealers only.</div>'; return; }
  const STATUS = { REQUESTED: ["Waiting for verification", "pending-tag"], APPROVED: ["Verified, waiting for release", "pending-tag"], RELEASED: ["Released", "ok-tag"], REJECTED: ["Rejected", "bad-tag"] };

  async function load() {
    const r = await api("/api/rewards/me");
    const nxt = r.next;
    const base = r.tier.min_yearly_sales, pct = nxt ? Math.min(100, ((r.sales - base) / (nxt.min_yearly_sales - base)) * 100) : 100;
    $("tier").innerHTML = `<span class="tierbadge">${esc(r.tier.name)}</span> <span class="sub">Financial year ${r.fy}</span>
      <div class="facts"><div><small>Batteries sold this year</small><b>${r.sales}</b></div><div><small>Bonus points</small><b>${r.tier.bonus_percent}%</b></div><div><small>Points balance</small><b>${r.balance}</b></div></div>
      <div class="bar" role="img" aria-label="Progress to next tier"><span style="width:${pct}%"></span></div>
      <p class="sub" style="margin:0">${nxt ? `${nxt.needed} more batteries to reach <b>${esc(nxt.name)}</b> (${nxt.bonus_percent}% bonus points)` : "You are in the top tier."}${r.tier.benefits ? " | " + esc(r.tier.benefits) : ""}</p>`;
    $("scheme").innerHTML = r.scheme ? `<b>${esc(r.scheme.name)}</b>: in every ${r.scheme.buy_qty + r.scheme.free_qty} batteries of one model you buy, ${r.scheme.free_qty} ${r.scheme.free_qty > 1 ? "are" : "is"} free. It is applied on your purchase bill automatically.` : '<span class="sub">No scheme is running for you right now.</span>';
    $("bal").innerHTML = `You have <b>${r.balance}</b> points.`;
    $("catalog").innerHTML = table(r.rewards, [["Reward", "title"], ["Type", "reward_type"], ["Points", "points_required", "num"], ["Tier", "min_tier"],
      ["", "id", "", (x) => x.eligible ? `<button class="btn sm" data-id="${x.id}">Redeem</button>` : `<small>${esc(x.reason)}</small>`]]);
    $("history").innerHTML = table(r.redemptions, [["Date", "requested_at", "", (x) => day(x.requested_at)], ["Reward", "title"], ["Points", "points_used", "num"],
      ["Status", "status", "", (x) => `<span class="tag ${STATUS[x.status][1]}">${STATUS[x.status][0]}</span>`],
      ["Details", "voucher_ref", "", (x) => esc([x.voucher_ref && "Ref: " + x.voucher_ref, x.admin_note].filter(Boolean).join(" | "))]]);
  }
  $("catalog").onclick = async (e) => {
    const id = e.target.dataset.id; if (!id) return;
    e.target.disabled = true;
    try { const r = await api("/api/rewards/redeem", { method: "POST", body: JSON.stringify({ reward_id: +id }) }); notice($("msg"), r.message, true); await load(); }
    catch (err) { notice($("msg"), err.message); e.target.disabled = false; }
  };
  await load();
})();
