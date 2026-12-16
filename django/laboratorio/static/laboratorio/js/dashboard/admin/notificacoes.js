document.addEventListener('DOMContentLoaded', () => {
    const cards = document.querySelectorAll('.notificacao-card');
    const modal = document.getElementById('modalNotificacao');
    const btnFechar = document.getElementById('fecharModalNotif');
    const avisoPedido = document.getElementById('modalNotifAvisoPedido');

    if (!modal) return;

    const campos = {
        ref: document.getElementById('modalNotifRef'),
        estado: document.getElementById('modalNotifEstado'),
        titulo: document.getElementById('modalNotifTitulo'),
        data: document.getElementById('modalNotifData'),
        cliente: document.getElementById('modalNotifCliente'),
        tipo: document.getElementById('modalNotifTipo'),
        motivo: document.getElementById('modalNotifMotivo'),
        paciente: document.getElementById('modalNotifPaciente'),
        criadoPor: document.getElementById('modalNotifCriadoPor'),
        descricao: document.getElementById('modalNotifDescricao'),
    };

    function abrirModal(card) {
        const d = card.dataset;

        campos.ref.textContent = d.referencia || 'ENC-000';
        campos.estado.textContent = d.estado || 'PENDENTE';
        campos.titulo.textContent = d.titulo || '';
        campos.data.textContent = d.data || '';
        campos.cliente.textContent = d.cliente || '—';
        campos.tipo.textContent = d.tipoTrabalho || d.tipo || '—';
        campos.motivo.textContent = d.motivo || '—';
        campos.paciente.textContent = d.paciente || '—';
        campos.criadoPor.textContent = d.criadoPor || '—';
        campos.descricao.textContent = d.descricao || '—';

        const ePedido = d.ePedido === 'true';
        avisoPedido.style.display = ePedido ? 'inline-block' : 'none';

        card.classList.remove('nao-lida');
        card.dataset.lida = 'true';

        modal.classList.add('aberto');
        modal.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
    }

    function fecharModal() {
        modal.classList.remove('aberto');
        modal.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
    }

    cards.forEach((card) => {
        card.addEventListener('click', () => abrirModal(card));
        card.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                abrirModal(card);
            }
        });
    });

    btnFechar?.addEventListener('click', fecharModal);
});