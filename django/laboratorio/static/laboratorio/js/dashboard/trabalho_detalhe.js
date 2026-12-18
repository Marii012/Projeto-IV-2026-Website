(function () {
    // Odontograma só de consulta: pinta os dentes do trabalho e tira os cliques.
    document.querySelectorAll('.trb-odontograma').forEach(function (caixa) {
        var escolhidos = (caixa.dataset.dentes || '').split(',').filter(Boolean);
        var svg = caixa.querySelector('svg');
        if (svg) {
            svg.setAttribute('role', 'img');
            svg.setAttribute('aria-label', escolhidos.length
                ? 'Odontograma: dentes ' + escolhidos.join(', ')
                : 'Odontograma: nenhum dente indicado');
        }
        caixa.querySelectorAll('.enc-dente').forEach(function (dente) {
            dente.classList.toggle('ativo', escolhidos.indexOf(dente.dataset.dente) !== -1);
            dente.removeAttribute('role');
            dente.removeAttribute('tabindex');
            dente.removeAttribute('aria-pressed');
            dente.setAttribute('aria-hidden', 'true');
        });
    });

    // Nota interna ou externa: o mesmo formulário, conforme a opção escolhida.
    var modalNota = document.getElementById('modalNota');
    if (modalNota) {
        var campoTexto = modalNota.querySelector('textarea[name="texto"]');
        var contadorTexto = modalNota.querySelector('#contadorTextoNota');
        var ajudaAnexos = modalNota.querySelector('.trb-upload-ajuda');
        var tipoNotaAtual = 'interna';

        function atualizarAjudaAnexos() {
            var maximo = parseInt(entradaAnexos.dataset.maximo, 10) || 10;
            var prefixo = tipoNotaAtual === 'externa'
                ? 'O cliente também vê estes ficheiros.'
                : 'Fotos, PDF, STL, ZIP…';
            ajudaAnexos.textContent = prefixo + ' Até ' + maximo + ' ficheiros de 1 GB cada. Selecionados: ' + escolhidos.length + '/' + maximo + '.';
        }

        campoTexto.addEventListener('input', function () {
            contadorTexto.textContent = campoTexto.value.length + ' / ' + campoTexto.maxLength;
        });

        // Ficheiros e fotos da nota: mostra os escolhidos e deixa tirar algum.
        var entradaAnexos = modalNota.querySelector('input[name="anexos"]');
        var listaAnexos = modalNota.querySelector('.trb-upload-lista');
        var escolhidos = [];
        var MAXIMO_MB = 1024;

        function mostrarAnexos() {
            var dt = new DataTransfer();
            escolhidos.forEach(function (f) { dt.items.add(f); });
            entradaAnexos.files = dt.files;
            listaAnexos.innerHTML = '';
            escolhidos.forEach(function (f, i) {
                var li = document.createElement('li');
                var nome = document.createElement('span');
                nome.textContent = f.name;
                var tamanho = document.createElement('small');
                tamanho.textContent = f.size < 1048576
                    ? Math.max(1, Math.round(f.size / 1024)) + ' KB'
                    : f.size < 1024 * 1048576
                        ? (f.size / 1048576).toFixed(1).replace('.', ',') + ' MB'
                        : (f.size / (1024 * 1048576)).toFixed(1).replace('.', ',') + ' GB';
                var tirar = document.createElement('button');
                tirar.type = 'button';
                tirar.setAttribute('aria-label', 'Tirar ' + f.name);
                tirar.innerHTML = '&times;';
                tirar.addEventListener('click', function () { escolhidos.splice(i, 1); mostrarAnexos(); });
                li.append(nome, tamanho, tirar);
                listaAnexos.appendChild(li);
            });
            listaAnexos.hidden = escolhidos.length === 0;
            atualizarAjudaAnexos();
        }

        entradaAnexos.addEventListener('change', function () {
            var maximo = parseInt(entradaAnexos.dataset.maximo, 10) || 10;
            var avisos = [];
            Array.prototype.forEach.call(entradaAnexos.files, function (f) {
                if (escolhidos.some(function (e) { return e.name === f.name && e.size === f.size; })) return;
                if (f.size > MAXIMO_MB * 1048576) { avisos.push(f.name + ' ultrapassa 1 GB.'); return; }
                if (escolhidos.length >= maximo) { avisos.push('Só podes anexar ' + maximo + ' ficheiros.'); return; }
                escolhidos.push(f);
            });
            mostrarAnexos();
            if (avisos.length) alert(avisos.filter(function (a, i) { return avisos.indexOf(a) === i; }).join('\n'));
        });

        modalNota.addEventListener('hidden.bs.modal', function () {
            escolhidos = [];
            mostrarAnexos();
            campoTexto.value = '';
            contadorTexto.textContent = '0 / ' + campoTexto.maxLength;
        });

        modalNota.querySelector('form').addEventListener('submit', function (e) {
            var botao = e.target.querySelector('button[type="submit"]');
            botao.disabled = true;
            botao.textContent = escolhidos.length ? 'A ENVIAR…' : 'A CRIAR…';
        });

        modalNota.addEventListener('show.bs.modal', function (e) {
            var tipo = (e.relatedTarget && e.relatedTarget.dataset.tipoNota) || 'interna';
            tipoNotaAtual = tipo;
            modalNota.querySelector('input[name="tipo_nota"]').value = tipo;
            modalNota.querySelector('.modal-title').textContent = tipo === 'externa' ? 'Nota externa' : 'Nota interna';
            modalNota.querySelectorAll('[data-ajuda]').forEach(function (p) { p.hidden = p.dataset.ajuda !== tipo; });
            atualizarAjudaAnexos();
        });
    }

    // Assumir etapa (administrador): "Assumir eu" ou "Encaminhar para colaborador".
    var modalAssumir = document.getElementById('modalAssumir');
    if (modalAssumir && modalAssumir.querySelector('input[name="destino"]')) {
        var campoColaborador = modalAssumir.querySelector('.trb-campo-colaborador');
        var selColaborador = campoColaborador.querySelector('select');
        var ajudaDestino = modalAssumir.querySelector('.trb-ajuda-destino');
        var botaoAssumir = modalAssumir.querySelector('.trb-btn-confirmar');

        function atualizarDestino() {
            var encaminhar = modalAssumir.querySelector('input[name="destino"]:checked').value === 'colaborador';
            campoColaborador.hidden = !encaminhar;
            selColaborador.disabled = !encaminhar;
            var opcao = selColaborador.options[selColaborador.selectedIndex];
            var quem = encaminhar ? (opcao && opcao.value ? opcao.textContent.trim() : '') : ajudaDestino.dataset.eu;
            if (quem) {
                var nome = document.createElement('strong');
                nome.textContent = quem;
                ajudaDestino.textContent = 'A etapa selecionada ficará atribuída a ';
                ajudaDestino.append(nome, '.');
            } else {
                ajudaDestino.textContent = 'Escolhe o colaborador que vai ficar com a etapa.';
            }
            botaoAssumir.textContent = encaminhar ? 'ENCAMINHAR ETAPA' : botaoAssumir.dataset.textoEu;
        }

        modalAssumir.addEventListener('change', atualizarDestino);
        modalAssumir.addEventListener('show.bs.modal', function () {
            modalAssumir.querySelector('input[name="destino"][value="eu"]').checked = true;
            selColaborador.value = '';
            atualizarDestino();
        });
        atualizarDestino();
    }

    // Concluir etapa: "Só concluir" ou "Encaminhar etapa seguinte" para um colaborador.
    var modalConcluir = document.getElementById('modalConcluirEtapa');
    if (modalConcluir) {
        var blocoEncaminhar = modalConcluir.querySelector('.trb-encaminhar');
        var botaoConcluir = modalConcluir.querySelector('.trb-btn-concluir-modal');

        function atualizarConcluir() {
            var encaminhar = modalConcluir.querySelector('input[name="destino"]:checked').value === 'colaborador';
            blocoEncaminhar.hidden = !encaminhar;
            blocoEncaminhar.querySelectorAll('select').forEach(function (s) { s.disabled = !encaminhar; });
            botaoConcluir.textContent = encaminhar ? 'CONCLUIR E ENCAMINHAR' : 'CONCLUIR ETAPA';
        }

        modalConcluir.addEventListener('change', atualizarConcluir);
        modalConcluir.addEventListener('show.bs.modal', function () {
            modalConcluir.querySelector('input[name="destino"][value="nenhum"]').checked = true;
            modalConcluir.querySelector('select[name="id_colaborador"]').value = '';
            atualizarConcluir();
        });
        atualizarConcluir();
    }

    // Formulários que pedem confirmação antes de enviar.
    var modal = document.getElementById('modalConfirmarTrabalho');
    var formPendente = null;
    document.querySelectorAll('form[data-confirmar]').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (!modal || form.dataset.confirmado === '1') return;
            e.preventDefault();
            formPendente = form;
            document.getElementById('textoConfirmarTrabalho').textContent = form.dataset.confirmar;
            bootstrap.Modal.getOrCreateInstance(modal).show();
        });
    });
    if (modal) {
        document.getElementById('botaoConfirmarTrabalho').addEventListener('click', function () {
            if (!formPendente) return;
            this.disabled = true;
            formPendente.dataset.confirmado = '1';
            formPendente.submit();
        });
    }

    // Evita envios repetidos.
    document.querySelectorAll('.trb-page form, .trb-modal').forEach(function (form) {
        form.addEventListener('submit', function (e) {
            if (e.defaultPrevented) return;
            var botao = form.querySelector('button[type="submit"]');
            if (botao) setTimeout(function () { botao.disabled = true; }, 0);
        });
    });
})();