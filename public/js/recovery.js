// Recovery code dialog, shared by register, login, forgot-password and the dashboard.
// HireFitRecovery.show(code, { title, onDone })  shows a code once and waits until the person confirms they saved it.
// HireFitRecovery.regenerate()                   asks for the password, then shows a new code (dashboard button).
(function () {

    const API_BASE_URL = (location.port === "5500" ? "http://127.0.0.1:5000" : "");

    function injectStyle() {
        if (document.getElementById("hfRecoveryStyle")) { return; }
        const style = document.createElement("style");
        style.id = "hfRecoveryStyle";
        style.textContent = `
            .hf-rc-overlay { position: fixed; inset: 0; z-index: 9999; display: flex; align-items: center; justify-content: center;
                padding: 16px; background: rgba(26, 35, 71, .55); }
            .hf-rc-card { width: min(460px, 100%); max-height: 100%; overflow: auto; padding: 24px; border-radius: var(--radius, 6px);
                background: var(--sheet, #fdfdfc); color: var(--ink, #1a2347); font-family: var(--body, system-ui, sans-serif);
                box-shadow: 0 20px 50px -20px rgba(26, 35, 71, .6); }
            .hf-rc-card h2 { margin: 0 0 8px; font-size: 1.25rem; }
            .hf-rc-card p { margin: 0 0 14px; line-height: 1.5; color: var(--ink-soft, #5a6380); }
            .hf-rc-code { display: block; margin: 0 0 14px; padding: 14px; text-align: center; font: 600 1.25rem/1.3 ui-monospace, Menlo, Consolas, monospace;
                letter-spacing: .06em; user-select: all; background: #fff6bf; border: 1px solid var(--rule, #c9cfdc); border-radius: var(--radius, 6px); }
            .hf-rc-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
            .hf-rc-card button { padding: 10px 14px; font: inherit; font-weight: 600; cursor: pointer; border-radius: var(--radius, 6px);
                border: 1px solid var(--pen, #2a3bd1); background: #fff; color: var(--pen, #2a3bd1); }
            .hf-rc-card button.hf-rc-primary { background: var(--pen, #2a3bd1); color: #fff; }
            .hf-rc-card button:disabled { opacity: .5; cursor: not-allowed; }
            .hf-rc-card label.hf-rc-check { display: flex; gap: 8px; align-items: flex-start; margin-bottom: 14px; cursor: pointer; }
            .hf-rc-card input[type=password] { width: 100%; padding: 10px; margin-bottom: 14px; font: inherit; border: 1px solid var(--rule, #c9cfdc); border-radius: var(--radius, 6px); }
            .hf-rc-error { color: var(--bad, #dc2f48); min-height: 1.2em; margin: 0 0 10px; }
        `;
        document.head.appendChild(style);
    }

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) { node.className = className; }
        if (text !== undefined) { node.textContent = text; }
        return node;
    }

    function openOverlay() {
        injectStyle();
        const overlay = element("div", "hf-rc-overlay");
        const card = element("div", "hf-rc-card");
        card.setAttribute("role", "dialog");
        card.setAttribute("aria-modal", "true");
        overlay.appendChild(card);
        document.body.appendChild(overlay);
        return { overlay: overlay, card: card, close: function () { overlay.remove(); } };
    }

    function show(code, options) {
        options = options || {};
        const dialog = openOverlay();
        const card = dialog.card;

        card.appendChild(element("h2", "", options.title || "Save your recovery code"));
        card.appendChild(element("p", "",
            "This code is the only way to reset your password if you forget it. It is shown once and we cannot show it again. Keep it somewhere safe."));

        const codeBox = element("code", "hf-rc-code", code);
        card.appendChild(codeBox);

        const row = element("div", "hf-rc-row");
        const copyButton = element("button", "", "Copy");
        copyButton.type = "button";
        copyButton.addEventListener("click", async function () {
            try {
                await navigator.clipboard.writeText(code);
                copyButton.textContent = "Copied";
            } catch (error) {
                const range = document.createRange();
                range.selectNodeContents(codeBox);
                const selection = window.getSelection();
                selection.removeAllRanges();
                selection.addRange(range);
                copyButton.textContent = "Press Ctrl/Cmd + C";
            }
        });

        const downloadButton = element("button", "", "Download");
        downloadButton.type = "button";
        downloadButton.addEventListener("click", function () {
            const blob = new Blob(["HireFit recovery code: " + code + "\n\nKeep this file private. You need it to reset your password.\n"], { type: "text/plain" });
            const link = document.createElement("a");
            link.href = URL.createObjectURL(blob);
            link.download = "hirefit-recovery-code.txt";
            document.body.appendChild(link);
            link.click();
            link.remove();
            setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
        });
        row.appendChild(copyButton);
        row.appendChild(downloadButton);
        card.appendChild(row);

        const label = element("label", "hf-rc-check");
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        label.appendChild(checkbox);
        label.appendChild(element("span", "", "I have saved my recovery code"));
        card.appendChild(label);

        const done = element("button", "hf-rc-primary", options.doneLabel || "Continue");
        done.type = "button";
        done.disabled = true;
        checkbox.addEventListener("change", function () { done.disabled = !checkbox.checked; });
        done.addEventListener("click", function () {
            dialog.close();
            if (typeof options.onDone === "function") { options.onDone(); }
        });
        card.appendChild(done);
        copyButton.focus();
    }

    function regenerate() {
        const dialog = openOverlay();
        const card = dialog.card;
        card.appendChild(element("h2", "", "Get a new recovery code"));
        card.appendChild(element("p", "", "Enter your password. Your old recovery code will stop working."));

        const input = document.createElement("input");
        input.type = "password";
        input.placeholder = "Your password";
        input.autocomplete = "current-password";
        card.appendChild(input);

        const error = element("p", "hf-rc-error");
        error.setAttribute("role", "alert");
        card.appendChild(error);

        const row = element("div", "hf-rc-row");
        const cancel = element("button", "", "Cancel");
        cancel.type = "button";
        cancel.addEventListener("click", dialog.close);
        const submit = element("button", "hf-rc-primary", "Create new code");
        submit.type = "button";
        row.appendChild(cancel);
        row.appendChild(submit);
        card.appendChild(row);
        input.focus();

        async function send() {
            error.textContent = "";
            if (!input.value) { error.textContent = "Please enter your password."; return; }
            submit.disabled = true;
            try {
                const response = await fetch(API_BASE_URL + "/api/auth/recovery-code", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    credentials: "include",
                    body: JSON.stringify({ password: input.value })
                });
                const data = await response.json();
                if (!response.ok) {
                    error.textContent = data.message || "Could not create a new code.";
                    submit.disabled = false;
                    return;
                }
                dialog.close();
                show(data.recovery_code, { title: "Your new recovery code", doneLabel: "Done" });
            } catch (e) {
                error.textContent = "Unable to connect to the server.";
                submit.disabled = false;
            }
        }
        submit.addEventListener("click", send);
        input.addEventListener("keydown", function (event) { if (event.key === "Enter") { send(); } });
    }

    window.HireFitRecovery = { show: show, regenerate: regenerate };

    const dashboardButton = document.getElementById("recoveryButton");
    if (dashboardButton) { dashboardButton.addEventListener("click", regenerate); }

})();
