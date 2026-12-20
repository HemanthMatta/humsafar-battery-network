(async () => {
  const me = await init("new-bill.html");
  const [buyers, st] = await Promise.all([api("/api/bills/buyers"), api("/api/stock")]);
  const msg = document.getElementById("msg");
  const selected = [];

  document.getElementById("sub").textContent = me.level === "ADMIN" ? "Dispatch factory stock to a state dealer." : "Sell batteries from your stock. Prices and GST are added automatically.";
  const buyerSel = document.getElementById("buyer");
  buyerSel.innerHTML = buyers.length
    ? buyers.map((b) => `<option value="${b.type}:${b.id}">${esc(b.name)} (${b.code ? esc(b.code) : "shop"})</option>`).join("")
    : '<option value="">No buyers linked to your account</option>';
  document.getElementById("product").innerHTML = st.summary.length
    ? st.summary.map((s) => `<option value="${s.product_id}">${esc(s.model_name)} (${s.qty} in stock)</option>`).join("")
    : '<option value="">No stock available</option>';

  function render() {
    document.getElementById("chips").innerHTML = selected.map((s, i) => `<span class="chip">${esc(s)}<button type="button" data-i="${i}" aria-label="Remove ${esc(s)}">&times;</button></span>`).join("");
    document.getElementById("count").textContent = selected.length ? `${selected.length} batteries on this bill` : "No batteries added yet.";
  }
  document.getElementById("chips").onclick = (e) => { if (e.target.dataset.i) { selected.splice(+e.target.dataset.i, 1); render(); } };

  document.getElementById("pick").onclick = async () => {
    const pid = document.getElementById("product").value, qty = +document.getElementById("qty").value;
    if (!pid) return notice(msg, "No stock available to pick from.");
    try {
      const r = await api(`/api/stock/pick?product_id=${pid}&qty=${qty}&exclude=${encodeURIComponent(selected.join(","))}`);
      selected.push(...r.serials); msg.className = "msg"; render();
    } catch (e) { notice(msg, e.message); }
  };
  document.getElementById("addSerial").onclick = () => {
    const input = document.getElementById("serial"), s = input.value.trim().toUpperCase();
    if (s && !selected.includes(s)) selected.push(s);
    input.value = ""; render();
  };

  document.getElementById("submit").onclick = async () => {
    const btn = document.getElementById("submit");
    if (!buyerSel.value) return notice(msg, "Choose who you are selling to.");
    if (!selected.length) return notice(msg, "Add at least one battery.");
    const [type, id] = buyerSel.value.split(":");
    btn.disabled = true;
    try {
      const r = await api("/api/bills", { method: "POST", body: JSON.stringify({ buyer_type: type, buyer_id: +id, serials: selected }) });
      location.href = "bills.html?id=" + r.id;
    } catch (e) { notice(msg, e.message); btn.disabled = false; }
  };
  function hint() {
    const b = buyers.find((x) => `${x.type}:${x.id}` === buyerSel.value), sc = b && b.scheme;
    document.getElementById("schemeHint").textContent = sc
      ? `${sc.name}: in every ${sc.buy_qty + sc.free_qty} batteries of one model, ${sc.free_qty} ${sc.free_qty > 1 ? "are" : "is"} free for this buyer (applied automatically).` : "";
  }
  buyerSel.onchange = hint; hint();
  render();
})();
