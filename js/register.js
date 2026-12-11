const registerForm = document.getElementById("registerForm");
const registerMessage = document.getElementById("registerMessage");

const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

registerForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword =
        document.getElementById("confirmPassword").value;

    registerMessage.textContent = "";

    if (password !== confirmPassword) {
        registerMessage.textContent =
            "Passwords do not match.";
        return;
    }

    if (password.length < 8) {
        registerMessage.textContent =
            "Password must contain at least 8 characters.";
        return;
    }

    try {

        const response = await fetch(
            `${API_BASE_URL}/api/auth/register`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    name: name,
                    email: email,
                    password: password
                })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            registerMessage.textContent =
                data.message || "Registration failed.";
            return;
        }

        registerForm.reset();

        function goToLogin() {
            window.location.href = "login.html";
        }

        // The recovery code is shown once; the person must save it before continuing.
        if (data.recovery_code && window.HireFitRecovery) {
            registerMessage.textContent = "Registration successful.";
            window.HireFitRecovery.show(data.recovery_code, { onDone: goToLogin });
            return;
        }

        registerMessage.textContent =
            "Registration successful. Redirecting...";

        setTimeout(goToLogin, 1200);

    } catch (error) {

        console.error(error);

        registerMessage.textContent =
            "Unable to connect to the server.";
    }
});