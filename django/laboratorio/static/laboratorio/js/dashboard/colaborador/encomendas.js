document.addEventListener('DOMContentLoaded', function () {

    const separadores = document.querySelectorAll('.encomendas-tab');
    const cards = document.querySelectorAll('.encomenda-card');

    const semEncomendas = document.getElementById('semEncomendas');
    const semTrabalhos = document.getElementById('semTrabalhos');

    function mudarSeparador(tipo) {

        const mostrarTrabalhos = tipo === 'trabalhos';

        // Atualizar separador ativo
        separadores.forEach(function (tab) {
            tab.classList.toggle('active', tab.dataset.tab === tipo);
        });

        // Mostrar ou esconder cartões
        cards.forEach(function (card) {
            card.style.display = mostrarTrabalhos ? 'none' : '';
        });

        // Mensagem de encomendas
        semEncomendas.style.display =
            !mostrarTrabalhos && cards.length === 0 ? '' : 'none';

        // Mensagem de trabalhos
        semTrabalhos.style.display =
            mostrarTrabalhos ? '' : 'none';
    }

    // Eventos dos separadores
    separadores.forEach(function (separador) {

        separador.addEventListener('click', function (evento) {
            evento.preventDefault();

            mudarSeparador(separador.dataset.tab);
        });

    });

    // Estado inicial
    mudarSeparador('encomendas');

});