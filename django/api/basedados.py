"""Todo o acesso à base de dados (SQL) do projeto, num só ficheiro."""
import os
import re
import secrets
import string
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone


# ==============================================================
# CATEGORIA_NOTIFICACAO
# ==============================================================

def listar_categorias():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM categoria_notificacao
        """)
        return cursor.fetchall()


def inserir_categoria(descricao):
    if len(descricao) > 50:
        raise ValueError("A descrição não pode ultrapassar 50 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO categoria_notificacao (descricao)
            VALUES (%s)
        """, [descricao])


def atualizar_categoria(id, descricao):
    if len(descricao) > 50:
        raise ValueError("A descrição não pode ultrapassar 50 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE categoria_notificacao
            SET descricao = %s
            WHERE id = %s
        """, [descricao, id])


def eliminar_categoria(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM categoria_notificacao
            WHERE id = %s
        """, [id])


# ==============================================================
# CLIENTE
# ==============================================================

def listar_clientes():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, nif, telefone, data_aprovacao, id_utilizador
            FROM cliente
            ORDER BY id
        """)
        return cursor.fetchall()

def listar_clientes_ativos_com_moradas():
    """Clientes com a conta Ativa e as moradas da sua ficha, para o modal
    "Criar encomenda": [{'id', 'nome', 'moradas': [{'id', 'morada'}]}]."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT c.id, c.nome, m.id, m.morada
            FROM cliente c
            JOIN utilizador u ON u.id = c.id_utilizador
            JOIN estado e ON e.id = u.id_estado
            LEFT JOIN morada m ON m.id_cliente = c.id
            WHERE LOWER(e.descricao) = 'ativo'
            ORDER BY c.nome, c.id, m.id
        """)
        linhas = cursor.fetchall()

    clientes = {}
    for id_cliente, nome, id_morada, morada in linhas:
        cliente = clientes.setdefault(
            id_cliente, {'id': id_cliente, 'nome': nome, 'moradas': []}
        )
        if id_morada is not None:
            cliente['moradas'].append({'id': id_morada, 'morada': morada})

    return list(clientes.values())


def obter_cliente(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, nif, telefone, data_aprovacao, id_utilizador
            FROM cliente
            WHERE id = %s
        """, [id])
        return cursor.fetchone()

def inserir_cliente(nome, nif, telefone, data_aprovacao, id_utilizador):
    if len(nome) > 120:
        raise ValueError("O nome não pode ultrapassar 120 caracteres.")

    if len(nif) != 9:
        raise ValueError("O NIF deve ter exatamente 9 caracteres.")

    if telefone and len(telefone) > 20:
        raise ValueError("O telefone não pode ultrapassar 20 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO cliente
                (nome, nif, telefone, data_aprovacao, id_utilizador)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
        """, [nome, nif, telefone, data_aprovacao, id_utilizador])

        resultado = cursor.fetchone()

        return resultado[0]

def obter_ou_criar_cliente_nao_registado(nome, nif, telefone):
    """Cliente de uma encomenda feita para quem não tem conta: fica na tabela
    cliente sem data de aprovação nem utilizador (não é um utilizador).
    O NIF é opcional. Se já houver um cliente não registado com o mesmo NIF,
    a encomenda fica nesse mesmo cliente (mesmo id); sem NIF cria-se sempre
    um novo. O NIF de um cliente com conta não pode ser usado aqui.
    Devolve o id do cliente."""
    nome = (nome or '').strip()
    nif = (nif or '').strip() or None
    telefone = (telefone or '').strip() or None

    if not nome:
        raise ValueError("Indica o nome do cliente não registado.")
    if len(nome) > 120:
        raise ValueError("O nome não pode ultrapassar 120 caracteres.")
    if nif is not None and not (len(nif) == 9 and nif.isdigit()):
        raise ValueError("O NIF do cliente não registado deve ter 9 algarismos.")
    if telefone and len(telefone) > 20:
        raise ValueError("O telefone não pode ultrapassar 20 caracteres.")

    with connection.cursor() as cursor:
        if nif is not None:
            cursor.execute("""
                SELECT id, id_utilizador
                FROM cliente
                WHERE nif = %s
                ORDER BY (id_utilizador IS NOT NULL) DESC, id
                LIMIT 1
            """, [nif])
            existente = cursor.fetchone()
            if existente:
                if existente[1] is not None:
                    raise ValueError(
                        "Já existe um cliente registado com este NIF: escolhe-o na lista de clientes."
                    )
                # Mesmo NIF de um cliente não registado: usa-se o mesmo id.
                return existente[0]

        cursor.execute("""
            INSERT INTO cliente
                (nome, nif, telefone, data_aprovacao, id_utilizador)
            VALUES (%s, %s, %s, NULL, NULL)
            RETURNING id
        """, [nome, nif, telefone])
        return cursor.fetchone()[0]


def atualizar_cliente(id, nome, nif, telefone, data_aprovacao, id_utilizador):
    if len(nome) > 120:
        raise ValueError("O nome não pode ultrapassar 120 caracteres.")

    if len(nif) != 9:
        raise ValueError("O NIF deve ter exatamente 9 caracteres.")

    if telefone and len(telefone) > 20:
        raise ValueError("O telefone não pode ultrapassar 20 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE cliente
            SET nome = %s,
                nif = %s,
                telefone = %s,
                data_aprovacao = %s,
                id_utilizador = %s
            WHERE id = %s
        """, [nome, nif, telefone, data_aprovacao, id_utilizador, id])

        return cursor.rowcount

def eliminar_cliente(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM cliente
            WHERE id = %s
        """, [id])

        return cursor.rowcount


# ==============================================================
# ENCOMENDA
# ==============================================================

def listar_encomendas():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, cliente_nome_avulso, morada_avulsa,
                   medico_nome, paciente_idade, observacoes_cliente,
                   motivo_standby, data_criacao, data_aceitacao,
                   prazo_dias_uteis, data_limite, data_finalizacao,
                   id_cliente, id_paciente, id_criado_por,
                   id_aceite_por, id_estado, id_encomenda_origem
            FROM encomenda
            ORDER BY data_criacao DESC
        """)
        return cursor.fetchall()


def obter_encomenda(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, cliente_nome_avulso, morada_avulsa,
                   medico_nome, paciente_idade, observacoes_cliente,
                   motivo_standby, data_criacao, data_aceitacao,
                   prazo_dias_uteis, data_limite, data_finalizacao,
                   id_cliente, id_paciente, id_criado_por,
                   id_aceite_por, id_estado, id_encomenda_origem
            FROM encomenda
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


# Fases de uma encomenda (as mesmas da página de detalhe).
FASES_ENCOMENDA = {
    'avaliacao': 'Avaliação',
    'producao': 'Em produção',
    'entrega': 'Entrega',
    'recusada': 'Recusada',
}

# Calcula a fase pela encomenda e pelos seus trabalhos:
# recusada -> Recusada; ainda não aprovada -> Avaliação;
# entregue/concluída ou todos os trabalhos concluídos -> Entrega;
# caso contrário -> Em produção.
SQL_FASE_ENCOMENDA = """
    CASE
        WHEN LOWER(COALESCE(es.descricao, '')) LIKE 'recus%%'
          OR LOWER(COALESCE(es.descricao, '')) LIKE 'cancel%%'
            THEN 'recusada'
        WHEN en.data_aceitacao IS NULL THEN 'avaliacao'
        WHEN LOWER(COALESCE(es.descricao, '')) LIKE '%%entreg%%'
          OR LOWER(COALESCE(es.descricao, '')) LIKE '%%conclu%%'
          OR (COUNT(pt.id) > 0 AND COUNT(pt.id) = COUNT(pt.id) FILTER (
                  WHERE LOWER(COALESCE(ept.descricao, '')) LIKE '%%conclu%%'
                     OR LOWER(COALESCE(ept.descricao, '')) LIKE '%%entreg%%'))
            THEN 'entrega'
        ELSE 'producao'
    END
"""


def obter_fase_encomenda(id_encomenda):
    """Fase atual da encomenda ('avaliacao', 'producao', 'entrega' ou
    'recusada'), calculada como na lista e no detalhe. None se não existir."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT """ + SQL_FASE_ENCOMENDA + """
            FROM encomenda en
            LEFT JOIN estado es ON es.id = en.id_estado
            LEFT JOIN pedido_trabalho pt ON pt.id_encomenda = en.id
            LEFT JOIN estado ept ON ept.id = pt.id_estado
            WHERE en.id = %s
            GROUP BY en.id, es.descricao
        """, [id_encomenda])
        linha = cursor.fetchone()
    return linha[0] if linha else None


def listar_encomendas_painel(pesquisa='', fase=None):
    """Encomendas para a lista do site: referência, cliente, fase (Avaliação,
    Em produção ou Entrega), tipos de trabalho, nº de peças e prazo.
    Filtra pelo texto (cliente, tipo ou referência) e/ou pela fase."""
    padrao = f'%{pesquisa}%'
    if fase not in FASES_ENCOMENDA:
        fase = None

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT t.id, t.referencia, t.cliente, t.fase,
                   t.tipos, t.pecas, t.data_limite
            FROM (
                SELECT en.id,
                       'ENC-' || LPAD(en.id::text, 3, '0') AS referencia,
                       COALESCE(c.nome, en.cliente_nome_avulso, '') AS cliente,
                       """ + SQL_FASE_ENCOMENDA + """ AS fase,
                       COALESCE(
                           STRING_AGG(DISTINCT tt.descricao, ', '), ''
                       ) AS tipos,
                       COUNT(pt.id) AS pecas,
                       en.data_limite,
                       en.data_criacao
                FROM encomenda en
                LEFT JOIN cliente c ON c.id = en.id_cliente
                LEFT JOIN estado es ON es.id = en.id_estado
                LEFT JOIN pedido_trabalho pt ON pt.id_encomenda = en.id
                LEFT JOIN estado ept ON ept.id = pt.id_estado
                LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
                -- Só as aprovadas; as que esperam aprovação estão em Pedidos.
                WHERE en.data_aceitacao IS NOT NULL
                GROUP BY en.id, c.nome, es.descricao
            ) t
            WHERE (%s IS NULL OR t.fase = %s)
              AND (t.referencia ILIKE %s
                   OR t.cliente ILIKE %s
                   OR t.tipos ILIKE %s)
            ORDER BY t.data_criacao DESC, t.id DESC
        """, [fase, fase, padrao, padrao, padrao])
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'referencia': linha[1],
            'cliente': linha[2],
            'fase': linha[3],
            'estado': FASES_ENCOMENDA.get(linha[3], ''),
            'tipos': linha[4],
            'pecas': linha[5],
            'data_limite': linha[6],
        }
        for linha in linhas
    ]


def contar_encomendas():
    """Nº de encomendas aprovadas (as que aparecem na lista)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM encomenda WHERE data_aceitacao IS NOT NULL")
        return cursor.fetchone()[0]


def listar_estados_das_encomendas():
    """Opções do filtro da lista de encomendas: as fases Em produção e Entrega
    (as que estão em Avaliação ainda não aparecem na lista; estão em Pedidos)."""
    return [
        {'id': chave, 'descricao': FASES_ENCOMENDA[chave]}
        for chave in ('producao', 'entrega')
    ]


def inserir_encomenda(
    cliente_nome_avulso, morada_avulsa, medico_nome,
    paciente_idade, observacoes_cliente, motivo_standby,
    data_aceitacao, prazo_dias_uteis, data_limite,
    data_finalizacao, id_cliente, id_paciente,
    id_criado_por, id_aceite_por, id_estado,
    id_encomenda_origem
):
    if cliente_nome_avulso and len(cliente_nome_avulso) > 120:
        raise ValueError("O nome do cliente não pode ultrapassar 120 caracteres.")

    if morada_avulsa and len(morada_avulsa) > 255:
        raise ValueError("A morada não pode ultrapassar 255 caracteres.")

    if len(medico_nome) > 120:
        raise ValueError("O nome do médico não pode ultrapassar 120 caracteres.")

    if not 0 <= paciente_idade <= 32767:
        raise ValueError("A idade do paciente está fora dos limites permitidos.")

    if prazo_dias_uteis is not None and not 0 <= prazo_dias_uteis <= 32767:
        raise ValueError("O prazo está fora dos limites permitidos.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO encomenda (
                cliente_nome_avulso, morada_avulsa, medico_nome,
                paciente_idade, observacoes_cliente, motivo_standby,
                data_aceitacao, prazo_dias_uteis, data_limite,
                data_finalizacao, id_cliente, id_paciente,
                id_criado_por, id_aceite_por, id_estado,
                id_encomenda_origem
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s
            )
        """, [
            cliente_nome_avulso, morada_avulsa, medico_nome,
            paciente_idade, observacoes_cliente, motivo_standby,
            data_aceitacao, prazo_dias_uteis, data_limite,
            data_finalizacao, id_cliente, id_paciente,
            id_criado_por, id_aceite_por, id_estado,
            id_encomenda_origem
        ])


def atualizar_encomenda(
    id, cliente_nome_avulso, morada_avulsa, medico_nome,
    paciente_idade, observacoes_cliente, motivo_standby,
    data_aceitacao, prazo_dias_uteis, data_limite,
    data_finalizacao, id_cliente, id_paciente,
    id_criado_por, id_aceite_por, id_estado,
    id_encomenda_origem
):
    if cliente_nome_avulso and len(cliente_nome_avulso) > 120:
        raise ValueError("O nome do cliente não pode ultrapassar 120 caracteres.")

    if morada_avulsa and len(morada_avulsa) > 255:
        raise ValueError("A morada não pode ultrapassar 255 caracteres.")

    if len(medico_nome) > 120:
        raise ValueError("O nome do médico não pode ultrapassar 120 caracteres.")

    if not 0 <= paciente_idade <= 32767:
        raise ValueError("A idade do paciente está fora dos limites permitidos.")

    if prazo_dias_uteis is not None and not 0 <= prazo_dias_uteis <= 32767:
        raise ValueError("O prazo está fora dos limites permitidos.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE encomenda
            SET cliente_nome_avulso = %s,
                morada_avulsa = %s,
                medico_nome = %s,
                paciente_idade = %s,
                observacoes_cliente = %s,
                motivo_standby = %s,
                data_aceitacao = %s,
                prazo_dias_uteis = %s,
                data_limite = %s,
                data_finalizacao = %s,
                id_cliente = %s,
                id_paciente = %s,
                id_criado_por = %s,
                id_aceite_por = %s,
                id_estado = %s,
                id_encomenda_origem = %s
            WHERE id = %s
        """, [
            cliente_nome_avulso, morada_avulsa, medico_nome,
            paciente_idade, observacoes_cliente, motivo_standby,
            data_aceitacao, prazo_dias_uteis, data_limite,
            data_finalizacao, id_cliente, id_paciente,
            id_criado_por, id_aceite_por, id_estado,
            id_encomenda_origem, id
        ])

