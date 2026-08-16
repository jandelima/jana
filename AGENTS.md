# Orientações para agentes de desenvolvimento

## Fonte de verdade

Antes de propor arquitetura ou implementar funcionalidades, leia integralmente:

1. `jana_especificacao_principios_requisitos.md` — visão e princípios do produto;
2. `jana_especificacao_tecnica.md` — decisões, estado real, limitações e próximo
   incremento;
3. `README.md` — preparação, execução e transporte entre máquinas.

O documento de princípios tem precedência em questões de comportamento e produto.
Não o altere sem solicitação explícita do usuário. A especificação técnica é viva:
atualize-a quando uma decisão for tomada ou o estado da implementação mudar.

## Premissas que não devem ser reinterpretadas

- Jana é uma entidade conversacional global; não introduza chats gerenciados pelo
  usuário como unidade principal de contexto.
- O produto é inicialmente monousuário, local-first, web e voltado ao desktop,
  mas deve permanecer portátil para servidor e uso móvel futuro.
- A agenda é própria da Jana, não uma integração obrigatória com terceiros.
- STT e TTS são bordas de transporte. Raciocínio, memória e ações pertencem ao
  núcleo textual e determinístico da Jana.
- Voz com baixa latência e interrupção é requisito da V1 oficial, embora o
  incremento atual seja apenas textual.
- A entrada original e a procedência das interpretações devem ser preservadas.
- A IA propõe ações estruturadas; o backend valida e executa as mudanças.

## Estado e sequência de trabalho

O código atual é um protótipo vertical, não a V1. Não trate botões visuais como
funcionalidades prontas. Consulte especialmente as seções 13.2 e 13.4 da
especificação técnica antes de escolher o próximo trabalho.

A prioridade registrada é completar a semântica textual — atualização,
confirmação, correção, referências e deduplicação — antes de transportar o fluxo
para voz.

## Segurança e dados locais

- Nunca versione `.env`, chaves de API ou bancos SQLite.
- O banco padrão `data/jana.db` pode conter senha derivada e conteúdo pessoal.
- Use `backend/.env.example` apenas como modelo sem segredo.
- Testes automatizados não devem chamar APIs pagas por padrão.
- Se adicionar teste real de contrato do Gemini, mantenha-o separado e opt-in.

## Verificação obrigatória

Antes de afirmar que uma alteração está concluída, execute:

```bash
cd backend
../.venv/bin/ruff check .
../.venv/bin/pytest -q

cd ../frontend
npm run build
```

Registre na especificação qualquer limitação nova ou mudança relevante para custo,
memória, segurança, portabilidade ou comportamento conversacional.

## Superpowers

Superpowers fica desabilitado por padrão. Só use uma skill `superpowers:*` quando
o usuário pedir explicitamente para habilitar ou usar Superpowers na conversa.
