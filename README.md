# 🗂️ Agente de Tarefas no Trello

Agente de IA em Python, feito com o **Google ADK** e o **Gemini**, que organiza as tarefas do dia num quadro do **Trello** a partir de uma conversa.

Projeto do desafio **"Criando um Agente para Automatizar um Fluxo de Trabalho"** da DIO, baseado no [agent04 do repositório da DIO](https://github.com/digitalinnovationone/agent-carbon-footprint/tree/main/agents/agent04).

<!-- Print da conversa no adk web ao lado do quadro: salve em docs/img/demo.png e troque este comentário por:
![Conversa no adk web ao lado do quadro](docs/img/demo.png) -->

## O que o agente faz

Assim que a conversa começa, ele informa a data de hoje e pergunta quais são as tarefas do dia. Para cada tarefa ele cria um card. Depois, quando você conta o que começou ou terminou, ele move o card.

| Ferramenta | O que faz |
|---|---|
| `get_temporal_context` | Devolve a data e a hora atuais |
| `adicionar_tarefa` | Cria um card em **A fazer** com nome, descrição e data |
| `listar_tarefas` | Lista todas as tarefas ou só as de um status |
| `mudar_status_tarefa` | Move o card entre **A fazer**, **Em andamento** e **Concluído** |
| `remover_tarefa` | Exclui um card, depois de pedir confirmação *(nova)* |

O ADK lê o nome, a docstring e os parâmetros de cada função Python e entrega isso ao Gemini como uma ferramenta. O modelo decide qual chamar pela instrução do agente e pelo que você escreve.

## Estrutura

```
agente-tarefas-trello/
├── agenttaskmanager/
│   ├── __init__.py
│   ├── agent.py          # ferramentas + root_agent
│   └── .env.exemplo      # modelo das credenciais
├── docs/
│   ├── guia-trello.md    # passo a passo da chave, segredo e token
│   └── img/              # prints da demonstração
├── tests/test_tools.py   # testes com Trello falso
├── requirements.txt
└── .gitignore            # .env fica fora do Git
```

## Como rodar

**Pré-requisitos:** Python 3.10 ou superior, uma conta no Trello e uma chave gratuita do [Google AI Studio](https://aistudio.google.com/apikey).

### 1. Trello

1. Crie um quadro chamado **DIO** com as listas **A fazer**, **Em andamento** e **Concluído**. Para usar outro nome, defina `TRELLO_BOARD` no `.env`.
2. Registre um app em <https://trello.com/power-ups/admin/> e gere a **chave**, o **segredo** e o **token**. O passo a passo está em [`docs/guia-trello.md`](docs/guia-trello.md).

### 2. Ambiente

```bash
git clone https://github.com/Gordiu/agente-tarefas-trello.git
cd agente-tarefas-trello
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Credenciais

```bash
cp agenttaskmanager/.env.exemplo agenttaskmanager/.env   # Windows: copy
```

Preencha `GOOGLE_API_KEY`, `TRELLO_API_KEY`, `TRELLO_API_SECRET` e `TRELLO_TOKEN`. O `.env` está no `.gitignore` e nunca vai para o repositório.

### 4. Conversar

```bash
adk web
```

Abra <http://localhost:8000>, escolha **agenttaskmanager** e diga "oi".

## Melhorias em relação ao código base

**Principal: data correta no Trello.** No código original, um card criado para `2026-11-26` aparecia no Trello em 25/11. O motivo é que a data sem horário é lida como meia-noite UTC, que no Brasil (UTC-3) cai às 21h do dia anterior. A função `_data_para_trello` agora transforma a data em um horário com fuso explícito (`2026-11-26T18:00:00-03:00`). O fuso pode ser mudado com `TZ_AGENTE`.

Outras melhorias:

- **Status com acento e variações.** "concluído", "Concluido", "feito", "done", "fazendo" e outras formas agora funcionam. Antes, só "concluido" sem acento era aceito. O texto é normalizado por `_normalizar`, que tira acentos e ignora maiúsculas.
- **Ferramenta `remover_tarefa`.** A instrução original prometia remover tarefas, mas essa ferramenta não existia.
- **try/except em todas as ferramentas.** Um erro vira uma mensagem com ❌ que o agente explica ao usuário, em vez de quebrar a conversa.
- **Conexão única.** A conexão com o Trello, que se repetia em cada ferramenta, agora fica só em `_conectar()`. O nome do quadro saiu do código e foi para o `.env`.
- **Instrução alinhada às ferramentas.** A instrução lista só o que o agente realmente sabe fazer.
- **requirements.txt corrigido.** O pacote `datetime` saiu (ele já vem com o Python). `dotenv` virou `python-dotenv`, e entrou `tzdata` para o fuso funcionar no Windows.

## Como testei

**Testes automáticos sem gastar a cota.** Os testes trocam o Trello por um quadro falso em memória, então não usam a internet nem a chave do Gemini:

```bash
pip install pytest
python -m pytest -q      # 10 passed
```

Eles conferem a data sem o dia a menos, os status com acento e variações, a listagem por status, a remoção e o tratamento de erros.

**Teste real no `adk web`:**

1. "Hoje tenho que estudar ADK e revisar o currículo": os cards aparecem em **A fazer** com a data de hoje, sem o dia a menos.
2. "Comecei a estudar ADK": o card vai para **Em andamento**.
3. "Terminei, está concluído": o card vai para **Concluído**, com acento.
4. "Quais tarefas estão em andamento?": o agente lista só as daquela lista.
5. "Remove a revisão do currículo": o agente pede confirmação e depois exclui o card.

## Tecnologias

Python · Google ADK · Gemini 2.5 Flash · py-trello · python-dotenv