def eliminar_encomenda(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM encomenda
            WHERE id = %s
        """, [id])

def criar_encomenda(
    id_criador, id_cliente, cliente_nome_avulso,
    morada_avulsa, medico_nome, paciente_identificador,
    paciente_sexo, paciente_idade, observacoes
):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_criar_encomenda(
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """, [
            id_criador,
            id_cliente,
            cliente_nome_avulso,
            morada_avulsa,
            medico_nome,
            paciente_identificador,
            paciente_sexo,
            paciente_idade,
            observacoes,
            None
        ])

        resultado = cursor.fetchone()
        return resultado[0]


# ==============================================================
# ESTADO
# ==============================================================

def listar_estados():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM estado
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_estado(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM estado
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_estado(descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO estado (descricao)
            VALUES (%s)
        """, [descricao])


def atualizar_estado(id, descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE estado
            SET descricao = %s
            WHERE id = %s
        """, [descricao, id])


def eliminar_estado(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM estado
            WHERE id = %s
        """, [id])


# ==============================================================
# ETAPA
# ==============================================================

def listar_etapas():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, designacao, ordem, e_administrativa,
                   limite_cancelamento, id_tipo_trabalho
            FROM etapa
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_etapa(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, designacao, ordem, e_administrativa,
                   limite_cancelamento, id_tipo_trabalho
            FROM etapa
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_etapa(
    designacao, ordem, e_administrativa,
    limite_cancelamento, id_tipo_trabalho
):
    if len(designacao) > 100:
        raise ValueError("A designação não pode ultrapassar 100 caracteres.")

    if ordem is not None and not -32768 <= ordem <= 32767:
        raise ValueError("A ordem está fora dos limites permitidos.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO etapa (
                designacao, ordem, e_administrativa,
                limite_cancelamento, id_tipo_trabalho
            )
            VALUES (%s, %s, %s, %s, %s)
        """, [
            designacao, ordem, e_administrativa,
            limite_cancelamento, id_tipo_trabalho
        ])


def atualizar_etapa(
    id, designacao, ordem, e_administrativa,
    limite_cancelamento, id_tipo_trabalho
):
    if len(designacao) > 100:
        raise ValueError("A designação não pode ultrapassar 100 caracteres.")

    if ordem is not None and not -32768 <= ordem <= 32767:
        raise ValueError("A ordem está fora dos limites permitidos.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE etapa
            SET designacao = %s,
                ordem = %s,
                e_administrativa = %s,
                limite_cancelamento = %s,
                id_tipo_trabalho = %s
            WHERE id = %s
        """, [
            designacao, ordem, e_administrativa,
            limite_cancelamento, id_tipo_trabalho, id
        ])


def eliminar_etapa(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM etapa
            WHERE id = %s
        """, [id])


# ==============================================================
# EXECUCAO_ETAPA
# ==============================================================

def listar_execucoes_etapa():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, data_inicio, data_fim,
                   id_pedido_trabalho, id_etapa, id_colaborador
            FROM execucao_etapa
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_execucao_etapa(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, data_inicio, data_fim,
                   id_pedido_trabalho, id_etapa, id_colaborador
            FROM execucao_etapa
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_execucao_etapa(
    data_inicio, data_fim, id_pedido_trabalho,
    id_etapa, id_colaborador
):
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO execucao_etapa (
                data_inicio, data_fim, id_pedido_trabalho,
                id_etapa, id_colaborador
            )
            VALUES (%s, %s, %s, %s, %s)
        """, [
            data_inicio, data_fim, id_pedido_trabalho,
            id_etapa, id_colaborador
        ])


def atualizar_execucao_etapa(
    id, data_inicio, data_fim, id_pedido_trabalho,
    id_etapa, id_colaborador
):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE execucao_etapa
            SET data_inicio = %s,
                data_fim = %s,
                id_pedido_trabalho = %s,
                id_etapa = %s,
                id_colaborador = %s
            WHERE id = %s
        """, [
            data_inicio, data_fim, id_pedido_trabalho,
            id_etapa, id_colaborador, id
        ])


def eliminar_execucao_etapa(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM execucao_etapa
            WHERE id = %s
        """, [id])


def encaminhar_etapa(
    id_execucao, id_utilizador, id_proxima_etapa,
    id_proximo_colaborador, nota, nota_visivel_cliente
):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_encaminhar_etapa(%s, %s, %s, %s, %s, %s, %s)
        """, [
            id_execucao,
            id_utilizador,
            id_proxima_etapa,
            id_proximo_colaborador,
            nota,
            nota_visivel_cliente,
            None
        ])

        resultado = cursor.fetchone()
        return resultado[0]


# ==============================================================
# FICHEIRO
# ==============================================================

def listar_ficheiros():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, caminho, versao, visivel_cliente, data,
                   id_encomenda, id_nota, id_enviado_por,
                   id_tipo_ficheiro, id_estado
            FROM ficheiro
            ORDER BY data DESC
        """)
        return cursor.fetchall()


def obter_ficheiro(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, caminho, versao, visivel_cliente, data,
                   id_encomenda, id_nota, id_enviado_por,
                   id_tipo_ficheiro, id_estado
            FROM ficheiro
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_ficheiro(
    caminho, versao, visivel_cliente, id_encomenda,
    id_nota, id_enviado_por, id_tipo_ficheiro, id_estado
):
    if len(caminho) > 500:
        raise ValueError("O caminho não pode ultrapassar 500 caracteres.")

    if not 0 <= versao <= 32767:
        raise ValueError("Versão inválida.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO ficheiro (
                caminho, versao, visivel_cliente,
                id_encomenda, id_nota, id_enviado_por,
                id_tipo_ficheiro, id_estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, [
            caminho, versao, visivel_cliente,
            id_encomenda, id_nota, id_enviado_por,
            id_tipo_ficheiro, id_estado
        ])


def atualizar_ficheiro(
    id, caminho, versao, visivel_cliente, id_encomenda,
    id_nota, id_enviado_por, id_tipo_ficheiro, id_estado
):
    if len(caminho) > 500:
        raise ValueError("O caminho não pode ultrapassar 500 caracteres.")

    if not 0 <= versao <= 32767:
        raise ValueError("Versão inválida.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE ficheiro
            SET caminho = %s,
                versao = %s,
                visivel_cliente = %s,
                id_encomenda = %s,
                id_nota = %s,
                id_enviado_por = %s,
                id_tipo_ficheiro = %s,
                id_estado = %s
            WHERE id = %s
        """, [
            caminho, versao, visivel_cliente,
            id_encomenda, id_nota, id_enviado_por,
            id_tipo_ficheiro, id_estado, id
        ])


def eliminar_ficheiro(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM ficheiro
            WHERE id = %s
        """, [id])


# ==============================================================
# MATERIAL
# ==============================================================

def listar_materiais():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, ativo
            FROM material
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_material(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, ativo
            FROM material
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_material(nome, ativo):
    if len(nome) > 80:
        raise ValueError("O nome não pode ultrapassar 80 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO material (nome, ativo)
            VALUES (%s, %s)
        """, [nome, ativo])


def atualizar_material(id, nome, ativo):
    if len(nome) > 80:
        raise ValueError("O nome não pode ultrapassar 80 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE material
            SET nome = %s,
                ativo = %s
            WHERE id = %s
        """, [nome, ativo, id])


def eliminar_material(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM material
            WHERE id = %s
        """, [id])


# ==============================================================
# MORADA
# ==============================================================

def listar_moradas():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome_clinica, morada, id_cliente
            FROM morada
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_morada(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome_clinica, morada, id_cliente
            FROM morada
            WHERE id = %s
        """, [id])
        return cursor.fetchone()



def inserir_morada(nome_clinica, morada, id_cliente):
    if len(nome_clinica) > 120:
        raise ValueError("O nome da clínica não pode ultrapassar 120 caracteres.")

    if len(morada) > 255:
        raise ValueError("A morada não pode ultrapassar 255 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO morada (nome_clinica, morada, id_cliente)
            VALUES (%s, %s, %s)
            RETURNING id
        """, [nome_clinica, morada, id_cliente])

        resultado = cursor.fetchone()

        return resultado[0]



def atualizar_morada(id, nome_clinica, morada, id_cliente):
    if len(nome_clinica) > 120:
        raise ValueError("O nome da clínica não pode ultrapassar 120 caracteres.")

    if len(morada) > 255:
        raise ValueError("A morada não pode ultrapassar 255 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE morada
            SET nome_clinica = %s,
                morada = %s,
                id_cliente = %s
            WHERE id = %s
        """, [nome_clinica, morada, id_cliente, id])

        return cursor.rowcount


def eliminar_morada(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM morada
            WHERE id = %s
        """, [id])

        return cursor.rowcount


# ==============================================================
# MOTIVO_SOLICITACAO
# ==============================================================

def listar_motivos_solicitacao():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, id_tipo_solicitacao
            FROM motivo_solicitacao
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_motivo_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, id_tipo_solicitacao
            FROM motivo_solicitacao
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_motivo_solicitacao(descricao, id_tipo_solicitacao):
    if len(descricao) > 80:
        raise ValueError("A descrição não pode ultrapassar 80 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO motivo_solicitacao (descricao, id_tipo_solicitacao)
            VALUES (%s, %s)
        """, [descricao, id_tipo_solicitacao])


def atualizar_motivo_solicitacao(id, descricao, id_tipo_solicitacao):
    if len(descricao) > 80:
        raise ValueError("A descrição não pode ultrapassar 80 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE motivo_solicitacao
            SET descricao = %s,
                id_tipo_solicitacao = %s
            WHERE id = %s
        """, [descricao, id_tipo_solicitacao, id])


def eliminar_motivo_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM motivo_solicitacao
            WHERE id = %s
        """, [id])


# ==============================================================
# NOTA
# ==============================================================

def listar_notas():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, texto, visivel_cliente, data,
                   id_encomenda, id_execucao_etapa, id_autor
            FROM nota
            ORDER BY data DESC
        """)
        return cursor.fetchall()


def obter_nota(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, texto, visivel_cliente, data,
                   id_encomenda, id_execucao_etapa, id_autor
            FROM nota
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_nota(texto, visivel_cliente, id_encomenda,
                 id_execucao_etapa, id_autor):
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO nota (
                texto, visivel_cliente, id_encomenda,
                id_execucao_etapa, id_autor
            )
            VALUES (%s, %s, %s, %s, %s)
        """, [texto, visivel_cliente, id_encomenda,
              id_execucao_etapa, id_autor])


def atualizar_nota(id, texto, visivel_cliente, id_encomenda,
                   id_execucao_etapa, id_autor):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE nota
            SET texto = %s,
                visivel_cliente = %s,
                id_encomenda = %s,
                id_execucao_etapa = %s,
                id_autor = %s
            WHERE id = %s
        """, [texto, visivel_cliente, id_encomenda,
              id_execucao_etapa, id_autor, id])


def eliminar_nota(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM nota
            WHERE id = %s
        """, [id])


# ==============================================================
# NOTIFICACAO
# ==============================================================

def listar_notificacoes():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, titulo, descricao, lida, data,
                   id_utilizador, id_encomenda, id_categoria
            FROM notificacao
            ORDER BY data DESC
        """)
        return cursor.fetchall()


def obter_notificacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, titulo, descricao, lida, data,
                   id_utilizador, id_encomenda, id_categoria
            FROM notificacao
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_notificacao(titulo, descricao, lida, id_utilizador,
                        id_encomenda, id_categoria):
    if len(titulo) > 150:
        raise ValueError("O título não pode ultrapassar 150 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO notificacao (
                titulo, descricao, lida, id_utilizador,
                id_encomenda, id_categoria
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, [titulo, descricao, lida, id_utilizador,
              id_encomenda, id_categoria])


def atualizar_notificacao(id, titulo, descricao, lida, id_utilizador,
                          id_encomenda, id_categoria):
    if len(titulo) > 150:
        raise ValueError("O título não pode ultrapassar 150 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE notificacao
            SET titulo = %s,
                descricao = %s,
                lida = %s,
                id_utilizador = %s,
                id_encomenda = %s,
                id_categoria = %s
            WHERE id = %s
        """, [titulo, descricao, lida, id_utilizador,
              id_encomenda, id_categoria, id])


def eliminar_notificacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM notificacao
            WHERE id = %s
        """, [id])


# ==============================================================
# PACIENTE
# ==============================================================

