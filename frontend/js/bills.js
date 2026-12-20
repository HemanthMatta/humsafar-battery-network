(async () => {
  const me = await init("bills.html");
  const view = document.getElementById("view");
  const id = new URLSearchParams(location.search).get("id");

  function party(p) {
    const lines = [esc(p.name)];
    if (p.code) lines.push(`${LEVELS[p.level]} code: ${esc(p.code)}`);
    if (p.mobile) lines.push("Mobile: " + esc(p.mobile));
    if (p.gstin) lines.push("GSTIN: " + esc(p.gstin));
    const place = [p.address, p.mandal, p.district].filter(Boolean).join(", ");
    if (place) lines.push(esc(place));
    return `<b>${lines.shift()}</b><br>${lines.join("<br>")}`;
  }

  if (id) {
    try {
      const b = await api("/api/bills/" + id);
      const gst = b.items[0] ? b.items[0].gst_percent : 0;
      view.innerHTML = `<p class="noprint"><a class="link" href="bills.html">&larr; All bills</a> &nbsp; <button class="btn alt" onclick="window.print()">Print bill</button></p>
      <div class="sheet"><header><div>${LOGO}</div><div style="text-align:right"><h2>Tax invoice</h2><b>${esc(b.bill_no)}</b><br>${day(b.bill_date)}</div></header>
      <div class="parties"><div><h4>Sold by</h4>${party(b.seller)}</div><div><h4>Billed to</h4>${party(b.buyer)}</div></div>
      <div class="scroll">${table(b.items, [["Model", "model_name", "", (r) => esc(r.model_name) + (r.scheme_name ? ` <small>(${esc(r.scheme_name)}: free)</small>` : "")], ["Serial number", "serial_no", "num"], ["Warranty", "warranty_months", "", (r) => r.warranty_months + " months"],
        ["Price", "price", "r", (r) => (r.scheme_name ? "Free" : money(r.price))], ["GST", "gst_amount", "r", (r) => (r.scheme_name ? "-" : money(r.gst_amount))], ["Total", "total", "r", (r) => (r.scheme_name ? "Free" : money(r.total))]])}</div>
      <div class="totals"><div><span>Subtotal</span><span>${money(b.subtotal)}</span></div><div><span>GST (${gst}%)</span><span>${money(b.gst_total)}</span></div>
      <div class="grand"><span>Total</span><span>${money(b.total)}</span></div></div>
      ${b.registration ? `<p style="margin-top:20px"><b>Warranty:</b> ${day(b.registration.warranty_start)} to ${day(b.registration.warranty_end)}${b.registration.vehicle_number ? ` &nbsp;|&nbsp; <b>Vehicle:</b> ${esc(b.registration.vehicle_type)} ${esc(b.registration.vehicle_number)}` : ""}</p>` : `<p class="sub" style="margin-top:20px">Warranty starts when the battery is registered to the customer.</p>`}</div>`;
    } catch (e) { view.innerHTML = `<div class="msg show bad">${esc(e.message)}</div>`; }
    return;
  }

  const bills = await api("/api/bills");
  view.innerHTML = `<h2 class="page">Bills</h2><p class="sub">Sales you made and purchases billed to you.</p><div class="scroll">` +
    table(bills, [["Bill no", "bill_no", "num", (r) => `<a class="link" href="bills.html?id=${r.id}">${esc(r.bill_no)}</a>`], ["Date", "bill_date", "", (r) => day(r.bill_date)],
      ["Type", "direction", "", (r) => `<span class="tag ${r.direction.toLowerCase()}">${r.direction === "SALE" ? "Sale" : "Purchase"}</span>`],
      ["Party", "buyer_name", "", (r) => esc(r.direction === "SALE" ? r.buyer_name : r.seller_name)], ["Qty", "qty", "num"], ["Total", "total", "r", (r) => money(r.total)]]) + "</div>";
})();
