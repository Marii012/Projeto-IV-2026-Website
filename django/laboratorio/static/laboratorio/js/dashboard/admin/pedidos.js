// Página de pedidos (admin).
// Mudar a situação (Pendentes, Autorizados...) aplica logo o filtro.
document.querySelectorAll('.ped-situacao').forEach(function (select) {
    select.addEventListener('change', function () { select.form.submit(); });
});

/* "Não autorizar" pede confirmação; depois de enviar, os botões ficam desativados. */
(function () {
    'use strict';
    var modalEl = document.getElementById('modalConfirmarPedido');
    var modal = window.bootstrap ? new bootstrap.Modal(modalEl) : null;
    var pendente = null;

    function bloquear(form) {
        form.closest('.ped-acoes').querySelectorAll('button').forEach(function (b) { b.disabled = true; });
    }

    document.querySelectorAll('.ped-acoes form').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (form.dataset.confirmar && form.dataset.confirmado !== '1') {
                e.preventDefault();
                if (!modal) {
                    if (window.confirm(form.dataset.confirmar)) { form.dataset.confirmado = '1'; bloquear(form); form.submit(); }
                    return;
                }
                pendente = form;
                document.getElementById('textoConfirmarPedido').textContent = form.dataset.confirmar;
                modal.show();
                return;
            }
            bloquear(form);
        });
    });

    document.getElementById('botaoConfirmarPedido').addEventListener('click', function () {
        if (!pendente) return;
        this.disabled = true;
        pendente.dataset.confirmado = '1';
        bloquear(pendente);
        pendente.submit();
    });
})();
