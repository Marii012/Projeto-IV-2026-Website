from django.core import signing
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

from api.basedados import ESTADOS_AUTORIZADOS, obter_utilizador

TOKEN_SALT = 'api.token'
TOKEN_VALIDADE_SEGUNDOS = 60 * 60 * 8  # 8 horas


def impressao_password(utilizador):
    """Pedaço do hash guardado na BD. Muda sempre que a palavra-passe muda,
    por isso os tokens antigos deixam de servir quando ela é alterada."""
    return (utilizador[3] or '')[-16:]


def gerar_token(utilizador):
    return signing.dumps(
        {'id': utilizador[0], 'ph': impressao_password(utilizador)},
        salt=TOKEN_SALT
    )


def ip_do_cliente(request):
    """O site (no mesmo servidor) envia o IP do visitante em X-Client-IP.
    Só se confia nesse cabeçalho se o pedido vier do próprio servidor."""
    ip = request.META.get('REMOTE_ADDR', '')

    if ip in ('127.0.0.1', '::1'):
        return request.headers.get('X-Client-IP') or ip

    return ip


class UtilizadorApi:

    def __init__(self, utilizador):
        self.id = utilizador[0]
        self.nome = utilizador[1]
        self.email = utilizador[2]
        self.tipo_utilizador = utilizador[6]
        self.estado = utilizador[7]
        self.is_authenticated = True


class AutenticacaoToken(BaseAuthentication):
    """Autentica com 'Authorization: Bearer <token>'. É o que o site e a app
    móvel usam. Não aceita cookies, por isso não há CSRF a explorar."""

    def authenticate(self, request):
        cabecalho = request.headers.get('Authorization', '')

        if not cabecalho.startswith('Bearer '):
            return None

        try:
            dados = signing.loads(
                cabecalho[len('Bearer '):].strip(),
                salt=TOKEN_SALT,
                max_age=TOKEN_VALIDADE_SEGUNDOS
            )
            id_utilizador = dados['id']
        except (signing.BadSignature, KeyError, TypeError):
            raise AuthenticationFailed('Token inválido ou expirado.')

        utilizador = obter_utilizador(id_utilizador)

        # A conta é confirmada na BD a cada pedido.
        if utilizador is None or utilizador[7] not in ESTADOS_AUTORIZADOS:
            raise AuthenticationFailed('A conta já não está autorizada.')

        if dados.get('ph') != impressao_password(utilizador):
            raise AuthenticationFailed('A palavra-passe foi alterada. Entra novamente.')

        return (UtilizadorApi(utilizador), None)

    def authenticate_header(self, request):
        # Faz com que "não autenticado" devolva 401 (e não 403).
        return 'Bearer'