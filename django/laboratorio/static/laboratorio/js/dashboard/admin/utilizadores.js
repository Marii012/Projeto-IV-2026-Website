// Pesquisa da página de utilizadores (admin).
// Filtra enquanto se escreve (com uma pequena pausa) e também ao carregar Enter.
// A pesquisa em si é feita pela API: este código só envia o formulário.
document.addEventListener('DOMContentLoaded', function () {
    const campo = document.querySelector('.users-search');
    if (!campo) return;

    const formulario = campo.closest('form');
    let temporizador = null;
    let valorEnviado = campo.value;

    // Depois de a página recarregar com uma pesquisa, volta a pôr o cursor no fim do texto.
    if (campo.value) {
        campo.focus();
        campo.setSelectionRange(campo.value.length, campo.value.length);
    }

    campo.addEventListener('input', function () {
        clearTimeout(temporizador);

        temporizador = setTimeout(function () {
            const valor = campo.value.trim();
            if (valor === valorEnviado.trim()) return;   // nada mudou
            valorEnviado = campo.value;
            formulario.submit();
        }, 400);
    });

    // O "x" do campo de pesquisa e o Enter também enviam o formulário.
    campo.addEventListener('search', function () {
        clearTimeout(temporizador);
        if (campo.value.trim() !== valorEnviado.trim()) {
            valorEnviado = campo.value;
            formulario.submit();
        }
    });
});

// Moradas dos modais "Criar cliente" e "Editar cliente": várias moradas (máximo em data-max).
// No modal de edição (data-com-id) cada linha leva também o id da morada existente;
// as linhas novas levam o id vazio e as removidas deixam de ser enviadas.
function iniciarMoradas(idContentor, idBotao) {
    const contentor = document.getElementById(idContentor);
    const botaoAdicionar = document.getElementById(idBotao);
    if (!contentor || !botaoAdicionar) return;

    const maximo = parseInt(contentor.dataset.max, 10) || 4;
    const comId = contentor.dataset.comId === '1';

    function atualizarBotao() {
        const total = contentor.querySelectorAll('.morada-linha').length;
        botaoAdicionar.disabled = total >= maximo;
        botaoAdicionar.textContent = total >= maximo
            ? 'Limite de ' + maximo + ' moradas atingido'
            : '+ Adicionar morada';
    }

    botaoAdicionar.addEventListener('click', function () {
        if (contentor.querySelectorAll('.morada-linha').length >= maximo) return;

        const linha = document.createElement('div');
        linha.className = 'morada-linha';

        if (comId) {
            const idMorada = document.createElement('input');
            idMorada.type = 'hidden';
            idMorada.name = 'morada_id[]';
            idMorada.value = '';
            linha.appendChild(idMorada);
        }

        const campo = document.createElement('input');
        campo.type = 'text';
        campo.name = 'morada[]';
        campo.placeholder = 'Rua, nº, código postal, cidade';
        campo.maxLength = 255;
        campo.required = true;

        const remover = document.createElement('button');
        remover.type = 'button';
        remover.className = 'users-remove-morada';
        remover.setAttribute('aria-label', 'Remover morada');
        remover.title = 'Remover morada';
        remover.textContent = '\u00d7';

        linha.appendChild(campo);
        linha.appendChild(remover);
        contentor.appendChild(linha);

        campo.focus();
        atualizarBotao();
    });

    contentor.addEventListener('click', function (evento) {
        const remover = evento.target.closest('.users-remove-morada');
        if (!remover) return;

        const linha = remover.closest('.morada-linha');
        if (contentor.querySelectorAll('.morada-linha').length > 1) {
            linha.remove();
            atualizarBotao();
        }
    });

    atualizarBotao();
}

document.addEventListener('DOMContentLoaded', function () {
    iniciarMoradas('moradasCliente', 'addMoradaCliente');
    iniciarMoradas('moradasEdicao', 'addMoradaEdicao');
});

// Modal "Editar utilizador": abre sozinho quando a página traz um utilizador para editar
// e, ao fechar, tira "editar" do endereço (para um refresh não o voltar a abrir).
document.addEventListener('DOMContentLoaded', function () {
    const modalElemento = document.getElementById('modalEditarUtilizador');
    if (!modalElemento || typeof bootstrap === 'undefined') return;

    modalElemento.addEventListener('hidden.bs.modal', function () {
        const url = new URL(window.location.href);
        url.searchParams.delete('editar');
        window.history.replaceState({}, '', url.pathname + url.search);
    });

    if (modalElemento.dataset.abrir === '1') {
        new bootstrap.Modal(modalElemento).show();
    }
});

// Modais "Criar cliente" e "Criar colaborador": depois de um erro, a página
// volta com o modal marcado (data-abrir="1") para mostrar o erro e o que se escreveu.
document.addEventListener('DOMContentLoaded', function () {
    if (typeof bootstrap === 'undefined') return;
    ['modalCriarCliente', 'modalCriarColaborador'].forEach(function (id) {
        const modalElemento = document.getElementById(id);
        if (modalElemento && modalElemento.dataset.abrir === '1') {
            new bootstrap.Modal(modalElemento).show();
        }
    });
});