def listar_pacientes():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, identificador, sexo
            FROM paciente
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_paciente(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, identificador, sexo
            FROM paciente
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_paciente(identificador, sexo):
    if len(identificador) > 60:
        raise ValueError("O identificador não pode ultrapassar 60 caracteres.")

    if len(sexo) > 1:
        raise ValueError("O sexo só pode ter 1 carácter.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO paciente (identificador, sexo)
            VALUES (%s, %s)
        """, [identificador, sexo])


def atualizar_paciente(id, identificador, sexo):
    if len(identificador) > 60:
        raise ValueError("O identificador não pode ultrapassar 60 caracteres.")

    if len(sexo) > 1:
        raise ValueError("O sexo só pode ter 1 carácter.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE paciente
            SET identificador = %s,
                sexo = %s
            WHERE id = %s
        """, [identificador, sexo, id])


def eliminar_paciente(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM paciente
            WHERE id = %s
        """, [id])

# ==============================================================
# PEDIDO_TRABALHO
# ==============================================================

def listar_pedidos_trabalho():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, e_digital, material_da_clinica, material_desc,
                   material_qtd, material_obs, cor, dentes,
                   data_proxima_consulta, id_encomenda,
                   id_tipo_trabalho, id_estado, id_material
            FROM pedido_trabalho
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_pedido_trabalho(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, e_digital, material_da_clinica, material_desc,
                   material_qtd, material_obs, cor, dentes,
                   data_proxima_consulta, id_encomenda,
                   id_tipo_trabalho, id_estado, id_material
            FROM pedido_trabalho
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_pedido_trabalho(e_digital, material_da_clinica, material_desc,
                            material_qtd, material_obs, cor, dentes,
                            data_proxima_consulta, id_encomenda,
                            id_tipo_trabalho, id_estado, id_material):

    if material_desc is not None and len(material_desc) > 255:
        raise ValueError("A descrição do material não pode ultrapassar 255 caracteres.")

    if material_qtd is not None and len(material_qtd) > 50:
        raise ValueError("A quantidade de material não pode ultrapassar 50 caracteres.")

    if cor is not None and len(cor) > 50:
        raise ValueError("A cor não pode ultrapassar 50 caracteres.")

    if dentes is not None and len(dentes) > 100:
        raise ValueError("A informação dos dentes não pode ultrapassar 100 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO pedido_trabalho (
                e_digital, material_da_clinica, material_desc,
                material_qtd, material_obs, cor, dentes,
                data_proxima_consulta, id_encomenda,
                id_tipo_trabalho, id_estado, id_material
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, [e_digital, material_da_clinica, material_desc,
              material_qtd, material_obs, cor, dentes,
              data_proxima_consulta, id_encomenda,
              id_tipo_trabalho, id_estado, id_material])


def atualizar_pedido_trabalho(id, e_digital, material_da_clinica,
                              material_desc, material_qtd, material_obs,
                              cor, dentes, data_proxima_consulta,
                              id_encomenda, id_tipo_trabalho,
                              id_estado, id_material):

    if material_desc is not None and len(material_desc) > 255:
        raise ValueError("A descrição do material não pode ultrapassar 255 caracteres.")

    if material_qtd is not None and len(material_qtd) > 50:
        raise ValueError("A quantidade de material não pode ultrapassar 50 caracteres.")

    if cor is not None and len(cor) > 50:
        raise ValueError("A cor não pode ultrapassar 50 caracteres.")

    if dentes is not None and len(dentes) > 100:
        raise ValueError("A informação dos dentes não pode ultrapassar 100 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE pedido_trabalho
            SET e_digital = %s,
                material_da_clinica = %s,
                material_desc = %s,
                material_qtd = %s,
                material_obs = %s,
                cor = %s,
                dentes = %s,
                data_proxima_consulta = %s,
                id_encomenda = %s,
                id_tipo_trabalho = %s,
                id_estado = %s,
                id_material = %s
            WHERE id = %s
        """, [e_digital, material_da_clinica, material_desc,
              material_qtd, material_obs, cor, dentes,
              data_proxima_consulta, id_encomenda,
              id_tipo_trabalho, id_estado, id_material, id])


def eliminar_pedido_trabalho(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM pedido_trabalho
            WHERE id = %s
        """, [id])

def listar_pedidos_trabalho_cliente(id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id, pt.e_digital, pt.material_da_clinica,
                   pt.material_desc, pt.material_qtd, pt.material_obs,
                   pt.cor, pt.dentes, pt.data_proxima_consulta,
                   pt.id_encomenda, pt.id_tipo_trabalho,
                   pt.id_estado, pt.id_material
            FROM pedido_trabalho pt
            INNER JOIN encomenda e ON e.id = pt.id_encomenda
            INNER JOIN cliente c ON c.id = e.id_cliente
            WHERE c.id_utilizador = %s
            ORDER BY pt.id
        """, [id_utilizador])

        return cursor.fetchall()


def obter_pedido_trabalho_cliente(id, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id, pt.e_digital, pt.material_da_clinica,
                   pt.material_desc, pt.material_qtd, pt.material_obs,
                   pt.cor, pt.dentes, pt.data_proxima_consulta,
                   pt.id_encomenda, pt.id_tipo_trabalho,
                   pt.id_estado, pt.id_material
            FROM pedido_trabalho pt
            INNER JOIN encomenda e ON e.id = pt.id_encomenda
            INNER JOIN cliente c ON c.id = e.id_cliente
            WHERE pt.id = %s AND c.id_utilizador = %s
        """, [id, id_utilizador])

        return cursor.fetchone()

def assumir_etapa(id_trabalho, id_etapa, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_assumir_etapa(%s, %s, %s, %s)
        """, [id_trabalho, id_etapa, id_utilizador, None])

        resultado = cursor.fetchone()
        return resultado[0]

    return cursor.fetchone()


def obter_trabalho_da_execucao(id_execucao):
    """Id do trabalho (pedido_trabalho) de uma execução de etapa, ou None."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id_pedido_trabalho FROM execucao_etapa WHERE id = %s", [id_execucao]
        )
        linha = cursor.fetchone()
    return linha[0] if linha else None


def colocar_em_prova(id_trabalho, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_colocar_em_prova(%s, %s)
        """, [id_trabalho, id_utilizador])

def finalizar_etapa(id_execucao, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_finalizar_etapa(%s, %s)
        """, [id_execucao, id_utilizador])

def concluir_trabalho(id_trabalho, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_concluir_trabalho(%s, %s)
        """, [id_trabalho, id_utilizador])


# ==============================================================
# SOLICITACAO
# ==============================================================

def listar_solicitacoes():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, data_pedido, data_decisao,
                   id_encomenda, id_solicitante, id_decisor,
                   id_tipo_solicitacao, id_motivo, id_estado
            FROM solicitacao
            ORDER BY data_pedido DESC
        """)
        return cursor.fetchall()


def obter_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, data_pedido, data_decisao,
                   id_encomenda, id_solicitante, id_decisor,
                   id_tipo_solicitacao, id_motivo, id_estado
            FROM solicitacao
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_solicitacao(descricao, data_decisao, id_encomenda,
                        id_solicitante, id_decisor, id_tipo_solicitacao,
                        id_motivo, id_estado):

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO solicitacao (
                descricao, data_decisao, id_encomenda,
                id_solicitante, id_decisor, id_tipo_solicitacao,
                id_motivo, id_estado
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, [descricao, data_decisao, id_encomenda,
              id_solicitante, id_decisor, id_tipo_solicitacao,
              id_motivo, id_estado])


def atualizar_solicitacao(id, descricao, data_decisao, id_encomenda,
                          id_solicitante, id_decisor, id_tipo_solicitacao,
                          id_motivo, id_estado):

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE solicitacao
            SET descricao = %s,
                data_decisao = %s,
                id_encomenda = %s,
                id_solicitante = %s,
                id_decisor = %s,
                id_tipo_solicitacao = %s,
                id_motivo = %s,
                id_estado = %s
            WHERE id = %s
        """, [descricao, data_decisao, id_encomenda,
              id_solicitante, id_decisor, id_tipo_solicitacao,
              id_motivo, id_estado, id])


def eliminar_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM solicitacao
            WHERE id = %s
        """, [id])

def criar_solicitacao(id_encomenda, id_solicitante,
                      id_tipo_solicitacao, id_motivo,
                      descricao, trabalhos):

    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_criar_solicitacao(%s, %s, %s, %s, %s, %s, %s)
        """, [
            id_encomenda,
            id_solicitante,
            id_tipo_solicitacao,
            id_motivo,
            descricao,
            trabalhos,
            None
        ])

        resultado = cursor.fetchone()
        return resultado[0]


def decidir_solicitacao(id_solicitacao, id_decisor, aprovar):

    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_decidir_solicitacao(%s, %s, %s, %s)
        """, [
            id_solicitacao,
            id_decisor,
            aprovar,
            None
        ])

        resultado = cursor.fetchone()
        return resultado[0]

def listar_solicitacoes_cliente(id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, data_pedido, data_decisao,
                   id_encomenda, id_solicitante, id_decisor,
                   id_tipo_solicitacao, id_motivo, id_estado
            FROM solicitacao
            WHERE id_solicitante = %s
            ORDER BY data_pedido DESC
        """, [id_utilizador])

        return cursor.fetchall()


def obter_solicitacao_cliente(id, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, data_pedido, data_decisao,
                   id_encomenda, id_solicitante, id_decisor,
                   id_tipo_solicitacao, id_motivo, id_estado
            FROM solicitacao
            WHERE id = %s AND id_solicitante = %s
        """, [id, id_utilizador])

        return cursor.fetchone()


# ==============================================================
# SOLICITACAO_TRABALHO
# ==============================================================

def listar_solicitacoes_trabalho():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id_solicitacao, id_pedido_trabalho
            FROM solicitacao_trabalho
            ORDER BY id_solicitacao
        """)
        return cursor.fetchall()


def obter_solicitacao_trabalho(id_solicitacao, id_pedido_trabalho):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id_solicitacao, id_pedido_trabalho
            FROM solicitacao_trabalho
            WHERE id_solicitacao = %s
              AND id_pedido_trabalho = %s
        """, [id_solicitacao, id_pedido_trabalho])
        return cursor.fetchone()


def inserir_solicitacao_trabalho(id_solicitacao, id_pedido_trabalho):
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO solicitacao_trabalho (
                id_solicitacao, id_pedido_trabalho
            )
            VALUES (%s, %s)
        """, [id_solicitacao, id_pedido_trabalho])


def atualizar_solicitacao_trabalho(id_solicitacao, id_pedido_trabalho,
                                   novo_id_solicitacao, novo_id_pedido_trabalho):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE solicitacao_trabalho
            SET id_solicitacao = %s,
                id_pedido_trabalho = %s
            WHERE id_solicitacao = %s
              AND id_pedido_trabalho = %s
        """, [novo_id_solicitacao, novo_id_pedido_trabalho,
              id_solicitacao, id_pedido_trabalho])


def eliminar_solicitacao_trabalho(id_solicitacao, id_pedido_trabalho):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM solicitacao_trabalho
            WHERE id_solicitacao = %s
              AND id_pedido_trabalho = %s
        """, [id_solicitacao, id_pedido_trabalho])


# ==============================================================
# TIPO_FICHEIRO
# ==============================================================

