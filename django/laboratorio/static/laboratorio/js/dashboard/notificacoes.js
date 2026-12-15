/* =========================================
   NOTIFICAÇÕES
   Pesquisa e filtro da lista, sem recarregar a página.
========================================= */

document.addEventListener('DOMContentLoaded', function () {
    const pesquisa = document.getElementById('pesquisaNotificacoes');
    const filtro = document.getElementById('filtroNotificacoes');
    const cartoes = Array.from(document.querySelectorAll('.nt-row'));
    const vazio = document.getElementById('semNotificacoes');
    const total = document.getElementById('totalNotificacoes');

    if (!pesquisa || !filtro) return;

    function aplicar() {
        const termo = pesquisa.value.trim().toLowerCase();
        const escolhido = filtro.value;
        const visiveis = [];

        cartoes.forEach(function (cartao) {
            const passaFiltro =
                escolhido === 'todas' ||
                (escolhido === 'nao_lidas' && cartao.dataset.lida === '0') ||
                cartao.dataset.filtro === escolhido;
            const passaPesquisa = !termo || cartao.dataset.texto.includes(termo);
            const mostrar = passaFiltro && passaPesquisa;

            cartao.hidden = !mostrar;
            cartao.classList.remove('par', 'ultima');
            if (mostrar) visiveis.push(cartao);
        });

        // Riscas alternadas e última linha só entre os cartões visíveis.
        visiveis.forEach(function (cartao, i) {
            if (i % 2 === 1) cartao.classList.add('par');
        });
        if (visiveis.length) visiveis[visiveis.length - 1].classList.add('ultima');

        if (vazio) vazio.hidden = visiveis.length > 0;
        if (total) total.textContent = visiveis.length;

        // Guarda o filtro no endereço, para voltar a ele com o botão "recuar".
        const url = new URL(window.location.href);
        if (escolhido === 'todas') url.searchParams.delete('filtro');
        else url.searchParams.set('filtro', escolhido);
        history.replaceState(null, '', url);
    }

    pesquisa.addEventListener('input', aplicar);
    filtro.addEventListener('change', aplicar);
    aplicar();
});
