// "Continue with Google" for login.html and register.html.
// The button only appears when the server has GOOGLE_CLIENT_ID set.
(function () {

    const block = document.getElementById("googleBlock");
    const button = document.getElementById("googleSignIn");
    const message = document.querySelector(".message");

    if (!block || !button) {
        return;
    }

    const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

    function showMessage(text, color) {
        if (message) {
            message.textContent = text;
            message.style.color = color || "";
        }
    }

    async function handleCredential(response) {

        showMessage("Signing in with Google...");

        try {

            const result = await fetch(
                `${API_BASE_URL}/api/auth/google`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    credentials: "include",
                    body: JSON.stringify({ credential: response.credential })
                }
            );

            const data = await result.json();

            if (!result.ok) {
                showMessage(data.message || "Google sign-in failed.", "var(--bad)");
                return;
            }

            showMessage("Login successful. Redirecting...", "var(--ok)");
            window.location.replace("dashboard.html");

        } catch (error) {
            showMessage("Unable to connect to the server.", "var(--bad)");
        }
    }

    function render(clientId) {

        window.google.accounts.id.initialize({
            client_id: clientId,
            callback: handleCredential
        });

        window.google.accounts.id.renderButton(button, {
            theme: "outline",
            size: "large",
            text: "continue_with",
            shape: "rectangular",
            width: Math.min(400, button.clientWidth || 360)
        });

        block.hidden = false;
    }

    async function init() {

        try {

            const response = await fetch(`${API_BASE_URL}/api/auth/config`, { credentials: "include" });

            if (!response.ok) {
                return;
            }

            const config = await response.json();

            if (!config.google_client_id) {
                return;
            }

            const script = document.createElement("script");
            script.src = "https://accounts.google.com/gsi/client";
            script.async = true;
            script.onload = function () { render(config.google_client_id); };
            document.head.appendChild(script);

        } catch (error) {
            // Server unreachable or Google blocked: the email form still works.
        }
    }

    init();

})();