def listar_tipos_ficheiro():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_ficheiro
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_tipo_ficheiro(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_ficheiro
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_tipo_ficheiro(descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO tipo_ficheiro (descricao)
            VALUES (%s)
        """, [descricao])


def atualizar_tipo_ficheiro(id, descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE tipo_ficheiro
            SET descricao = %s
            WHERE id = %s
        """, [descricao, id])


def eliminar_tipo_ficheiro(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM tipo_ficheiro
            WHERE id = %s
        """, [id])


# ==============================================================
# TIPO_SOLICITACAO
# ==============================================================

def listar_tipos_solicitacao():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_solicitacao
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_tipo_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_solicitacao
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_tipo_solicitacao(descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO tipo_solicitacao (descricao)
            VALUES (%s)
        """, [descricao])


def atualizar_tipo_solicitacao(id, descricao):
    if len(descricao) > 40:
        raise ValueError("A descrição não pode ultrapassar 40 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE tipo_solicitacao
            SET descricao = %s
            WHERE id = %s
        """, [descricao, id])


def eliminar_tipo_solicitacao(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM tipo_solicitacao
            WHERE id = %s
        """, [id])


# ==============================================================
# TIPO_TRABALHO
# ==============================================================

def listar_tipos_trabalho():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, detalhe, ativo
            FROM tipo_trabalho
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_tipo_trabalho(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao, detalhe, ativo
            FROM tipo_trabalho
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_tipo_trabalho(descricao, detalhe, ativo):
    if len(descricao) > 80:
        raise ValueError("A descrição não pode ultrapassar 80 caracteres.")

    if detalhe is not None and len(detalhe) > 255:
        raise ValueError("O detalhe não pode ultrapassar 255 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO tipo_trabalho (descricao, detalhe, ativo)
            VALUES (%s, %s, %s)
        """, [descricao, detalhe, ativo])


def atualizar_tipo_trabalho(id, descricao, detalhe, ativo):
    if len(descricao) > 80:
        raise ValueError("A descrição não pode ultrapassar 80 caracteres.")

    if detalhe is not None and len(detalhe) > 255:
        raise ValueError("O detalhe não pode ultrapassar 255 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE tipo_trabalho
            SET descricao = %s,
                detalhe = %s,
                ativo = %s
            WHERE id = %s
        """, [descricao, detalhe, ativo, id])


def eliminar_tipo_trabalho(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM tipo_trabalho
            WHERE id = %s
        """, [id])


# ==============================================================
# SERVIÇOS (página Configurações do admin)
# Um serviço é um tipo_trabalho; as etapas são as linhas de etapa
# desse tipo_trabalho, pela ordem do campo "ordem".
# ==============================================================

def listar_servicos_com_etapas(apenas_ativos=False):
    """Serviços com as etapas ordenadas:
    [{'id','descricao','detalhe','ativo','etapas':[{'id','designacao','ordem','e_administrativa'}]}]"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT tt.id, tt.descricao, tt.detalhe, tt.ativo,
                   e.id, e.designacao, e.ordem, e.e_administrativa
            FROM tipo_trabalho tt
            LEFT JOIN etapa e ON e.id_tipo_trabalho = tt.id
            WHERE (%s = FALSE OR tt.ativo IS TRUE)
            ORDER BY tt.id, e.ordem NULLS LAST, e.id
        """, [apenas_ativos])
        linhas = cursor.fetchall()

    servicos = {}
    for (id_servico, descricao, detalhe, ativo,
         id_etapa, designacao, ordem, e_administrativa) in linhas:
        servico = servicos.setdefault(id_servico, {
            'id': id_servico,
            'descricao': descricao,
            'detalhe': detalhe,
            'ativo': bool(ativo),
            'etapas': [],
        })
        if id_etapa is not None:
            servico['etapas'].append({
                'id': id_etapa,
                'designacao': designacao,
                'ordem': ordem,
                'e_administrativa': bool(e_administrativa),
            })
    return list(servicos.values())


def _validar_servico(descricao, detalhe):
    if not descricao:
        raise ValueError("O nome do serviço é obrigatório.")
    if len(descricao) > 80:
        raise ValueError("O nome do serviço não pode ultrapassar 80 caracteres.")
    if detalhe is not None and len(detalhe) > 255:
        raise ValueError("A descrição não pode ultrapassar 255 caracteres.")


def criar_servico(descricao, detalhe):
    """Cria um serviço ativo e devolve o id."""
    _validar_servico(descricao, detalhe)
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO tipo_trabalho (descricao, detalhe, ativo)
            VALUES (%s, %s, TRUE)
            RETURNING id
        """, [descricao, detalhe])
        return cursor.fetchone()[0]


def editar_servico(id, descricao, detalhe, ativo):
    """Altera o serviço. Devolve False se não existir."""
    _validar_servico(descricao, detalhe)
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE tipo_trabalho
            SET descricao = %s, detalhe = %s, ativo = %s
            WHERE id = %s
        """, [descricao, detalhe, ativo, id])
        return cursor.rowcount > 0


def eliminar_servico(id):
    """Apaga o serviço e as suas etapas. Devolve False se não existir.
    Se já tiver sido usado (trabalhos/execuções), a BD recusa (IntegrityError)."""
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM etapa WHERE id_tipo_trabalho = %s", [id])
        cursor.execute("DELETE FROM tipo_trabalho WHERE id = %s", [id])
        return cursor.rowcount > 0


def _validar_etapa(designacao):
    if not designacao:
        raise ValueError("O nome da etapa é obrigatório.")
    if len(designacao) > 100:
        raise ValueError("O nome da etapa não pode ultrapassar 100 caracteres.")


def _renumerar_etapas(cursor, id_tipo_trabalho):
    """Volta a numerar as etapas do serviço 1, 2, 3... sem buracos.
    Passa primeiro por números negativos para nunca haver duas etapas
    com a mesma ordem a meio da operação."""
    cursor.execute("""
        UPDATE etapa e
        SET ordem = -n.nova
        FROM (
            SELECT id, ROW_NUMBER() OVER (ORDER BY ordem NULLS LAST, id) AS nova
            FROM etapa
            WHERE id_tipo_trabalho = %s
        ) n
        WHERE e.id = n.id
    """, [id_tipo_trabalho])
    cursor.execute("""
        UPDATE etapa SET ordem = -ordem
        WHERE id_tipo_trabalho = %s AND ordem < 0
    """, [id_tipo_trabalho])


def adicionar_etapa_servico(id_tipo_trabalho, designacao, e_administrativa):
    """Acrescenta uma etapa no fim do serviço e devolve o id.
    Devolve None se o serviço não existir."""
    _validar_etapa(designacao)
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM tipo_trabalho WHERE id = %s", [id_tipo_trabalho])
        if cursor.fetchone() is None:
            return None
        cursor.execute("""
            INSERT INTO etapa (
                designacao, ordem, e_administrativa,
                limite_cancelamento, id_tipo_trabalho
            )
            VALUES (
                %s,
                (SELECT COALESCE(MAX(ordem), 0) + 1 FROM etapa WHERE id_tipo_trabalho = %s),
                %s, FALSE, %s
            )
            RETURNING id
        """, [designacao, id_tipo_trabalho, e_administrativa, id_tipo_trabalho])
        return cursor.fetchone()[0]


def editar_etapa_servico(id, designacao, e_administrativa):
    """Muda o nome e o tipo (administrativa/produção). Devolve False se não existir."""
    _validar_etapa(designacao)
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE etapa
            SET designacao = %s, e_administrativa = %s
            WHERE id = %s
        """, [designacao, e_administrativa, id])
        return cursor.rowcount > 0


def mover_etapa_servico(id, direcao):
    """Troca a etapa com a anterior ('cima') ou a seguinte ('baixo').
    Devolve False se a etapa não existir."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT id_tipo_trabalho FROM etapa WHERE id = %s", [id])
        linha = cursor.fetchone()
        if linha is None:
            return False
        id_tipo_trabalho = linha[0]
        _renumerar_etapas(cursor, id_tipo_trabalho)

        cursor.execute("SELECT ordem FROM etapa WHERE id = %s", [id])
        ordem = cursor.fetchone()[0]
        vizinha = ordem - 1 if direcao == 'cima' else ordem + 1

        cursor.execute("""
            SELECT id FROM etapa
            WHERE id_tipo_trabalho = %s AND ordem = %s
        """, [id_tipo_trabalho, vizinha])
        outra = cursor.fetchone()
        if outra is None:          # já é a primeira/última
            return True

        # Troca as duas posições (passando por um valor temporário).
        cursor.execute("UPDATE etapa SET ordem = %s WHERE id = %s", [-ordem, id])
        cursor.execute("UPDATE etapa SET ordem = %s WHERE id = %s", [ordem, outra[0]])
        cursor.execute("UPDATE etapa SET ordem = %s WHERE id = %s", [vizinha, id])
        return True


def eliminar_etapa_servico(id):
    """Apaga a etapa e renumera as restantes. Devolve False se não existir.
    Se já tiver execuções, a BD recusa (IntegrityError)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM etapa WHERE id = %s
            RETURNING id_tipo_trabalho
        """, [id])
        linha = cursor.fetchone()
        if linha is None:
            return False
        _renumerar_etapas(cursor, linha[0])
        return True


# ==============================================================
# TIPO_UTILIZADOR
# ==============================================================

def listar_tipos_utilizador():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_utilizador
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_tipo_utilizador(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM tipo_utilizador
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def inserir_tipo_utilizador(descricao):
    if len(descricao) > 30:
        raise ValueError("A descrição não pode ultrapassar 30 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO tipo_utilizador (descricao)
            VALUES (%s)
        """, [descricao])


def atualizar_tipo_utilizador(id, descricao):
    if len(descricao) > 30:
        raise ValueError("A descrição não pode ultrapassar 30 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE tipo_utilizador
            SET descricao = %s
            WHERE id = %s
        """, [descricao, id])


def eliminar_tipo_utilizador(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM tipo_utilizador
            WHERE id = %s
        """, [id])


# ==============================================================
# UTILIZADOR
# ==============================================================

def listar_utilizadores():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, email, password_hash, cargo,
                   data_registo, id_tipo_utilizador, id_estado
            FROM utilizador
            ORDER BY id
        """)
        return cursor.fetchall()


def obter_utilizador(id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, email, password_hash, cargo,
                   data_registo, id_tipo_utilizador, id_estado
            FROM utilizador
            WHERE id = %s
        """, [id])
        return cursor.fetchone()


def obter_utilizador_por_email(email):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, nome, email, password_hash, cargo,
                   data_registo, id_tipo_utilizador, id_estado
            FROM utilizador
            WHERE LOWER(email) = LOWER(%s)
        """, [email])

        return cursor.fetchone()


def inserir_utilizador(nome, email, password, cargo,
                       id_tipo_utilizador, id_estado):

    if len(nome) > 100:
        raise ValueError("O nome não pode ultrapassar 100 caracteres.")

    if len(email) > 150:
        raise ValueError("O email não pode ultrapassar 150 caracteres.")

    if cargo is not None and len(cargo) > 60:
        raise ValueError("O cargo não pode ultrapassar 60 caracteres.")

    # Se não existir palavra-passe, criar uma conta sem password utilizável.
    password_hash = make_password(password)

    if len(password_hash) > 255:
        raise ValueError("A password hash não pode ultrapassar 255 caracteres.")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO utilizador (
                nome, email, password_hash, cargo,
                id_tipo_utilizador, id_estado
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """, [
            nome, email, password_hash, cargo,
            id_tipo_utilizador, id_estado
        ])

        resultado = cursor.fetchone()
        return resultado[0]


def atualizar_utilizador(id, nome, email, password, cargo,
                         id_tipo_utilizador, id_estado):

    if len(nome) > 100:
        raise ValueError("O nome não pode ultrapassar 100 caracteres.")

    if len(email) > 150:
        raise ValueError("O email não pode ultrapassar 150 caracteres.")

    if cargo is not None and len(cargo) > 60:
        raise ValueError("O cargo não pode ultrapassar 60 caracteres.")

    with connection.cursor() as cursor:

        if password:
            password_hash = make_password(password)

            if len(password_hash) > 255:
                raise ValueError("A password hash não pode ultrapassar 255 caracteres.")

            cursor.execute("""
                UPDATE utilizador
                SET nome = %s,
                    email = %s,
                    password_hash = %s,
                    cargo = %s,
                    id_tipo_utilizador = %s,
                    id_estado = %s
                WHERE id = %s
            """, [
                nome, email, password_hash, cargo,
                id_tipo_utilizador, id_estado, id
            ])

        else:
            cursor.execute("""
                UPDATE utilizador
                SET nome = %s,
                    email = %s,
                    cargo = %s,
                    id_tipo_utilizador = %s,
                    id_estado = %s
                WHERE id = %s
            """, [
                nome, email, cargo,
                id_tipo_utilizador, id_estado, id
            ])

        return cursor.rowcount


def eliminar_utilizador(id):

    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM utilizador
            WHERE id = %s
        """, [id])

        return cursor.rowcount


# ==============================================================
# CONSTANTES
# ==============================================================

TIPO_ADMINISTRADOR = 1
TIPO_COLABORADOR = 2
TIPO_CLIENTE = 3

ESTADO_PENDENTE = 1
ESTADO_APROVADO = 2
ESTADO_ATIVO = 12

# Estados em que uma conta pode entrar na aplicação (Aprovado ou Ativo).
ESTADOS_AUTORIZADOS = (ESTADO_APROVADO, ESTADO_ATIVO)

# Estados visíveis na lista de utilizadores do administrador (descrição na tabela estado).
ESTADOS_PAINEL = ('ativo', 'inativo')

MAX_MORADAS = 4


# ==============================================================
# VALIDAÇÕES (levantam ValueError com a mensagem para o utilizador)
# ==============================================================

def limpar(valor):
    return str(valor).strip() if valor is not None else ''


def validar_nome(nome):
    if not nome:
        raise ValueError('O nome é obrigatório.')
    if len(nome) > 100:
        raise ValueError('O nome não pode ultrapassar 100 caracteres.')


def validar_email(email):
    if not email:
        raise ValueError('O email é obrigatório.')
    if len(email) > 150:
        raise ValueError('O email não pode ultrapassar 150 caracteres.')
    try:
        validate_email(email)
    except ValidationError:
        raise ValueError('O email não é válido.')


def validar_nif(nif):
    if not re.fullmatch(r'\d{9}', nif):
        raise ValueError('O NIF deve ter exatamente 9 algarismos.')


def validar_telefone(telefone):
    if not telefone:
        raise ValueError('O telefone é obrigatório.')
    if not re.fullmatch(r'\d{1,20}', telefone):
        raise ValueError('O telefone deve ter apenas algarismos (máximo 20).')


def validar_password(password, confirmar):
    if len(password) < 8:
        raise ValueError('A palavra-passe deve ter pelo menos 8 caracteres.')
    if password != confirmar:
        raise ValueError('As palavras-passe não coincidem.')


def validar_moradas(moradas):
    """Devolve a lista de moradas limpa (sem vazias) e validada."""
    if not isinstance(moradas, list):
        raise ValueError('As moradas têm de ser enviadas como lista.')

    limpas = [limpar(m) for m in moradas if limpar(m)]

    if not limpas:
        raise ValueError('Indica pelo menos uma morada.')
    if len(limpas) > MAX_MORADAS:
        raise ValueError(f'Não podes indicar mais de {MAX_MORADAS} moradas.')
    if any(len(m) > 255 for m in limpas):
        raise ValueError('Cada morada não pode ultrapassar 255 caracteres.')

    return limpas


# ==============================================================
# CLIENTES: NIF
# ==============================================================

def nif_existe(nif):
    """True se o NIF já é de um cliente com conta. Os clientes não registados
    (sem utilizador) podem repetir NIFs e não contam."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM cliente WHERE nif = %s AND id_utilizador IS NOT NULL LIMIT 1",
            [nif]
        )
        return cursor.fetchone() is not None


# ==============================================================
# ENCOMENDAS E TRABALHOS: procedimentos da BD (CALL sp_...)
# ==============================================================

def recusar_encomenda(id_encomenda, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_recusar_encomenda(%s, %s)
        """, [id_encomenda, id_utilizador])


def entregar_encomenda(id_encomenda, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_entregar_encomenda(%s, %s)
        """, [id_encomenda, id_utilizador])


