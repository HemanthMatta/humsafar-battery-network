(async () => {
  const me = await init("stock.html");
  const admin = me.level === "ADMIN";
  document.getElementById("title").textContent = admin ? "Factory stock" : "My stock";
  document.getElementById("sub").textContent = admin ? "Batteries printed at the factory and not yet dispatched." : "Batteries currently with you, available to bill.";

  async function load() {
    const st = await api("/api/stock");
    document.getElementById("summary").innerHTML = table(st.summary, [["Model", "model_name"], ["Type", "battery_type"], ["Available", "qty", "num"]]) + `<p style="margin-top:8px">Total: <b>${st.total}</b></p>`;
    document.getElementById("shown").textContent = st.total > st.serials.length ? `(first ${st.serials.length} of ${st.total})` : "";
    document.getElementById("serialList").innerHTML = table(st.serials, [["Serial number", "serial_no", "num"], ["Model", "model_name"], ["Manufactured", "manufactured_on", "", (r) => day(r.manufactured_on)]]);
  }
  await load();
  if (!admin) return;

  document.getElementById("addPanel").hidden = false;
  const [products, factories] = await Promise.all([api("/api/products"), api("/api/factories")]);
  document.getElementById("product").innerHTML = products.map((p) => `<option value="${p.id}">${esc(p.model_name)} (${p.battery_type})</option>`).join("");
  document.getElementById("factory").innerHTML = factories.map((f) => `<option value="${f.id}">${esc(f.name)}</option>`).join("");
  document.getElementById("mfg").value = new Date().toISOString().slice(0, 10);

  document.getElementById("gen").onclick = () => {
    const prefix = document.getElementById("prefix").value.trim().toUpperCase();
    const start = +document.getElementById("start").value, count = +document.getElementById("count").value;
    if (!prefix || !(start > 0) || !(count > 0)) return notice(document.getElementById("addMsg"), "Enter a prefix, start number and count.");
    document.getElementById("serials").value = Array.from({ length: count }, (_, i) => prefix + String(start + i).padStart(6, "0")).join("\n");
  };

  document.getElementById("addBtn").onclick = async () => {
    const msg = document.getElementById("addMsg"), btn = document.getElementById("addBtn");
    const serials = document.getElementById("serials").value.split(/[\s,;]+/).filter(Boolean);
    btn.disabled = true;
    try {
      const r = await api("/api/factory/batteries", { method: "POST", body: JSON.stringify({
        product_id: +document.getElementById("product").value, factory_id: +document.getElementById("factory").value,
        manufactured_on: document.getElementById("mfg").value, serials }) });
      notice(msg, `${r.added} batteries added to factory stock.`, true);
      document.getElementById("serials").value = "";
      await load();
    } catch (e) { notice(msg, e.message); } finally { btn.disabled = false; }
  };
})();
