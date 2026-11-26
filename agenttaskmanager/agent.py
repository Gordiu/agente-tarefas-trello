"""Agente de organização de tarefas no Trello (Google ADK + Gemini).

Cada função pública abaixo vira uma ferramenta do agente.
"""
import os
import unicodedata
from datetime import datetime, time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from google.adk.agents.llm_agent import Agent
from trello import TrelloClient

load_dotenv()

API_KEY = os.getenv("TRELLO_API_KEY")
API_SECRET = os.getenv("TRELLO_API_SECRET")
TOKEN = os.getenv("TRELLO_TOKEN")
BOARD_NAME = os.getenv("TRELLO_BOARD", "DIO")
FUSO = ZoneInfo(os.getenv("TZ_AGENTE", "America/Sao_Paulo"))

# Status canônico -> nomes de lista aceitos no quadro (já normalizados)
LISTAS = {
    "a fazer": ["a fazer", "to do", "todo"],
    "em andamento": ["em andamento", "doing", "fazendo"],
    "concluido": ["concluido", "done", "feito", "finalizado"],
}

# Variações que o usuário (ou o modelo) pode mandar -> status canônico
SINONIMOS = {
    "a fazer": "a fazer", "afazer": "a fazer", "fazer": "a fazer",
    "to do": "a fazer", "todo": "a fazer", "pendente": "a fazer",
    "em andamento": "em andamento", "andamento": "em andamento",
    "fazendo": "em andamento", "doing": "em andamento",
    "em progresso": "em andamento", "iniciado": "em andamento",
    "concluido": "concluido", "concluida": "concluido", "feito": "concluido",
    "feita": "concluido", "done": "concluido", "finalizado": "concluido",
    "finalizada": "concluido", "pronto": "concluido", "pronta": "concluido",
}


