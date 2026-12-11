const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

const form = document.getElementById("resetForm");
const message = document.getElementById("resetMessage");
const button = document.getElementById("resetButton");
const token = new URLSearchParams(location.search).get("token") || "";

if (!token) {
    message.textContent = "This link is missing its reset code. Please request a new link.";
    button.disabled = true;
}

form.addEventListener("submit", async function (event) {
    event.preventDefault();
    const password = document.getElementById("password").value;
    const confirm = document.getElementById("confirm").value;
    message.style.color = "";

    if (password.length < 8) { message.textContent = "Password must contain at least 8 characters."; return; }
    if (password !== confirm) { message.textContent = "The two passwords do not match."; return; }

    message.textContent = "Saving...";
    button.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/api/auth/reset-password`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({ token: token, password: password })
        });
        const data = await response.json();
        message.textContent = data.message || "Something went wrong.";
        if (response.ok) {
            message.style.color = "var(--ok)";
            setTimeout(function () { window.location.replace("login.html"); }, 2000);
        } else {
            button.disabled = false;
        }
    } catch (error) {
        message.textContent = "Could not reach the server. Please try again.";
        button.disabled = false;
    }
});
