const params = new URLSearchParams(location.search).get("mode");
const mode = params === "activate" ? "ACTIVATE" : params === "signup" ? "SIGNUP" : "RESET";
const $ = (id) => document.getElementById(id);
let setupToken = "", map = null, marker = null;

const TEXT = {
  ACTIVATE: ["Activate dealer account", "First time here? Verify your mobile number, confirm your shop details and set your passkey."],
  SIGNUP: ["Customer registration", "Register with your mobile number to see your batteries and warranty."],
  RESET: ["Forgot passkey", "Verify your registered mobile number to set a new passkey."],
};
$("title").textContent = TEXT[mode][0]; $("lead").textContent = TEXT[mode][1];
$("pageTitle").textContent = TEXT[mode][0] + " | Exide Network";
if (mode === "SIGNUP") { $("signupFields").hidden = false; $("mobileLabel").textContent = "Mobile number"; }
if (mode === "ACTIVATE") {
  $("note").hidden = false;
  $("note").innerHTML = 'Sub dealers: your mandal dealer must add you first. Customer? <a href="reset.html?mode=signup">Register here</a>.';
  $("card").classList.add("wide");
}

function show(n) {
  [1, 2, 3].forEach((i) => { $("step" + i).hidden = i !== n; $("s" + i).className = i <= n ? "on" : ""; });
  $("error").classList.remove("show");
}
function fail(msg) { $("error").textContent = msg; $("error").classList.add("show"); window.scrollTo({ top: 0, behavior: "smooth" }); }

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong");
  return data;
}

async function sendOtp() {
  const mobile = $("mobile").value.trim();
  if (!/^\d{10}$/.test(mobile)) return fail("Enter a valid 10-digit mobile number.");
  if (mode === "SIGNUP") {
    if (!$("first").value.trim() || !$("area").value.trim()) return fail("Enter your name and area.");
    if (!/^[1-9]\d{5}$/.test($("pin").value.trim())) return fail("Enter a valid 6-digit pincode.");
  }
  try {
    const r = mode === "SIGNUP" ? await post("/api/auth/customer/otp", { mobile }) : await post("/api/auth/otp/request", { mobile, purpose: mode });
    $("demo").hidden = !r.dev_otp;
    $("demo").innerHTML = r.dev_otp ? `Demo mode: no SMS is sent. Your OTP is <b>${r.dev_otp}</b>` : "";
    show(2);
  } catch (e) { fail(e.message); }
}
$("send").onclick = sendOtp;
$("resend").onclick = (e) => { e.preventDefault(); sendOtp(); };

$("verify").onclick = async () => {
  const mobile = $("mobile").value.trim(), otp = $("otp").value.trim();
  try {
    const r = mode === "SIGNUP" ? await post("/api/auth/customer/verify", { mobile, otp }) : await post("/api/auth/otp/verify", { mobile, purpose: mode, otp });
    setupToken = r.setup_token;
    if (mode === "ACTIVATE") fillProfile(r.profile, mobile);
    show(3);
    if (mode === "ACTIVATE") initMap(r.profile);
  } catch (e) { fail(e.message); }
};

function fillProfile(p, mobile) {
  $("profile").hidden = false;
  $("pCode").value = p.code; $("pMobile").value = mobile; $("pShop").value = p.name || "";
  $("pOwner").value = p.owner_name || ""; $("pAddress").value = p.address || ""; $("pPin").value = p.pincode || "";
  if (p.latitude && p.longitude) { $("lat").value = p.latitude; $("lng").value = p.longitude; }
}

// ---- shop location map (OpenStreetMap via Leaflet) ----
function setCoords(lat, lng) { $("lat").value = lat.toFixed(6); $("lng").value = lng.toFixed(6); }
function place(lat, lng) {
  setCoords(lat, lng);
  if (!map) return;
  if (!marker) {
    marker = L.marker([lat, lng], { draggable: true }).addTo(map);
    marker.on("dragend", () => { const p = marker.getLatLng(); setCoords(p.lat, p.lng); });
  } else marker.setLatLng([lat, lng]);
  map.setView([lat, lng], Math.max(map.getZoom(), 16));
}
function initMap(p) {
  if (typeof L === "undefined") { $("map").hidden = true; $("mapNote").textContent = "The map could not load. Enter the latitude and longitude manually."; return; }
  const has = p.latitude && p.longitude;
  if (!map) {
    map = L.map("map").setView(has ? [p.latitude, p.longitude] : [16.3, 80.0], has ? 16 : 7);   // starts over Andhra Pradesh
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" }).addTo(map);
    map.on("click", (e) => place(e.latlng.lat, e.latlng.lng));
  }
  if (has) place(p.latitude, p.longitude);
  setTimeout(() => map.invalidateSize(), 150);
}
["lat", "lng"].forEach((id) => $(id).addEventListener("change", () => {
  const lat = parseFloat($("lat").value), lng = parseFloat($("lng").value);
  if (!isNaN(lat) && !isNaN(lng)) place(lat, lng);
}));
$("locate").onclick = () => {
  if (!navigator.geolocation) return fail("Your browser cannot share its location. Tap on the map instead.");
  navigator.geolocation.getCurrentPosition((pos) => place(pos.coords.latitude, pos.coords.longitude),
    () => fail("Could not get your location. Allow location access, or tap on the map."), { enableHighAccuracy: true, timeout: 10000 });
};

$("save").onclick = async () => {
  const passkey = $("passkey").value, confirm = $("confirm").value;
  try {
    if (mode === "SIGNUP") {
      await post("/api/auth/customer/signup", { setup_token: setupToken, first_name: $("first").value, last_name: $("last").value, area: $("area").value, pincode: $("pin").value.trim(), passkey, confirm });
    } else {
      const body = { setup_token: setupToken, passkey, confirm };
      if (mode === "ACTIVATE") {
        Object.assign(body, { shop_name: $("pShop").value, owner_name: $("pOwner").value, address: $("pAddress").value, pincode: $("pPin").value.trim(),
          latitude: $("lat").value === "" ? null : parseFloat($("lat").value), longitude: $("lng").value === "" ? null : parseFloat($("lng").value) });
      }
      await post("/api/auth/passkey", body);
    }
    ["step1", "step2", "step3"].forEach((i) => ($(i).hidden = true));
    $("error").classList.remove("show"); $("done").hidden = false;
  } catch (e) { fail(e.message); }
};
