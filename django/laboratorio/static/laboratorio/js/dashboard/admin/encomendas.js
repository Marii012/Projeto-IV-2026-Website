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

// ==============================================================
// MODAL "CRIAR ENCOMENDA" (3 passos)
// Os clientes ativos e as moradas vêm da API (através da view do site):
// cada opção da lista de clientes traz as suas moradas em data-moradas.
// ==============================================================
(function () {
    const modal = document.getElementById('modalNovaEncomenda');
    if (!modal) return;

    const formulario = document.getElementById('formCriarEncomenda');
    const titulo = document.getElementById('tituloCriarEncomenda');
    const erro = document.getElementById('erroCriarEncomenda');
    const selCliente = document.getElementById('encCliente');
    const selMorada = document.getElementById('encMorada');
    const btnSeguinte = document.getElementById('encSeguinte');
    const btnAnterior = document.getElementById('encAnterior');
    const btnCancelar = document.getElementById('encCancelar');
    const passos = modal.querySelectorAll('.enc-passo');
    const barras = modal.querySelectorAll('.enc-passo-barra');
    const TOTAL_PASSOS = passos.length;

    let passoAtual = 1;

    function opcao(valor, texto) {
        const o = document.createElement('option');
        o.value = valor;
        o.textContent = texto;
        return o;
    }

    // A morada é a da ficha do cliente: com uma só fica escolhida,
    // com várias é preciso escolher uma.
    function moradasDoCliente() {
        const escolhido = selCliente.options[selCliente.selectedIndex];
        if (!escolhido || !escolhido.value) return null;
        try {
            return JSON.parse(escolhido.dataset.moradas || '[]')
                .map(m => (typeof m === 'string' ? m : m.morada))
                .filter(Boolean);
        } catch (e) {
            return [];
        }
    }

    const grupoClienteNome = document.getElementById('encGrupoClienteNome');
    const inpClienteNome = document.getElementById('encClienteNome');
    const inpMoradaTexto = document.getElementById('encMoradaTexto');
    const lblMorada = document.getElementById('encMoradaLabel');

    function clienteNaoRegistado() {
        return selCliente.value === 'avulso';
    }

    // Cliente não registado: nome e morada em caixas de texto
    // (a lista de moradas fica escondida e desativada).
    function mostrarClienteNaoRegistado(ativo) {
        grupoClienteNome.hidden = !ativo;
        grupoClienteNome.querySelectorAll('input').forEach(c => { c.disabled = !ativo; });
        inpMoradaTexto.hidden = !ativo;
        inpMoradaTexto.disabled = !ativo;
        selMorada.hidden = ativo;
        lblMorada.htmlFor = ativo ? 'encMoradaTexto' : 'encMorada';
    }

    function preencherMoradas() {
        const avulso = clienteNaoRegistado();
        mostrarClienteNaoRegistado(avulso);
        selMorada.innerHTML = '';

        if (avulso) {
            selMorada.appendChild(opcao('', ''));
            selMorada.disabled = true;
            atualizarBotoes();
            inpClienteNome.focus();
            return;
        }

        const moradas = moradasDoCliente();

        if (moradas === null) {
            selMorada.appendChild(opcao('', 'Seleccione primeiro um cliente'));
            selMorada.disabled = true;
        } else if (moradas.length === 0) {
            selMorada.appendChild(opcao('', 'Este cliente não tem moradas na ficha'));
            selMorada.disabled = true;
        } else if (moradas.length === 1) {
            // Só uma morada: vai logo escolhida.
            selMorada.appendChild(opcao(moradas[0], moradas[0]));
            selMorada.value = moradas[0];
            selMorada.disabled = false;
        } else {
            // Várias moradas: é preciso escolher qual.
            selMorada.appendChild(opcao('', 'Seleccionar morada...'));
            moradas.forEach(m => selMorada.appendChild(opcao(m, m)));
            selMorada.disabled = false;
        }
        atualizarBotoes();
    }

    function passoValido(numero) {
        const seccao = modal.querySelector('.enc-passo[data-passo="' + numero + '"]');

        // A morada só fica desativada quando ainda não há morada para escolher.
        if (numero === 1 && !clienteNaoRegistado() && selMorada.disabled) return false;

        // Campos desativados (ex.: os da natureza não escolhida) não contam.
        const campos = seccao.querySelectorAll('input, select, textarea');
        for (const campo of campos) {
            if (!campo.disabled && !campo.checkValidity()) return false;
        }

        if (numero === 2) {
            const trabalhos = listaTrabalhos.querySelectorAll('.enc-trabalho');
            if (!trabalhos.length) return false;
            for (const trabalho of trabalhos) {
                if (!trabalhoValido(trabalho)) return false;
            }
        }
        return true;
    }

    function mostrarErro(texto) {
        erro.textContent = texto || '';
        erro.hidden = !texto;
    }

    function irPara(numero) {
        passoAtual = numero;
        passos.forEach(function (p) {
            p.hidden = Number(p.dataset.passo) !== numero;
            if (!p.hidden) titulo.textContent = p.dataset.titulo;
        });
        barras.forEach(function (b) {
            b.classList.toggle('ativo', Number(b.dataset.passo) <= numero);
        });
        btnAnterior.hidden = numero === 1;
        btnCancelar.hidden = numero !== 1;
        btnSeguinte.innerHTML = numero === TOTAL_PASSOS ? 'CONFIRMAR' : 'SEGUINTE &rarr;';
        btnSeguinte.classList.toggle('enc-btn-confirmar', numero === TOTAL_PASSOS);
        if (numero === TOTAL_PASSOS) montarResumo();
        mostrarErro('');
        atualizarBotoes();
        modal.querySelector('.modal-body').scrollTop = 0;
    }

    // ----------------------------------------------------------
    // PASSO 3: RESUMO PARA CONFIRMAR
    // (o texto é sempre posto com textContent, nunca como HTML)
    // ----------------------------------------------------------
    const resumo = document.getElementById('encResumo');

    function el(tag, classe, texto) {
        const e = document.createElement(tag);
        if (classe) e.className = classe;
        if (texto !== undefined && texto !== null) e.textContent = texto;
        return e;
    }

    function textoOpcao(select) {
        const o = select && select.options[select.selectedIndex];
        return o && o.value ? o.textContent.trim() : '';
    }

    function textoEscolhido(contexto, nome) {
        const r = contexto.querySelector('input[name$="' + nome + '"]:checked');
        return r ? r.closest('label').textContent.trim() : '';
    }

    function dataPT(iso) {
        if (!iso) return '';
        const [a, m, d] = iso.split('-');
        return d + '/' + m + '/' + a;
    }

    function nomesFicheiros(input) {
        return input ? Array.from(input.files).map(f => f.name) : [];
    }

    function linha(partes, classe) {
        const texto = partes.filter(Boolean).join(' · ');
        return texto ? el('p', classe || 'enc-resumo-linha', texto) : null;
    }

    function montarResumo() {
        resumo.innerHTML = '';
        const passo1 = modal.querySelector('.enc-passo[data-passo="1"]');

        // Encomenda
        const sexo = textoEscolhido(passo1, 'paciente_sexo');
        const idade = document.getElementById('encIdade').value;
        const cartao = el('section', 'enc-resumo-cartao');
        cartao.append(
            el('span', 'enc-resumo-kicker', 'ENCOMENDA'),
            el('h3', 'enc-resumo-cliente', clienteNaoRegistado()
                ? inpClienteNome.value.trim() + ' (cliente não registado)'
                : textoOpcao(selCliente))
        );
        [
            linha([
                'Médico: ' + document.getElementById('encMedico').value.trim(),
                'Paciente: ' + document.getElementById('encPaciente').value.trim(),
                sexo ? sexo.charAt(0) + sexo.slice(1).toLowerCase() : '',
                idade ? idade + (idade === '1' ? ' ano' : ' anos') : '',
            ]),
            clienteNaoRegistado() ? linha([
                document.getElementById('encClienteNif').value.trim()
                    ? 'NIF: ' + document.getElementById('encClienteNif').value.trim() : '',
                document.getElementById('encClienteTelefone').value.trim()
                    ? 'Telefone: ' + document.getElementById('encClienteTelefone').value.trim() : '',
            ], 'enc-resumo-linha enc-resumo-suave') : null,
            linha(['Morada: ' + (clienteNaoRegistado() ? inpMoradaTexto.value.trim() : selMorada.value)],
                  'enc-resumo-linha enc-resumo-suave'),
        ].forEach(l => l && cartao.appendChild(l));
        resumo.appendChild(cartao);

        // Trabalhos
        listaTrabalhos.querySelectorAll('.enc-trabalho').forEach(function (trabalho, i) {
            const naturezaInput = trabalho.querySelector('input[name$="_natureza"]:checked');
            const natureza = naturezaInput ? naturezaInput.value : '';
            const c = el('section', 'enc-resumo-cartao');

            const topo = el('header', 'enc-resumo-topo');
            topo.append(
                el('h3', 'enc-resumo-trabalho', 'Trabalho ' + (i + 1)),
                el('span', 'enc-resumo-natureza', natureza === 'digital' ? 'Digital' : 'Físico')
            );
            c.appendChild(topo);

            const servico = textoOpcao(trabalho.querySelector('select[name$="_servico"]'));
            c.appendChild(el('p', 'enc-resumo-servico', servico || 'Serviço não indicado'));

            const dentes = trabalho.querySelector('.enc-dentes-valor').value
                .split(',').filter(Boolean)
                .sort((a, b) => Number(a) - Number(b)).join(', ');
            const cor = textoOpcao(trabalho.querySelector('select[name$="_cor"]'));
            const consulta = dataPT(trabalho.querySelector('.enc-data').value);
            [
                linha([
                    'Dentes: ' + dentes,
                    cor ? 'Cor: ' + cor : '',
                    consulta ? 'Consulta: ' + consulta : '',
                ]),
                linha(['Material: ' + textoEscolhido(trabalho, '_origem').charAt(0) +
                       textoEscolhido(trabalho, '_origem').slice(1).toLowerCase()],
                      'enc-resumo-linha enc-resumo-suave'),
            ].forEach(l => l && c.appendChild(l));

            if (natureza === 'fisico') {
                const material = trabalho.querySelector('input[name$="_material"]').value.trim();
                const descricao = trabalho.querySelector('textarea[name$="_descricao"]').value.trim();
                const ficheiros = nomesFicheiros(trabalho.querySelector('input[name$="_ficheiros"]'));
                if (material) c.appendChild(el('p', 'enc-resumo-linha', 'Material físico: ' + material));
                if (descricao) c.appendChild(el('p', 'enc-resumo-linha enc-resumo-texto', 'Descrição: ' + descricao));
                if (ficheiros.length) c.appendChild(el('p', 'enc-resumo-linha enc-resumo-suave', 'Ficheiros: ' + ficheiros.join(', ')));
            } else if (natureza === 'digital') {
                const stl = nomesFicheiros(trabalho.querySelector('input[name$="_stl_zip"]'));
                const fotos = nomesFicheiros(trabalho.querySelector('input[name$="_fotografias"]'));
                const matClinica = trabalho.querySelector('input[name$="_material_clinica"]');
                if (!matClinica.disabled && matClinica.value.trim()) c.appendChild(el('p', 'enc-resumo-linha', 'Material da clínica: ' + matClinica.value.trim()));
                if (stl.length) c.appendChild(el('p', 'enc-resumo-linha enc-resumo-suave', 'Ficheiros STL/ZIP: ' + stl.join(', ')));
                if (fotos.length) c.appendChild(el('p', 'enc-resumo-linha enc-resumo-suave', 'Fotografias: ' + fotos.join(', ')));
            }

            resumo.appendChild(c);
        });
    }

    function atualizarBotoes() {
        btnSeguinte.disabled = !passoValido(passoAtual);
    }

    // ----------------------------------------------------------
    // PASSO 2: TRABALHOS
    // ----------------------------------------------------------
    const listaTrabalhos = document.getElementById('encTrabalhos');
    const modeloTrabalho = document.getElementById('tplTrabalho');
    const btnAdicionar = document.getElementById('encAdicionarTrabalho');
    let contadorTrabalhos = 0;

    // Natureza Digital: pelo menos um ficheiro STL/ZIP ou uma fotografia.
    // Dentes: pelo menos um.
    function trabalhoValido(trabalho) {
        const natureza = trabalho.querySelector('input[name$="_natureza"]:checked');
        if (natureza && natureza.value === 'digital') {
            const ficheiros = trabalho.querySelectorAll('[data-natureza="digital"] input[type="file"]');
            const total = Array.from(ficheiros).reduce((soma, f) => soma + f.files.length, 0);
            if (total === 0) return false;
        }
        return trabalho.querySelector('.enc-dentes-valor').value !== '';
    }

    function hojeISO() {
        const d = new Date();
        d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
        return d.toISOString().slice(0, 10);
    }

    // Mostra só os campos da natureza escolhida (os outros ficam desativados).
    // No digital, o "Material da clínica" só aparece com a origem Clínica.
    function mostrarNatureza(trabalho) {
        const escolhida = trabalho.querySelector('input[name$="_natureza"]:checked');
        const origem = trabalho.querySelector('input[name$="_origem"]:checked');
        const daClinica = !!origem && origem.value === 'clinica';
        trabalho.querySelectorAll('.enc-bloco-natureza').forEach(function (bloco) {
            const ativo = !!escolhida && bloco.dataset.natureza === escolhida.value;
            bloco.hidden = !ativo;
            bloco.querySelectorAll('input, textarea, select').forEach(c => { c.disabled = !ativo; });
        });
        const grupoClinica = trabalho.querySelector('.enc-material-clinica');
        const mostrar = !!escolhida && escolhida.value === 'digital' && daClinica;
        grupoClinica.hidden = !mostrar;
        grupoClinica.querySelector('input').disabled = !mostrar;
    }

    function renumerarTrabalhos() {
        const trabalhos = listaTrabalhos.querySelectorAll('.enc-trabalho');
        trabalhos.forEach(function (trabalho, i) {
            trabalho.querySelector('.enc-trabalho-titulo').textContent = 'Trabalho ' + (i + 1);
            // Só se pode remover quando há mais do que um trabalho.
            trabalho.querySelector('.enc-trabalho-remover').hidden = trabalhos.length === 1;
        });
    }

    function adicionarTrabalho() {
        contadorTrabalhos += 1;
        const html = modeloTrabalho.innerHTML.replace(/__N__/g, contadorTrabalhos);
        const caixa = document.createElement('div');
        caixa.innerHTML = html.trim();
        const trabalho = caixa.firstElementChild;

        trabalho.querySelector('.enc-data').min = hojeISO();
        listaTrabalhos.appendChild(trabalho);
        renumerarTrabalhos();
        atualizarBotoes();
        return trabalho;
    }

    // Anexos: cada campo de ficheiros guarda a sua lista (anexosPorCampo).
    // Escolher mais ficheiros junta-os aos que já lá estavam, e cada um pode
    // ser apagado no "×". O <input type="file"> é sempre atualizado com a
    // lista (DataTransfer), por isso é essa lista que vai no formulário.
    const anexosPorCampo = new WeakMap();

    function chaveFicheiro(f) {
        return f.name + '|' + f.size + '|' + f.lastModified;
    }

    function aplicarAnexos(input, ficheiros) {
        anexosPorCampo.set(input, ficheiros);
        const dt = new DataTransfer();
        ficheiros.forEach(f => dt.items.add(f));
        input.files = dt.files;
        listarAnexos(input);
    }

    function juntarAnexos(input) {
        const atuais = anexosPorCampo.get(input) || [];
        const chaves = new Set(atuais.map(chaveFicheiro));
        const novos = Array.from(input.files).filter(f => !chaves.has(chaveFicheiro(f)));
        aplicarAnexos(input, atuais.concat(novos));
    }

    function listarAnexos(input) {
        const lista = input.closest('.enc-form-group').querySelector('.enc-anexo-lista');
        const ficheiros = anexosPorCampo.get(input) || [];
        lista.innerHTML = '';

        ficheiros.forEach(function (f, i) {
            const li = document.createElement('li');

            const nome = document.createElement('span');
            nome.className = 'enc-anexo-nome';
            nome.textContent = f.name;

            const apagar = document.createElement('button');
            apagar.type = 'button';
            apagar.className = 'enc-anexo-apagar';
            apagar.dataset.indice = i;
            apagar.setAttribute('aria-label', 'Apagar ' + f.name);
            apagar.title = 'Apagar';
            apagar.innerHTML = '&times;';

            li.append(nome, apagar);
            lista.appendChild(li);
        });
    }

    function apagarAnexo(botao) {
        const grupo = botao.closest('.enc-form-group');
        const input = grupo.querySelector('input[type="file"]');
        const ficheiros = (anexosPorCampo.get(input) || []).slice();
        ficheiros.splice(Number(botao.dataset.indice), 1);
        aplicarAnexos(input, ficheiros);
        atualizarBotoes();
    }

    function alternarDente(trabalho, dente) {
        const ativo = dente.classList.toggle('ativo');
        dente.setAttribute('aria-pressed', ativo ? 'true' : 'false');
        const escolhidos = Array.from(trabalho.querySelectorAll('.enc-dente.ativo'))
            .map(d => d.getAttribute('data-dente'));
        trabalho.querySelector('.enc-dentes-valor').value = escolhidos.join(',');
        atualizarBotoes();
    }

    // Com o teclado: Enter ou Espaço escolhem o dente.
    listaTrabalhos.addEventListener('keydown', function (e) {
        const dente = e.target.closest && e.target.closest('.enc-dente');
        if (!dente || (e.key !== 'Enter' && e.key !== ' ')) return;
        e.preventDefault();
        alternarDente(dente.closest('.enc-trabalho'), dente);
    });

    listaTrabalhos.addEventListener('click', function (e) {
        const trabalho = e.target.closest('.enc-trabalho');
        if (!trabalho) return;

        // Escolher / tirar um dente
        const dente = e.target.closest('.enc-dente');
        if (dente) {
            alternarDente(trabalho, dente);
            return;
        }

        const apagar = e.target.closest('.enc-anexo-apagar');
        if (apagar) {
            apagarAnexo(apagar);
            return;
        }

        if (e.target.closest('.enc-trabalho-remover')) {
            trabalho.remove();
            renumerarTrabalhos();
            atualizarBotoes();
        }
    });

    listaTrabalhos.addEventListener('change', function (e) {
        const trabalho = e.target.closest('.enc-trabalho');
        if (!trabalho) return;
        if (e.target.name && /_(natureza|origem)$/.test(e.target.name)) mostrarNatureza(trabalho);
        if (e.target.type === 'file') juntarAnexos(e.target);
        atualizarBotoes();
    });

    btnAdicionar.addEventListener('click', function () {
        const novo = adicionarTrabalho();
        novo.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    function limparTrabalhos() {
        listaTrabalhos.innerHTML = '';
        contadorTrabalhos = 0;
        adicionarTrabalho();
    }

    selCliente.addEventListener('change', preencherMoradas);
    selCliente.addEventListener('input', preencherMoradas);
    formulario.addEventListener('input', atualizarBotoes);
    formulario.addEventListener('change', atualizarBotoes);

    // O NIF só aceita algarismos.
    const inpNif = document.getElementById('encClienteNif');
    inpNif.addEventListener('input', function () {
        const limpo = inpNif.value.replace(/\D/g, '').slice(0, 9);
        if (limpo !== inpNif.value) inpNif.value = limpo;
    });

    // A idade só aceita números inteiros.
    const idade = document.getElementById('encIdade');
    idade.addEventListener('keydown', function (e) {
        if (['e', 'E', '+', '-', '.', ','].includes(e.key)) e.preventDefault();
    });

    btnSeguinte.addEventListener('click', function () {
        if (!passoValido(passoAtual)) {
            mostrarErro(passoAtual === 2
                ? 'Em cada trabalho escolhe a natureza, a origem do material e os dentes (no digital, anexa pelo menos um ficheiro; com origem Clínica, descreve o material).'
                : 'Preenche todos os campos deste passo.');
            return;
        }
        if (passoAtual < TOTAL_PASSOS) {
            irPara(passoAtual + 1);
            return;
        }

        // CONFIRMAR: envia o formulário (com os anexos) ao site, que pede à API
        // para gravar a encomenda e depois os ficheiros de cada trabalho.
        btnSeguinte.disabled = true;
        btnAnterior.disabled = true;
        btnSeguinte.textContent = 'A GRAVAR...';
        formulario.submit();
    });

    btnAnterior.addEventListener('click', function () {
        if (passoAtual > 1) irPara(passoAtual - 1);
    });

    // Ao fechar, o modal volta ao início e limpo.
    modal.addEventListener('hidden.bs.modal', function () {
        formulario.reset();
        preencherMoradas();
        limparTrabalhos();
        irPara(1);
    });

    preencherMoradas();
    limparTrabalhos();
    irPara(1);
})();
