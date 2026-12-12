/* Configurações (admin): editar etapas na própria linha e confirmar eliminações. */
(function () {
    'use strict';

    // Lápis: troca a linha da etapa pelo formulário de edição.
    document.querySelectorAll('.cfg-etapa').forEach(function (linha) {
        var ver = linha.querySelector('.cfg-etapa-ver');
        var editar = linha.querySelector('.cfg-etapa-editar');
        if (!ver || !editar) return;

        function mostrarEdicao(ativa) {
            ver.hidden = ativa;
            editar.hidden = !ativa;
            if (ativa) {
                var campo = editar.querySelector('input[name="designacao"]');
                campo.focus();
                campo.select();
            } else {
                editar.reset();
            }
        }

        linha.querySelector('.cfg-editar-etapa').addEventListener('click', function () {
            mostrarEdicao(true);
        });
        linha.querySelector('.cfg-cancelar-etapa').addEventListener('click', function () {
            mostrarEdicao(false);
        });
        editar.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') mostrarEdicao(false);
        });
    });

    // Eliminar: pede confirmação numa janela antes de enviar o formulário.
    var modalEl = document.getElementById('modalConfirmar');
    var texto = document.getElementById('textoConfirmar');
    var botao = document.getElementById('botaoConfirmar');
    var formPendente = null;
    var modal = modalEl && window.bootstrap ? new bootstrap.Modal(modalEl) : null;

    document.querySelectorAll('form[data-confirmar]').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (form.dataset.confirmado === '1') return;
            e.preventDefault();
            if (!modal) {
                if (window.confirm(form.dataset.confirmar)) {
                    form.dataset.confirmado = '1';
                    form.submit();
                }
                return;
            }
            formPendente = form;
            texto.textContent = form.dataset.confirmar;
            modal.show();
        });
    });

    if (botao) {
        botao.addEventListener('click', function () {
            if (!formPendente) return;
            botao.disabled = true;
            formPendente.dataset.confirmado = '1';
            formPendente.submit();
        });
    }

    // Ao abrir o modal de criar, o cursor vai logo para o nome.
    var modalCriar = document.getElementById('modalCriarServico');
    if (modalCriar) {
        modalCriar.addEventListener('shown.bs.modal', function () {
            modalCriar.querySelector('input[name="descricao"]').focus();
        });
    }
})();
