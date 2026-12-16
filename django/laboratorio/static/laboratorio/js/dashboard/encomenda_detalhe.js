(function () {
    'use strict';

    /* Pedido de reabertura/cancelamento:
       exige pelo menos um trabalho e desativa o botão ao enviar. */

    document.querySelectorAll('.det-modal-pedido').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            var caixas = form.querySelectorAll('input[name="trabalhos"]');
            var escolhidas = form.querySelectorAll('input[name="trabalhos"]:checked');

            if (caixas.length && !escolhidas.length) {
                e.preventDefault();
                caixas[0].setCustomValidity('Escolhe pelo menos um trabalho.');
                caixas[0].reportValidity();
                return;
            }

            form.querySelector('button[type="submit"]').disabled = true;
        });

        form.querySelectorAll('input[name="trabalhos"]').forEach(function (caixa) {
            caixa.addEventListener('change', function () {
                form.querySelectorAll('input[name="trabalhos"]').forEach(function (c) {
                    c.setCustomValidity('');
                });
            });
        });
    });

    /* Confirmação de entrega (apenas administrador) */

    var form = document.querySelector('.det-entregar');
    
    if (form && form.dataset.admin === 'true') {
        var modalEl = document.getElementById('modalConfirmarDetalhe');
    
        if (modalEl) {
            var modal = window.bootstrap ? new bootstrap.Modal(modalEl) : null;
    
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
    
                document.getElementById('textoConfirmarDetalhe').textContent =
                    form.dataset.confirmar;
    
                modal.show();
            });
    
            document.getElementById('botaoConfirmarDetalhe').addEventListener('click', function () {
                this.disabled = true;
                form.dataset.confirmado = '1';
                form.submit();
            });
        }
    }

})();