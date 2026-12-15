document.addEventListener('DOMContentLoaded', function () {
    const sidebar = document.getElementById('dashboardSidebar');
    const toggle = document.getElementById('dashboardMenuToggle');
    const backdrop = document.getElementById('dashboardMenuBackdrop');

    if (!sidebar || !toggle || !backdrop) return;

    function setMenuOpen(isOpen) {
        sidebar.classList.toggle('is-open', isOpen);
        backdrop.hidden = !isOpen;
        toggle.setAttribute('aria-expanded', String(isOpen));
        toggle.setAttribute('aria-label', isOpen ? 'Fechar menu' : 'Abrir menu');
        document.body.classList.toggle('dashboard-menu-open', isOpen);
    }

    toggle.addEventListener('click', function () {
        setMenuOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });

    backdrop.addEventListener('click', function () {
        setMenuOpen(false);
    });

    sidebar.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', function () {
            setMenuOpen(false);
        });
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') setMenuOpen(false);
    });

    window.addEventListener('resize', function () {
        if (window.matchMedia('(min-width: 768px)').matches) {
            setMenuOpen(false);
        }
    });
});
