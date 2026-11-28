# TaskFlow

Ferramenta de gestão e organização operacional de tarefas desenvolvida em Python com Django.

---

## Integrantes

* **Diogo Lucas Sobreira de Lucena**
* **Gabriel Sousa Lima**
* **Davi Carneiro da Costa**

**Disciplina:** Integração DevOps

---

## Motivação — Por que escolhemos este projeto?

Escolhemos o **TaskFlow** porque identificamos a necessidade real de uma **ferramenta de produtividade** simples, objetiva e determinística para equipes. No dia a dia operacional, é comum haver falta de visibilidade sobre:

* **O que** precisa ser entregue (título e descrição clara da demanda);
* **Por quem** a atividade está sendo conduzida (atribuição explícita e carga de trabalho por membro);
* **Até quando** o trabalho deve ser concluído (monitoramento de prazos e detecção automática de atrasos).

O TaskFlow centraliza o cadastro, a edição, a validação e a consolidação dessas demandas, transformando uma lista bruta de tarefas em uma visão executável com agrupamento por status, carga individual por responsável, lista de pendências atrasadas e taxa percentual de conclusão.

---

## Molde do Diagrama de Arquitetura

Abaixo está o molde estrutural da arquitetura atual da aplicação, pronto para ser replicado em ferramentas visuais (Draw.io, Lucidchart, Excalidraw, Figma, etc.).

### Diagrama em Blocos (Mermaid)

```mermaid
flowchart TD
    U["Usuário (Navegador)"]

    subgraph FE ["Camada de Apresentação — Frontend (tasks/templates/tasks/index.html)"]
        F1["Formulário de Cadastro\n(validação local de campos, ID único e prazo >= criação)"]
        F2["Tabela de Tarefas Cadastradas\n(Ver descrição via Modal | Editar via Modal | Remover)"]
        F3["Painel de Resultados\n(Métricas | Status | Carga por Responsável | Atrasadas)"]
    end

    subgraph DJ ["Camada Web — Django (taskflow/urls.py & tasks/urls.py)"]
        R1["GET /  ->  index_view"]
        R2["POST /api/organizar/  ->  organizar_tarefas_view"]
    end

    subgraph BL ["Camada de Domínio / Regra de Negócio (tasks/organizer.py)"]
        V1["Validações de Contrato\n(_validar_ids_unicos, _validar_tarefa, _parse_datetime)"]
        P1["Processamento e Consolidação\n(organizar_tarefas)"]
    end

    U -->|"Acessa interface"| R1
    R1 -->|"Renderiza HTML/CSS/JS"| FE
    F1 -->|"Adiciona tarefa em memória"| F2
    F2 -->|"Dispara POST JSON\n{ tarefas, data_referencia }"| R2
    R2 -->|"Chama função pura"| V1
    V1 -->|"Válido"| P1
    V1 -->|"ValueError (RN violada)"| R2
    P1 -->|"Dicionário consolidado"| R2
    R2 -->|"HTTP 200 JSON / HTTP 400 / HTTP 422"| F3
```

### Guia de Blocos para Reprodução Manual

Caso deseje desenhar o diagrama do zero em outra ferramenta, utilize esta divisão em **3 camadas**:

1. **Camada Cliente / Apresentação (Browser)**
   * **Bloco 1:** Interface Web (`index.html`) dividida em:
     * *Cadastro de Tarefas* (formulário com validação prévia de campos obrigatórios, ID único e coerência de datas);
     * *Gerenciamento* (tabela de tarefas cadastradas com modais de **Visualização de Descrição** e **Edição**);
     * *Visualização Analítica* (métricas gerais, colunas por status, tabela de carga por responsável e lista de atrasos).
   * **Comunicação de saída:** Requisição assíncrona `fetch` (`POST /api/organizar/`) enviando `Content-Type: application/json`.

2. **Camada de Roteamento e Controle (Django Web)**
   * **Roteador Principal (`taskflow/urls.py`):**
     * `/` -> `tasks.views.index_view`
     * `/admin/` -> Django Admin
     * `/api/` -> delega para `tasks/urls.py`
   * **Roteador do App (`tasks/urls.py`):**
     * `organizar/` -> `tasks.views.organizar_tarefas_view`
   * **Camada de Views (`tasks/views.py`):**
     * Recebe HTTP, faz parsing do JSON, trata erros de entrada (`HTTP 400`), captura `ValueError` de negócio (`HTTP 422`) e serializa o resultado (`HTTP 200`).

3. **Camada de Negócio / Núcleo (Python Puro)**
   * **Módulo Organizador (`tasks/organizer.py`):**
     * Desacoplado de banco de dados (recebe lista de dicionários e `data_referencia` opcional);
     * Valida unicidade de IDs e regras de negócio (RN-01 a RN-06);
     * Calcula agrupamento ordenado por `data_prazo`, carga por responsável, atrasos em horas e taxa de conclusão;
     * Registra eventos e alertas via `logging`.

