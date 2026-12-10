// Página de encomendas (admin).
// A pesquisa e o filtro são feitos pela API: este código só envia o formulário
// (ao escrever, com uma pequena pausa, ao carregar Enter ou ao mudar o estado).
document.addEventListener('DOMContentLoaded', function () {
    const campo = document.querySelector('.enc-search');
    const estado = document.querySelector('.enc-estado');
    if (!campo) return;

    const formulario = campo.closest('form');
    let temporizador = null;
    let valorEnviado = campo.value;

    // Depois de a página recarregar com uma pesquisa, volta a pôr o cursor no fim do texto.
    if (campo.value) {
        campo.focus();
        campo.setSelectionRange(campo.value.length, campo.value.length);
    }

    function enviarSeMudou() {
        clearTimeout(temporizador);
        if (campo.value.trim() === valorEnviado.trim()) return;
        valorEnviado = campo.value;
        formulario.submit();
    }

    campo.addEventListener('input', function () {
        clearTimeout(temporizador);
        temporizador = setTimeout(enviarSeMudou, 400);
    });

    // O "x" do campo de pesquisa também limpa a pesquisa.
    campo.addEventListener('search', enviarSeMudou);

    if (estado) {
        estado.addEventListener('change', function () {
            clearTimeout(temporizador);
            formulario.submit();
        });
    }
});
