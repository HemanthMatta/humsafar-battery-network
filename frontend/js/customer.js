(async () => {
  const me = await api("/api/customer/me");
  document.getElementById("top").innerHTML = `${LOGO}<nav class="nav"></nav><span class="who-chip"><b>${esc(me.name)}</b><small>Customer</small></span><button class="ghost" id="logout">Log out</button>`;
  document.getElementById("logout").onclick = () => { localStorage.removeItem("token"); location.href = "index.html"; };
  document.getElementById("sub").textContent = [me.mobile, me.area, me.pincode].filter(Boolean).join(" | ");

  const list = await api("/api/customer/batteries");
  const labels = { humsafar_code: "Humsafar code", mandal_code: "Mandal code" };
  document.getElementById("cards").innerHTML = list.length ? list.map((b) => {
    const valid = b.days_left >= 0;
    const codes = Object.entries(b.codes).map(([k, v]) => `${labels[k]}: <b>${esc(v)}</b>`).join(" &nbsp;|&nbsp; ");
    const map = b.latitude ? ` | <a class="link" target="_blank" rel="noopener" href="https://www.google.com/maps?q=${b.latitude},${b.longitude}">View on map</a>` : "";
    return `<div class="bcard"><h3>${esc(b.model_name)}</h3>
      <p>Serial <b>${esc(b.serial_no)}</b>${b.vehicle_number ? " | " + esc(b.vehicle_type) + " " + esc(b.vehicle_number) : " | Inverter battery"}</p>
      <p><span class="tag ${valid ? "ok-tag" : "bad-tag"}">${valid ? b.days_left + " days of warranty left" : "Warranty expired"}</span> &nbsp; ${day(b.warranty_start)} to ${day(b.warranty_end)}</p>
      <p style="margin-top:10px"><b>Bought from</b> ${esc(b.dealer_name)}<br>${codes}<br>${esc([b.address, b.pincode].filter(Boolean).join(", "))}${map}</p></div>`;
  }).join("") : '<div class="empty">No batteries registered to your number yet. Your dealer registers the battery when you buy it.</div>';
})();
