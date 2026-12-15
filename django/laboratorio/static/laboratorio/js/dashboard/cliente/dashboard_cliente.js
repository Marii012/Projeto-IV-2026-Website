(function () {
    const campoPesquisa = document.getElementById('pesquisaEncomendas');
    const filtroEstado = document.getElementById('filtroEstado');
    const cartoes = document.querySelectorAll('.cliente-order-card');
    const semResultados = document.getElementById('semEncomendasPesquisa');

    if (!campoPesquisa || !filtroEstado || !semResultados) return;

    function normalizar(texto) {
        return texto
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '')
            .toLowerCase();
    }

    function filtrarEncomendas() {
        const pesquisa = normalizar(campoPesquisa.value.trim());
        const estado = filtroEstado.value;
        let visiveis = 0;

        cartoes.forEach(function (cartao) {
            const correspondePesquisa = normalizar(cartao.textContent).includes(pesquisa);
            const correspondeEstado =
                estado === 'todos' || cartao.dataset.estado === estado;
            const mostrar = correspondePesquisa && correspondeEstado;

            cartao.hidden = !mostrar;
            if (mostrar) visiveis += 1;
        });

        semResultados.hidden = visiveis > 0;
    }

    campoPesquisa.addEventListener('input', filtrarEncomendas);
    filtroEstado.addEventListener('change', filtrarEncomendas);
    filtrarEncomendas();
})();
