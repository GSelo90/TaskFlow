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

## Estrutura do Projeto

```text
TaskFlow/
├── manage.py                         # Utilitário CLI do Django
├── requirements.txt                  # Dependências (Django, Gunicorn, WhiteNoise, Psycopg)
├── Dockerfile                        # Build multi-stage com usuário não-root (UID 1000)
├── .dockerignore                     # Exclusões do contexto de build Docker
├── docker-entrypoint.sh              # Entrypoint (migrações opcionais via RUN_MIGRATIONS)
├── compose.yaml                      # Orquestração local (TaskFlow + PostgreSQL 16)
├── .env.example                      # Modelo de variáveis de ambiente para Docker Compose
├── README.md                         # Documentação do projeto
├── k8s/                              # Manifestos Kubernetes (Minikube)
│   ├── 00-namespace.yaml             # Namespace isolado (taskflow)
│   ├── 01-configmap.yaml             # Variáveis não sensíveis (12-Factor)
│   ├── 02-secret.yaml                # Credenciais e SECRET_KEY
│   ├── 03-postgres.yaml              # PVC (1Gi), Service ClusterIP e StatefulSet PostgreSQL
│   ├── 04-web-deployment.yaml        # Deployment (2 réplicas), initContainers e probes
│   ├── 05-web-service.yaml           # Service ClusterIP (porta 80 -> 8000)
│   ├── 06-ingress.yaml               # Ingress NGINX (host taskflow.local)
│   └── 07-hpa.yaml                   # HorizontalPodAutoscaler (2 a 5 réplicas por CPU)
├── taskflow/                         # Configurações globais do projeto Django
│   ├── __init__.py
│   ├── asgi.py                       # Ponto de entrada ASGI
│   ├── settings.py                   # Configurações 12-Factor (PostgreSQL no container / SQLite local)
│   ├── urls.py                       # Rotas raiz ('/', '/health/', '/ready/', '/admin/', '/api/')
│   └── wsgi.py                       # Ponto de entrada WSGI (Gunicorn)
└── tasks/                            # App principal de gestão de tarefas
    ├── __init__.py
    ├── admin.py
    ├── apps.py                       # Configuração TasksConfig
    ├── models.py                     # Reservado para modelos ORM futuros
    ├── organizer.py                  # Núcleo de regras de negócio e consolidação
    ├── urls.py                       # Rota 'organizar/'
    ├── views.py                      # Views HTTP (index, organizar, health e ready)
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
* **`health_view(request: HttpRequest) -> JsonResponse`** (`GET /health/`)
  * Endpoint de *liveness probe*: retorna HTTP 200 (`{"status": "ok"}`) confirmando que o processo WSGI está ativo.
* **`ready_view(request: HttpRequest) -> JsonResponse`** (`GET /ready/`)
  * Endpoint de *readiness probe*: valida a conexão ativa com o banco de dados (`connection.ensure_connection()`), retornando HTTP 200 (`{"status": "ready", "database": "ok"}`) ou HTTP 503 caso o banco esteja indisponível.

---

### 3. Interface Web — `tasks/templates/tasks/index.html`

Template único em HTML, CSS (paleta grafite escuro com títulos em azulado, mantendo verde para sucesso e vermelho para erros/atrasos) e JavaScript puro:

* **Cadastro de Tarefas (`adicionarTarefa`):** Valida campos obrigatórios, unicidade de ID e impede `data_prazo < data_criacao` já no navegador, além de sincronizar o atributo `min` do campo de prazo com a data de criação (`sincronizarMinimoPrazo`).
* **Tabela de Tarefas Cadastradas (`renderTaskList`):** Exibe ID, título, botão **Ver descrição**, responsável, prioridade, criação, prazo, status e ações (**Editar** e **Remover**).
* **Modal de Descrição (`abrirModalDescricao` / `fecharModalDescricao`):** Exibe a descrição completa sem comprometer o layout da tabela.
* **Modal de Edição (`abrirModalEdicao` / `salvarEdicao` / `fecharModalEdicao`):** Permite editar todos os campos da tarefa mantendo as mesmas validações e atualizando os resultados automaticamente quando já visíveis.
* **Consolidação (`organizarTarefas` / `renderResults`):** Envia as tarefas para `/api/organizar/` e renderiza métricas, colunas por status, tabela de carga por responsável e lista de tarefas atrasadas.

---

## Arquitetura de Conteinerização e Orquestração (Docker & Kubernetes)

O projeto segue os princípios **12-Factor App** para garantir portabilidade entre desenvolvimento local, Docker Compose e Kubernetes:

```mermaid
flowchart LR
    User["Navegador / Cliente API"] --> Ingress["Ingress (NGINX)"]
    Ingress --> SvcWeb["Service ClusterIP (taskflow-web:80)"]
    SvcWeb --> Pod1["Pod Django + Gunicorn (Réplica 1)"]
    SvcWeb --> Pod2["Pod Django + Gunicorn (Réplica 2)"]
    Pod1 --> SvcDB["Service ClusterIP (taskflow-db:5432)"]
    Pod2 --> SvcDB
    SvcDB --> PG["StatefulSet PostgreSQL"]
    PG --> PVC["PersistentVolumeClaim (postgres-pvc)"]
