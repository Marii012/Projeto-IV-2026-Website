from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('contacto/', views.contacto, name='contacto'),
    path('entrar/', views.entrar, name='entrar'),
    path('recuperar-password/', views.recuperar_password, name='recuperar_password'),
    path('registo/', views.registo, name='registo'),
    path('logout/', views.logout, name='logout'),

    path('dashboard/admin/', views.dashboard_admin, name='dashboard_admin'),
    path('dashboard/colaborador/', views.dashboard_colaborador, name='dashboard_colaborador'),
    path('dashboard/colaborador/encomendas/', views.encomendas_colaborador, name='encomendas_colaborador'),
    path('dashboard/cliente/', views.dashboard_cliente, name='dashboard_cliente'),

    path('dashboard/cliente/encomendas/', views.encomendas_cliente, name='encomendas_cliente'),

    path('dashboard/admin/utilizadores/', views.utilizadores_admin, name='utilizadores_admin'),
    path('dashboard/admin/encomendas/', views.encomendas_admin, name='encomendas_admin'),
    path('dashboard/admin/pedidos/', views.pedidos_admin, name='pedidos_admin'),
    path('dashboard/admin/configuracoes/', views.configuracoes_admin, name='configuracoes_admin'),

    path('dashboard/encomendas/<int:id>/', views.encomenda_detalhe, name='encomenda_detalhe'),
    path('dashboard/trabalhos/<int:id>/', views.trabalho_detalhe, name='trabalho_detalhe'),
    path('dashboard/trabalhos/<int:id_trabalho>/ficheiros/<int:id_ficheiro>/', views.descarregar_ficheiro, name='descarregar_ficheiro'),
    path('dashboard/trabalhos/<int:id_trabalho>/ficheiros/<int:id_ficheiro>/ver/', views.ver_ficheiro, name='ver_ficheiro'),

    path('dashboard/notificacoes/', views.notificacoes, name='notificacoes'),
    path('dashboard/notificacoes/ler_todas/', views.notificacoes_ler_todas, name='notificacoes_ler_todas'),
    path('dashboard/notificacoes/<int:id>/ler/', views.notificacao_ler, name='notificacao_ler'),

    path('dashboard/perfil/', views.perfil, name='perfil'),
    path('conta/palavra-passe/', views.alterar_password, name='alterar_password'),
]