
    // GET /api/me answers 200 when a student is logged in, 401 when accounts are on and
    // nobody is logged in, and 404 when accounts are off. Pages wait on this before they
    // decide whether to filter the document list by this browser's saved IDs.
    window.accountState = fetch('/api/me')
        .then(response => {
            if (response.status === 401) {
                location.replace('login.html');
                return null;
            }
            return response.ok ? response.json() : null;
        })
        .catch(() => null);

    document.addEventListener("DOMContentLoaded", () => {
        fetch('navbar.html')
            .then(response => response.text())
            .then(html => {
            document.getElementById("navbar").insertAdjacentHTML('beforeend', html);
            return window.accountState;
        })
            .then(account => {
            const menu = document.getElementById('account-menu');
            if (!account) {
                if (menu) menu.hidden = true;
                return;
            }
            document.getElementById('profile-name').textContent = account.email;
            document.getElementById('sign-out').onclick = async event => {
                event.preventDefault();
                await fetch('/api/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}).catch(() => {});
                location.replace('login.html');
            };
        });
    });
