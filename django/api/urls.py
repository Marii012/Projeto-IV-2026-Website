from django.urls import path
from django.urls import path
from .views import perfil
from .views import (
    auth,
    utilizadores,
    clientes,
    encomendas,
    moradas,
    pedidos_trabalhos,
    solicitacoes,
    execucoes_etapa,
    servicos,
    notas,
    ficheiros,
    notificações,
)

urlpatterns = [
    # Utilizadores
    path('utilizadores/', utilizadores.listar, name='api_utilizadores'),
    path('utilizadores/painel/', utilizadores.painel, name='api_utilizadores_painel'),
    path('utilizadores/admin/', utilizadores.criar_admin, name='api_criar_utilizador_admin'),
    path('utilizadores/pendentes/', utilizadores.pendentes, name='api_contas_pendentes'),
    path('utilizadores/<int:id>/decidir/', utilizadores.decidir, name='api_decidir_conta'),
    path('utilizadores/<int:id>/detalhe/', utilizadores.detalhe_admin, name='api_detalhe_utilizador_admin'),
    path('utilizadores/<int:id>/editar/', utilizadores.editar_admin, name='api_editar_utilizador_admin'),
    path('utilizadores/<int:id>/', utilizadores.obter, name='api_obter_utilizador'),
    path('utilizadores/criar/', utilizadores.criar, name='api_criar_utilizador'),
    path('utilizadores/<int:id>/atualizar/', utilizadores.atualizar, name='api_atualizar_utilizador'),
    path('utilizadores/<int:id>/eliminar/', utilizadores.eliminar, name='api_eliminar_utilizador'),

    # Clientes
    path('clientes/', clientes.listar, name='api_clientes'),
    path('clientes/ativos/', clientes.ativos, name='api_clientes_ativos'),
    path('clientes/<int:id>/', clientes.obter, name='api_obter_cliente'),
    path('clientes/criar/', clientes.criar, name='api_criar_cliente'),
    path('clientes/<int:id>/atualizar/', clientes.atualizar, name='api_atualizar_cliente'),
    path('clientes/<int:id>/eliminar/', clientes.eliminar, name='api_eliminar_cliente'),

    # Moradas
    path('moradas/', moradas.listar, name='api_moradas'),
    path('moradas/<int:id>/', moradas.obter, name='api_obter_morada'),
    path('moradas/criar/', moradas.criar, name='api_criar_morada'),
    path('moradas/<int:id>/atualizar/', moradas.atualizar, name='api_atualizar_morada'),
    path('moradas/<int:id>/eliminar/', moradas.eliminar, name='api_eliminar_morada'),

    # Encomendas
    path('encomendas/painel/', encomendas.painel, name='api_encomendas_painel'),
    path('encomendas/pendentes/', encomendas.pendentes, name='api_encomendas_pendentes'),
    path('encomendas/', encomendas.listar, name='api_encomendas'),
    path('encomendas/<int:id>/', encomendas.obter, name='api_obter_encomenda'),
    path('encomendas/criar/', encomendas.criar, name='api_criar_encomenda'),
    path('encomendas/<int:id>/recusar/', encomendas.recusar, name='api_recusar_encomenda'),
    path('encomendas/<int:id>/entregar/', encomendas.entregar, name='api_entregar_encomenda'),
    path('encomendas/resumo/', encomendas.resumo, name='api_encomendas_resumo'),
    path('encomendas/<int:id>/detalhe/', encomendas.detalhe, name='api_detalhe_encomenda'),
    path('encomendas/<int:id>/trabalhos/', encomendas.trabalhos_da_encomenda, name='api_trabalhos_da_encomenda'),

    # Pedido de Trabalho
    path('trabalhos/', pedidos_trabalhos.listar, name='api_trabalhos'),
    path('trabalhos/<int:id>/', pedidos_trabalhos.obter, name='api_obter_trabalho'),
    path('trabalhos/<int:id>/assumir/', pedidos_trabalhos.assumir, name='api_assumir_etapa'),
    path('encomendas/<int:id>/autorizar/', encomendas.autorizar, name='api_autorizar_encomenda'),
    path('trabalhos/<int:id>/espera/', pedidos_trabalhos.espera, name='api_trabalho_espera'),
    path('trabalhos/<int:id>/prova/', pedidos_trabalhos.prova, name='api_trabalho_prova'),
    path('execucoes/<int:id>/finalizar/', pedidos_trabalhos.finalizar, name='api_finalizar_etapa'),
    path('trabalhos/<int:id>/concluir/', pedidos_trabalhos.concluir, name='api_concluir_trabalho'),
    path('trabalhos/meus/', pedidos_trabalhos.meus, name='api_trabalhos_meus'),
    path('trabalhos/<int:id>/detalhe/', pedidos_trabalhos.detalhe, name='api_trabalho_detalhe'),
    path('trabalhos/<int:id>/etapas/', pedidos_trabalhos.etapas, name='api_trabalho_etapas'),
    path('painel/colaborador/', pedidos_trabalhos.painel, name='api_painel_colaborador'),

    # Solicitações
    path('solicitacoes/', solicitacoes.listar, name='api_solicitacoes'),
    path('solicitacoes/opcoes/', solicitacoes.opcoes, name='api_opcoes_solicitacao'),
    path('solicitacoes/painel/', solicitacoes.painel, name='api_solicitacoes_painel'),
    path('solicitacoes/<int:id>/decidir-painel/', solicitacoes.decidir_painel, name='api_decidir_solicitacao_painel'),
    path('solicitacoes/<int:id>/', solicitacoes.obter, name='api_obter_solicitacao'),
    path('solicitacoes/criar/', solicitacoes.criar, name='api_criar_solicitacao'),
    path('solicitacoes/<int:id>/decidir/', solicitacoes.decidir, name='api_decidir_solicitacao'),

    # Execuções de Etapas
    path('execucoes/', execucoes_etapa.listar, name='api_execucoes'),
    path('execucoes/<int:id>/', execucoes_etapa.obter, name='api_obter_execucao'),
    path('execucoes/<int:id>/encaminhar/', execucoes_etapa.encaminhar, name='api_encaminhar_etapa'),

    # Serviços (tipos de trabalho) e as suas etapas
    path('servicos/', servicos.listar, name='api_servicos'),
    path('servicos/criar/', servicos.criar, name='api_criar_servico'),
    path('servicos/<int:id>/editar/', servicos.editar, name='api_editar_servico'),
    path('servicos/<int:id>/eliminar/', servicos.eliminar, name='api_eliminar_servico'),
    path('servicos/<int:id>/etapas/criar/', servicos.criar_etapa, name='api_criar_etapa_servico'),
    path('etapas/<int:id>/editar/', servicos.editar_etapa, name='api_editar_etapa_servico'),
    path('etapas/<int:id>/mover/', servicos.mover_etapa, name='api_mover_etapa_servico'),
    path('etapas/<int:id>/eliminar/', servicos.eliminar_etapa, name='api_eliminar_etapa_servico'),

    # Autenticação
    path('auth/login/', auth.login, name='api_login'),
    path('auth/registo/', auth.registo, name='api_registo'),
    path('auth/eu/', auth.eu, name='api_eu'),
    path('auth/alterar-password/', auth.alterar_password, name='api_alterar_password'),
    path('auth/esqueci-password/', auth.esqueci_password, name='api_esqueci_password'),
    path('auth/redefinir-password/', auth.redefinir_password, name='api_redefinir_password'),


    # Perfil do utilizador autenticado em mobile
        path('perfil/', perfil.perfil, name='api_perfil'),
    # Notas
    path('notas/', notas.listar, name='api_notas'),
    path('notas/criar/', notas.criar, name='api_criar_nota'),
    path('notas/<int:id>/', notas.obter, name='api_obter_nota'),
    path('notas/<int:id>/atualizar/', notas.atualizar, name='api_atualizar_nota'),
    path('notas/<int:id>/eliminar/', notas.eliminar, name='api_eliminar_nota'),

    # Ficheiros
    path('ficheiros/', ficheiros.listar, name='api_ficheiros'),
    path('ficheiros/criar/', ficheiros.criar, name='api_criar_ficheiro'),
    path('ficheiros/<int:id>/', ficheiros.obter, name='api_obter_ficheiro'),
    path('ficheiros/<int:id>/atualizar/', ficheiros.atualizar, name='api_atualizar_ficheiro'),
    path('ficheiros/<int:id>/eliminar/', ficheiros.eliminar, name='api_eliminar_ficheiro'),

    # Notificações
    path('notificacoes/', notificações.listar, name='api_notificacoes'),
    path('notificacoes/contar/', notificações.contar, name='api_contar_notificacoes'),
    path('notificacoes/ler-todas/', notificações.ler_todas, name='api_ler_todas_notificacoes'),
    path('notificacoes/<int:id>/ler/', notificações.ler, name='api_ler_notificacao'),

]
