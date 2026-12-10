document.addEventListener('DOMContentLoaded', function () {

    // 1. Alternar separadores
    const separadores = document.querySelectorAll('.encomendas-tab');

    separadores.forEach(function (separador) {
        separador.addEventListener('click', function (evento) {
            evento.preventDefault();

            separadores.forEach(function (item) {
                item.classList.remove('active');
            });

            separador.classList.add('active');
        });
    });


    // 2. Elementos da modal
    const modal = document.getElementById('modalCriarEncomenda');
    const btnAbrir = document.getElementById('btnAbrirModalCriar');
    const btnFecharX = document.getElementById('btnFecharModalX');
    const btnVoltar = document.getElementById('btnVoltarModal');
    const btnSeguinte = document.getElementById('btnSeguinteModal');
    const tituloModal = document.getElementById('tituloModalEncomenda');
    const form = document.getElementById('formCriarEncomenda');

    const sexoBtns = document.querySelectorAll('.sexo-btn');
    const sexoInput = document.getElementById('id_sexo');

    const clienteSelect = document.getElementById('id_cliente');
    const moradaSelect = document.getElementById('id_morada');

    const listaTrabalhos = document.getElementById('listaTrabalhos');
    const btnAdicionarTrabalho = document.getElementById('btnAdicionarTrabalho');
    const resumoCliente = document.getElementById('resumoCliente');
    const resumoPaciente = document.getElementById('resumoPaciente');
    const resumoDadosPaciente = document.getElementById('resumoDadosPaciente');
    const resumoTrabalhos = document.getElementById('resumoTrabalhos');

    const titulosPassos = {
        1: 'Paciente',
        2: 'Trabalhos',
        3: 'Confirmação'
    };

    let passoAtual = 1;
    const totalPassos = 3;


    // 3. Moradas estáticas dos clientes
    const moradasClientes = {
        1: [
            'Rua Central, n.º 10, Viseu',
            'Avenida da Liberdade, n.º 25, Viseu'
        ],
        2: [
            'Rua das Flores, n.º 5, Coimbra'
        ],
        3: [
            'Avenida Europa, n.º 42, Porto',
            'Rua do Comércio, n.º 8, Porto',
            'Rua Nova, n.º 15, Porto'
        ]
    };


    // 4. Sincronizar campos ocultos de um cartão de trabalho
    function sincronizarTrabalho(card) {
        if (!card) return;

        const servicos = Array.from(card.querySelectorAll('.servico-btn.active'))
            .map(function (btn) { return btn.dataset.servico; });
        const inputServicos = card.querySelector('.input-servicos-trabalho');
        if (inputServicos) {
            inputServicos.value = JSON.stringify(servicos);
        }

        const dentes = Array.from(card.querySelectorAll('.dente-btn.active'))
            .map(function (btn) { return btn.dataset.dente; });
        const inputDentes = card.querySelector('.input-dentes-trabalho');
        if (inputDentes) {
            inputDentes.value = JSON.stringify(dentes);
        }

        const selectCor = card.querySelector('.campo-cor-real');
        if (selectCor) {
            selectCor.dispatchEvent(new Event('change', { bubbles: true }));
        }
    }


    // 5. Validar o passo atual
    function validarPasso() {
        const passo = document.querySelector(
            `.passo-encomenda[data-step="${passoAtual}"]`
        );

        if (!passo) return false;

        if (passoAtual === 1) {
            let valido = true;
            const campos = passo.querySelectorAll('input:not([type="hidden"]), select');

            campos.forEach(function (campo) {
                if (campo.disabled) return;
                if (!campo.value.trim()) {
                    valido = false;
                }
            });

            if (!sexoInput || !sexoInput.value) {
                valido = false;
            }

            return valido;
        }

        if (passoAtual === 2) {
            const cards = passo.querySelectorAll('.trabalho-card');
            if (cards.length === 0) return false;

            let valido = true;

            cards.forEach(function (card) {
                const valorServicos = card.querySelector('.input-servicos-trabalho')?.value;
                let temServico = false;
                if (valorServicos) {
                    try {
                        temServico = JSON.parse(valorServicos).length > 0;
                    } catch (erro) {
                        temServico = Boolean(valorServicos.trim());
                    }
                }
                if (!temServico) {
                    temServico = card.querySelectorAll('.dropdown-servicos input[type="checkbox"]:checked').length > 0;
                }
                const natureza = card.querySelector('.input-natureza-trabalho')?.value
                    || card.querySelector('.escolha-btn.active[data-grupo="natureza"]')?.dataset.valor;
                const origem = card.querySelector('.input-origem-trabalho')?.value
                    || card.querySelector('.escolha-btn.active[data-grupo="origem"]')?.dataset.valor;
                const cor = card.querySelector('.campo-cor-real')?.value
                    || (card.querySelector('.dropdown-cor-btn span')?.textContent !== 'Seleccionar cor...'
                        ? card.querySelector('.dropdown-cor-btn span')?.textContent
                        : '')
                    || card.querySelector('select')?.value;
                const consulta = card.querySelector('input[type="date"]')?.value;
                const temDente = card.querySelectorAll('.dente-btn.active').length > 0;

                if (!temServico || !natureza || !origem || !cor || !consulta || !temDente) {
                    valido = false;
                }
            });

            return valido;
        }

        return true;
    }


    // 6. Atualizar estado dos botões
    function atualizarBotao() {
        if (btnSeguinte) {
            const valido = validarPasso();
    
            btnSeguinte.disabled = !valido;
            btnSeguinte.classList.toggle('valido', valido);
        }
    }

    function renderizarResumo() {
        if (!resumoCliente || !resumoPaciente || !resumoDadosPaciente || !resumoTrabalhos) {
            return;
        }

        const cliente = clienteSelect?.selectedOptions[0]?.textContent.trim();
        const nomePaciente = document.getElementById('id_paciente')?.value.trim();
        const sexo = document.querySelector('.sexo-btn.active')?.textContent.trim();
        const idade = document.getElementById('id_idade')?.value.trim();
        const medico = document.getElementById('id_medico')?.value.trim();
        const morada = moradaSelect?.selectedOptions[0]?.textContent.trim();

        resumoCliente.textContent = cliente || 'Cliente não indicado';
        resumoPaciente.textContent = [
            nomePaciente,
            sexo,
            idade ? `${idade} anos` : ''
        ].filter(Boolean).join(' · ');
        resumoDadosPaciente.textContent = [
            medico ? `Médico: ${medico}` : '',
            morada && !moradaSelect?.disabled ? `Morada: ${morada}` : ''
        ].filter(Boolean).join(' · ');
        resumoDadosPaciente.hidden = !resumoDadosPaciente.textContent;
        resumoTrabalhos.replaceChildren();

        function adicionarLinha(elemento, texto, classe) {
            if (!texto) return;
            const linha = document.createElement('p');
            if (classe) linha.className = classe;
            linha.textContent = texto;
            elemento.appendChild(linha);
        }

        document.querySelectorAll('#listaTrabalhos .trabalho-card').forEach(function (card, index) {
            const resumo = document.createElement('section');
            resumo.className = 'resumo-trabalho';

            const cabecalho = document.createElement('div');
            cabecalho.className = 'resumo-trabalho-cabecalho';

            const titulo = document.createElement('h3');
            titulo.textContent = `Trabalho ${index + 1}`;
            cabecalho.appendChild(titulo);

            const natureza = card.querySelector('.input-natureza-trabalho')?.value;
            const etiquetaNatureza = document.createElement('span');
            etiquetaNatureza.className = 'resumo-natureza';
            etiquetaNatureza.textContent = natureza === 'FISICO' ? 'Físico' : 'Digital';
            cabecalho.appendChild(etiquetaNatureza);
            resumo.appendChild(cabecalho);

            const servicos = Array.from(card.querySelectorAll('.dropdown-servicos input:checked'))
                .map(function (checkbox) { return checkbox.value; });
            adicionarLinha(resumo, servicos.join(', '), 'resumo-servicos');

            const dentes = Array.from(card.querySelectorAll('.dente-btn.active'))
                .map(function (dente) { return dente.dataset.dente; });
            const cor = card.querySelector('.campo-cor-real')?.value;
            const consulta = card.querySelector('input[type="date"]')?.value;
            adicionarLinha(
                resumo,
                `Dentes: ${dentes.join(', ')} · Cor: ${cor} · Consulta: ${consulta}`,
                'resumo-detalhes'
            );

            const origem = card.querySelector('.input-origem-trabalho')?.value;
            adicionarLinha(
                resumo,
                `Material: ${origem === 'CLINICA' ? 'Clínica' : 'Laboratório'}`,
                'resumo-material'
            );

            if (natureza === 'FISICO') {
                const material = card.querySelector('.select-material-fisico');
                const descricaoFisico = card.querySelector('.input-material-fisico')?.value.trim();
                const textoMaterial = material?.selectedOptions[0]?.textContent;
                adicionarLinha(
                    resumo,
                    [textoMaterial && material.value ? `Material a enviar: ${textoMaterial}` : '',
                        descricaoFisico ? `Descrição: ${descricaoFisico}` : '']
                        .filter(Boolean).join(' · '),
                    'resumo-texto-secundario'
                );
            }

            if (origem === 'CLINICA') {
                const descricao = card.querySelector('[data-campo-material="descricao"]')?.value.trim();
                const quantidade = card.querySelector('[data-campo-material="quantidade"]')?.value.trim();
                const observacoes = card.querySelector('[data-campo-material="observacoes"]')?.value.trim();
                adicionarLinha(
                    resumo,
                    [descricao ? `Descrição do material: ${descricao}` : '',
                        quantidade ? `Quantidade: ${quantidade}` : '',
                        observacoes ? `Observações: ${observacoes}` : '']
                        .filter(Boolean).join(' · '),
                    'resumo-texto-secundario'
                );
            }

            const ficheiros = Array.from(card.querySelector('.input-anexo[accept=".stl,.zip"]')?.files || [])
                .map(function (ficheiro) { return ficheiro.name; });
            const fotografias = Array.from(card.querySelector('.input-anexo[accept=".jpg,.jpeg,.png"]')?.files || [])
                .map(function (ficheiro) { return ficheiro.name; });
            adicionarLinha(
                resumo,
                [
                    ficheiros.length ? `Ficheiros: ${ficheiros.join(', ')}` : '',
                    fotografias.length ? `Fotografias: ${fotografias.join(', ')}` : ''
                ].filter(Boolean).join(' · '),
                'resumo-texto-secundario'
            );

            resumoTrabalhos.appendChild(resumo);
        });
    }


    // 7. Atualizar passo da modal
    function atualizarPasso(novoPasso) {
        passoAtual = novoPasso;

        if (passoAtual === 3) {
            renderizarResumo();
        }

        if (tituloModal && titulosPassos[passoAtual]) {
            tituloModal.textContent = titulosPassos[passoAtual];
        }

        document.querySelectorAll('.passo-encomenda').forEach(function (el) {
            el.classList.toggle(
                'passo-oculto',
                Number(el.dataset.step) !== passoAtual
            );
        });

        document.querySelectorAll('.modal-step-bar').forEach(function (bar) {
            bar.classList.toggle(
                'active',
                Number(bar.dataset.stepBar) <= passoAtual
            );
        });

        if (btnSeguinte) {
            btnSeguinte.textContent =
                passoAtual === totalPassos ? 'Guardar' : 'Seguinte →';
        }

        if (btnVoltar) {
            btnVoltar.innerHTML = '&larr; Voltar';
            btnVoltar.hidden = passoAtual === 1;
        }

        atualizarBotao();
    }


    // 8. Abrir e fechar modal
    function abrirModal() {
        if (!modal) return;
        atualizarPasso(1);
        modal.classList.add('is-open');
        modal.setAttribute('aria-hidden', 'false');
    }

    function fecharModal() {
        if (!modal) return;
        modal.classList.remove('is-open');
        modal.setAttribute('aria-hidden', 'true');
    }

    if (btnAbrir) btnAbrir.addEventListener('click', abrirModal);
    if (btnFecharX) btnFecharX.addEventListener('click', fecharModal);

    if (modal) {
        modal.addEventListener('click', function (evento) {
            if (evento.target === modal) {
                return;
            }
        });
    }

    document.addEventListener('keydown', function (evento) {
        if (
            evento.key === 'Escape' &&
            modal &&
            modal.classList.contains('is-open')
        ) {
            fecharModal();
        }
    });


    // 9. Seleção de sexo (Passo 1)
    sexoBtns.forEach(function (btn) {
        btn.addEventListener('click', function () {
            sexoBtns.forEach(function (b) {
                b.classList.remove('active');
            });

            this.classList.add('active');

            if (sexoInput) {
                sexoInput.value = this.dataset.sexo;
            }

            atualizarBotao();
        });
    });


    // 10. Seleção de cliente e respetivas moradas (Passo 1)
    if (clienteSelect && moradaSelect) {
        clienteSelect.addEventListener('change', function () {
            const clienteId = this.value;
            moradaSelect.innerHTML = '';

            if (clienteId === 'nao_registado') {
                moradaSelect.add(
                    new Option('Introduzir morada manualmente', 'manual')
                );
                moradaSelect.disabled = true;
                atualizarBotao();
                return;
            }

            const moradas = moradasClientes[clienteId] || [];

            if (moradas.length === 0) {
                moradaSelect.add(
                    new Option('Selecione primeiro um cliente', '')
                );
                moradaSelect.disabled = true;
                atualizarBotao();
                return;
            }

            moradas.forEach(function (morada, index) {
                const textoMorada = moradas.length === 1
                    ? morada
                    : `Morada ${index + 1} — ${morada}`;

                moradaSelect.add(new Option(textoMorada, index + 1));
            });

            moradaSelect.disabled = false;
            moradaSelect.selectedIndex = 0;
            atualizarBotao();
        });
    }


    // 11. Eventos dos cartões de Trabalho (Passo 2)
    function atualizarNumeracaoTrabalhos() {
        if (!listaTrabalhos) return;

        const cards = listaTrabalhos.querySelectorAll('.trabalho-card');
        if (btnAdicionarTrabalho) {
            const limiteAtingido = cards.length >= 10;
            btnAdicionarTrabalho.disabled = limiteAtingido;
            btnAdicionarTrabalho.classList.toggle('limite-atingido', limiteAtingido);
            btnAdicionarTrabalho.textContent = limiteAtingido
                ? 'Limite de 10 trabalhos'
                : '+ Adicionar trabalho';
        }
        cards.forEach(function (card, idx) {
            const numero = idx + 1;
            card.dataset.trabalhoIndex = numero;

            const titulo = card.querySelector('.trabalho-card-titulo');
            if (titulo) {
                titulo.textContent = `Trabalho ${numero}`;
            }

            const btnRemover = card.querySelector('.btn-remover-trabalho');
            if (btnRemover) {
                btnRemover.classList.toggle('passo-oculto', cards.length === 1);
            }

            const inputServicos = card.querySelector('.input-servicos-trabalho');
            if (inputServicos) inputServicos.name = `trabalho_${numero}_servicos`;

            const inputNatureza = card.querySelector('.input-natureza-trabalho');
            if (inputNatureza) inputNatureza.name = `trabalho_${numero}_natureza`;

            const inputOrigem = card.querySelector('.input-origem-trabalho');
            if (inputOrigem) inputOrigem.name = `trabalho_${numero}_origem`;

            const selectCor = card.querySelector('.campo-cor-real');
            if (selectCor) {
                selectCor.id = `trabalho_${numero}_cor`;
                selectCor.name = `trabalho_${numero}_cor`;
            }

            const materialFisico = card.querySelector('.select-material-fisico');
            if (materialFisico) {
                materialFisico.id = `trabalho_${numero}_material_fisico`;
                materialFisico.name = `trabalho_${numero}_material_fisico`;
                const label = materialFisico.closest('.campo-grupo')?.querySelector('label');
                if (label) label.htmlFor = materialFisico.id;
            }

            const descricaoFisico = card.querySelector('.input-material-fisico');
            if (descricaoFisico) {
                descricaoFisico.id = `trabalho_${numero}_material_fisico_descricao`;
                descricaoFisico.name = `trabalho_${numero}_material_fisico_descricao`;
                const label = descricaoFisico.closest('.campo-grupo')?.querySelector('label');
                if (label) label.htmlFor = descricaoFisico.id;
            }

            card.querySelectorAll('.input-material-clinica').forEach(function (campo) {
                const tipoCampo = campo.dataset.campoMaterial;
                const sufixo = {
                    descricao: 'desc',
                    quantidade: 'qtd',
                    observacoes: 'obs'
                }[tipoCampo];

                if (sufixo) {
                    campo.id = `trabalho_${numero}_material_clinica_${sufixo}`;
                    campo.name = `trabalho_${numero}_material_clinica_${sufixo}`;
                    const label = campo.closest('.campo-grupo')?.querySelector('label');
                    if (label) label.htmlFor = campo.id;
                }
            });

            const inputConsulta = card.querySelector('input[type="date"]');
            if (inputConsulta) {
                inputConsulta.id = `trabalho_${numero}_consulta`;
                inputConsulta.name = `trabalho_${numero}_proxima_consulta`;
            }

            const inputDentes = card.querySelector('.input-dentes-trabalho');
            if (inputDentes) inputDentes.name = `trabalho_${numero}_dentes`;

            const inputStl = card.querySelector('.input-anexo[accept=".stl,.zip"]');
            const labelStl = card.querySelector('label[for$="_stl_zip"]');
            if (inputStl) {
                inputStl.id = `trabalho_${numero}_stl_zip`;
                inputStl.name = `trabalho_${numero}_stl_zip`;
            }
            if (labelStl) labelStl.htmlFor = `trabalho_${numero}_stl_zip`;

            const inputFotos = card.querySelector('.input-anexo[accept=".jpg,.jpeg,.png"]');
            const labelFotos = card.querySelector('label[for$="_fotografias"]');
            if (inputFotos) {
                inputFotos.id = `trabalho_${numero}_fotografias`;
                inputFotos.name = `trabalho_${numero}_fotografias`;
            }
            if (labelFotos) labelFotos.htmlFor = `trabalho_${numero}_fotografias`;
        });
    }

    function configurarEventosTrabalho(card) {
        function atualizarCamposCondicionais() {
            const natureza = card.querySelector('.input-natureza-trabalho')?.value;
            const origem = card.querySelector('.input-origem-trabalho')?.value;
            const camposFisicos = card.querySelector('.campos-material-fisico');
            const camposClinica = card.querySelector('.campos-material-clinica');
            const eFisico = natureza === 'FISICO';
            const eClinica = origem === 'CLINICA';

            if (camposFisicos) {
                camposFisicos.classList.toggle('passo-oculto', !eFisico);
                if (!eFisico) {
                    const selectMaterial = camposFisicos.querySelector('.select-material-fisico');
                    const descricao = camposFisicos.querySelector('.input-material-fisico');
                    if (selectMaterial) selectMaterial.value = '';
                    if (descricao) descricao.value = '';
                }
            }

            if (camposClinica) {
                camposClinica.classList.toggle('passo-oculto', !eClinica);
                if (!eClinica) {
                    camposClinica.querySelectorAll('input').forEach(function (campo) {
                        campo.value = '';
                    });
                }
            }
        }

        card.querySelectorAll('.dropdown-cor').forEach(function (dropdown) {
            const botao = dropdown.querySelector('.dropdown-cor-btn');
            const texto = botao?.querySelector('span');
            const select = dropdown.querySelector('.campo-cor-real');
            const opcoes = dropdown.querySelectorAll('.dropdown-cor-lista button');

            if (botao && !botao.dataset.eventosConfigurados) {
                botao.dataset.eventosConfigurados = 'true';
                botao.addEventListener('click', function () {
                    dropdown.classList.toggle('aberto');
                    botao.setAttribute('aria-expanded', dropdown.classList.contains('aberto'));
                });

                opcoes.forEach(function (opcao) {
                    opcao.addEventListener('click', function () {
                        const cor = opcao.dataset.cor;
                        if (select) select.value = cor;
                        if (texto) texto.textContent = cor || 'Seleccionar cor...';
                        opcoes.forEach(function (item) {
                            item.classList.toggle('active', item === opcao);
                        });
                        dropdown.classList.remove('aberto');
                        botao.setAttribute('aria-expanded', 'false');
                        atualizarBotao();
                    });
                });
            }
        });

        card.querySelectorAll('.dropdown-servicos').forEach(function (dropdown) {
            const botao = dropdown.querySelector('.dropdown-servicos-btn');
            const texto = botao?.querySelector('span');
            const checkboxes = dropdown.querySelectorAll('input[type="checkbox"]');
            const inputHidden = card.querySelector('.input-servicos-trabalho');

            if (botao && !botao.dataset.eventosConfigurados) {
                botao.dataset.eventosConfigurados = 'true';
                botao.addEventListener('click', function () {
                    dropdown.classList.toggle('aberto');
                    botao.setAttribute('aria-expanded', dropdown.classList.contains('aberto'));
                });

                checkboxes.forEach(function (checkbox) {
                    checkbox.addEventListener('change', function () {
                        checkbox.closest('label')?.classList.toggle('selecionado', checkbox.checked);

                        const selecionados = Array.from(checkboxes)
                            .filter(function (item) { return item.checked; })
                            .map(function (item) { return item.value; });

                        if (inputHidden) inputHidden.value = JSON.stringify(selecionados);
                        if (texto) {
                            texto.textContent = selecionados.length > 0
                                ? `Serviços (${selecionados.length})`
                                : 'Selecionar serviços';
                        }
                        atualizarBotao();
                    });
                });
            }
        });

        card.querySelectorAll('.input-anexo').forEach(function (input) {
            if (!input.dataset.eventosConfigurados) {
                input.dataset.eventosConfigurados = 'true';
                input._ficheirosSelecionados = Array.from(input.files || []);

                function atualizarFicheirosInput() {
                    if (typeof DataTransfer === 'undefined') return;
                    const transferencia = new DataTransfer();
                    input._ficheirosSelecionados.forEach(function (ficheiro) {
                        transferencia.items.add(ficheiro);
                    });
                    input.files = transferencia.files;
                }

                function formatarTamanho(bytes) {
                    if (bytes >= 1024 * 1024 * 1024) {
                        return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
                    }
                    if (bytes >= 1024 * 1024) {
                        return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
                    }
                    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
                }

                function renderizarPreviews(mensagemErro) {
                    const preview = input.closest('.campo-grupo')?.querySelector('.anexo-preview');
                    if (!preview) return;

                    atualizarFicheirosInput();
                    preview.replaceChildren();

                    if (mensagemErro) {
                        const erro = document.createElement('span');
                        erro.className = 'anexo-erro';
                        erro.textContent = mensagemErro;
                        preview.appendChild(erro);
                    }

                    const grelha = document.createElement('div');
                    grelha.className = 'anexo-preview-ficheiros';

                    input._ficheirosSelecionados.forEach(function (ficheiro, index) {
                        const item = document.createElement('div');
                        item.className =
                            input.accept === '.jpg,.jpeg,.png'
                                ? 'anexo-preview-ficheiro foto'
                                : 'anexo-preview-ficheiro lista';

                        if (input.accept === '.jpg,.jpeg,.png') {
                            const imagem = document.createElement('img');
                            imagem.src = URL.createObjectURL(ficheiro);
                            imagem.alt = ficheiro.name;
                            item.appendChild(imagem);
                        } else {
                            const nome = document.createElement('span');
                            nome.className = 'anexo-preview-nome';
                            nome.textContent = `${ficheiro.name} — ${formatarTamanho(ficheiro.size)}`;
                            nome.title = ficheiro.name;
                            item.appendChild(nome);
                        }

                        const remover = document.createElement('button');
                        remover.type = 'button';
                        remover.className = 'anexo-remover';
                        remover.setAttribute('aria-label', `Remover ${ficheiro.name}`);
                        remover.textContent = '×';
                        remover.addEventListener('click', function () {
                            if (input.accept === '.jpg,.jpeg,.png') {
                                const imagem = item.querySelector('img');
                                if (imagem?.src) URL.revokeObjectURL(imagem.src);
                            }
                            input._ficheirosSelecionados.splice(index, 1);
                            atualizarFicheirosInput();
                            renderizarPreviews('');
                        });

                        item.appendChild(remover);
                        grelha.appendChild(item);
                    });

                    preview.appendChild(grelha);
                }

                input.addEventListener('change', function () {
                    const novosFicheiros = Array.from(input.files || []);
                    let ficheiros = input._ficheirosSelecionados.concat(novosFicheiros);

                    if (input.accept === '.jpg,.jpeg,.png') {
                        const formatosPermitidos = ['jpg', 'jpeg', 'png'];
                        const invalidos = novosFicheiros.filter(function (ficheiro) {
                            const extensao = ficheiro.name.split('.').pop().toLowerCase();
                            return !formatosPermitidos.includes(extensao);
                        });
                        const demasiados = ficheiros.length > 5;
                        const demasiadoGrande = novosFicheiros.some(function (ficheiro) {
                            return ficheiro.size > 5 * 1024 * 1024;
                        });

                        if (invalidos.length > 0) {
                            renderizarPreviews('Apenas JPG, JPEG ou PNG.');
                            return;
                        }
                        if (demasiados) {
                            renderizarPreviews('Máximo de 5 fotografias por trabalho.');
                            return;
                        }
                        if (demasiadoGrande) {
                            renderizarPreviews('Cada fotografia deve ter no máximo 5 MB.');
                            return;
                        }
                    }

                    if (input.accept === '.stl,.zip') {
                        const formatosPermitidos = ['stl', 'zip'];
                        const invalidos = novosFicheiros.filter(function (ficheiro) {
                            const extensao = ficheiro.name.split('.').pop().toLowerCase();
                            return !formatosPermitidos.includes(extensao);
                        });
                        const demasiados = ficheiros.length > 5;
                        const demasiadoGrande = novosFicheiros.some(function (ficheiro) {
                            return ficheiro.size > 1024 * 1024 * 1024;
                        });
                        const totalDemasiadoGrande = ficheiros.reduce(function (total, ficheiro) {
                            return total + ficheiro.size;
                        }, 0) > 2 * 1024 * 1024 * 1024;

                        if (invalidos.length > 0) {
                            renderizarPreviews('Formatos permitidos: STL ou ZIP.');
                            return;
                        }
                        if (demasiados) {
                            renderizarPreviews('Máximo de 5 ficheiros por trabalho.');
                            return;
                        }
                        if (demasiadoGrande) {
                            renderizarPreviews('Cada ficheiro STL ou ZIP deve ter no máximo 1 GB.');
                            return;
                        }
                        if (totalDemasiadoGrande) {
                            renderizarPreviews('O total dos ficheiros não pode ultrapassar 2 GB por trabalho.');
                            return;
                        }
                    }

                    input._ficheirosSelecionados = ficheiros;
                    atualizarFicheirosInput();
                    renderizarPreviews('');
                });
            }
        });

        card.querySelectorAll('.servico-btn').forEach(function (btn) {
            btn.addEventListener('click', function () {
                this.classList.toggle('active');
                sincronizarTrabalho(card);
                atualizarBotao();
            });
        });

        card.querySelectorAll('.escolha-btn').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const grupo = this.dataset.grupo;
                card.querySelectorAll(`.escolha-btn[data-grupo="${grupo}"]`).forEach(function (b) {
                    b.classList.remove('active');
                });
                this.classList.add('active');

                if (grupo === 'natureza') {
                    const input = card.querySelector('.input-natureza-trabalho');
                    if (input) input.value = this.dataset.valor;
                } else if (grupo === 'origem') {
                    const input = card.querySelector('.input-origem-trabalho');
                    if (input) input.value = this.dataset.valor;
                }

                atualizarCamposCondicionais();
                atualizarBotao();
            });
        });

        card.querySelectorAll('.dente-btn').forEach(function (btn) {
            btn.addEventListener('click', function () {
                this.classList.toggle('active');
                sincronizarTrabalho(card);
                atualizarBotao();
            });
        });

        const btnRemover = card.querySelector('.btn-remover-trabalho');
        if (btnRemover) {
            btnRemover.addEventListener('click', function () {
                if (listaTrabalhos && listaTrabalhos.querySelectorAll('.trabalho-card').length > 1) {
                    card.remove();
                    atualizarNumeracaoTrabalhos();
                    atualizarBotao();
                }
            });
        }

        atualizarCamposCondicionais();
    }

    if (listaTrabalhos) {
        const primeiroCard = listaTrabalhos.querySelector('.trabalho-card');
        if (primeiroCard) {
            configurarEventosTrabalho(primeiroCard);
        }
    }

    if (btnAdicionarTrabalho && listaTrabalhos) {
        btnAdicionarTrabalho.addEventListener('click', function () {
            const baseCard = listaTrabalhos.querySelector('.trabalho-card');
            if (!baseCard) return;
            if (listaTrabalhos.querySelectorAll('.trabalho-card').length >= 10) return;

            const novoCard = baseCard.cloneNode(true);
            novoCard.querySelectorAll('.active').forEach(function (el) {
                el.classList.remove('active');
            });
            novoCard.querySelectorAll('input[type="hidden"]').forEach(function (input) {
                input.value = '';
            });
            novoCard.querySelectorAll('select, input[type="date"]').forEach(function (campo) {
                campo.value = '';
            });
            novoCard.querySelectorAll('.input-material-fisico, .input-material-clinica').forEach(function (campo) {
                campo.value = '';
            });
            novoCard.querySelectorAll('.campos-material-fisico, .campos-material-clinica').forEach(function (campos) {
                campos.classList.add('passo-oculto');
            });
            novoCard.querySelectorAll('input[type="checkbox"]').forEach(function (checkbox) {
                checkbox.checked = false;
                checkbox.closest('label')?.classList.remove('selecionado');
            });
            novoCard.querySelectorAll('[data-eventos-configurados]').forEach(function (elemento) {
                delete elemento.dataset.eventosConfigurados;
            });
            novoCard.querySelectorAll('.dropdown-servicos').forEach(function (dropdown) {
                dropdown.classList.remove('aberto');
                const botao = dropdown.querySelector('.dropdown-servicos-btn');
                if (botao) botao.setAttribute('aria-expanded', 'false');
                const texto = botao?.querySelector('span');
                if (texto) texto.textContent = 'Selecionar serviços';
            });
            novoCard.querySelectorAll('.dropdown-cor').forEach(function (dropdown) {
                dropdown.classList.remove('aberto');
                const botao = dropdown.querySelector('.dropdown-cor-btn');
                if (botao) {
                    botao.setAttribute('aria-expanded', 'false');
                    const texto = botao.querySelector('span');
                    if (texto) texto.textContent = 'Seleccionar cor...';
                }
                dropdown.querySelectorAll('.dropdown-cor-lista button').forEach(function (opcao) {
                    opcao.classList.remove('active');
                });
            });
            novoCard.querySelectorAll('.input-anexo').forEach(function (input) {
                input.value = '';
                input._ficheirosSelecionados = [];
                delete input.dataset.eventosConfigurados;
            });
            novoCard.querySelectorAll('.anexo-preview').forEach(function (preview) {
                preview.replaceChildren();
            });

            listaTrabalhos.appendChild(novoCard);
            atualizarNumeracaoTrabalhos();
            configurarEventosTrabalho(novoCard);
            atualizarBotao();
        });
    }


    // 12. Atualizar validação quando os campos mudam
    document.addEventListener('input', function (evento) {
        if (evento.target.closest('.passo-encomenda')) {
            atualizarBotao();
        }
    });

    document.addEventListener('change', function (evento) {
        if (evento.target.closest('.passo-encomenda')) {
            atualizarBotao();
        }
    });


    // 13. Botões Voltar e Seguinte / Guardar
    if (btnVoltar) {
        btnVoltar.addEventListener('click', function () {
            if (passoAtual > 1) {
                atualizarPasso(passoAtual - 1);
            } else {
                fecharModal();
            }
        });
    }

    if (btnSeguinte) {
        btnSeguinte.addEventListener('click', function () {
            if (!validarPasso()) {
                atualizarBotao();
                return;
            }

            if (passoAtual < totalPassos) {
                atualizarPasso(passoAtual + 1);
            } else if (form) {
                form.submit();
            }
        });
    }

    // Impedir datas anteriores ao dia de hoje
    const hoje = new Date();
    const dataHoje = hoje.getFullYear() + '-' +
        String(hoje.getMonth() + 1).padStart(2, '0') + '-' +
        String(hoje.getDate()).padStart(2, '0');
    
    document.querySelectorAll('input[type="date"]').forEach(function (campo) {
        campo.min = dataHoje;
    });

    atualizarNumeracaoTrabalhos();
    atualizarBotao();

});