```

### Principais Decisões Arquiteturais

* **Imagem Multi-stage e Usuário Não-Root (`Dockerfile`):** Baseada em `python:3.13-slim`, separa o estágio de build de dependências (`/opt/venv`) do runtime final e executa o Gunicorn com UID/GID `1000:1000` (compatível com `runAsNonRoot: true` no Kubernetes).
* **Servidor WSGI + Estáticos (`Gunicorn` + `WhiteNoise`):** Substitui o `runserver` de desenvolvimento por múltiplos workers WSGI e serve arquivos estáticos diretamente pelo container quando `DJANGO_DEBUG=False`.
* **Desacoplamento de Banco (PostgreSQL em Container Separado):** Em `taskflow/settings.py`, a aplicação usa PostgreSQL automaticamente quando `DB_HOST` está definido e mantém SQLite como fallback local. Isso permite escalar os Pods da aplicação horizontalmente sem conflito de escrita do SQLite.
* **Persistência e Orquestração no Kubernetes (`k8s/`):**
  * `Namespace` (`taskflow`) para isolamento lógico;
  * `ConfigMap` e `Secret` para injetar configurações e credenciais fora da imagem;
  * `StatefulSet` + `PersistentVolumeClaim` (`1Gi`) + `Service` interno (`ClusterIP`) para o PostgreSQL, isolado de acesso externo;
  * `Deployment` (`taskflow-web`) com 2 réplicas, `RollingUpdate` (`maxUnavailable: 0`), `initContainers` (`wait-for-db` + `migrate`), `readinessProbe` (`/ready/`), `livenessProbe` (`/health/`) e `resources`;
  * `Ingress` (NGINX) e `HorizontalPodAutoscaler` (escala de 2 a 5 réplicas ao atingir 70% de uso de CPU).

---

## Como Executar

### Opção 1 — Execução Local (Python + SQLite)

1. **Acesse a pasta do projeto e ative o ambiente virtual:**
   ```bash
   cd TaskFlow
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Instale as dependências:**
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

5. **Acesse no navegador:** `http://127.0.0.1:8000/`

---

### Opção 2 — Execução com Docker e Docker Compose (TaskFlow + PostgreSQL)

> **Pré-requisito:** Docker Desktop em execução. Não é necessário ativar `.venv` nem instalar dependências Python no host.

1. **(Opcional) Crie um arquivo `.env` a partir do modelo:**
   ```bash
   cp .env.example .env
   ```

2. **Suba os containers com build:**
   ```bash
   docker compose up --build
   ```

3. **Valide os endpoints:**
   * Interface web: `http://localhost:8000/`
   * Liveness: `http://localhost:8000/health/` (`{"status": "ok"}`)
   * Readiness (conexão com PostgreSQL): `http://localhost:8000/ready/` (`{"status": "ready", "database": "ok"}`)

4. **Para encerrar os containers:**
   ```bash
   docker compose down
   ```

---

### Opção 3 — Orquestração com Kubernetes (Minikube + Docker Hub)

> **Pré-requisitos:** Docker Desktop, `kubectl` e `minikube` (`brew install minikube`).

#### A) Executar a aplicação no Kubernetes (usuário comum / avaliador)

Não é necessário fazer `docker login`, `docker build` nem `docker push`: o manifesto [04-web-deployment.yaml](k8s/04-web-deployment.yaml) já aponta para a imagem pública `diogolucena1/taskflow:1.0.0` no Docker Hub, que o Kubernetes baixa automaticamente.

1. **Inicie o Minikube e habilite Ingress e Metrics Server (para o HPA):**
   ```bash
   minikube start --driver=docker
   minikube addons enable ingress
   minikube addons enable metrics-server
   ```

2. **Aplique todos os manifestos Kubernetes e acompanhe os Pods:**
   ```bash
   kubectl apply -f k8s/
   kubectl get pods -n taskflow -w
   ```
   Aguarde `postgres-0` e as 2 réplicas `taskflow-web-...` ficarem com `STATUS: Running` e `READY: 1/1` (`Ctrl + C` para sair).

3. **Acesse a aplicação:**
   * **Via `port-forward` (mais rápido):**
     ```bash
     kubectl port-forward -n taskflow svc/taskflow-web 8080:80
     ```
     Acesse `http://localhost:8080/` e `http://localhost:8080/ready/`.
   * **Via `Ingress` (`http://taskflow.local`):** mantenha `minikube tunnel` rodando em outro terminal e adicione `127.0.0.1 taskflow.local` ao `/etc/hosts`.

4. **Comandos úteis para validação (HPA, auto-recuperação e persistência):**
   ```bash
   # Verificar métricas de CPU e estado do autoscaler
   kubectl get hpa -n taskflow

   # Simular falha de uma réplica e observar o Deployment recriando o Pod
   kubectl delete pod -n taskflow -l app=taskflow-web --wait=false
   kubectl get pods -n taskflow -w

   # Pausar o cluster ao finalizar os testes
   minikube stop
   ```

#### B) Publicar uma nova imagem (apenas se você alterar o código)

Caso modifique o código-fonte e queira distribuir sua própria versão pelo Docker Hub:

```bash
docker login -u <SEU_USUARIO_DOCKERHUB>
docker build -t <SEU_USUARIO_DOCKERHUB>/taskflow:1.0.0 .
docker push <SEU_USUARIO_DOCKERHUB>/taskflow:1.0.0
```
*(Para publicar imagem compatível com Mac Apple Silicon `arm64` e PCs Intel/AMD `amd64` simultaneamente:)*
```bash
docker buildx build --platform linux/amd64,linux/arm64 -t <SEU_USUARIO_DOCKERHUB>/taskflow:1.0.0 --push .
```
Depois, atualize o campo `image:` em `k8s/04-web-deployment.yaml` para `<SEU_USUARIO_DOCKERHUB>/taskflow:1.0.0` e reaplique com `kubectl apply -f k8s/`.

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
