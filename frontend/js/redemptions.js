(async () => {
  const me = await init("redemptions.html");
  const $ = (id) => document.getElementById(id);
  if (me.level !== "ADMIN") { document.querySelector("main").innerHTML = '<div class="msg show bad">Only Exide HQ can open this page.</div>'; return; }
  const STATUS = { REQUESTED: ["Waiting", "pending-tag"], APPROVED: ["Verified", "pending-tag"], RELEASED: ["Released", "ok-tag"], REJECTED: ["Rejected", "bad-tag"] };
  const LV = { STATE: "State", MANDAL: "Mandal", SUB: "Sub dealer" };

  async function load() {
    const rows = await api("/api/rewards/admin/redemptions" + ($("filter").value ? "?status=" + $("filter").value : ""));
    $("list").innerHTML = table(rows, [["Date", "requested_at", "", (r) => day(r.requested_at)],
      ["Dealer", "dealer_name", "", (r) => `${esc(r.dealer_name)}<br><small>${LV[r.dealer_level]} | ${esc(r.dealer_code)} | ${esc(r.dealer_mobile)}</small>`],
      ["Reward", "title", "", (r) => `${esc(r.title)}<br><small>${esc(r.reward_type)}</small>`], ["Points", "points_used", "num"],
      ["Status", "status", "", (r) => `<span class="tag ${STATUS[r.status][1]}">${STATUS[r.status][0]}</span>${r.voucher_ref ? "<br><small>Ref: " + esc(r.voucher_ref) + "</small>" : ""}${r.admin_note ? "<br><small>" + esc(r.admin_note) + "</small>" : ""}`],
      ["Action", "id", "", (r) => {
        const input = (r.status === "REQUESTED" || r.status === "APPROVED") ? `<input data-note="${r.id}" placeholder="${r.status === "APPROVED" ? "Voucher code / payment ref" : "Note (needed to reject)"}">` : "";
        const go = r.status === "REQUESTED" ? `<button class="btn sm" data-id="${r.id}" data-act="approve">Approve</button>` : r.status === "APPROVED" ? `<button class="btn sm" data-id="${r.id}" data-act="release">Release</button>` : "";
        const no = (r.status === "REQUESTED" || r.status === "APPROVED") ? `<button class="btn alt sm" data-id="${r.id}" data-act="reject">Reject</button>` : "";
        return input + "<br>" + go + " " + no;
      }]]);
  }
  $("filter").onchange = load;
  $("list").onclick = async (e) => {
    const id = e.target.dataset.id, act = e.target.dataset.act; if (!id) return;
    const text = document.querySelector(`[data-note="${id}"]`).value;
    const body = { action: act, note: act === "reject" ? text : "", voucher_ref: act === "release" ? text : "" };
    try { await api("/api/rewards/admin/redemptions/" + id, { method: "POST", body: JSON.stringify(body) }); notice($("msg"), `Request ${act}d.`, true); await load(); }
    catch (err) { notice($("msg"), err.message); }
  };
  await load();
})();
