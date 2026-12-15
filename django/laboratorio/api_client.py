"""Cliente HTTP da API do laboratório (só com a biblioteca standard do Python).

O site (Django) nunca fala com a base de dados: tudo passa pela API.
"""
import json as jsonlib
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

# Liga sempre diretamente ao servidor (ignora proxies configurados no sistema).
_abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


class ApiError(Exception):
    """Erro devolvido pela API (ou impossibilidade de a contactar)."""

    def __init__(self, status, detalhe):
        super().__init__(detalhe)
        self.status = status
        self.detalhe = detalhe


def api(metodo, caminho, request=None, json=None, params=None, headers=None):
    """Faz um pedido à API e devolve o JSON (ou None se não houver corpo).

    - Se `request` for dado, envia o token guardado na sessão do utilizador
      e o IP do visitante (para o limite de tentativas de login).
    - Em caso de erro levanta ApiError(status, detalhe) com a mensagem da API.
    """
    headers = dict(headers or {})

    if request is not None:
        token = request.session.get('token')
        if token:
            headers['Authorization'] = f'Bearer {token}'
        headers['X-Client-IP'] = request.META.get('REMOTE_ADDR', '')

    url = settings.API_URL.rstrip('/') + caminho
    if params:
        url += '?' + urllib.parse.urlencode(params)

    corpo = None
    if json is not None:
        corpo = jsonlib.dumps(json).encode('utf-8')
        headers['Content-Type'] = 'application/json'

    pedido = urllib.request.Request(
        url, data=corpo, headers=headers, method=metodo.upper()
    )

    try:
        with _abrir(pedido, timeout=settings.API_TIMEOUT) as resposta:
            status = resposta.status
            conteudo = resposta.read()
    except urllib.error.HTTPError as erro:      # a API respondeu com 4xx/5xx
        status = erro.code
        conteudo = erro.read()
    except OSError as erro:                     # sem ligação, tempo esgotado...
        print('ERRO AO CONTACTAR A API:', repr(erro))
        raise ApiError(
            503, 'Não foi possível contactar o servidor. Tenta novamente mais tarde.'
        )

    if status >= 400:
        try:
            corpo_erro = jsonlib.loads(conteudo)

            if isinstance(corpo_erro, dict):
                detalhe = (
                    corpo_erro.get('erro')
                    or corpo_erro.get('detail')
                    or corpo_erro.get('mensagem')
                )
            else:
                detalhe = None

        except (ValueError, AttributeError):
            detalhe = None

        if not isinstance(detalhe, str):
            print('ERRO API - STATUS:', status)
            print(
                'ERRO API - RESPOSTA:',
                conteudo.decode('utf-8', errors='replace')
            )
            detalhe = f'O servidor devolveu um erro (HTTP {status}).'

        raise ApiError(status, detalhe)

    if status == 204 or not conteudo:
        return None

    return jsonlib.loads(conteudo)