def autorizar_encomenda(id_encomenda, id_utilizador, prazo_dias_uteis):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_aceitar_encomenda(%s, %s, %s)
        """, [id_encomenda, id_utilizador, prazo_dias_uteis])


# Prazo de uma encomenda: 5 dias úteis contados a partir do dia em que foi criada.
PRAZO_ENCOMENDA_DIAS_UTEIS = 5


def somar_dias_uteis(data, dias):
    """Soma dias úteis (segunda a sexta) a uma data. Não conta feriados."""
    while dias > 0:
        data += timedelta(days=1)
        if data.weekday() < 5:
            dias -= 1
    return data


def aprovar_encomenda(id_encomenda, id_admin, prazo_dias_uteis=PRAZO_ENCOMENDA_DIAS_UTEIS):
    """Aprova a encomenda (passa a avaliação e segue para produção) com o
    sp_aceitar_encomenda e fixa o prazo a contar da data de criação.
    Devolve a data limite. Chamar dentro de transaction.atomic()."""
    autorizar_encomenda(id_encomenda, id_admin, prazo_dias_uteis)

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT data_criacao FROM encomenda WHERE id = %s", [id_encomenda]
        )
        data_criacao = cursor.fetchone()[0]
        if isinstance(data_criacao, datetime):
            data_criacao = timezone.localtime(data_criacao).date() \
                if timezone.is_aware(data_criacao) else data_criacao.date()
        data_limite = somar_dias_uteis(
            data_criacao or timezone.localdate(), prazo_dias_uteis
        )

        # Garante a data/quem aceitou, caso o procedimento não as preencha.
        cursor.execute("""
            UPDATE encomenda
            SET prazo_dias_uteis = %s,
                data_limite = %s,
                data_aceitacao = COALESCE(data_aceitacao, NOW()),
                id_aceite_por = COALESCE(id_aceite_por, %s)
            WHERE id = %s
        """, [prazo_dias_uteis, data_limite, id_admin, id_encomenda])

    return data_limite


# ==============================================================
# PEDIDOS (página Pedidos do admin): o que espera uma decisão
# ==============================================================

# Filtro da página Pedidos -> condição SQL sobre a coluna "situacao".
SITUACOES_PEDIDO = ('pendentes', 'autorizados', 'nao_autorizados', 'todos')


def _so_data(valor):
    if isinstance(valor, datetime):
        return timezone.localtime(valor).date() if timezone.is_aware(valor) else valor.date()
    return valor


def listar_pedidos_encomendas(situacao='pendentes'):
    """Encomendas criadas por colaboradores e clientes, com a situação:
    'pendente' (à espera de aprovação), 'autorizado' ou 'nao_autorizado'."""
    if situacao not in SITUACOES_PEDIDO:
        situacao = 'pendentes'

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT * FROM (
                SELECT en.id,
                       'ENC-' || LPAD(en.id::text, 3, '0') AS referencia,
                       COALESCE(c.nome, en.cliente_nome_avulso, '') AS cliente,
                       en.morada_avulsa, en.medico_nome,
                       p.identificador, p.sexo, en.paciente_idade,
                       en.data_criacao,
                       u.nome AS criado_por, tu.descricao AS tipo_criador,
                       COUNT(pt.id) AS pecas,
                       COALESCE(STRING_AGG(DISTINCT tt.descricao, ', '), '') AS tipos,
                       CASE
                           WHEN LOWER(COALESCE(es.descricao, '')) LIKE 'recus%%'
                               THEN 'nao_autorizado'
                           WHEN en.data_aceitacao IS NULL THEN 'pendente'
                           ELSE 'autorizado'
                       END AS situacao,
                       en.data_aceitacao
                FROM encomenda en
                LEFT JOIN cliente c ON c.id = en.id_cliente
                LEFT JOIN paciente p ON p.id = en.id_paciente
                LEFT JOIN utilizador u ON u.id = en.id_criado_por
                LEFT JOIN tipo_utilizador tu ON tu.id = u.id_tipo_utilizador
                LEFT JOIN estado es ON es.id = en.id_estado
                LEFT JOIN pedido_trabalho pt ON pt.id_encomenda = en.id
                LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
                -- As do admin são aprovadas ao criar; só entram se ainda pendentes.
                WHERE COALESCE(u.id_tipo_utilizador, 0) <> %s
                   OR en.data_aceitacao IS NULL
                GROUP BY en.id, c.nome, p.identificador, p.sexo,
                         u.nome, tu.descricao, es.descricao
            ) t
            WHERE %s = 'todos'
               OR (%s = 'pendentes' AND t.situacao = 'pendente')
               OR (%s = 'autorizados' AND t.situacao = 'autorizado')
               OR (%s = 'nao_autorizados' AND t.situacao = 'nao_autorizado')
            ORDER BY (t.situacao = 'pendente') DESC, t.data_criacao DESC, t.id DESC
        """, [TIPO_ADMINISTRADOR] + [situacao] * 4)
        linhas = cursor.fetchall()

    pedidos = []
    for linha in linhas:
        data_criacao = _so_data(linha[8])
        pedidos.append({
            'id': linha[0],
            'referencia': linha[1],
            'cliente': linha[2],
            'morada': linha[3],
            'medico': linha[4],
            'paciente': linha[5],
            'paciente_sexo': linha[6],
            'paciente_idade': linha[7],
            'data_criacao': linha[8],
            'criado_por': linha[9],
            'tipo_criador': linha[10],
            'pecas': linha[11],
            'tipos': linha[12],
            'situacao': linha[13],
            'data_limite_prevista': somar_dias_uteis(
                data_criacao, PRAZO_ENCOMENDA_DIAS_UTEIS
            ) if data_criacao else None,
        })
    return pedidos


def listar_contas_pendentes():
    """Contas de clientes e colaboradores à espera de aprovação (estado Pendente)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.id, u.nome, u.email, u.data_registo, u.id_tipo_utilizador,
                   c.nif, c.telefone
            FROM utilizador u
            LEFT JOIN cliente c ON c.id_utilizador = u.id
            WHERE u.id_estado = %s
              AND u.id_tipo_utilizador IN (%s, %s)
            ORDER BY u.data_registo DESC NULLS LAST, u.id DESC
        """, [ESTADO_PENDENTE, TIPO_CLIENTE, TIPO_COLABORADOR])
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'nome': linha[1],
            'email': linha[2],
            'data_registo': linha[3],
            'tipo': 'cliente' if linha[4] == TIPO_CLIENTE else 'colaborador',
            'nif': linha[5],
            'telefone': linha[6],
            'situacao': 'pendente',
        }
        for linha in linhas
    ]


def decidir_conta(id_utilizador, id_admin, aprovar):
    """Aprova ou recusa uma conta pendente (sp_decidir_conta).
    Devolve False se a conta não existir ou já não estiver pendente."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 1 FROM utilizador
            WHERE id = %s AND id_estado = %s AND id_tipo_utilizador IN (%s, %s)
        """, [id_utilizador, ESTADO_PENDENTE, TIPO_CLIENTE, TIPO_COLABORADOR])
        if cursor.fetchone() is None:
            return False
        cursor.execute(
            "CALL sp_decidir_conta(%s, %s, %s)", [id_utilizador, id_admin, aprovar]
        )
    return True


# Separadores da página Pedidos -> início da descrição em tipo_solicitacao.
TIPOS_SOLICITACAO_PEDIDO = {'reabertura': 'reab', 'cancelamentos': 'cancel'}


def listar_pedidos_solicitacoes(tipo, situacao='pendentes'):
    """Solicitações de reabertura ou de cancelamento, com a encomenda, quem
    pediu, o motivo, o nº de trabalhos e a situação (pendente/autorizado/
    nao_autorizado)."""
    prefixo = TIPOS_SOLICITACAO_PEDIDO.get(tipo)
    if prefixo is None:
        raise ValueError('Tipo de solicitação inválido.')
    if situacao not in SITUACOES_PEDIDO:
        situacao = 'pendentes'

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT * FROM (
                SELECT s.id, s.descricao, s.data_pedido, s.data_decisao,
                       s.id_encomenda,
                       'ENC-' || LPAD(s.id_encomenda::text, 3, '0') AS encomenda,
                       COALESCE(c.nome, en.cliente_nome_avulso, '') AS cliente,
                       u.nome AS solicitante, tu.descricao AS tipo_solicitante,
                       m.descricao AS motivo,
                       (SELECT COUNT(*) FROM solicitacao_trabalho st
                         WHERE st.id_solicitacao = s.id) AS trabalhos,
                       es.descricao AS estado,
                       CASE
                           WHEN s.data_decisao IS NULL THEN 'pendente'
                           WHEN LOWER(COALESCE(es.descricao, '')) SIMILAR TO
                                '(recus|rejeit|não|nao|neg|indefer)%%'
                               THEN 'nao_autorizado'
                           ELSE 'autorizado'
                       END AS situacao
                FROM solicitacao s
                JOIN tipo_solicitacao ts ON ts.id = s.id_tipo_solicitacao
                LEFT JOIN encomenda en ON en.id = s.id_encomenda
                LEFT JOIN cliente c ON c.id = en.id_cliente
                LEFT JOIN utilizador u ON u.id = s.id_solicitante
                LEFT JOIN tipo_utilizador tu ON tu.id = u.id_tipo_utilizador
                LEFT JOIN motivo_solicitacao m ON m.id = s.id_motivo
                LEFT JOIN estado es ON es.id = s.id_estado
                WHERE LOWER(ts.descricao) LIKE %s
            ) t
            WHERE %s = 'todos'
               OR (%s = 'pendentes' AND t.situacao = 'pendente')
               OR (%s = 'autorizados' AND t.situacao = 'autorizado')
               OR (%s = 'nao_autorizados' AND t.situacao = 'nao_autorizado')
            ORDER BY (t.situacao = 'pendente') DESC, t.data_pedido DESC, t.id DESC
        """, [prefixo + '%'] + [situacao] * 4)
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'descricao': linha[1],
            'data_pedido': linha[2],
            'data_decisao': linha[3],
            'id_encomenda': linha[4],
            'encomenda': linha[5],
            'cliente': linha[6],
            'solicitante': linha[7],
            'tipo_solicitante': linha[8],
            'motivo': linha[9],
            'trabalhos': linha[10],
            'estado': linha[11],
            'situacao': linha[12],
        }
        for linha in linhas
    ]


def opcoes_solicitacao():
    """Tipos de solicitação da página de detalhe (reabertura e cancelamento)
    com os motivos de cada um:
    {'reabertura': {'id_tipo', 'motivos': [{'id','descricao'}]}, 'cancelamento': {...}}"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ts.id, LOWER(ts.descricao), m.id, m.descricao
            FROM tipo_solicitacao ts
            LEFT JOIN motivo_solicitacao m ON m.id_tipo_solicitacao = ts.id
            ORDER BY ts.id, m.id
        """)
        linhas = cursor.fetchall()

    opcoes = {}
    for id_tipo, descricao, id_motivo, motivo in linhas:
        if descricao.startswith('reab'):
            chave = 'reabertura'
        elif descricao.startswith('cancel'):
            chave = 'cancelamento'
        else:
            continue
        tipo = opcoes.setdefault(chave, {'id_tipo': id_tipo, 'motivos': []})
        if tipo['id_tipo'] == id_tipo and id_motivo is not None:
            tipo['motivos'].append({'id': id_motivo, 'descricao': motivo})
    return opcoes


def solicitacao_pendente(id_solicitacao):
    """True se a solicitação existe e ainda não foi decidida."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM solicitacao WHERE id = %s AND data_decisao IS NULL",
            [id_solicitacao]
        )
        return cursor.fetchone() is not None


def colocar_em_espera(id_trabalho, motivo, id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            CALL sp_colocar_em_espera(%s, %s, %s)
        """, [id_trabalho, id_utilizador, motivo])


# ==============================================================
# NOTIFICAÇÕES DO UTILIZADOR (criadas pela BD com sp_notificar)
# ==============================================================

def listar_notificacoes_utilizador(id_utilizador, apenas_nao_lidas=False):
    """Notificações de um utilizador (as mais recentes primeiro)."""
    filtro = "AND n.lida = FALSE" if apenas_nao_lidas else ""

    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT n.id, n.titulo, n.descricao, n.lida, n.data,
                   n.id_encomenda, c.descricao
            FROM notificacao n
            LEFT JOIN categoria_notificacao c ON c.id = n.id_categoria
            WHERE n.id_utilizador = %s {filtro}
            ORDER BY n.data DESC
            LIMIT 100
        """, [id_utilizador])
        return cursor.fetchall()


def contar_notificacoes_nao_lidas(id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*)
            FROM notificacao
            WHERE id_utilizador = %s AND lida = FALSE
        """, [id_utilizador])
        return cursor.fetchone()[0]


def marcar_notificacao_lida(id, id_utilizador):
    """Só marca se a notificação for do próprio utilizador."""
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE notificacao
            SET lida = TRUE
            WHERE id = %s AND id_utilizador = %s
        """, [id, id_utilizador])
        return cursor.rowcount


def marcar_todas_notificacoes_lidas(id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE notificacao
            SET lida = TRUE
            WHERE id_utilizador = %s AND lida = FALSE
        """, [id_utilizador])
        return cursor.rowcount


# ==============================================================
# NOTIFICAÇÕES DE NOVOS PEDIDOS (para os administradores)
# ==============================================================

# Cada notificação de um pedido leva a referência no título (ex.:
# "Pedido de reabertura · REA-0003"); é por ela que a página de
# notificações sabe para que pedido levar quem clica.
REFERENCIA_PEDIDO = re.compile(r'\b(CLI|COL|ENC|REA|CAN)-(\d+)\b')


def _categoria_notificacao_pedidos(cursor):
    """Categoria a usar nas notificações de pedidos: a primeira da tabela
    categoria_notificacao cuja descrição fala de pedidos/solicitações.
    Não cria categorias: se não houver nenhuma, fica sem categoria."""
    cursor.execute("""
        SELECT id FROM categoria_notificacao
        WHERE LOWER(descricao) LIKE '%%pedido%%'
           OR LOWER(descricao) LIKE '%%solicita%%'
        ORDER BY id
        LIMIT 1
    """)
    linha = cursor.fetchone()
    return linha[0] if linha else None


def notificar_administradores(titulo, descricao, id_encomenda=None, excluir=None):
    """Cria uma notificação (não lida) para cada administrador ativo, menos
    para quem fez o pedido (excluir). Se a base de dados já tiver criado,
    neste último minuto, uma notificação desta encomenda para esse
    administrador (sp_notificar), não repete. Nunca impede o pedido de ficar
    gravado: se a notificação falhar, o erro é ignorado."""
    titulo = (titulo or '')[:150]

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                id_categoria = _categoria_notificacao_pedidos(cursor)
                cursor.execute("""
                    INSERT INTO notificacao (
                        titulo, descricao, lida, data,
                        id_utilizador, id_encomenda, id_categoria
                    )
                    SELECT %s, %s, FALSE, NOW(), u.id, %s, %s
                    FROM utilizador u
                    WHERE u.id_tipo_utilizador = %s
                      AND u.id_estado IN %s
                      AND u.id <> COALESCE(%s, 0)
                      AND NOT EXISTS (
                          SELECT 1 FROM notificacao n
                          WHERE n.id_utilizador = u.id
                            AND (n.titulo = %s
                                 -- Criada pela BD (sem a referência no título)
                                 -- para esta encomenda, há menos de um minuto.
                                 OR (%s IS NOT NULL
                                     AND n.id_encomenda = %s
                                     AND n.titulo !~ '(CLI|COL|ENC|REA|CAN)-[0-9]+'
                                     AND n.data >= NOW() - INTERVAL '1 minute'))
                      )
                """, [
                    titulo, descricao, id_encomenda, id_categoria,
                    TIPO_ADMINISTRADOR, ESTADOS_AUTORIZADOS, excluir,
                    titulo, id_encomenda, id_encomenda,
                ])
    except DatabaseError:
        pass


def notificar_nova_conta(id_utilizador, nome, email):
    notificar_administradores(
        f'Novo cliente registado · CLI-{id_utilizador:04d}',
        f'{nome} ({email}) registou-se e aguarda a aprovação da conta.',
    )


def notificar_nova_encomenda(id_encomenda, id_criador, nome_criador):
    notificar_administradores(
        f'Nova encomenda · ENC-{id_encomenda:03d}',
        f'Encomenda criada por {nome_criador}. Aguarda a tua autorização.',
        id_encomenda=id_encomenda,
        excluir=id_criador,
    )


def notificar_nova_solicitacao(id_solicitacao, id_encomenda, id_solicitante,
                               id_tipo_solicitacao, id_motivo, descricao):
    reabertura = False
    for chave, tipo in opcoes_solicitacao().items():
        if tipo.get('id_tipo') == id_tipo_solicitacao:
            reabertura = chave.startswith('reab')

    motivo = obter_motivo_solicitacao(id_motivo) if isinstance(id_motivo, int) else None
    texto = f'Motivo: {motivo[1]}' if motivo else 'Motivo não indicado'
    if (descricao or '').strip():
        texto += f'\n{descricao.strip()}'

    notificar_administradores(
        f"{'Pedido de reabertura' if reabertura else 'Pedido de cancelamento'} · "
        f"{'REA' if reabertura else 'CAN'}-{id_solicitacao:04d}",
        texto,
        id_encomenda=id_encomenda,
        excluir=id_solicitante,
    )


def _situacao_conta(id_estado):
    if id_estado == ESTADO_PENDENTE:
        return 'pendente'
    return 'autorizado' if id_estado in ESTADOS_AUTORIZADOS else 'nao_autorizado'


def pedidos_das_notificacoes(titulos):
    """Para as notificações do administrador: a partir da referência que vem
    no título, devolve {referencia: {'separador', 'dados'}} com os dados
    atuais de cada pedido (os mesmos da página Pedidos, com a situação)."""
    referencias = {}
    for titulo in titulos:
        encontrada = REFERENCIA_PEDIDO.search(titulo or '')
        if encontrada:
            referencias[encontrada.group(0)] = (encontrada.group(1), int(encontrada.group(2)))

    prefixos = {prefixo for prefixo, _ in referencias.values()}
    resultado = {}

    if prefixos & {'CLI', 'COL'}:
        ids = [i for prefixo, i in referencias.values() if prefixo in ('CLI', 'COL')]
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT u.id, u.nome, u.email, u.data_registo, u.id_tipo_utilizador,
                       c.nif, c.telefone, u.id_estado
                FROM utilizador u
                LEFT JOIN cliente c ON c.id_utilizador = u.id
                WHERE u.id = ANY(%s)
            """, [ids])
            for linha in cursor.fetchall():
                cliente = linha[4] == TIPO_CLIENTE
                resultado[f"{'CLI' if cliente else 'COL'}-{linha[0]:04d}"] = {
                    'separador': 'clientes',
                    'dados': {
                        'id': linha[0], 'nome': linha[1], 'email': linha[2],
                        'data_registo': linha[3],
                        'tipo': 'cliente' if cliente else 'colaborador',
                        'nif': linha[5], 'telefone': linha[6],
                        'situacao': _situacao_conta(linha[7]),
                    },
                }

    if 'ENC' in prefixos:
        for encomenda in listar_pedidos_encomendas('todos'):
            if encomenda['referencia'] in referencias:
                resultado[encomenda['referencia']] = {'separador': 'encomendas', 'dados': encomenda}

    for prefixo, separador in (('REA', 'reabertura'), ('CAN', 'cancelamentos')):
        if prefixo in prefixos:
            for solicitacao in listar_pedidos_solicitacoes(separador, 'todos'):
                referencia = f"{prefixo}-{solicitacao['id']:04d}"
                if referencia in referencias:
                    resultado[referencia] = {'separador': separador, 'dados': solicitacao}

    return resultado


