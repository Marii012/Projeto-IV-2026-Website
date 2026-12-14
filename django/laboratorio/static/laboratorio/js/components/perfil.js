// Página de perfil (todos os perfis): modais "Alterar e-mail / dados" e
// "Alterar palavra-passe".
document.addEventListener('DOMContentLoaded', function () {

    // Depois de um erro, a página volta com o modal marcado (data-abrir="1").
    if (typeof bootstrap !== 'undefined') {
        document.querySelectorAll('.modal[data-abrir="1"]').forEach(function (modal) {
            new bootstrap.Modal(modal).show();
        });
    }

    // NIF e telefone: só algarismos.
    document.querySelectorAll('[data-so-algarismos]').forEach(function (campo) {
        campo.addEventListener('input', function () {
            const limpo = campo.value.replace(/\D/g, '');
            if (limpo !== campo.value) campo.value = limpo;
        });
    });

    // Moradas do cliente: acrescentar e tirar (pelo menos uma, no máximo data-max).
    const lista = document.querySelector('.perfil-moradas');
    const botaoMais = document.querySelector('.perfil-mais-morada');
    if (lista && botaoMais) {
        const maximo = parseInt(lista.dataset.max, 10) || 4;

        function atualizar() {
            const linhas = lista.querySelectorAll('.perfil-morada-linha');
            linhas.forEach(function (linha) {
                linha.querySelector('.perfil-tirar-morada').hidden = linhas.length === 1;
            });
            botaoMais.hidden = linhas.length >= maximo;
        }

        botaoMais.addEventListener('click', function () {
            const nova = lista.querySelector('.perfil-morada-linha').cloneNode(true);
            nova.querySelector('input[type="hidden"]').value = '';   // morada nova (sem id)
            const texto = nova.querySelector('input[type="text"]');
            texto.value = '';
            lista.appendChild(nova);
            atualizar();
            texto.focus();
        });

        lista.addEventListener('click', function (e) {
            const tirar = e.target.closest('.perfil-tirar-morada');
            if (!tirar || lista.querySelectorAll('.perfil-morada-linha').length === 1) return;
            tirar.closest('.perfil-morada-linha').remove();
            atualizar();
        });

        atualizar();
    }

    // As palavras-passe têm de coincidir antes de enviar.
    const formPassword = document.querySelector('#modalPerfilPassword form');
    if (formPassword) {
        const nova = formPassword.querySelector('[name="password_nova"]');
        const confirmar = formPassword.querySelector('[name="password_confirmar"]');
        function verificar() {
            confirmar.setCustomValidity(
                confirmar.value && confirmar.value !== nova.value ? 'As palavras-passe não coincidem.' : ''
            );
        }
        nova.addEventListener('input', verificar);
        confirmar.addEventListener('input', verificar);
    }

    // Ao enviar, o botão fica desativado (não se envia duas vezes).
    document.querySelectorAll('.perfil-modal').forEach(function (form) {
        form.addEventListener('submit', function () {
            form.querySelector('.perfil-btn-guardar').disabled = true;
        });
    });

    // Ao fechar um modal, a palavra-passe escrita é apagada.
    document.querySelectorAll('#modalPerfilDados, #modalPerfilPassword').forEach(function (modal) {
        modal.addEventListener('hidden.bs.modal', function () {
            modal.querySelectorAll('input[type="password"]').forEach(function (c) { c.value = ''; });
        });
    });
});
