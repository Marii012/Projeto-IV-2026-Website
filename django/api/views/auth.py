import logging

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.http import request
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from api.authentication import (
    gerar_token,
    gerar_token_reset,
    ip_do_cliente,
    utilizador_do_token_reset,
)
from api.basedados import (
    ESTADOS_AUTORIZADOS,
    atualizar_password,
    contar_notificacoes_nao_lidas,
    limpar,
    obter_utilizador,
    obter_utilizador_por_email,
    registar_cliente,
    validar_email,
    validar_password,
)

MAX_TENTATIVAS_EMAIL = 5      # falhas seguidas por (IP + email)
MAX_TENTATIVAS_IP = 20        # falhas seguidas por IP, com qualquer email
MAX_TENTATIVAS_PASSWORD = 5   # tentativas erradas da palavra-passe atual
BLOQUEIO_SEGUNDOS = 15 * 60

MENSAGEM_BLOQUEIO = 'Demasiadas tentativas falhadas. Tenta novamente dentro de 15 minutos.'

# Palavra-passe falsa: gasta o mesmo tempo quando o email não existe,
# para ninguém conseguir descobrir que emails estão registados.
HASH_FALSO = make_password('palavra-passe-falsa-para-igualar-o-tempo')


def _dados(request):
    return request.data if hasattr(request.data, 'get') else {}


def _chaves_tentativas(request, email):
    ip = ip_do_cliente(request)
    return (
        (f'login:{ip}:{email.lower()}', MAX_TENTATIVAS_EMAIL),
        (f'login:{ip}', MAX_TENTATIVAS_IP),
    )


def _login_bloqueado(request, email):
    return any(
        cache.get(chave, 0) >= maximo
        for chave, maximo in _chaves_tentativas(request, email)
    )


def _registar_falha(request, email):
    for chave, _ in _chaves_tentativas(request, email):
        cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
        cache.incr(chave)


def _limpar_falhas(request, email):
    cache.delete(_chaves_tentativas(request, email)[0][0])


