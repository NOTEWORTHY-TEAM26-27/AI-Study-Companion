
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

    // Back after Sign Out can bring this page back from the browser's back/forward cache
    // without running it again, so check the session once more.
    window.addEventListener('pageshow', event => {
        if (event.persisted) {
            fetch('/api/me').then(response => { if (response.status === 401) location.replace('login.html'); }).catch(() => {});
        }
    });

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
                const response = await fetch('/api/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}).catch(() => null);
                if (!response || !response.ok) {
                    alert('Could not sign out. Try again.');
                    return;
                }
                // Forget this browser's document choices so the next person starts clean.
                try {
                    localStorage.removeItem('noteworthy-selected-document');
                    localStorage.removeItem('noteworthy-my-documents');
                } catch (error) { /* storage unavailable */ }
                location.replace('login.html');
            };
        });
    });