# ==============================================================
# PAINEL DE UTILIZADORES (administrador)
# ==============================================================

def _padrao(pesquisa):
    escapado = pesquisa.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return f'%{escapado}%'


def contar_utilizadores():
    """Devolve (total_clientes, total_colaboradores)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                (SELECT COUNT(*)
                 FROM cliente c
                 JOIN utilizador u ON u.id = c.id_utilizador
                 JOIN estado e ON e.id = u.id_estado
                 WHERE LOWER(e.descricao) IN %s),
                (SELECT COUNT(*)
                 FROM utilizador u
                 JOIN estado e ON e.id = u.id_estado
                 WHERE u.id_tipo_utilizador = 2
                   AND LOWER(e.descricao) IN %s)
        """, [ESTADOS_PAINEL, ESTADOS_PAINEL])
        return cursor.fetchone()


def listar_clientes_painel(pesquisa):
    padrao = _padrao(pesquisa)

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.id, c.nome, u.email, c.nif, e.descricao,
                   COUNT(pt.id) AS total_trabalhos
            FROM cliente c
            JOIN utilizador u ON u.id = c.id_utilizador
            JOIN estado e ON e.id = u.id_estado
            LEFT JOIN encomenda enc ON enc.id_cliente = c.id
            LEFT JOIN pedido_trabalho pt ON pt.id_encomenda = enc.id
            WHERE LOWER(e.descricao) IN %s
              AND (c.nome ILIKE %s
                   OR c.nif ILIKE %s
                   OR u.email ILIKE %s)
            GROUP BY u.id, c.nome, u.email, c.nif, e.descricao
            ORDER BY c.nome
        """, [ESTADOS_PAINEL, padrao, padrao, padrao])
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'nome': linha[1],
            'email': linha[2],
            'nif': linha[3],
            'estado': linha[4],
            'total_trabalhos': linha[5],
        }
        for linha in linhas
    ]


def listar_colaboradores_ativos():
    """Colaboradores com a conta Ativa: [{'id', 'nome'}] (id do utilizador),
    para o administrador encaminhar etapas."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.id, u.nome
            FROM utilizador u
            JOIN estado e ON e.id = u.id_estado
            WHERE u.id_tipo_utilizador = 2
              AND LOWER(e.descricao) = 'ativo'
            ORDER BY u.nome, u.id
        """)
        return [{'id': linha[0], 'nome': linha[1]} for linha in cursor.fetchall()]


def listar_colaboradores_painel(pesquisa):
    padrao = _padrao(pesquisa)

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT u.id, u.nome, u.email, e.descricao
            FROM utilizador u
            JOIN estado e ON e.id = u.id_estado
            WHERE u.id_tipo_utilizador = 2
              AND LOWER(e.descricao) IN %s
              AND (u.nome ILIKE %s OR u.email ILIKE %s)
            ORDER BY u.nome
        """, [ESTADOS_PAINEL, padrao, padrao])
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'nome': linha[1],
            'email': linha[2],
            'estado': linha[3],
        }
        for linha in linhas
    ]


# ==============================================================
# EDIÇÃO DE UTILIZADORES (administrador)
# ==============================================================

def listar_estados_painel():
    """Estados que o administrador pode escolher (Ativo / Inativo)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, descricao
            FROM estado
            WHERE LOWER(descricao) IN %s
            ORDER BY descricao
        """, [ESTADOS_PAINEL])
        return [{'id': l[0], 'descricao': l[1]} for l in cursor.fetchall()]


def nif_existe_outro(nif, id_cliente):
    """True se o NIF já pertence a outro cliente com conta (os clientes não
    registados não contam)."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM cliente WHERE nif = %s AND id <> %s"
            " AND id_utilizador IS NOT NULL LIMIT 1",
            [nif, id_cliente]
        )
        return cursor.fetchone() is not None


def obter_utilizador_detalhe(id_utilizador):
    """Toda a informação de um cliente ou colaborador, para o modal de edição.
    Devolve None se não existir ou se for administrador."""
    utilizador = obter_utilizador(id_utilizador)

    if utilizador is None or utilizador[6] not in (TIPO_COLABORADOR, TIPO_CLIENTE):
        return None

    with connection.cursor() as cursor:
        cursor.execute("SELECT descricao FROM estado WHERE id = %s", [utilizador[7]])
        linha = cursor.fetchone()

    detalhe = {
        'id': utilizador[0],
        'tipo': 'cliente' if utilizador[6] == TIPO_CLIENTE else 'colaborador',
        'id_tipo_utilizador': utilizador[6],
        'nome': utilizador[1],
        'email': utilizador[2],
        'cargo': utilizador[4],
        'data_registo': utilizador[5],
        'id_estado': utilizador[7],
        'estado': linha[0] if linha else None,
        'estados': listar_estados_painel(),
    }

    if utilizador[6] == TIPO_CLIENTE:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, nif, telefone, data_aprovacao
                FROM cliente
                WHERE id_utilizador = %s
            """, [id_utilizador])
            cliente = cursor.fetchone()

            id_cliente = cliente[0] if cliente else None
            moradas = []
            total_trabalhos = 0

            if id_cliente is not None:
                cursor.execute("""
                    SELECT id, morada
                    FROM morada
                    WHERE id_cliente = %s
                    ORDER BY id
                """, [id_cliente])
                moradas = [{'id': m[0], 'morada': m[1]} for m in cursor.fetchall()]

                cursor.execute("""
                    SELECT COUNT(pt.id)
                    FROM encomenda enc
                    JOIN pedido_trabalho pt ON pt.id_encomenda = enc.id
                    WHERE enc.id_cliente = %s
                """, [id_cliente])
                total_trabalhos = cursor.fetchone()[0]

        detalhe.update({
            'id_cliente': id_cliente,
            'nif': cliente[1] if cliente else '',
            'telefone': cliente[2] if cliente else '',
            'data_aprovacao': cliente[3] if cliente else None,
            'moradas': moradas,
            'total_trabalhos': total_trabalhos,
        })

    return detalhe


def _validar_moradas_edicao(moradas, ids_existentes):
    """Devolve [(id_ou_None, texto)] validado. Cada morada pode trazer o id de
    uma morada já existente (é atualizada) ou não (é criada)."""
    if not isinstance(moradas, list):
        raise ValueError('As moradas têm de ser enviadas como lista.')

    limpas = []
    vistos = set()

    for m in moradas:
        if isinstance(m, dict):
            id_morada, texto = m.get('id'), limpar(m.get('morada'))
        else:
            id_morada, texto = None, limpar(m)

        if not texto:
            continue

        if id_morada in (None, ''):
            id_morada = None
        else:
            try:
                id_morada = int(id_morada)
            except (TypeError, ValueError):
                raise ValueError('Morada inválida.')
            if id_morada not in ids_existentes or id_morada in vistos:
                raise ValueError('Morada inválida.')
            vistos.add(id_morada)

        limpas.append((id_morada, texto))

    if not limpas:
        raise ValueError('Indica pelo menos uma morada.')
    if len(limpas) > MAX_MORADAS:
        raise ValueError(f'Não podes indicar mais de {MAX_MORADAS} moradas.')
    if any(len(t) > 255 for _, t in limpas):
        raise ValueError('Cada morada não pode ultrapassar 255 caracteres.')

    return limpas


def atualizar_utilizador_admin(id_utilizador, nome, email, id_estado,
                               telefone='', nif='', moradas=None, cargo=None):
    """O administrador edita um cliente ou colaborador (a palavra-passe não muda).
    Devolve False se o utilizador não existir. Levanta ValueError com a mensagem a mostrar."""
    detalhe = obter_utilizador_detalhe(id_utilizador)

    if detalhe is None:
        return False

    nome = limpar(nome)
    email = limpar(email)

    validar_nome(nome)
    validar_email(email)

    existente = obter_utilizador_por_email(email)
    if existente is not None and existente[0] != id_utilizador:
        raise ValueError('Este email já está associado a outro utilizador.')

    try:
        id_estado = int(id_estado)
    except (TypeError, ValueError):
        raise ValueError('Estado inválido.')

    permitidos = {e['id'] for e in detalhe['estados']} | {detalhe['id_estado']}
    if id_estado not in permitidos:
        raise ValueError('Estado inválido.')

    eh_cliente = detalhe['tipo'] == 'cliente'
    cargo_final = detalhe['cargo']

    if eh_cliente:
        if detalhe['id_cliente'] is None:
            raise ValueError('Este utilizador não tem ficha de cliente associada.')

        telefone = limpar(telefone)
        nif = limpar(nif)

        validar_telefone(telefone)
        validar_nif(nif)

        if nif_existe_outro(nif, detalhe['id_cliente']):
            raise ValueError('Já existe um cliente registado com este NIF.')

        moradas = _validar_moradas_edicao(
            moradas, {m['id'] for m in detalhe['moradas']}
        )
    else:
        cargo_final = limpar(cargo) or None
        if cargo_final is not None and len(cargo_final) > 60:
            raise ValueError('O cargo não pode ultrapassar 60 caracteres.')

    try:
        # Tudo ou nada: se algo falhar, nada fica alterado.
        with transaction.atomic():
            atualizar_utilizador(
                id_utilizador, nome, email, None, cargo_final,
                detalhe['id_tipo_utilizador'], id_estado
            )

            if eh_cliente:
                id_cliente = detalhe['id_cliente']

                atualizar_cliente(
                    id_cliente, nome, nif, telefone,
                    detalhe['data_aprovacao'], id_utilizador
                )

                manter = {i for i, _ in moradas if i is not None}

                for m in detalhe['moradas']:
                    if m['id'] in manter:
                        continue
                    try:
                        with transaction.atomic():
                            eliminar_morada(m['id'])
                    except IntegrityError:
                        raise ValueError(
                            'Não é possível remover a morada "' + m['morada'] +
                            '" porque já está associada a encomendas.'
                        )

                # O nome da clínica das moradas acompanha o nome do cliente.
                for id_morada, texto in moradas:
                    if id_morada is None:
                        inserir_morada(nome, texto, id_cliente)
                    else:
                        atualizar_morada(id_morada, nome, texto, id_cliente)
    except IntegrityError:
        raise ValueError('Já existe um utilizador com estes dados.')

    return True


# ==============================================================
# O MEU PERFIL (cada utilizador vê e altera a sua própria conta)
# ==============================================================

def obter_perfil(id_utilizador):
    """Dados da própria conta: nome, email e tipo; nos clientes também NIF,
    telefone e moradas. None se o utilizador não existir."""
    utilizador = obter_utilizador(id_utilizador)
    if utilizador is None:
        return None

    perfil = {
        'id': utilizador[0],
        'nome': utilizador[1],
        'email': utilizador[2],
        'id_tipo_utilizador': utilizador[6],
    }
    if utilizador[6] == TIPO_CLIENTE:
        detalhe = obter_utilizador_detalhe(id_utilizador) or {}
        perfil.update({
            'nif': detalhe.get('nif') or '',
            'telefone': detalhe.get('telefone') or '',
            'moradas': detalhe.get('moradas') or [],
        })
    return perfil


