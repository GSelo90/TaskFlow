"""Módulo organizador de tarefas do TaskFlow.

Centraliza a lógica de negócio para organização, validação e consolidação
de tarefas, calculando métricas de carga por responsável, detecção de
atrasos e taxa de conclusão.

Contrato definido conforme Especificação SDD — TaskFlow.
"""

from datetime import datetime
from typing import Any
import logging

logger = logging.getLogger(__name__)

PRIORIDADES_VALIDAS: set[str] = {"BAIXA", "MEDIA", "ALTA"}
STATUS_VALIDOS: set[str] = {"A_FAZER", "EM_ANDAMENTO", "CONCLUIDA", "CANCELADA"}
STATUS_PENDENTES: set[str] = {"A_FAZER", "EM_ANDAMENTO"}


def _parse_datetime(valor: str | datetime, campo: str) -> datetime:
    """Converte um valor para datetime, aceitando string ISO 8601 ou datetime.

    Args:
        valor: Valor a ser convertido (string ISO 8601 ou objeto datetime).
        campo: Nome do campo, utilizado em mensagens de erro.

    Returns:
        Objeto datetime correspondente ao valor fornecido.

    Raises:
        ValueError: Se o valor não puder ser convertido para datetime.
    """
    if isinstance(valor, datetime):
        return valor
    try:
        return datetime.fromisoformat(valor)
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"Campo '{campo}' com formato de data/hora inválido: '{valor}'."
        ) from exc


def _validar_tarefa(tarefa: dict[str, Any]) -> None:
    """Valida uma tarefa individual conforme as regras de negócio.

    Aplica as regras RN-01, RN-02 e RN-06 (domínio) a uma única tarefa.

    Args:
        tarefa: Dicionário representando uma tarefa com os campos definidos
            no contrato de interface.

    Raises:
        ValueError: Se qualquer regra de validação for violada.
    """
    tarefa_id = tarefa.get("id", "?")

    # RN-01: titulo deve ser string não vazia após strip
    titulo = tarefa.get("titulo", "")
    if not isinstance(titulo, str) or not titulo.strip():
        raise ValueError(
            f"Tarefa '{tarefa_id}': campo 'titulo' é obrigatório "
            f"e não pode ser vazio."
        )

    # RN-01: descricao deve ser string não vazia após strip
    descricao = tarefa.get("descricao", "")
    if not isinstance(descricao, str) or not descricao.strip():
        raise ValueError(
            f"Tarefa '{tarefa_id}': campo 'descricao' é obrigatório "
            f"e não pode ser vazio."
        )

    # RN-01: responsavel deve ser string não vazia após strip
    responsavel = tarefa.get("responsavel", "")
    if not isinstance(responsavel, str) or not responsavel.strip():
        raise ValueError(
            f"Tarefa '{tarefa_id}': campo 'responsavel' é obrigatório "
            f"e não pode ser vazio."
        )

    # RN-06: prioridade deve pertencer ao domínio válido
    prioridade = tarefa.get("prioridade", "")
    if prioridade not in PRIORIDADES_VALIDAS:
        raise ValueError(
            f"Tarefa '{tarefa_id}': prioridade '{prioridade}' inválida. "
            f"Valores permitidos: {sorted(PRIORIDADES_VALIDAS)}."
        )

    # RN-06: status deve pertencer ao domínio válido
    status = tarefa.get("status", "")
    if status not in STATUS_VALIDOS:
        raise ValueError(
            f"Tarefa '{tarefa_id}': status '{status}' inválido. "
            f"Valores permitidos: {sorted(STATUS_VALIDOS)}."
        )

    # RN-02: data_prazo não pode ser anterior a data_criacao
    data_criacao = _parse_datetime(tarefa["data_criacao"], "data_criacao")
    data_prazo = _parse_datetime(tarefa["data_prazo"], "data_prazo")

    if data_prazo < data_criacao:
        raise ValueError(
            f"Tarefa '{tarefa_id}': data_prazo ({data_prazo.isoformat()}) "
            f"é anterior à data_criacao ({data_criacao.isoformat()}). "
            f"Incoerência temporal detectada."
        )


def _validar_ids_unicos(tarefas: list[dict[str, Any]]) -> None:
    """Verifica unicidade dos identificadores na lista de tarefas (RN-06).

    Args:
        tarefas: Lista de dicionários de tarefas.

    Raises:
        ValueError: Se houver IDs duplicados.
    """
    ids_vistos: set[Any] = set()
    for tarefa in tarefas:
        tarefa_id = tarefa.get("id")
        if tarefa_id in ids_vistos:
            raise ValueError(
                f"ID duplicado encontrado: '{tarefa_id}'. "
                f"Cada tarefa deve possuir identificador único."
            )
        ids_vistos.add(tarefa_id)


def _inicializar_carga(responsavel: str) -> dict[str, int]:
    """Cria estrutura inicial de carga de trabalho para um responsável.

    Args:
        responsavel: Nome ou identificador do responsável.

    Returns:
        Dicionário com contadores zerados de carga de trabalho.
    """
    return {
        "total_atribuidas": 0,
        "pendentes": 0,
        "concluidas": 0,
        "atrasadas": 0,
    }