def _resposta_utilizador(utilizador):
    return {
        'id': utilizador[0],
        'nome': utilizador[1],
        'email': utilizador[2],
        'id_tipo_utilizador': utilizador[6],
    }


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
        """Devolve um token para usar em 'Authorization: Bearer <token>'.
    A app móvel pode enviar "lembrar": true para um token de 14 dias."""
        dados = _dados(request)
        email = limpar(dados.get('email'))
        password = dados.get('password') or ''
        lembrar = dados.get('lembrar') is True   # só o booleano true, nada de "true" em texto

        if _login_bloqueado(request, email):
            return Response({'erro': MENSAGEM_BLOQUEIO}, status=429)

        utilizador = obter_utilizador_por_email(email)

    # A verificação gasta sempre o mesmo tempo, exista ou não o email.
        hash_guardado = utilizador[3] if utilizador and utilizador[3] else HASH_FALSO
        password_certa = check_password(password, hash_guardado)

        if utilizador is None or not utilizador[3] or not password_certa:
            _registar_falha(request, email)
            return Response({'erro': 'Email ou palavra-passe inválidos.'}, status=401)

        _limpar_falhas(request, email)

        if utilizador[7] not in ESTADOS_AUTORIZADOS:
         return Response({'erro': 'A conta não está autorizada a entrar.'}, status=403)

        return Response({
        'token': gerar_token(utilizador, lembrar=lembrar),
        'utilizador': _resposta_utilizador(utilizador),
    })


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def registo(request):
    """Auto-registo de um cliente. Fica Pendente até o administrador aprovar."""
    dados = _dados(request)

    try:
        id_utilizador = registar_cliente(
            nome=dados.get('nome'),
            email=dados.get('email'),
            telefone=dados.get('telefone'),
            nif=dados.get('nif'),
            password=dados.get('password'),
            confirmar_password=dados.get('confirmar_password'),
            moradas=dados.get('moradas') or [],
        )
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    return Response({
        'mensagem': 'Pedido de registo enviado. Aguarda a aprovação do administrador.',
        'id': id_utilizador
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def eu(request):
    """Quem sou eu. O site chama isto a cada página para confirmar que a
    conta continua ativa, qual é o tipo e quantas notificações tem por ler."""
    utilizador = request.user

    return Response({
        'id': utilizador.id,
        'nome': utilizador.nome,
        'email': utilizador.email,
        'id_tipo_utilizador': utilizador.tipo_utilizador,
        'nao_lidas': contar_notificacoes_nao_lidas(utilizador.id),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def alterar_password(request):
    """Muda a palavra-passe e devolve um token novo. Os tokens antigos
    (de outros dispositivos ou de um atacante) deixam de servir."""
    dados = _dados(request)
    id_utilizador = request.user.id
    chave = f'password:{id_utilizador}'

    if cache.get(chave, 0) >= MAX_TENTATIVAS_PASSWORD:
        return Response({'erro': MENSAGEM_BLOQUEIO}, status=429)

    atual = dados.get('password_atual') or ''
    nova = dados.get('password_nova') or ''
    confirmar = dados.get('password_confirmar') or ''

    utilizador = obter_utilizador(id_utilizador)

    # Pede sempre a palavra-passe atual (protege contra um token roubado).
    if not check_password(atual, utilizador[3] or ''):
        cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
        cache.incr(chave)
        return Response({'erro': 'A palavra-passe atual está errada.'}, status=400)

    try:
        validar_password(nova, confirmar)

        if nova == atual:
            raise ValueError('A nova palavra-passe tem de ser diferente da atual.')
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    atualizar_password(id_utilizador, nova)
    cache.delete(chave)

    return Response({
        'mensagem': 'Palavra-passe alterada com sucesso.',
                # O token novo mantém a mesma duração do anterior (8 horas ou 14 dias).
        'token': gerar_token(
            obter_utilizador(id_utilizador), lembrar=request.user.lembrar
        ),
    })


# ==============================================================
# RECUPERAÇÃO DE PALAVRA-PASSE
# esqueci_password: recebe o email e envia o link com o token.
# redefinir_password: recebe o token e a nova palavra-passe.
# ==============================================================

logger = logging.getLogger(__name__)

MAX_PEDIDOS_RESET = 3          # pedidos por email (e por IP+email) em 15 minutos
MAX_PEDIDOS_RESET_IP = 10      # pedidos por IP, com qualquer email

MENSAGEM_ESQUECI = (
    'Se o email estiver registado, vais receber as instruções '
    'para definir uma nova palavra-passe.'
)


def _enviar_email_reset(utilizador):
    link = f"{settings.SITE_URL.rstrip('/')}/redefinir-password/{gerar_token_reset(utilizador)}/"
    texto = (
        f'Olá, {utilizador[1]}.\n\n'
        'Recebemos um pedido para redefinir a palavra-passe da tua conta '
        'no Laboratório Catarina Domingos.\n\n'
        f'Para escolheres uma nova palavra-passe abre este link (válido durante 30 minutos):\n{link}\n\n'
        'Se não foste tu a pedir, ignora este email. A tua palavra-passe não muda.\n'
    )
    send_mail(
        'Recuperar palavra-passe | Laboratório Catarina Domingos',
        texto, None, [utilizador[2]], fail_silently=False
    )


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def esqueci_password(request):
    """Pede o email de recuperação. A resposta é sempre a mesma, exista ou não
    o email, para ninguém descobrir que emails estão registados."""
    email = limpar(_dados(request).get('email'))

    try:
        validar_email(email)
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    ip = ip_do_cliente(request)
    chaves = (
        (f'reset:{ip}:{email.lower()}', MAX_PEDIDOS_RESET),
        (f'reset:email:{email.lower()}', MAX_PEDIDOS_RESET),
        (f'reset:{ip}', MAX_PEDIDOS_RESET_IP),
    )
    if any(cache.get(chave, 0) >= maximo for chave, maximo in chaves):
        return Response({'erro': MENSAGEM_BLOQUEIO}, status=429)
    for chave, _ in chaves:
        cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
        cache.incr(chave)

    utilizador = obter_utilizador_por_email(email)
    if utilizador and utilizador[7] in ESTADOS_AUTORIZADOS:
        try:
            _enviar_email_reset(utilizador)
        except Exception:
            # Não se diz ao visitante que falhou (revelava que o email existe).
            logger.exception('Falha ao enviar o email de recuperação.')

    return Response({'mensagem': MENSAGEM_ESQUECI})


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def redefinir_password(request):
    """Define a nova palavra-passe a partir do link enviado por email."""
    dados = _dados(request)
    token = dados.get('token')

    utilizador = utilizador_do_token_reset(token) if isinstance(token, str) else None
    if utilizador is None:
        return Response(
            {'erro': 'O link é inválido ou já expirou. Pede um novo.'}, status=400
        )

    password = dados.get('password') or ''
    confirmar = dados.get('confirmar_password') or ''

    try:
        validar_password(password, confirmar)
        if check_password(password, utilizador[3] or ''):
            raise ValueError('A nova palavra-passe tem de ser diferente da atual.')
    except ValueError as erro:
        return Response({'erro': str(erro)}, status=400)

    # Ao mudar o hash, o link usado e todos os tokens de login antigos deixam de servir.
    atualizar_password(utilizador[0], password)

    return Response({'mensagem': 'Palavra-passe alterada com sucesso.'})