def atualizar_perfil(id_utilizador, email, telefone=None, nif=None, moradas=None):
    """A própria pessoa altera a sua conta (a palavra-passe atual é confirmada
    pela API antes). Administrador e colaborador só mudam o email; o cliente
    muda também o NIF, o telefone e as moradas. Levanta ValueError com a
    mensagem a mostrar."""
    utilizador = obter_utilizador(id_utilizador)
    if utilizador is None:
        raise ValueError('Utilizador não encontrado.')

    if utilizador[6] == TIPO_CLIENTE:
        # As mesmas validações (email, NIF, telefone, moradas) da edição do
        # administrador; o nome e o estado ficam como estão.
        atualizar_utilizador_admin(
            id_utilizador, nome=utilizador[1], email=email, id_estado=utilizador[7],
            telefone=telefone, nif=nif, moradas=moradas,
        )
        return

    email = limpar(email)
    validar_email(email)
    existente = obter_utilizador_por_email(email)
    if existente is not None and existente[0] != id_utilizador:
        raise ValueError('Este email já está associado a outro utilizador.')

    try:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE utilizador SET email = %s WHERE id = %s", [email, id_utilizador])
    except IntegrityError:
        raise ValueError('Este email já está associado a outro utilizador.')


# ==============================================================
# OPERAÇÕES COMPOSTAS (várias tabelas numa só transação)
# ==============================================================

def registar_cliente(nome, email, telefone, nif, password, confirmar_password, moradas):
    """Auto-registo de um cliente: fica Pendente até o administrador aprovar.
    Devolve o id do utilizador. Levanta ValueError com a mensagem a mostrar."""
    nome = limpar(nome)
    email = limpar(email)
    telefone = limpar(telefone)
    nif = limpar(nif)
    password = password or ''
    confirmar_password = confirmar_password or ''

    validar_nome(nome)
    validar_email(email)
    validar_telefone(telefone)
    validar_nif(nif)
    validar_password(password, confirmar_password)
    moradas = validar_moradas(moradas)

    if obter_utilizador_por_email(email) is not None:
        raise ValueError('Já existe uma conta registada com este email.')

    if nif_existe(nif):
        raise ValueError('Já existe um cliente registado com este NIF.')

    try:
        # Utilizador + cliente + moradas: ou fica tudo gravado, ou nada.
        with transaction.atomic():
            id_utilizador = inserir_utilizador(
                nome, email, password, None, TIPO_CLIENTE, ESTADO_PENDENTE
            )
            id_cliente = inserir_cliente(nome, nif, telefone, None, id_utilizador)

            for morada in moradas:
                inserir_morada(nome, morada, id_cliente)
    except IntegrityError:
        raise ValueError('Já existe uma conta com estes dados.')

    return id_utilizador


def _password_temporaria():
    alfabeto = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alfabeto) for _ in range(12))


def criar_utilizador_admin(tipo, nome, email, telefone='', nif='', morada='',
                           moradas=None):
    """O administrador cria um cliente ou um colaborador já ativo.
    Devolve (id_utilizador, palavra-passe temporária).
    Levanta ValueError com a mensagem a mostrar."""
    tipo = limpar(tipo)

    if tipo not in ('cliente', 'colaborador'):
        raise ValueError('Tipo de utilizador inválido.')

    nome = limpar(nome)
    email = limpar(email)

    validar_nome(nome)
    validar_email(email)

    if tipo == 'cliente':
        telefone = limpar(telefone)
        nif = limpar(nif)
        # Aceita uma lista de moradas (até MAX_MORADAS); 'morada' mantém-se por compatibilidade.
        moradas = validar_moradas(moradas if moradas is not None else [morada])

        validar_telefone(telefone)
        validar_nif(nif)

        if nif_existe(nif):
            raise ValueError('Já existe um cliente registado com este NIF.')

    if obter_utilizador_por_email(email) is not None:
        raise ValueError('Já existe um utilizador registado com este email.')

    password = _password_temporaria()

    try:
        with transaction.atomic():
            id_utilizador = inserir_utilizador(
                nome,
                email,
                password,
                None,
                TIPO_CLIENTE if tipo == 'cliente' else TIPO_COLABORADOR,
                ESTADO_ATIVO
            )

            if tipo == 'cliente':
                id_cliente = inserir_cliente(
                    nome, nif, telefone, timezone.now(), id_utilizador
                )
                for morada_cliente in moradas:
                    inserir_morada(nome, morada_cliente, id_cliente)
    except IntegrityError:
        raise ValueError('Já existe um utilizador com estes dados.')

    return id_utilizador, password


def atualizar_password(id_utilizador, nova_password):
    """Guarda a nova palavra-passe (sempre com hash)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            UPDATE utilizador
            SET password_hash = %s
            WHERE id = %s
        """, [make_password(nova_password), id_utilizador])
        return cursor.rowcount


def obter_id_cliente_por_utilizador(id_utilizador):
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM cliente WHERE id_utilizador = %s", [id_utilizador])
        linha = cursor.fetchone()
        return linha[0] if linha else None


# ==============================================================
# ENCOMENDAS COM NOMES (para os dashboards): só leitura, com JOIN
# ==============================================================

def listar_encomendas_resumo():
    """Cada encomenda com o nome do cliente, o nome do estado, os tipos de
    trabalho e o nº de trabalhos (peças). Não altera nenhuma tabela."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT e.id, e.medico_nome, e.data_criacao, e.data_limite,
                   e.prazo_dias_uteis, e.id_cliente,
                   COALESCE(c.nome, e.cliente_nome_avulso) AS cliente_nome,
                   e.id_estado, es.descricao AS estado,
                   COUNT(pt.id) AS total_trabalhos,
                   COALESCE(
                       ARRAY_AGG(tt.descricao ORDER BY pt.id)
                           FILTER (WHERE pt.id IS NOT NULL),
                       ARRAY[]::text[]
                   ) AS tipos_trabalho
            FROM encomenda e
            LEFT JOIN cliente c ON c.id = e.id_cliente
            LEFT JOIN estado es ON es.id = e.id_estado
            LEFT JOIN pedido_trabalho pt ON pt.id_encomenda = e.id
            LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
            GROUP BY e.id, e.medico_nome, e.data_criacao, e.data_limite,
                     e.prazo_dias_uteis, e.id_cliente, c.nome,
                     e.cliente_nome_avulso, e.id_estado, es.descricao
            ORDER BY e.data_criacao DESC, e.id DESC
        """)
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'medico_nome': linha[1],
            'data_criacao': linha[2],
            'data_limite': linha[3],
            'prazo_dias_uteis': linha[4],
            'id_cliente': linha[5],
            'cliente_nome': linha[6],
            'id_estado': linha[7],
            'estado': linha[8],
            'total_trabalhos': linha[9],
            'tipos_trabalho': linha[10],
        }
        for linha in linhas
    ]


def listar_trabalhos_da_encomenda(id_encomenda):
    """Os trabalhos de uma encomenda, com o nome do tipo, do estado e do material."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id, pt.id_tipo_trabalho, tt.descricao,
                   pt.id_estado, es.descricao,
                   pt.cor, pt.dentes, pt.data_proxima_consulta,
                   pt.e_digital, pt.material_da_clinica,
                   COALESCE(m.nome, pt.material_desc), pt.material_obs
            FROM pedido_trabalho pt
            LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
            LEFT JOIN estado es ON es.id = pt.id_estado
            LEFT JOIN material m ON m.id = pt.id_material
            WHERE pt.id_encomenda = %s
            ORDER BY pt.id
        """, [id_encomenda])
        linhas = cursor.fetchall()

    return [
        {
            'id': linha[0],
            'id_tipo_trabalho': linha[1],
            'tipo_trabalho': linha[2],
            'id_estado': linha[3],
            'estado': linha[4],
            'cor': linha[5],
            'dentes': linha[6],
            'data_proxima_consulta': linha[7],
            'e_digital': linha[8],
            'material_da_clinica': linha[9],
            'material': linha[10],
            'material_obs': linha[11],
        }
        for linha in linhas
    ]


def obter_encomenda_detalhe(id_encomenda):
    """Uma encomenda com os nomes do cliente, paciente, estado e de quem
    a criou/aceitou, para a página de detalhe. None se não existir."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT en.id, 'ENC-' || LPAD(en.id::text, 3, '0'),
                   en.id_cliente, COALESCE(c.nome, en.cliente_nome_avulso, ''),
                   c.nif, c.telefone, en.morada_avulsa,
                   en.medico_nome,
                   p.identificador, p.sexo, en.paciente_idade,
                   en.observacoes_cliente, en.motivo_standby,
                   en.data_criacao, en.data_aceitacao, en.prazo_dias_uteis,
                   en.data_limite, en.data_finalizacao,
                   en.id_estado, es.descricao,
                   uc.nome, ua.nome
            FROM encomenda en
            LEFT JOIN cliente c ON c.id = en.id_cliente
            LEFT JOIN paciente p ON p.id = en.id_paciente
            LEFT JOIN estado es ON es.id = en.id_estado
            LEFT JOIN utilizador uc ON uc.id = en.id_criado_por
            LEFT JOIN utilizador ua ON ua.id = en.id_aceite_por
            WHERE en.id = %s
        """, [id_encomenda])
        linha = cursor.fetchone()

    if linha is None:
        return None

    return {
        'id': linha[0],
        'referencia': linha[1],
        'id_cliente': linha[2],
        'cliente': linha[3],
        'cliente_nif': linha[4],
        'cliente_telefone': linha[5],
        'morada': linha[6],
        'medico': linha[7],
        'paciente': linha[8],
        'paciente_sexo': linha[9],
        'paciente_idade': linha[10],
        'observacoes': linha[11],
        'motivo_standby': linha[12],
        'data_criacao': linha[13],
        'data_aceitacao': linha[14],
        'prazo_dias_uteis': linha[15],
        'data_limite': linha[16],
        'data_finalizacao': linha[17],
        'id_estado': linha[18],
        'estado': linha[19],
        'criado_por': linha[20],
        'aceite_por': linha[21],
    }

# ==============================================================
# DETALHE DE UM TRABALHO (página universal do trabalho)
# ==============================================================

def obter_trabalho_detalhe(id_trabalho):
    """Um trabalho com os dados da encomenda, as etapas do serviço (com a
    última execução de cada uma), as notas e os ficheiros. None se não existir."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id, pt.id_encomenda,
                   'ENC-' || LPAD(pt.id_encomenda::text, 3, '0'),
                   (SELECT COUNT(*) FROM pedido_trabalho o
                     WHERE o.id_encomenda = pt.id_encomenda AND o.id <= pt.id),
                   pt.id_tipo_trabalho, tt.descricao,
                   pt.id_estado, es.descricao,
                   pt.e_digital, pt.material_da_clinica,
                   COALESCE(m.nome, pt.material_desc),
                   pt.cor, pt.dentes, pt.data_proxima_consulta,
                   en.id_cliente, en.data_aceitacao, en.data_limite,
                   en.medico_nome, p.identificador, ee.descricao
            FROM pedido_trabalho pt
            JOIN encomenda en ON en.id = pt.id_encomenda
            LEFT JOIN estado ee ON ee.id = en.id_estado
            LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
            LEFT JOIN estado es ON es.id = pt.id_estado
            LEFT JOIN material m ON m.id = pt.id_material
            LEFT JOIN paciente p ON p.id = en.id_paciente
            WHERE pt.id = %s
        """, [id_trabalho])
        linha = cursor.fetchone()
        if linha is None:
            return None

        trabalho = {
            'id': linha[0],
            'id_encomenda': linha[1],
            'referencia_encomenda': linha[2],
            'numero': linha[3],
            'id_tipo_trabalho': linha[4],
            'tipo_trabalho': linha[5],
            'id_estado': linha[6],
            'estado': linha[7],
            'e_digital': linha[8],
            'material_da_clinica': linha[9],
            'material': linha[10],
            'cor': linha[11],
            'dentes': linha[12],
            'data_proxima_consulta': linha[13],
            'id_cliente': linha[14],
            'encomenda_aceite': linha[15] is not None,
            'prazo': linha[16],
            'medico': linha[17],
            'paciente': linha[18],
            'estado_encomenda': linha[19],
        }

        # Etapas do serviço, cada uma com a sua execução mais recente.
        cursor.execute("""
            SELECT et.id, et.designacao, et.ordem, et.e_administrativa,
                   ex.id, ex.data_inicio, ex.data_fim, u.nome, ex.id_colaborador
            FROM etapa et
            LEFT JOIN LATERAL (
                SELECT x.id, x.data_inicio, x.data_fim, x.id_colaborador
                FROM execucao_etapa x
                WHERE x.id_pedido_trabalho = %s AND x.id_etapa = et.id
                ORDER BY x.data_inicio DESC NULLS LAST, x.id DESC
                LIMIT 1
            ) ex ON TRUE
            LEFT JOIN utilizador u ON u.id = ex.id_colaborador
            WHERE et.id_tipo_trabalho = %s
            ORDER BY et.ordem, et.id
        """, [id_trabalho, trabalho['id_tipo_trabalho']])
        trabalho['etapas'] = [
            {
                'id': e[0],
                'designacao': e[1],
                'ordem': e[2],
                'e_administrativa': e[3],
                'id_execucao': e[4],
                'data_inicio': e[5],
                'data_fim': e[6],
                'responsavel': e[7],
                'id_responsavel': e[8],
            }
            for e in cursor.fetchall()
        ]
        marcar_situacao_etapas(trabalho['etapas'])

        # Notas: as das execuções deste trabalho e as gerais da encomenda.
        cursor.execute("""
            SELECT n.id, n.texto, n.visivel_cliente, n.data, u.nome
            FROM nota n
            LEFT JOIN utilizador u ON u.id = n.id_autor
            WHERE n.id_execucao_etapa IN (
                      SELECT id FROM execucao_etapa WHERE id_pedido_trabalho = %s)
               OR (n.id_execucao_etapa IS NULL AND n.id_encomenda = %s)
            ORDER BY n.data DESC, n.id DESC
        """, [id_trabalho, trabalho['id_encomenda']])
        trabalho['notas'] = [
            {'id': n[0], 'texto': n[1], 'visivel_cliente': n[2], 'data': n[3], 'autor': n[4],
             'ficheiros': []}
            for n in cursor.fetchall()
        ]
        ids_notas = [n['id'] for n in trabalho['notas']] or [0]

        # Ficheiros da encomenda e os anexados às notas deste trabalho.
        cursor.execute("""
            SELECT f.id, f.caminho, f.versao, f.visivel_cliente, f.data, tf.descricao,
                   f.id_nota
            FROM ficheiro f
            LEFT JOIN tipo_ficheiro tf ON tf.id = f.id_tipo_ficheiro
            WHERE (f.id_encomenda = %s
                   -- anexos guardados pelo site: o trabalho vem no caminho
                   AND (f.caminho NOT LIKE 'encomendas/%%/trabalho\\_%%'
                        OR f.caminho LIKE %s))
               OR f.id_nota = ANY(%s)
            ORDER BY f.data DESC, f.id DESC
        """, [trabalho['id_encomenda'],
              f"encomendas/{trabalho['id_encomenda']}/trabalho\\_{id_trabalho}/%",
              ids_notas])
        trabalho['ficheiros'] = [
            {'id': f[0], 'caminho': f[1], 'versao': f[2], 'visivel_cliente': f[3],
             'data': f[4], 'tipo': f[5], 'id_nota': f[6]}
            for f in cursor.fetchall()
        ]

        # Cada nota leva os seus ficheiros (do mais antigo para o mais recente).
        notas_por_id = {n['id']: n for n in trabalho['notas']}
        for f in reversed(trabalho['ficheiros']):
            if f['id_nota'] in notas_por_id:
                notas_por_id[f['id_nota']]['ficheiros'].append(dict(f))

    return trabalho