def organizar_tarefas(
    tarefas: list[dict[str, Any]],
    data_referencia: str | datetime | None = None,
) -> dict[str, Any]:
    """Organiza e consolida uma lista de tarefas conforme contrato SDD.

    Recebe uma lista de tarefas e uma data de referência, valida todas as
    entradas conforme regras de negócio, e retorna uma estrutura consolidada
    com agrupamento por status, carga por responsável, tarefas atrasadas
    e taxa de conclusão.

    Args:
        tarefas: Lista de dicionários, cada um representando uma tarefa
            conforme o contrato de interface (campos: id, titulo, descricao,
            responsavel, prioridade, data_criacao, data_prazo, status).
        data_referencia: Data/hora de referência para avaliação de atrasos.
            Aceita string ISO 8601 ou objeto datetime. Se None, utiliza
            a data/hora atual.

    Returns:
        Dicionário consolidado contendo:
            - total_tarefas (int): Quantidade total de tarefas recebidas.
            - tarefas_por_status (dict): Tarefas agrupadas por status,
              ordenadas por data_prazo crescente.
            - carga_por_responsavel (dict): Visão por responsável com
              total_atribuidas, pendentes, concluidas e atrasadas.
            - tarefas_atrasadas (list): Tarefas pendentes com prazo vencido,
              incluindo horas_atraso.
            - taxa_conclusao_percentual (float): Percentual de conclusão
              sobre tarefas ativas (excluindo canceladas).

    Raises:
        ValueError: Se qualquer regra de negócio for violada (RN-01 a RN-06).
    """
    logger.info("Iniciando organização de %d tarefa(s).", len(tarefas))

    # Resolver data de referência
    if data_referencia is None:
        data_ref = datetime.now()
    else:
        data_ref = _parse_datetime(data_referencia, "data_referencia")

    # RN-05: Lista vazia retorna estrutura zerada
    if not tarefas:
        logger.info("Lista de tarefas vazia. Retornando estrutura zerada.")
        return {
            "total_tarefas": 0,
            "tarefas_por_status": {},
            "carga_por_responsavel": {},
            "tarefas_atrasadas": [],
            "taxa_conclusao_percentual": 0.0,
        }

    # RN-06: Verificar IDs duplicados
    _validar_ids_unicos(tarefas)

    # Validar cada tarefa individualmente (RN-01, RN-02, RN-06 domínio)
    for tarefa in tarefas:
        _validar_tarefa(tarefa)

    # Processar e consolidar
    tarefas_por_status: dict[str, list[dict[str, Any]]] = {}
    carga_por_responsavel: dict[str, dict[str, int]] = {}
    tarefas_atrasadas: list[dict[str, Any]] = []
    total_concluidas: int = 0
    total_ativas: int = 0

    for tarefa in tarefas:
        status: str = tarefa["status"]
        responsavel: str = tarefa["responsavel"].strip()
        data_prazo: datetime = _parse_datetime(tarefa["data_prazo"], "data_prazo")

        # Agrupar por status
        tarefas_por_status.setdefault(status, []).append(tarefa)

        # Calcular carga por responsável
        if responsavel not in carga_por_responsavel:
            carga_por_responsavel[responsavel] = _inicializar_carga(responsavel)
        carga = carga_por_responsavel[responsavel]
        carga["total_atribuidas"] += 1

        if status in STATUS_PENDENTES:
            carga["pendentes"] += 1

            # RN-03: Detectar atraso
            if data_prazo < data_ref:
                carga["atrasadas"] += 1
                horas_atraso = (data_ref - data_prazo).total_seconds() / 3600
                tarefas_atrasadas.append({
                    **tarefa,
                    "horas_atraso": round(horas_atraso, 2),
                })
                logger.warning(
                    "Tarefa '%s' atrasada em %.2f hora(s).",
                    tarefa.get("id"),
                    horas_atraso,
                )

        elif status == "CONCLUIDA":
            carga["concluidas"] += 1

        # Contabilizar ativas (excluindo CANCELADA)
        if status != "CANCELADA":
            total_ativas += 1
        if status == "CONCLUIDA":
            total_concluidas += 1

    # RN-04: Ordenar cada grupo por data_prazo ascendente
    for grupo in tarefas_por_status.values():
        grupo.sort(key=lambda t: _parse_datetime(t["data_prazo"], "data_prazo"))

    # RN-05: Taxa de conclusão sem divisão por zero
    if total_ativas == 0:
        taxa_conclusao: float = 0.0
    else:
        taxa_conclusao = (total_concluidas / total_ativas) * 100

    resultado: dict[str, Any] = {
        "total_tarefas": len(tarefas),
        "tarefas_por_status": tarefas_por_status,
        "carga_por_responsavel": carga_por_responsavel,
        "tarefas_atrasadas": tarefas_atrasadas,
        "taxa_conclusao_percentual": taxa_conclusao,
    }

    logger.info(
        "Organização concluída: %d tarefa(s), %.1f%% de conclusão.",
        resultado["total_tarefas"],
        taxa_conclusao,
    )

    return resultado
