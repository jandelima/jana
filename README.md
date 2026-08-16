# Jana

Jana é uma assistente pessoal local-first, monousuário e orientada a conversa.
Este repositório contém o primeiro incremento textual: uma aplicação web local
que interpreta entradas com Gemini, persiste o texto original e executa um
conjunto inicial de ações estruturadas.

Este incremento é um protótipo vertical, não a V1 oficial. A visão do produto
está em [jana_especificacao_principios_requisitos.md](jana_especificacao_principios_requisitos.md)
e as decisões, limitações e estado atual estão em
[jana_especificacao_tecnica.md](jana_especificacao_tecnica.md).

## O que funciona

- senha local e sessão por cookie `HttpOnly`;
- conversa textual global com `gemini-3.6-flash`;
- criação inicial de tarefas, eventos, projetos, objetivos e progresso;
- persistência SQLite da entrada, resposta, ações e uso de tokens;
- histórico textual e painel de tarefas;
- interface React responsiva;
- testes automatizados do fluxo principal.

Voz, correções, confirmações, busca, memória semântica, telas completas das
entidades, custo monetário e pesquisa na internet ainda não foram implementados.

## Preparação local

Requisitos: Python 3.12 ou superior e Node.js compatível com Vite 6.

```bash
python3 -m venv .venv
.venv/bin/pip install -e 'backend[dev]'
cp backend/.env.example .env
cd frontend
npm install
cd ..
```

Preencha `JANA_GEMINI_API_KEY` no `.env` da raiz. O arquivo é ignorado pelo Git
e nunca deve ser enviado ao GitHub.

## Executar em desenvolvimento

Em um terminal, na raiz:

```bash
.venv/bin/uvicorn jana.main:app --reload --app-dir backend/src --port 8010
```

Em outro terminal:

```bash
cd frontend
npm run dev
```

Acesse `http://127.0.0.1:5173`. O Vite encaminha `/api` para o backend na porta
8010. Na primeira execução, a interface solicitará uma senha com pelo menos oito
caracteres.

## Verificação

```bash
cd backend
../.venv/bin/ruff check .
../.venv/bin/pytest -q

cd ../frontend
npm run build
```

Os testes usam um interpretador controlado e não gastam tokens. A chamada real
ao Gemini depende da chave configurada e deve ser validada separadamente.

## Dados locais e mudança de máquina

- `.env` contém a chave e não é versionado; recrie-o na outra máquina.
- `data/jana.db` contém senha, conversas e registros locais e não é versionado.
- Para começar sem dados, basta não copiar o banco; Jana criará outro.
- Para transportar o estado atual, copie `data/jana.db` separadamente por um meio
  privado, com a aplicação parada. Não o publique no GitHub.
- Não há migrações de banco neste incremento; as tabelas são criadas no início
  da aplicação.

## Estrutura

- `backend/src/jana`: API, autenticação, domínio, persistência e Gemini.
- `backend/tests`: testes do fluxo textual e autenticação.
- `frontend/src`: interface React.
- `jana_especificacao_principios_requisitos.md`: princípios do produto.
- `jana_especificacao_tecnica.md`: especificação viva e estado de implementação.
