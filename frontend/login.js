// SafeSocket administrator login

(() => {
    "use strict";

    const local = ["127.0.0.1", "localhost"]
        .includes(window.location.hostname);

    const apiBase = local
        ? `${window.location.protocol}//${window.location.hostname}:8000`
        : `${window.location.origin}/api`;

    const form = document.getElementById("loginForm");
    const message = document.getElementById("loginMessage");
    const button = document.getElementById("loginButton");

    async function alreadySignedIn() {
        try {
            const response = await fetch(
                `${apiBase}/auth/me`,
                {
                    credentials: "include",
                    cache: "no-store"
                }
            );

            if (response.ok) {
                window.location.replace("index.html");
            }

        } catch (_) {
            // Keep the login form available
        }
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        button.disabled = true;
        message.textContent = "Signing in...";

        try {
            const response = await fetch(
                `${apiBase}/auth/login`,
                {
                    method: "POST",
                    credentials: "include",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    cache: "no-store",
                    body: JSON.stringify({
                        username: document
                            .getElementById("username")
                            .value.trim(),

                        password: document
                            .getElementById("password")
                            .value
                    })
                }
            );

            if (!response.ok) {
                message.textContent =
                    response.status === 401
                        ? "Incorrect username or password."
                        : `Login failed: HTTP ${response.status}`;
                return;
            }

            // Confirm the browser stored the session
            const verify = await fetch(
                `${apiBase}/auth/me`,
                {
                    credentials: "include",
                    cache: "no-store"
                }
            );

            if (!verify.ok) {
                message.textContent =
                    "Login succeeded, but the session " +
                    "cookie was not saved.";
                return;
            }

            window.location.replace("index.html");

        } catch (error) {
            message.textContent =
                "Cannot connect to SafeSocket API.";

            console.error("Login error:", error);

        } finally {
            button.disabled = false;
        }
    });

    alreadySignedIn();
})();