---

## Estrutura do Projeto

```text
TaskFlow/
├── manage.py                         # Utilitário CLI do Django
├── requirements.txt                  # Dependência principal (Django>=5.0,<7.0)
├── db.sqlite3                        # Banco SQLite padrão (admin/auth/sessions)
├── README.md                         # Documentação do projeto
├── taskflow/                         # Configurações globais do projeto Django
│   ├── __init__.py
│   ├── asgi.py                       # Ponto de entrada ASGI
│   ├── settings.py                   # Configurações (INSTALLED_APPS inclui 'tasks')
│   ├── urls.py                       # Rotas raiz ('/', '/admin/', '/api/')
│   └── wsgi.py                       # Ponto de entrada WSGI
└── tasks/                            # App principal de gestão de tarefas
    ├── __init__.py
    ├── admin.py
    ├── apps.py                       # Configuração TasksConfig
    ├── models.py                     # Reservado para modelos ORM futuros
    ├── organizer.py                  # Núcleo de regras de negócio e consolidação
    ├── urls.py                       # Rota 'organizar/'
    ├── views.py                      # Views HTTP (index_view e organizar_tarefas_view)
    ├── migrations/
    │   └── __init__.py
    └── templates/
        └── tasks/
            └── index.html            # Interface web (HTML + CSS + JS)
```

---

## Documentação do Código

### 1. Núcleo de Negócio — `tasks/organizer.py`

Módulo Python puro com tipagem estática (*type hints*), docstrings no padrão Google e observabilidade via `logging`.

#### Constantes de Domínio
* `PRIORIDADES_VALIDAS`: `{"BAIXA", "MEDIA", "ALTA"}`
* `STATUS_VALIDOS`: `{"A_FAZER", "EM_ANDAMENTO", "CONCLUIDA", "CANCELADA"}`
* `STATUS_PENDENTES`: `{"A_FAZER", "EM_ANDAMENTO"}`

#### Contrato de Entrada (`Tarefa`)
Cada item da lista recebida por `organizar_tarefas` deve ser um dicionário contendo:

| Campo | Tipo | Obrigatório | Restrições |
| :--- | :--- | :--- | :--- |
| `id` | `str \| int` | Sim | Identificador único na entrada |
| `titulo` | `str` | Sim | String não vazia após `strip()` |
| `descricao` | `str` | Sim | String não vazia após `strip()` (separada do título) |
| `responsavel` | `str` | Sim | String não vazia após `strip()` |
| `prioridade` | `str` | Sim | `"BAIXA"`, `"MEDIA"` ou `"ALTA"` |
| `data_criacao` | `str \| datetime` | Sim | Formato ISO 8601 (`YYYY-MM-DDTHH:MM:SS`) ou `datetime` |
| `data_prazo` | `str \| datetime` | Sim | Formato ISO 8601 ou `datetime`; não pode ser menor que `data_criacao` |
| `status` | `str` | Sim | `"A_FAZER"`, `"EM_ANDAMENTO"`, `"CONCLUIDA"` ou `"CANCELADA"` |

#### Funções do Módulo

* **`organizar_tarefas(tarefas: list[dict[str, Any]], data_referencia: str | datetime | None = None) -> dict[str, Any]`**
  * Função pública principal. Se `data_referencia` for `None`, usa `datetime.now()`.
  * Caso `tarefas` seja vazia, retorna estrutura com contadores zerados e listas/dicionários vazios.
  * Executa validação de IDs únicos e validação individual de cada tarefa.
  * Retorna um dicionário com:
    * `total_tarefas` (`int`): total de tarefas recebidas;
    * `tarefas_por_status` (`dict[str, list[dict]]`): agrupadas por status e ordenadas por `data_prazo` ascendente;
    * `carga_por_responsavel` (`dict[str, dict[str, int]]`): contém `total_atribuidas`, `pendentes`, `concluidas` e `atrasadas` por responsável;
    * `tarefas_atrasadas` (`list[dict]`): tarefas pendentes (`A_FAZER` ou `EM_ANDAMENTO`) com `data_prazo < data_referencia`, acrescidas de `horas_atraso` (arredondado para 2 casas decimais);
    * `taxa_conclusao_percentual` (`float`): `(concluidas / total_ativas) * 100`, desconsiderando `"CANCELADA"` (retorna `0.0` se `total_ativas == 0`).
  * Dispara `ValueError` em violações de contrato.

* **`_parse_datetime(valor: str | datetime, campo: str) -> datetime`**
  * Converte string ISO 8601 via `datetime.fromisoformat` ou retorna o `datetime` diretamente. Dispara `ValueError` em formato inválido.

* **`_validar_tarefa(tarefa: dict[str, Any]) -> None`**
  * Valida `titulo`, `descricao` e `responsavel` não vazios (RN-01), domínio de `prioridade` e `status` (RN-06), e coerência temporal `data_prazo >= data_criacao` (RN-02).

