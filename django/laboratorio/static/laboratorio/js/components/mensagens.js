// Avisos do canto inferior direito: fecham no "×" ou sozinhos
// (os de sucesso mais depressa; os de erro e de aviso ficam mais tempo).
// Com o rato por cima, o tempo pára.
(function () {
    const TEMPO = { success: 5000, info: 6000, warning: 12000, error: 12000 };

    function fechar(aviso) {
        if (aviso.classList.contains('a-sair')) return;
        aviso.classList.add('a-sair');
        setTimeout(function () {
            const lista = aviso.parentElement;
            aviso.remove();
            if (lista && !lista.children.length) lista.remove();
        }, 300);
    }

    document.querySelectorAll('.avisos .aviso').forEach(function (aviso) {
        const tipo = Object.keys(TEMPO).find(t => aviso.classList.contains(t)) || 'info';
        let restante = TEMPO[tipo];
        let inicio;
        let temporizador;

        function contar() {
            inicio = Date.now();
            temporizador = setTimeout(function () { fechar(aviso); }, restante);
        }

        aviso.addEventListener('mouseenter', function () {
            clearTimeout(temporizador);
            restante -= Date.now() - inicio;
        });
        aviso.addEventListener('mouseleave', contar);
        aviso.querySelector('.aviso-fechar').addEventListener('click', function () { fechar(aviso); });

        contar();
    });
})();
