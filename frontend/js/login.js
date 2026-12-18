const form = document.getElementById("loginForm");
const errorBox = document.getElementById("error");
const submit = document.getElementById("submit");

if (localStorage.getItem("token")) location.href = "dashboard.html";

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorBox.classList.remove("show");
  const mobile = document.getElementById("mobile").value.trim();
  const passkey = document.getElementById("passkey").value;
  if (!/^\d{10}$/.test(mobile)) return showError("Enter a valid 10-digit mobile number.");
  if (!passkey) return showError("Enter your passkey.");
  submit.disabled = true;
  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mobile, passkey }),
    });
    const data = await res.json();
    if (!res.ok) return showError(data.detail || "Login failed.");
    localStorage.setItem("token", data.token);
    location.href = "dashboard.html";
  } catch {
    showError("Cannot reach the server. Check that the API is running.");
  } finally {
    submit.disabled = false;
  }
});

function showError(msg) { errorBox.textContent = msg; errorBox.classList.add("show"); }
