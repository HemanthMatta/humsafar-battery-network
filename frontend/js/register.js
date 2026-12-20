(async () => {
  const me = await init("register.html");
  const $ = (id) => document.getElementById(id);
  const main = document.querySelector("main");
  if (!["MANDAL", "SUB"].includes(me.level)) { main.innerHTML = '<div class="msg show bad">Only mandal and sub dealers can register batteries.</div>'; return; }
  let battery = null;
  const today = new Date().toISOString().slice(0, 10);
  $("date").value = today; $("date").max = today;

  function reset() { battery = null; ["info", "p2", "p3", "done"].forEach((i) => ($(i).hidden = true)); ["msg1", "msg2", "msg3"].forEach((i) => ($(i).className = "msg")); $("otp").value = ""; }
  $("serial").addEventListener("input", reset);

  $("check").onclick = async () => {
    reset();
    const s = $("serial").value.trim();
    if (!s) return notice($("msg1"), "Enter a serial number.");
    try {
      battery = await api("/api/registrations/check/" + encodeURIComponent(s));
      $("info").innerHTML = `<div><small>Model</small>${esc(battery.model)}</div><div><small>Type</small>${esc(battery.type)}</div><div><small>Warranty</small>${battery.warranty_months} months</div>`;
      $("info").hidden = false; $("p2").hidden = false;
      document.querySelectorAll("[data-vehicle]").forEach((e) => (e.hidden = !battery.needs_vehicle));
      $("invNote").hidden = battery.needs_vehicle;
    } catch (e) { notice($("msg1"), e.message); }
  };

  $("sendOtp").onclick = async () => {
    try {
      const r = await api("/api/registrations/otp", { method: "POST", body: JSON.stringify({ mobile: $("mobile").value.trim() }) });
      $("demo").hidden = !r.dev_otp;
      $("demo").innerHTML = r.dev_otp ? `Demo mode: no SMS is sent. The customer OTP is <b>${r.dev_otp}</b>` : "";
      $("p3").hidden = false; notice($("msg2"), r.message, true);
    } catch (e) { notice($("msg2"), e.message); }
  };

  $("confirm").onclick = async () => {
    const btn = $("confirm"); btn.disabled = true;
    try {
      const r = await api("/api/registrations", { method: "POST", body: JSON.stringify({
        serial: battery.serial, first_name: $("first").value, last_name: $("last").value, mobile: $("mobile").value.trim(),
        purchase_date: $("date").value, vehicle_type: battery.needs_vehicle ? $("vtype").value : null,
        vehicle_number: battery.needs_vehicle ? $("vnum").value : null, otp: $("otp").value }) });
      ["p2", "p3", "info"].forEach((i) => ($(i).hidden = true));
      $("done").hidden = false;
      $("done").innerHTML = `<h3>Registered</h3><div class="facts"><div><small>Serial</small>${esc(r.serial)}</div><div><small>Warranty till</small>${day(r.warranty_end)}</div><div><small>Points earned</small>${r.points}</div><div><small>Customer bill</small>${esc(r.bill_no)}</div></div>
        <p style="margin-top:14px"><a class="link" href="bills.html?id=${r.bill_id}">View customer bill</a></p>`;
      $("serial").value = ""; ["first", "last", "mobile", "vnum", "otp"].forEach((i) => ($(i).value = ""));
      loadRecent();
    } catch (e) { notice($("msg3"), e.message); } finally { btn.disabled = false; }
  };

  async function loadRecent() {
    const rows = await api("/api/registrations");
    $("recent").innerHTML = table(rows, [["Serial", "serial_no", "num"], ["Model", "model_name"], ["Customer", "first_name", "", (r) => esc((r.first_name + " " + (r.last_name || "")).trim())],
      ["Mobile", "mobile", "num"], ["Vehicle", "vehicle_number", "", (r) => esc(r.vehicle_number || "Inverter")], ["Warranty till", "warranty_end", "", (r) => day(r.warranty_end)],
      ["Bill", "bill_id", "", (r) => `<a class="link" href="bills.html?id=${r.bill_id}">View</a>`]]);
  }
  loadRecent();
})();
