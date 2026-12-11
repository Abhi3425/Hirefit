// Landing page: if the visitor is already signed in, send the buttons to the dashboard instead.
(function () {

    const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

    async function init() {

        try {

            const response = await fetch(`${API_BASE_URL}/api/auth/me`, { credentials: "include" });

            if (!response.ok) {
                return;
            }

            document.querySelectorAll("[data-auth-link]").forEach((link) => {
                if (link.dataset.authLink === "register") {
                    link.textContent = "Open dashboard";
                    link.href = "dashboard.html";
                } else {
                    link.hidden = true;
                }
            });

        } catch (error) {
            // Server unreachable: the sign-in links stay as they are.
        }
    }

    init();

})();