* **`_validar_ids_unicos(tarefas: list[dict[str, Any]]) -> None`**
  * Garante que não existam dois registros com o mesmo `id` na mesma entrada (RN-06).

* **`_inicializar_carga(responsavel: str) -> dict[str, int]`**
  * Cria o dicionário inicial zerado para contabilização de carga por responsável.

#### Regras de Negócio Implementadas
* **RN-01 (Clareza de Escopo e Responsabilidade):** `titulo`, `descricao` e `responsavel` obrigatórios e não vazios.
* **RN-02 (Coerência Temporal):** `data_prazo` não pode ser anterior à `data_criacao`.
* **RN-03 (Critério de Atraso):** Somente tarefas `"A_FAZER"` ou `"EM_ANDAMENTO"` com `data_prazo < data_referencia` entram em `tarefas_atrasadas`.
* **RN-04 (Ordenação por Prazo):** Grupos em `tarefas_por_status` ordenados em ordem cronológica ascendente de `data_prazo`.
* **RN-05 (Entrada Vazia ou Sem Ativas):** Retorna indicadores zerados (`0` / `0.0`) sem erro de divisão por zero.
* **RN-06 (Domínio e Unicidade):** Valores fora do domínio ou `id` duplicado disparam `ValueError`.

---

### 2. Camada HTTP e Rotas — `tasks/views.py`, `tasks/urls.py`, `taskflow/urls.py`

* **`index_view(request: HttpRequest) -> HttpResponse`** (`GET /`)
  * Renderiza o template `tasks/templates/tasks/index.html`.
* **`organizar_tarefas_view(request: HttpRequest) -> JsonResponse`** (`POST /api/organizar/`)
  * Espera corpo JSON com `{"tarefas": [...], "data_referencia": "..."}` (`data_referencia` opcional).
  * **HTTP 200:** Retorna o dicionário consolidado em JSON.
  * **HTTP 400:** Corpo JSON inválido ou campo `tarefas` não é uma lista.
  * **HTTP 422:** Violação de regra de negócio (`ValueError` levantado por `organizar_tarefas`).

---

### 3. Interface Web — `tasks/templates/tasks/index.html`

Template único em HTML, CSS (paleta grafite escuro com títulos em azulado, mantendo verde para sucesso e vermelho para erros/atrasos) e JavaScript puro:

* **Cadastro de Tarefas (`adicionarTarefa`):** Valida campos obrigatórios, unicidade de ID e impede `data_prazo < data_criacao` já no navegador, além de sincronizar o atributo `min` do campo de prazo com a data de criação (`sincronizarMinimoPrazo`).
* **Tabela de Tarefas Cadastradas (`renderTaskList`):** Exibe ID, título, botão **Ver descrição**, responsável, prioridade, criação, prazo, status e ações (**Editar** e **Remover**).
* **Modal de Descrição (`abrirModalDescricao` / `fecharModalDescricao`):** Exibe a descrição completa sem comprometer o layout da tabela.
* **Modal de Edição (`abrirModalEdicao` / `salvarEdicao` / `fecharModalEdicao`):** Permite editar todos os campos da tarefa mantendo as mesmas validações e atualizando os resultados automaticamente quando já visíveis.
* **Consolidação (`organizarTarefas` / `renderResults`):** Envia as tarefas para `/api/organizar/` e renderiza métricas, colunas por status, tabela de carga por responsável e lista de tarefas atrasadas.

---

## Como Executar Localmente

1. **Acesse a pasta do projeto e ative o ambiente virtual:**
   ```bash
   cd TaskFlow
   source .venv/bin/activate
   ```

2. **Instale as dependências (caso ainda não estejam instaladas):**
   ```bash
   pip install -r requirements.txt
   ```

3. **Aplique as migrações padrão do Django (necessário apenas na primeira execução):**
   ```bash
   python manage.py migrate
   ```

4. **Inicie o servidor de desenvolvimento:**
   ```bash
   python manage.py runserver
   ```

5. **Acesse no navegador:**
   ```text
   http://127.0.0.1:8000/
   ```

### Exemplo de Uso Direto da API (`POST /api/organizar/`)

```bash
curl -X POST http://127.0.0.1:8000/api/organizar/ \
  -H "Content-Type: application/json" \
  -d '{
    "data_referencia": "2026-11-28T12:00:00",
    "tarefas": [
      {
        "id": "T001",
        "titulo": "Configurar pipeline CI/CD",
        "descricao": "Criar workflow de build e deploy automatizado.",
        "responsavel": "Diogo",
        "prioridade": "ALTA",
        "data_criacao": "2026-11-20T09:00:00",
        "data_prazo": "2026-11-30T18:00:00",
        "status": "A_FAZER"
      }
    ]
  }'
```
