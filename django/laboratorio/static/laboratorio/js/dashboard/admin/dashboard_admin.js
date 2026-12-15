// Dashboard do administrador: filtros da lista de trabalhos disponíveis e
// modal "Assumir etapa" (assumir eu ou encaminhar para um colaborador).
(function () {
    // Filtros: mudar uma opção aplica logo (a pesquisa aplica com Enter).
    var filtros = document.getElementById('filtrosPainel');
    filtros.querySelectorAll('select').forEach(function (s) {
        s.addEventListener('change', function () { filtros.submit(); });
    });

    var modal = document.getElementById('modalAssumirPainel');
    var form = modal.querySelector('form');
    var selectEtapa = form.querySelector('select[name="id_etapa"]');
    var campoColab = form.querySelector('.adm-campo-colaborador');
    var selectColab = campoColab.querySelector('select');
    var ajuda = form.querySelector('.adm-ajuda-destino');
    var confirmar = form.querySelector('.adm-btn-confirmar');

    function atualizarDestino() {
        var encaminhar = form.querySelector('input[name="destino"]:checked').value === 'colaborador';
        campoColab.hidden = !encaminhar;
        selectColab.disabled = !encaminhar;
        var nome = selectColab.selectedIndex > 0 ? 'a ' + selectColab.options[selectColab.selectedIndex].text : 'ao colaborador escolhido';
        ajuda.textContent = encaminhar ? 'A etapa fica atribuída ' + nome + '.' : 'A etapa fica atribuída a ti.';
        confirmar.textContent = encaminhar ? 'ENCAMINHAR ETAPA' : 'ASSUMIR ETAPA';
    }

    form.querySelectorAll('input[name="destino"]').forEach(function (r) { r.addEventListener('change', atualizarDestino); });
    selectColab.addEventListener('change', atualizarDestino);

    modal.addEventListener('show.bs.modal', function (e) {
        var botao = e.relatedTarget;
        if (!botao) return;
        form.action = botao.dataset.url;
        modal.querySelector('.adm-modal-kicker').textContent = botao.dataset.ref;
        selectEtapa.innerHTML = '';
        JSON.parse(botao.dataset.etapas || '[]').forEach(function (etapa) {
            var opcao = document.createElement('option');
            opcao.value = etapa.id;
            opcao.textContent = etapa.nome;
            selectEtapa.appendChild(opcao);
        });
        form.querySelector('input[name="destino"][value="eu"]').checked = true;
        selectColab.selectedIndex = 0;
        atualizarDestino();
    });

    form.addEventListener('submit', function () { confirmar.disabled = true; });
})();
