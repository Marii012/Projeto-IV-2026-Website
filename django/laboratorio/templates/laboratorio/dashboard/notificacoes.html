{% extends 'laboratorio/dashboard/base_dashboard.html' %}
{% load static %}

{% block title %}Notificações{% endblock %}

{% block extra_css %}
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{% static 'laboratorio/css/dashboard/notificacoes.css' %}?v=2">
{% endblock %}

{% block content %}

<div class="nt-page">

    <!-- Separador -->
    <div class="nt-tabs">
        <span class="nt-tab active">NOTIFICAÇÕES (<span id="totalNotificacoes">{{ notificacoes|length }}</span>)</span>

        {% if por_ler %}
        <form method="POST" action="{% url 'notificacoes_ler_todas' %}" class="nt-ler-todas">
            {% csrf_token %}
            <button type="submit">Marcar todas como lidas</button>
        </form>
        {% endif %}
    </div>

    <!-- Pesquisa e filtro (filtram a lista sem recarregar a página) -->
    <div class="nt-filtros">
        <input type="search"
               id="pesquisaNotificacoes"
               class="nt-search"
               maxlength="100"
               placeholder="Pesquisar por referência, cliente ou descrição..."
               autocomplete="off">

        <select id="filtroNotificacoes" class="nt-filtro" aria-label="Filtrar notificações">
            {% for chave, nome in filtros %}
                <option value="{{ chave }}" {% if chave == filtro %}selected{% endif %}>{{ nome }}</option>
            {% endfor %}
        </select>
    </div>

    <!-- Lista -->
    <section class="nt-lista" id="listaNotificacoes">

        {% for notificacao in notificacoes %}
            <article class="nt-row {% if not notificacao.lida %}por-ler{% endif %} {% if notificacao.ir or not notificacao.lida %}clicavel{% endif %}"
                     data-filtro="{{ notificacao.filtro }}"
                     data-lida="{{ notificacao.lida|yesno:'1,0' }}"
                     data-texto="{{ notificacao.texto|lower }}">

                <div class="nt-linha-topo">
                    {% if notificacao.referencia %}<span class="nt-ref">{{ notificacao.referencia }}</span>{% endif %}
                    {% if notificacao.nova %}<span class="nt-badge nova">NOVA</span>{% endif %}
                    {% if notificacao.etiqueta %}<span class="nt-badge {{ notificacao.situacao }}">{{ notificacao.etiqueta }}</span>{% endif %}
                </div>

                <h2>{{ notificacao.titulo }}</h2>
                {% if notificacao.subtitulo %}<p class="nt-sub">{{ notificacao.subtitulo }}</p>{% endif %}

                {% if notificacao.quem or notificacao.detalhes %}
                <div class="nt-citacao">
                    {% if notificacao.quem %}<strong>{{ notificacao.quem }}</strong>{% endif %}
                    {% for linha in notificacao.detalhes %}
                        <p>{{ linha }}</p>
                    {% endfor %}
                </div>
                {% endif %}

                {% if notificacao.ir or not notificacao.lida %}
                <!-- O cartão todo é clicável: marca como lida e abre o pedido -->
                <form method="POST" action="{% url 'notificacao_ler' notificacao.id_notificacao %}">
                    {% csrf_token %}
                    <input type="hidden" name="ir" value="{{ notificacao.ir }}">
                    <button type="submit" class="nt-abrir"
                            aria-label="{% if notificacao.ir %}Abrir {{ notificacao.titulo }}{% else %}Marcar como lida: {{ notificacao.titulo }}{% endif %}"
                            title="{% if notificacao.ir %}Abrir o pedido{% else %}Marcar como lida{% endif %}"></button>
                </form>
                {% endif %}

            </article>
        {% endfor %}

        <div class="nt-vazio" id="semNotificacoes" {% if notificacoes %}hidden{% endif %}>
            <p>{% if notificacoes %}Não há notificações para este filtro.{% else %}Não existem notificações para apresentar.{% endif %}</p>
        </div>

    </section>

</div>

{% endblock %}

{% block extra_js %}
<script src="{% static 'laboratorio/js/dashboard/notificacoes.js' %}?v=1"></script>
{% endblock %}
