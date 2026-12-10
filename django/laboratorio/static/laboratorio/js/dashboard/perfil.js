
document.addEventListener('DOMContentLoaded', function () {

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
        });
    });

    // FECHAR AO CLICAR FORA DA CAIXA
    document.querySelectorAll('.modal-overlay').forEach(function (modal) {

        modal.addEventListener('click', function (evento) {

            if (evento.target === modal) {
                modal.classList.remove('aberto');
                modal.setAttribute('aria-hidden', 'true');
            }
        });
    });

    // FECHAR COM ESC
    document.addEventListener('keydown', function (evento) {

        if (evento.key === 'Escape') {

            document.querySelectorAll('.modal-overlay.aberto').forEach(function (modal) {
                modal.classList.remove('aberto');
                modal.setAttribute('aria-hidden', 'true');
            });

            if (dropdown) {
                dropdown.classList.remove('ativo');
                btnMenu.setAttribute('aria-expanded', 'false');
            }
        }
    });

});