def painel_trabalhos(inicio_do_dia):
    """Dados do painel do laboratório: os trabalhos ativos (encomenda aceite e
    trabalho por concluir), cada um com as suas etapas e a situação delas, e
    o nº de etapas concluídas desde `inicio_do_dia`."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id, pt.id_encomenda,
                   (SELECT COUNT(*) FROM pedido_trabalho o
                     WHERE o.id_encomenda = pt.id_encomenda AND o.id <= pt.id),
                   pt.id_tipo_trabalho, tt.descricao, es.descricao, pt.dentes,
                   COALESCE(c.nome, en.cliente_nome_avulso), p.identificador,
                   en.medico_nome, en.data_limite
            FROM pedido_trabalho pt
            JOIN encomenda en ON en.id = pt.id_encomenda
            LEFT JOIN estado ee ON ee.id = en.id_estado
            LEFT JOIN estado es ON es.id = pt.id_estado
            LEFT JOIN tipo_trabalho tt ON tt.id = pt.id_tipo_trabalho
            LEFT JOIN cliente c ON c.id = en.id_cliente
            LEFT JOIN paciente p ON p.id = en.id_paciente
            WHERE en.data_aceitacao IS NOT NULL
              AND COALESCE(es.descricao, '') !~* '(conclu|entreg|cancel|recus)'
              AND COALESCE(ee.descricao, '') !~* '(entreg|cancel|recus)'
            ORDER BY en.data_limite NULLS LAST, pt.id_encomenda, pt.id
        """)
        trabalhos = [
            {
                'id': t[0],
                'id_encomenda': t[1],
                'numero': t[2],
                'id_tipo_trabalho': t[3],
                'tipo_trabalho': t[4],
                'estado': t[5],
                'dentes': t[6],
                'cliente': t[7],
                'paciente': t[8],
                'medico': t[9],
                'prazo': t[10],
                'etapas': [],
            }
            for t in cursor.fetchall()
        ]

        por_id = {t['id']: t for t in trabalhos}
        if por_id:
            # Etapas de todos estes trabalhos, cada uma com a execução mais recente.
            cursor.execute("""
                SELECT pt.id, et.id, et.designacao, et.ordem, et.e_administrativa,
                       ex.id, ex.data_inicio, ex.data_fim, u.nome, ex.id_colaborador
                FROM pedido_trabalho pt
                JOIN etapa et ON et.id_tipo_trabalho = pt.id_tipo_trabalho
                LEFT JOIN LATERAL (
                    SELECT x.id, x.data_inicio, x.data_fim, x.id_colaborador
                    FROM execucao_etapa x
                    WHERE x.id_pedido_trabalho = pt.id AND x.id_etapa = et.id
                    ORDER BY x.data_inicio DESC NULLS LAST, x.id DESC
                    LIMIT 1
                ) ex ON TRUE
                LEFT JOIN utilizador u ON u.id = ex.id_colaborador
                WHERE pt.id = ANY(%s)
                ORDER BY pt.id, et.ordem, et.id
            """, [list(por_id)])
            for e in cursor.fetchall():
                por_id[e[0]]['etapas'].append({
                    'id': e[1],
                    'designacao': e[2],
                    'ordem': e[3],
                    'e_administrativa': e[4],
                    'id_execucao': e[5],
                    'data_inicio': e[6],
                    'data_fim': e[7],
                    'responsavel': e[8],
                    'id_responsavel': e[9],
                })
        for trabalho in trabalhos:
            marcar_situacao_etapas(trabalho['etapas'])

        cursor.execute(
            "SELECT COUNT(*) FROM execucao_etapa WHERE data_fim >= %s", [inicio_do_dia]
        )
        concluidas_hoje = cursor.fetchone()[0]

    return trabalhos, concluidas_hoje


def marcar_situacao_etapas(etapas):
    """Regra das etapas de um trabalho (pela ordem do serviço):
    - uma etapa administrativa só pode começar quando TODAS as etapas
      anteriores estiverem concluídas (as administrativas seguem a ordem);
    - uma etapa de produção pode ser feita em qualquer ordem, mas só depois
      de concluídas as etapas administrativas que estão antes dela.
    Dá a cada etapa 'situacao' (concluida, em_curso, disponivel ou
    bloqueada) e, se estiver bloqueada, 'bloqueada_por' (a etapa em falta)."""
    for i, etapa in enumerate(etapas):
        etapa['bloqueada_por'] = None
        if etapa.get('data_fim'):
            etapa['situacao'] = 'concluida'
            continue
        if etapa.get('id_execucao'):
            etapa['situacao'] = 'em_curso'
            continue

        anteriores = etapas[:i]
        if not etapa.get('e_administrativa'):
            anteriores = [a for a in anteriores if a.get('e_administrativa')]
        em_falta = next((a for a in anteriores if not a.get('data_fim')), None)

        if em_falta is None:
            etapa['situacao'] = 'disponivel'
        else:
            etapa['situacao'] = 'bloqueada'
            etapa['bloqueada_por'] = em_falta['designacao']
    return etapas


def criar_nota_trabalho(id_trabalho, texto, visivel_cliente, id_autor):
    """Nota de um trabalho: fica sempre na encomenda e, se alguma etapa já foi
    iniciada, também na execução mais recente do trabalho."""
    texto = (texto or '').strip()
    if not texto:
        raise ValueError('Escreve o texto da nota.')
    if len(texto) > 1000:
        raise ValueError('A nota não pode ultrapassar 1000 caracteres.')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT pt.id_encomenda,
                   (SELECT x.id FROM execucao_etapa x
                     WHERE x.id_pedido_trabalho = pt.id
                     ORDER BY x.data_inicio DESC NULLS LAST, x.id DESC LIMIT 1)
            FROM pedido_trabalho pt
            WHERE pt.id = %s
        """, [id_trabalho])
        linha = cursor.fetchone()
        if linha is None:
            raise LookupError('Trabalho não encontrado.')
        id_encomenda, id_execucao = linha

    # Na tabela nota, id_encomenda e data são obrigatórios; a execução da
    # etapa (se o trabalho já tiver uma) liga a nota a este trabalho.
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO nota (texto, visivel_cliente, data, id_encomenda,
                              id_execucao_etapa, id_autor)
            VALUES (%s, %s, NOW(), %s, %s, %s)
            RETURNING id
        """, [texto, bool(visivel_cliente), id_encomenda, id_execucao, id_autor])
        return cursor.fetchone()[0]


# ==============================================================
# FICHEIROS DOS TRABALHOS (anexos do criar encomenda)
# ==============================================================
# A tabela ficheiro guarda o caminho; o conteúdo fica em disco, na pasta
# media/ficheiros do projeto (a pasta media/ já está no .gitignore).
# Como a tabela não tem coluna para o trabalho, o trabalho fica no caminho:
#     encomendas/<id encomenda>/trabalho_<id trabalho>/<código>/<nome>

PASTA_FICHEIROS = Path(settings.BASE_DIR) / 'media' / 'ficheiros'

TAMANHO_MAXIMO_FICHEIRO = 50 * 1024 * 1024      # 50 MB

EXTENSOES_FICHEIRO = {
    'stl_zip': {'.stl', '.zip'},
    'fotografias': {'.jpg', '.jpeg', '.png', '.heic', '.webp', '.gif', '.heif'},
    'ficheiros': {'.stl', '.zip', '.jpg', '.jpeg', '.png', '.heic', '.webp', '.gif', '.heif',
                  '.pdf', '.obj', '.ply', '.dcm'},
}

EXTENSOES_FOTOGRAFIA = EXTENSOES_FICHEIRO['fotografias']


def _nome_seguro(nome):
    """Só o nome (sem pastas), sem caracteres estranhos e com tamanho limitado."""
    nome = Path(str(nome or '').replace('\\', '/')).name.strip()
    nome = re.sub(r'[^\w.\- ()]', '_', nome).strip(' .')
    raiz, extensao = os.path.splitext(nome)
    return (raiz[:100] or 'ficheiro') + extensao[:10].lower()


def _id_tipo_ficheiro(cursor, extensao):
    """Escolhe o tipo de ficheiro (tabela tipo_ficheiro) pela extensão.
    Se nenhum tipo servir, fica sem tipo."""
    if extensao in EXTENSOES_FOTOGRAFIA:
        padroes = ['%foto%', '%imag%']
    elif extensao == '.stl':
        padroes = ['%stl%']
    elif extensao == '.zip':
        padroes = ['%zip%']          # um ZIP fica ZIP (nunca é aberto nem convertido)
    elif extensao == '.pdf':
        padroes = ['%pdf%', '%document%']
    else:
        return None
    for padrao in padroes:
        cursor.execute(
            "SELECT id FROM tipo_ficheiro WHERE descricao ILIKE %s ORDER BY id LIMIT 1",
            [padrao]
        )
        linha = cursor.fetchone()
        if linha:
            return linha[0]
    return None


def _id_estado_ficheiro(cursor):
    """Estado de um ficheiro acabado de enviar: "Ativo" (a BD obriga a ter estado)."""
    cursor.execute(
        "SELECT id FROM estado WHERE lower(descricao) IN ('ativo', 'ativa') ORDER BY id LIMIT 1"
    )
    linha = cursor.fetchone()
    return linha[0] if linha else ESTADO_ATIVO


def guardar_ficheiro_trabalho(id_trabalho, ficheiro, categoria, id_utilizador, id_nota=None):
    """Grava em disco um ficheiro enviado (UploadedFile do Django) e regista-o
    na tabela ficheiro, ligado à encomenda do trabalho. Com id_nota, fica também
    ligado a essa nota (e o cliente só o vê se a nota for externa). Devolve o id."""
    if categoria not in EXTENSOES_FICHEIRO:
        raise ValueError('Tipo de anexo inválido.')

    nome = _nome_seguro(getattr(ficheiro, 'name', ''))
    extensao = os.path.splitext(nome)[1]
    if extensao not in EXTENSOES_FICHEIRO[categoria]:
        raise ValueError(f'O ficheiro {nome} não é de um tipo aceite.')
    if ficheiro.size > TAMANHO_MAXIMO_FICHEIRO:
        raise ValueError(f'O ficheiro {nome} ultrapassa os 50 MB.')

    with connection.cursor() as cursor:
        cursor.execute("SELECT id_encomenda FROM pedido_trabalho WHERE id = %s", [id_trabalho])
        linha = cursor.fetchone()
    if linha is None:
        raise LookupError('Trabalho não encontrado.')
    id_encomenda = linha[0]

    visivel_cliente = True
    if id_nota is not None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id_encomenda, visivel_cliente FROM nota WHERE id = %s",
                           [id_nota])
            nota = cursor.fetchone()
        if nota is None or nota[0] != id_encomenda:
            raise LookupError('Nota não encontrada neste trabalho.')
        visivel_cliente = bool(nota[1])

    relativo = (Path('encomendas') / str(id_encomenda) / f'trabalho_{id_trabalho}'
                / uuid.uuid4().hex[:12] / nome)
    destino = PASTA_FICHEIROS / relativo
    destino.parent.mkdir(parents=True, exist_ok=True)

    with open(destino, 'wb') as saida:
        for bocado in ficheiro.chunks():
            saida.write(bocado)

    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO ficheiro (caminho, versao, visivel_cliente, id_encomenda,
                                      id_nota, id_enviado_por, id_tipo_ficheiro, id_estado)
                VALUES (%s, 1, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, [relativo.as_posix(), visivel_cliente, id_encomenda, id_nota, id_utilizador,
                  _id_tipo_ficheiro(cursor, extensao), _id_estado_ficheiro(cursor)])
            return cursor.fetchone()[0]
    except Exception:
        # Se a BD recusar, nem o ficheiro nem a pasta dele ficam no disco.
        destino.unlink(missing_ok=True)
        try:
            destino.parent.rmdir()
        except OSError:
            pass
        raise


def obter_ficheiro_para_descarregar(id_ficheiro):
    """Dados para descarregar um ficheiro: caminho no disco (ou endereço),
    nome, se o cliente o pode ver e o cliente da encomenda. None se não existir."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT f.caminho, f.visivel_cliente, en.id_cliente
            FROM ficheiro f
            LEFT JOIN encomenda en ON en.id = f.id_encomenda
            WHERE f.id = %s
        """, [id_ficheiro])
        linha = cursor.fetchone()
    if linha is None:
        return None

    caminho = linha[0] or ''
    dados = {
        'nome': _nome_seguro(caminho),
        'visivel_cliente': linha[1],
        'id_cliente': linha[2],
        'endereco': caminho if caminho.startswith(('http://', 'https://')) else None,
        'caminho_disco': None,
    }
    if not dados['endereco']:
        pasta = PASTA_FICHEIROS.resolve()
        completo = (pasta / caminho).resolve()
        # Nunca sai da pasta dos ficheiros (nada de "../").
        if completo.is_relative_to(pasta) and completo.is_file():
            dados['caminho_disco'] = completo
    return dados

