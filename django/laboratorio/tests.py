from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.test import SimpleTestCase


class LoginTests(SimpleTestCase):
    @patch('laboratorio.views.obter_utilizador_por_email')
    def test_login_uses_django_session(self, obter_utilizador):
        obter_utilizador.return_value = (
            7, 'Ana', 'ana@example.com', make_password('senha-segura'),
            None, None, 1, 12,
        )

        resposta = self.client.post(
            '/entrar/',
            {'username': 'ana@example.com', 'password': 'senha-segura'},
        )

        self.assertRedirects(resposta, '/dashboard/admin/', fetch_redirect_response=False)
        self.assertEqual(self.client.session['utilizador_id'], 7)
        self.assertEqual(self.client.session['tipo_utilizador_id'], 1)

    @patch('laboratorio.views.obter_utilizador_por_email')
    def test_login_rejects_invalid_password(self, obter_utilizador):
        obter_utilizador.return_value = (
            7, 'Ana', 'ana@example.com', make_password('senha-segura'),
            None, None, 1, 12,
        )

        resposta = self.client.post(
            '/entrar/',
            {'username': 'ana@example.com', 'password': 'incorreta'},
        )

        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('utilizador_id', self.client.session)


class EncomendasColaboradorTests(SimpleTestCase):
    @patch('laboratorio.views.api')
    def test_encomenda_abre_pagina_de_detalhe(self, api):
        api.side_effect = [
            {'id_tipo_utilizador': 2, 'nao_lidas': 0},
            {
                'encomendas': [{
                    'id': 42,
                    'referencia': 'ENC-042',
                    'cliente': 'Clínica Exemplo',
                    'fase': 'producao',
                    'estado': 'Em produção',
                    'tipos': 'Coroa',
                    'pecas': 1,
                    'data_limite': None,
                }],
            },
        ]
        session = self.client.session
        session['token'] = 'token-teste'
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

        resposta = self.client.get('/dashboard/colaborador/encomendas/')

        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'href="/dashboard/encomendas/42/"')
        self.assertContains(resposta, 'ENC-042')
        self.assertContains(resposta, 'Clínica Exemplo')
