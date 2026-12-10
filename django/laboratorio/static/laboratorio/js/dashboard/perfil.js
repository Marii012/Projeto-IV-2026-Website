document.addEventListener('DOMContentLoaded', function () {

    document.querySelectorAll('[data-password-toggle]').forEach(function (button) {
        button.addEventListener('click', function () {
            const passwordInput = button.parentElement.querySelector('input');
            const passwordVisible = passwordInput.type === 'text';

            passwordInput.type = passwordVisible ? 'password' : 'text';
            button.setAttribute('aria-pressed', String(!passwordVisible));
            button.setAttribute(
                'aria-label',
                passwordVisible ? 'Mostrar palavra-passe' : 'Ocultar palavra-passe'
            );
        });
    });

    // MENU DOS TRÊS PONTOS
    const btnMenu = document.getElementById('btnMenuAcoes');
    const dropdown = document.getElementById('dropdownAcoes');

    if (btnMenu && dropdown) {

        btnMenu.addEventListener('click', function (evento) {
            evento.stopPropagation();

            dropdown.classList.toggle('ativo');

            const aberto = dropdown.classList.contains('ativo');
            btnMenu.setAttribute('aria-expanded', aberto);
        });

        document.addEventListener('click', function (evento) {
            if (!dropdown.contains(evento.target) && !btnMenu.contains(evento.target)) {
                dropdown.classList.remove('ativo');
                btnMenu.setAttribute('aria-expanded', 'false');
            }
        });
    }

    // VISTAS DO MODAL DA PALAVRA-PASSE
    const vistaAlterar = document.getElementById('vistaAlterarPassword');
    const vistaRecuperar = document.getElementById('vistaRecuperarPassword');

    const botoesRecuperar = document.querySelectorAll('[data-recuperar-password]');
    const modalPassword = document.getElementById('modalPassword');
    const btnVoltarAlterar = document.getElementById('btnVoltarAlterarPassword');

    function mostrarVistaPassword(vista) {
        if (!vistaAlterar || !vistaRecuperar) return;

        vistaAlterar.hidden = vista !== 'alterar';
        vistaRecuperar.hidden = vista !== 'recuperar';
    }

    botoesRecuperar.forEach(function (botao) {
        botao.addEventListener('click', function () {
            const modalOrigem = botao.closest('.modal-overlay');

            if (modalOrigem && modalOrigem.id !== 'modalPassword') {
                modalOrigem.classList.remove('aberto');
                modalOrigem.setAttribute('aria-hidden', 'true');
            }

            mostrarVistaPassword('recuperar');

            if (modalPassword) {
                modalPassword.classList.add('aberto');
                modalPassword.setAttribute('aria-hidden', 'false');
            }
        });
    });

    if (btnVoltarAlterar) {
        btnVoltarAlterar.addEventListener('click', function () {
            mostrarVistaPassword('alterar');
        });
    }

    const btnVoltarFooter = document.getElementById('btnVoltarAlterarPasswordFooter');

    if (btnVoltarFooter) {
        btnVoltarFooter.addEventListener('click', function () {
            mostrarVistaPassword('alterar');
        });
    }

    // ABRIR MODAIS
    const botoesAbrir = document.querySelectorAll('[data-abrir-modal]');

    botoesAbrir.forEach(function (botao) {

        botao.addEventListener('click', function () {

            const idModal = botao.getAttribute('data-abrir-modal');
            const modal = document.getElementById(idModal);

            if (modal) {
                modal.classList.add('aberto');
                modal.setAttribute('aria-hidden', 'false');
            }

            mostrarVistaPassword('alterar');

            if (dropdown) {
                dropdown.classList.remove('ativo');
                btnMenu.setAttribute('aria-expanded', 'false');
            }
        });
    });

    // FECHAR MODAIS
    const botoesFechar = document.querySelectorAll('[data-close]');

    botoesFechar.forEach(function (botao) {

        botao.addEventListener('click', function () {

            const modal = botao.closest('.modal-overlay');

            if (modal) {
                modal.classList.remove('aberto');
                modal.setAttribute('aria-hidden', 'true');
            }

            mostrarVistaPassword('alterar');
        });
    });

    // FECHAR COM ESC
    document.addEventListener('keydown', function (evento) {

        if (evento.key === 'Escape') {

            document.querySelectorAll('.modal-overlay.aberto').forEach(function (modal) {
                modal.classList.remove('aberto');
                modal.setAttribute('aria-hidden', 'true');
            });

            mostrarVistaPassword('alterar');

            if (dropdown) {
                dropdown.classList.remove('ativo');
                btnMenu.setAttribute('aria-expanded', 'false');
            }
        }
    });

});