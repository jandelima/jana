# Jana

Jana é uma assistente pessoal local-first, monousuário e orientada a conversa.
Este repositório contém um incremento funcional local: uma aplicação web que
interpreta entradas com Gemini, preserva o texto original, executa ações
estruturadas e oferece conversa por texto ou voz em turnos.

Este incremento é um protótipo vertical, não a V1 oficial. A visão do produto
está em [jana_especificacao_principios_requisitos.md](jana_especificacao_principios_requisitos.md)
e as decisões, limitações e estado atual estão em
[jana_especificacao_tecnica.md](jana_especificacao_tecnica.md).

## O que funciona

- senha local e sessão por cookie `HttpOnly`;
- conversa textual global com `gemini-3.6-flash`;
- criação, atualização, conclusão, cancelamento e arquivamento conversacional;
- confirmação e desfazimento de ações pela conversa ou interface;
- resolução inicial de referências e deduplicação exata de itens ativos;
- agenda, tarefas, projetos e objetivos em telas próprias;
- sessão de voz por WebSocket, captura PCM contínua e detecção local de silêncio;
- transcrição multimodal com Gemini Flash-Lite e TTS progressivo do Gemini;
- turnos identificados e canceláveis, preparados para interrupção automática;
- persistência SQLite da entrada, resposta, ações e uso de tokens;
- histórico textual com cartões de ações restauráveis;
- interface de cockpit holográfico: a Jana ocupa o centro e trilhos de
  telemetria mostram agenda, tarefas, projetos e objetivos de forma permanente.
  Clicar num painel — ou pedir falando (“me mostra a agenda”) — abre a
  superfície expandida, que some com `Esc` ou clique fora. Painéis de vidro
  sobre um campo atmosférico, com parallax do ponteiro e um núcleo que reage à
  fase da voz. Sem abas, sem barra lateral, sem formato de chat;
- ações incompletas viram pendências de esclarecimento em vez de derrubar o turno;
- timeout, retentativas e mensagens explicáveis nas chamadas ao provedor;
- testes automatizados do fluxo principal e do contrato de ações.

- recorrência real de agenda: regra RRULE do RFC 5545, expandida sob demanda,
  com cancelamento de uma ocorrência sem desfazer a série;
- relações muitos-para-muitos entre registros e contextos, guardando como cada
  vinculação foi feita;
- schema versionado por migrações do Alembic.

Busca, memória semântica, lembretes, custo monetário e pesquisa na internet ainda
não foram implementados.

A voz atual é por turnos: o áudio de entrada é transmitido continuamente e a
resposta é reproduzida à medida que chega, mas ainda não há transcrição parcial
nem interrupção automática ao detectar que o usuário voltou a falar.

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

O modelo padrão de raciocínio é `gemini-3.1-flash-lite`, escolhido por medição:
é o mais rápido que cumpre o contrato de ações (~2 s por turno, contra ~6,4 s do
`gemini-3.6-flash`). É uma decisão de fase — troque `JANA_GEMINI_MODEL` por um
modelo maior onde a medição mostrar que faz falta.

Uma chave no plano gratuito tem cota baixa e o turno pode falhar. A Jana explica
o erro e tenta de novo, mas uso cotidiano pede uma chave com faturamento.

A mesma `JANA_GEMINI_API_KEY` habilita raciocínio, transcrição e TTS. O modelo
rápido de transcrição, o modelo de voz e a voz podem ser alterados por
`JANA_GEMINI_STT_MODEL`, `JANA_GEMINI_TTS_MODEL` e `JANA_GEMINI_TTS_VOICE`.
Não é necessário configurar Google Cloud ou `gcloud` para o fluxo atual.

`JANA_GOOGLE_CLOUD_PROJECT` permanece opcional para testar o Google Cloud
Speech-to-Text dedicado antes da futura sessão em tempo real. Quando preenchido,
esse modo exige Application Default Credentials.

## Executar em desenvolvimento

Em um terminal, na raiz:

```bash
.venv/bin/uvicorn jana.main:create_app --factory --reload --app-dir backend/src --port 8010
```

A fábrica (`--factory`) é obrigatória: `jana.main` não cria mais a aplicação no
nível do módulo, para que importar o pacote não abra o banco nem rode migrações
como efeito colateral.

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

O teste pago e opt-in do contrato textual pode ser executado explicitamente:

```bash
cd backend
JANA_RUN_GEMINI_CONTRACT=1 ../.venv/bin/pytest -q contract_tests
```

## Dados locais e mudança de máquina

- `.env` contém a chave e não é versionado; recrie-o na outra máquina.
- `data/jana.db` contém senha, conversas e registros locais e não é versionado.
- Para começar sem dados, basta não copiar o banco; Jana criará outro.
- Para transportar o estado atual, copie `data/jana.db` separadamente por um meio
  privado, com a aplicação parada. Não o publique no GitHub.
- O schema é controlado por migrações do Alembic, aplicadas automaticamente ao
  iniciar a aplicação.
- O histórico de migrações foi colapsado num baseline único em 17 de agosto de
  2026, descartando os dados dos testes iniciais. A partir daqui as migrações
  preservam dados: se você já tem um banco anterior a essa data, ele não é mais
  compatível e deve ser recriado.
- Para inspecionar ou gerar migrações manualmente:

```bash
cd backend
../.venv/bin/alembic current
../.venv/bin/alembic upgrade head --sql   # revisa o SQL sem aplicar
```

## Estrutura

- `backend/src/jana`: API, autenticação, domínio, persistência e Gemini.
- `backend/tests`: testes do fluxo textual e autenticação.
- `frontend/src`: interface React.
- `jana_especificacao_principios_requisitos.md`: princípios do produto.
- `jana_especificacao_tecnica.md`: especificação viva e estado de implementação.
