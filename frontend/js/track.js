(async () => {
  await init("track.html");
  const msg = document.getElementById("msg"), input = document.getElementById("serial"), out = document.getElementById("result");

  async function go() {
    const s = input.value.trim();
    if (!s) return notice(msg, "Enter a serial number.");
    msg.className = "msg"; out.innerHTML = "";
    try {
      const t = await api("/api/track/" + encodeURIComponent(s));
      const who = (p) => esc(p.name) + (p.level ? ` <small>(${esc(p.level)})</small>` : "");
      const steps = [`<li><b>Manufactured</b><br>${esc(t.factory)}<br><small>${day(t.manufactured_on)}</small></li>`].concat(
        t.journey.map((j) => `<li><b>${who(j.to)}</b><br>From ${who(j.from)}<br><small>Bill ${esc(j.bill_no)} | ${day(j.at)}</small></li>`));
      steps[steps.length - 1] = steps[steps.length - 1].replace("<li>", '<li class="last">');
      out.innerHTML = `<div class="panel"><h3>${esc(t.serial)}</h3><p>${esc(t.model)} | ${esc(t.type)} | Status: <b>${esc(t.status.replace("_", " ").toLowerCase())}</b></p><ul class="timeline">${steps.join("")}</ul></div>`;
    } catch (e) { notice(msg, e.message); }
  }
  document.getElementById("go").onclick = go;
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
})();