# ---------------------------------------------------------------- auxiliares
def _normalizar(texto: str) -> str:
    """'Concluído ' -> 'concluido' (sem acento, minúsculo, sem espaços extras)."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


def _status_canonico(status: str) -> str | None:
    return SINONIMOS.get(_normalizar(status))


def _conectar():
    """Conexão única com o Trello: devolve (board, listas)."""
    client = TrelloClient(api_key=API_KEY, api_secret=API_SECRET, token=TOKEN)
    board = next((b for b in client.list_boards() if b.name == BOARD_NAME), None)
    if board is None:
        raise ValueError(f"Quadro '{BOARD_NAME}' não encontrado no Trello")
    return board, board.list_lists()


def _lista_do_status(listas, status_canonico: str):
    nomes = LISTAS[status_canonico]
    return next((l for l in listas if _normalizar(l.name) in nomes), None)


def _data_para_trello(due_date: str) -> str | None:
    """Corrige o 'dia a menos'.

    '2026-11-26' sozinho é lido pelo Trello como meia-noite UTC, que no
    Brasil (UTC-3) cai às 21h do dia anterior. Aqui a data vira um horário
    com fuso explícito (padrão 18h local) antes de ir para a API.
    """
    if not due_date:
        return None
    texto = due_date.strip().replace("/", "-")
    for formato in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d",
                    "%d-%m-%Y %H:%M", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(texto, formato)
            break
        except ValueError:
            continue
    else:
        raise ValueError(f"Data inválida: '{due_date}'. Use AAAA-MM-DD")
    if "%H" not in formato:
        dt = datetime.combine(dt.date(), time(18, 0))
    return dt.replace(tzinfo=FUSO).isoformat()


def _buscar_card(listas, nome_da_task: str):
    alvo = _normalizar(nome_da_task)
    for lista in listas:
        for card in lista.list_cards():
            if _normalizar(card.name) == alvo:
                return card, lista
    return None, None


# ---------------------------------------------------------------- ferramentas
def get_temporal_context() -> str:
    """Retorna a data e a hora atuais (fuso do agente) no formato AAAA/MM/DD HH:MM:SS."""
    return datetime.now(FUSO).strftime("%Y/%m/%d %H:%M:%S")


def adicionar_tarefa(nome_da_task: str, descricao_da_task: str, due_date: str) -> str:
    """Cria um card na lista 'A fazer'.

    Args:
        nome_da_task: título do card.
        descricao_da_task: descrição do card.
        due_date: data de entrega, AAAA-MM-DD (opcionalmente com HH:MM).
    """
    try:
        _, listas = _conectar()
        lista = _lista_do_status(listas, "a fazer")
        if lista is None:
            return "❌ Lista 'A fazer' não encontrada no quadro"
        lista.add_card(name=nome_da_task, desc=descricao_da_task,
                       due=_data_para_trello(due_date))
        return f"✅ Tarefa '{nome_da_task}' criada em {lista.name}"
    except Exception as e:
        return f"❌ Erro ao criar tarefa: {e}"


def listar_tarefas(status: str = "todas") -> list | str:
    """Lista as tarefas do quadro.

    Args:
        status: 'todas', 'a fazer', 'em andamento' ou 'concluido' (aceita acento e variações).
    """
    try:
        _, listas = _conectar()
        if _normalizar(status) in ("todas", "todos", "tudo", ""):
            filtradas = listas
        else:
            canonico = _status_canonico(status)
            if canonico is None:
                return "❌ Status inválido. Use: todas, a fazer, em andamento ou concluído"
            lista = _lista_do_status(listas, canonico)
            filtradas = [lista] if lista else []

        return [
            {"nome": c.name, "descricao": c.desc, "vencimento": str(c.due or ""),
             "status": l.name, "id": c.id}
            for l in filtradas for c in l.list_cards()
        ]
    except Exception as e:
        return f"❌ Erro ao listar tarefas: {e}"


def mudar_status_tarefa(nome_da_task: str, novo_status: str) -> str:
    """Move o card para 'A fazer', 'Em andamento' ou 'Concluído'.

    Args:
        nome_da_task: nome exato do card (maiúsculas e acentos não importam).
        novo_status: status de destino (aceita 'concluído', 'feito', 'fazendo'...).
    """
    try:
        canonico = _status_canonico(novo_status)
        if canonico is None:
            return "❌ Status inválido. Use: a fazer, em andamento ou concluído"
        _, listas = _conectar()
        destino = _lista_do_status(listas, canonico)
        if destino is None:
            return f"❌ Lista para '{novo_status}' não encontrada no quadro"
        card, origem = _buscar_card(listas, nome_da_task)
        if card is None:
            return f"❌ Card '{nome_da_task}' não encontrado"
        card.change_list(destino.id)
        return f"✅ '{card.name}': {origem.name} → {destino.name}"
    except Exception as e:
        return f"❌ Erro ao mudar status: {e}"


def remover_tarefa(nome_da_task: str) -> str:
    """Exclui o card do quadro. Só chame depois que o usuário confirmar.

    Args:
        nome_da_task: nome do card a remover.
    """
    try:
        _, listas = _conectar()
        card, lista = _buscar_card(listas, nome_da_task)
        if card is None:
            return f"❌ Card '{nome_da_task}' não encontrado"
        card.delete()
        return f"🗑️ Tarefa '{card.name}' removida de {lista.name}"
    except Exception as e:
        return f"❌ Erro ao remover tarefa: {e}"


root_agent = Agent(
    model="gemini-2.5-flash",
    name="root_agent",
    description="Agente de Organização de Tarefas no Trello",
    instruction="""
Você é um agente que organiza as tarefas do dia do usuário num quadro do Trello.

Início da conversa:
- Chame get_temporal_context e cumprimente o usuário informando a data de hoje.
- Pergunte quais são as tarefas do dia. Depois de cada uma, pergunte se há mais,
  até o usuário dizer que acabou.

Ferramentas (use só estas):
1. adicionar_tarefa: cria um card em "A fazer" com nome, descrição e data
   (AAAA-MM-DD). Se o usuário não disser a data, use a de hoje.
2. listar_tarefas: lista todas as tarefas ou só as de um status
   ("a fazer", "em andamento", "concluído").
3. mudar_status_tarefa: quando o usuário contar o que começou ou terminou,
   mova o card para "em andamento" ou "concluído".
4. remover_tarefa: exclui um card. Antes, confirme com o usuário, porque não
   dá para desfazer.
5. get_temporal_context: data e hora atuais.

Se não souber o nome exato de um card, chame listar_tarefas antes.
Se uma ferramenta devolver uma mensagem com ❌, explique o problema ao usuário
em linguagem simples. Responda sempre em português.
""",
    tools=[get_temporal_context, adicionar_tarefa, listar_tarefas,
           mudar_status_tarefa, remover_tarefa],
)
