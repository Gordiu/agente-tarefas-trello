"""Testes das ferramentas com um Trello falso (não usa rede nem cota do Gemini).

Rodar: python -m pytest -q
"""
from unittest.mock import patch

import pytest

from agenttaskmanager import agent


class FakeCard:
    def __init__(self, name, lista, desc="", due=None):
        self.id, self.name, self.desc, self.due, self.lista = name, name, desc, due, lista

    def change_list(self, list_id):
        self.lista.cards.remove(self)
        destino = next(l for l in self.lista.board.listas if l.id == list_id)
        destino.cards.append(self)
        self.lista = destino

    def delete(self):
        self.lista.cards.remove(self)


class FakeList:
    def __init__(self, name, board):
        self.id, self.name, self.board, self.cards = name, name, board, []

    def list_cards(self):
        return list(self.cards)

    def add_card(self, name, desc=None, due=None):
        self.cards.append(FakeCard(name, self, desc, due))


class FakeBoard:
    def __init__(self):
        self.listas = []
        self.listas = [FakeList(n, self) for n in ("A fazer", "Em andamento", "Concluído")]


@pytest.fixture
def board():
    b = FakeBoard()
    with patch.object(agent, "_conectar", return_value=(b, b.listas)):
        yield b


def test_data_nao_perde_um_dia():
    assert agent._data_para_trello("2026-11-26") == "2026-11-26T18:00:00-03:00"
    assert agent._data_para_trello("26/11/2026 09:30") == "2026-11-26T09:30:00-03:00"


@pytest.mark.parametrize("status", ["concluído", "Concluido", "CONCLUÍDO", "feito", "done"])
def test_status_com_acento_e_variacoes(board, status):
    agent.adicionar_tarefa("Estudar ADK", "aula 3", "2026-11-26")
    msg = agent.mudar_status_tarefa("estudar adk", status)
    assert msg.startswith("✅")
    assert board.listas[2].cards[0].name == "Estudar ADK"


def test_status_invalido(board):
    assert agent.mudar_status_tarefa("x", "amanhã").startswith("❌ Status inválido")


def test_listar_por_status(board):
    agent.adicionar_tarefa("A", "", "2026-11-26")
    agent.adicionar_tarefa("B", "", "2026-11-26")
    agent.mudar_status_tarefa("B", "fazendo")
    assert [t["nome"] for t in agent.listar_tarefas("em andamento")] == ["B"]
    assert len(agent.listar_tarefas()) == 2


def test_remover_tarefa(board):
    agent.adicionar_tarefa("Apagar", "", "2026-11-26")
    assert agent.remover_tarefa("apagar").startswith("🗑️")
    assert agent.listar_tarefas() == []


def test_erros_viram_mensagem():
    with patch.object(agent, "_conectar", side_effect=ValueError("Quadro 'DIO' não encontrado")):
        for msg in (agent.adicionar_tarefa("a", "b", "2026-11-26"),
                    agent.listar_tarefas(), agent.mudar_status_tarefa("a", "feito"),
                    agent.remover_tarefa("a")):
            assert msg.startswith("❌") and "DIO" in msg
