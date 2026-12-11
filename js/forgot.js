// Forgot password without email: the person enters their email, the recovery code they saved at sign-up, and a new password.
const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

const form = document.getElementById("forgotForm");
const message = document.getElementById("forgotMessage");
const button = document.getElementById("forgotButton");

form.addEventListener("submit", async function (event) {
    event.preventDefault();

    const email = document.getElementById("email").value.trim();
    const recoveryCode = document.getElementById("recoveryCode").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;

    message.style.color = "var(--bad)";

    if (password !== confirmPassword) {
        message.textContent = "Passwords do not match.";
        return;
    }
    if (password.length < 8) {
        message.textContent = "Password must contain at least 8 characters.";
        return;
    }

    message.style.color = "";
    message.textContent = "Checking...";
    button.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/api/auth/reset-with-code`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "include",
            body: JSON.stringify({ email: email, recovery_code: recoveryCode, password: password })
        });
        const data = await response.json();

        if (!response.ok) {
            message.style.color = "var(--bad)";
            message.textContent = data.message || "Something went wrong.";
            button.disabled = false;
            return;
        }

        message.style.color = "var(--ok)";
        message.textContent = "Password changed.";
        form.reset();

        // The old code is now used up, so the person must save the new one before going to log in.
        window.HireFitRecovery.show(data.recovery_code, {
            title: "Your new recovery code",
            doneLabel: "Go to log in",
            onDone: function () { window.location.href = "login.html"; }
        });
    } catch (error) {
        message.style.color = "var(--bad)";
        message.textContent = "Could not reach the server. Please try again.";
        button.disabled = false;
    }
});
