// SafeSocket shared authentication
(() => {
    "use strict";

    const local = ["127.0.0.1", "localhost"]
        .includes(window.location.hostname);

    const apiBase = local
        ? `${window.location.protocol}//${window.location.hostname}:8000`
        : `${window.location.origin}/api`;

    const nativeFetch = window.fetch.bind(window);
    let redirecting = false;

    function goToLogin() {
        if (
            redirecting ||
            window.location.pathname.endsWith("/login.html")
        ) return;

        redirecting = true;
        window.location.replace("login.html");
    }

    // Attach session cookies to SafeSocket API requests
    window.fetch = async (input, init = {}) => {
        const address = input instanceof Request
            ? input.url
            : String(input);

        const isApi = address.startsWith(`${apiBase}/`);

        if (!isApi) {
            return nativeFetch(input, init);
        }

        const response = await nativeFetch(input, {
            ...init,
            credentials: "include",
            cache: init.cache || "no-store"
        });

        if (
            response.status === 401 &&
            !address.endsWith("/auth/login") &&
            !address.endsWith("/auth/me")
        ) {
            goToLogin();
        }

        return response;
    };

    async function checkSession() {
        try {
            const response = await nativeFetch(
                `${apiBase}/auth/me`,
                {
                    credentials: "include",
                    cache: "no-store"
                }
            );

            if (!response.ok) {
                goToLogin();
                return;
            }

            document.documentElement.classList.remove(
                "auth-checking"
            );

        } catch (error) {
            console.error("Session error:", error);
            goToLogin();
        }
    }

    async function logout() {
        const button = document.getElementById(
            "logoutButton"
        );

        if (button) button.disabled = true;

        try {
            const response = await nativeFetch(
                `${apiBase}/auth/logout`,
                {
                    method: "POST",
                    credentials: "include",
                    cache: "no-store"
                }
            );

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            window.location.replace("login.html");

        } catch (error) {
            console.error("Logout error:", error);
            alert("Logout failed. Please try again.");

            if (button) button.disabled = false;
        }
    }

    window.SafeSocketAuth = {
        apiBase,
        checkSession,
        logout
    };

    document.documentElement.classList.add(
        "auth-checking"
    );

    document.addEventListener(
        "DOMContentLoaded",
        () => {
            const button = document.getElementById(
                "logoutButton"
            );

            if (button) {
                button.addEventListener(
                    "click",
                    logout
                );
            }
        }
    );

    checkSession();
})();