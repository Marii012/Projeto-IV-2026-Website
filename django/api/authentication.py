import time
import hashlib
import hmac

from django.conf import settings
from django.core import signing
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from api.basedados import ESTADOS_AUTORIZADOS, obter_utilizador

TOKEN_SALT = 'api.token'
TOKEN_VALIDADE_SEGUNDOS = 60 * 60 * 8                 # normal (site): 8 horas
TOKEN_VALIDADE_LEMBRAR_SEGUNDOS = 60 * 60 * 24 * 14   # app móvel com "Lembrar-me": 14 dias


def impressao_password(utilizador):
    """Pedaço do hash guardado na BD. Muda sempre que a palavra-passe muda,
    por isso os tokens antigos deixam de servir quando ela é alterada."""
    return (utilizador[3] or '')[-16:]


def gerar_token(utilizador, lembrar=False):
    """Token assinado. A validade vai dentro do token (assinada, por isso
    ninguém a consegue aumentar): 8 horas, ou 14 dias com 'lembrar'."""
    validade = TOKEN_VALIDADE_LEMBRAR_SEGUNDOS if lembrar else TOKEN_VALIDADE_SEGUNDOS

    return signing.dumps(
        {
            'id': utilizador[0],
            'ph': impressao_password(utilizador),
            'iat': int(time.time()),   # quando foi emitido
            'dur': validade,           # durante quanto tempo serve
        },
        salt=TOKEN_SALT
    )


def _ler_token(token):
    erro = AuthenticationFailed('Token inválido ou expirado.')

    # 1.º: assinatura válida e dentro do limite máximo possível
    try:
        dados = signing.loads(
            token, salt=TOKEN_SALT, max_age=TOKEN_VALIDADE_LEMBRAR_SEGUNDOS
        )
        dados['id']
    except (signing.BadSignature, KeyError, TypeError):
        raise erro

    emitido = dados.get('iat')
    duracao = dados.get('dur')

    # 2.º: a validade escolhida quando o token foi criado
    if emitido is None or duracao is None:
        # Token antigo (sem validade própria): vale só o limite normal.
        try:
            signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_VALIDADE_SEGUNDOS)
        except signing.BadSignature:
            raise erro
    elif time.time() - emitido > duracao:
        raise erro

    return dados


def ip_do_cliente(request):
    """O site (no mesmo servidor) envia o IP do visitante em X-Client-IP.
    Só se confia nesse cabeçalho se o pedido vier do próprio servidor."""
    ip = request.META.get('REMOTE_ADDR', '')

    if ip in ('127.0.0.1', '::1'):
        return request.headers.get('X-Client-IP') or ip

    return ip


class UtilizadorApi:

    def __init__(self, utilizador, lembrar=False):
        self.id = utilizador[0]
        self.nome = utilizador[1]
        self.email = utilizador[2]
        self.tipo_utilizador = utilizador[6]
        self.estado = utilizador[7]
        self.lembrar = lembrar
        self.is_authenticated = True


class AutenticacaoToken(BaseAuthentication):
    """Autentica com 'Authorization: Bearer <token>'. É o que o site e a app
    móvel usam. Não aceita cookies, por isso não há CSRF a explorar."""

    def authenticate(self, request):
        cabecalho = request.headers.get('Authorization', '')

        if not cabecalho.startswith('Bearer '):
            return None

        dados = _ler_token(cabecalho[len('Bearer '):].strip())

        utilizador = obter_utilizador(dados['id'])

        # A conta é confirmada na BD a cada pedido.
        if utilizador is None or utilizador[7] not in ESTADOS_AUTORIZADOS:
            raise AuthenticationFailed('A conta já não está autorizada.')

        if dados.get('ph') != impressao_password(utilizador):
            raise AuthenticationFailed('A palavra-passe foi alterada. Entra novamente.')

        lembrar = (dados.get('dur') or TOKEN_VALIDADE_SEGUNDOS) > TOKEN_VALIDADE_SEGUNDOS

        return (UtilizadorApi(utilizador, lembrar=lembrar), None)

    def authenticate_header(self, request):
        # Faz com que "não autenticado" devolva 401 (e não 403).
        return 'Bearer'


# ----- Recuperação de palavra-passe -----
RESET_SALT = 'api.reset-password'          # sal diferente do login: um token não serve no outro
RESET_VALIDADE_SEGUNDOS = 60 * 30          # o link dura 30 minutos


def _carimbo_reset(utilizador):
    """Resumo do hash atual da palavra-passe (não se vê o hash no link).
    Quando a palavra-passe muda, o carimbo muda e o link deixa de servir."""
    return hmac.new(
        settings.SECRET_KEY.encode(),
        (utilizador[3] or '').encode(),
        hashlib.sha256
    ).hexdigest()[:24]


def gerar_token_reset(utilizador):
    return signing.dumps(
        {'id': utilizador[0], 'c': _carimbo_reset(utilizador)},
        salt=RESET_SALT
    )


def utilizador_do_token_reset(token):
    """Devolve a linha do utilizador se o link for válido, senão None."""
    try:
        dados = signing.loads(token, salt=RESET_SALT, max_age=RESET_VALIDADE_SEGUNDOS)
        id_utilizador = dados['id']
        carimbo = dados['c']
    except (signing.BadSignature, KeyError, TypeError):
        return None

    utilizador = obter_utilizador(id_utilizador)
    if utilizador is None or utilizador[7] not in ESTADOS_AUTORIZADOS:
        return None
    if not hmac.compare_digest(carimbo, _carimbo_reset(utilizador)):
        return None   # a palavra-passe já mudou: o link já foi usado

    return utilizador