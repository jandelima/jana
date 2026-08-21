# Jana — Especificação Técnica

## 1. Propósito e status

Este documento traduz os princípios e requisitos comportamentais da Jana em
decisões de produto, arquitetura e implementação. Ele deve ser lido em conjunto
com `jana_especificacao_principios_requisitos.md`.

Esta é uma especificação viva. Seu conteúdo será atualizado conforme as decisões
forem tomadas. Para evitar que propostas sejam confundidas com requisitos, os
itens relevantes usam um dos seguintes estados:

- **Confirmado**: decisão aceita e que deve orientar a implementação.
- **Proposto**: recomendação ainda não confirmada.
- **Em aberto**: decisão que ainda precisa ser discutida.

O documento de princípios continua sendo a fonte de verdade para o comportamento
e a visão do produto. Em caso de conflito, a implementação técnica deve ser
revista para preservar os princípios.

## 2. Direção do produto

### 2.1. Usuário e implantação inicial

**Estado: Confirmado**

- A primeira versão será feita para um único usuário.
- O funcionamento inicial será local e voltado ao desktop.
- A aplicação será acessada pelo navegador e terá interface responsiva.
- O acesso por celular, a sincronização entre dispositivos e o acesso remoto
  serão evoluções posteriores.
- A arquitetura não deve impedir uma migração futura para um servidor dedicado.
- Nenhum equipamento específico, incluindo Raspberry Pi, é requisito ou
  restrição arquitetural.

Mesmo sendo inicialmente monousuário, o modelo persistente poderá reservar uma
identidade de proprietário onde isso evitar uma migração estrutural futura. Isso
não implica implementar cadastro, autenticação ou administração multiusuário na
primeira versão.

### 2.2. Incrementos de teste e primeira versão oficial

**Estado: Confirmado**

O desenvolvimento poderá produzir incrementos incompletos para validação. Esses
incrementos não definem o escopo do primeiro release oficial.

A primeira versão oficial deverá ser estável e conter a maior parte das
capacidades descritas no documento de princípios. Entrada e saída por voz são
requisitos primordiais desse release, ainda que os primeiros incrementos sejam
validados apenas com texto e conversa por turnos.

## 3. Arquitetura inicial

### 3.1. Tecnologias principais

**Estado: Confirmado**

- Backend: Python com FastAPI.
- Frontend: React com TypeScript.
- Persistência inicial: SQLite local.
- Desenvolvimento: execução por comandos locais.
- Implantação portátil: configuração por Docker, sem obrigar o uso de Docker no
  ciclo cotidiano de desenvolvimento.
- IA inicial: Gemini, acessado no backend por meio de uma interface interna de
  provedor.
- Modelo textual padrão da fase atual de desenvolvimento: `gemini-3.1-flash-lite`,
  substituível pela variável `JANA_GEMINI_MODEL` sem alteração do domínio. A
  escolha é deliberada e provisória: enquanto o objetivo é ver o sistema
  funcionando, vale o modelo mais rápido que cumpre o contrato de ações. Modelos
  mais fortes serão adotados onde a medição mostrar que fazem falta, e não por
  antecipação.
- Modelo multimodal padrão para transcrição de turnos curtos:
  `gemini-3.1-flash-lite`, substituível por `JANA_GEMINI_STT_MODEL`.

O schema de structured output enviado ao Gemini é construído explicitamente
(`gemini_plan_schema`) e não derivado de `model_json_schema()` do Pydantic. O
schema gerado pelo Pydantic descreve campos opcionais como `anyOf` com
`format: date-time`, e nesse formato o modelo omitia sistematicamente as datas.
Campos essenciais são declarados obrigatórios, com `""` significando "não se
aplica", porque é isso que faz o modelo realmente emiti-los.

A interface de provedor deve impedir que detalhes específicos do Gemini se
espalhem pelo domínio da aplicação. O objetivo é permitir substituição futura,
não construir antecipadamente uma plataforma complexa de múltiplos modelos.

### 3.2. Topologia local

**Estado: Confirmado**

Na implantação inicial, o navegador acessa um backend executado no mesmo
computador. O backend é responsável por:

- proteger credenciais de provedores externos;
- persistir e consultar os dados locais;
- executar regras determinísticas de domínio;
- preparar contexto para os modelos de IA;
- validar e aplicar as ações propostas pela IA;
- registrar rastreabilidade e histórico.

Credenciais permanentes de IA não devem ser expostas no frontend.

### 3.3. Conectividade e modo offline

**Estado: Confirmado**

O happy path pressupõe acesso à internet. Sem conexão, a aplicação deve avisar
claramente que está em modo restrito. Operações puramente locais poderão continuar
disponíveis, mas capacidades dependentes de Gemini, pesquisa ou serviços de voz
externos poderão ser bloqueadas ou adiadas.

O comportamento exato de enfileiramento e reprocessamento offline ainda será
definido.

### 3.4. Controle de acesso local

**Estado: Confirmado**

A aplicação exigirá uma senha inicial para acesso. Autenticação multiusuário não
será implementada. A proteção dos arquivos locais continuará apoiada na conta e
nas proteções do sistema operacional.

A senha não deve ser armazenada em texto puro. Recuperação de acesso, sessão
local e armazenamento das chaves de API serão detalhados no projeto de segurança.

### 3.5. Contabilidade de uso e custos de IA

**Estado: Confirmado**

Toda chamada a um provedor externo deve produzir um registro de consumo. O
registro deve conter, quando fornecido ou calculável:

- provedor, modelo e capacidade usada;
- data, duração e identificador da requisição ou sessão;
- tokens de entrada, saída, cache, pensamento e ferramentas;
- segundos ou minutos de áudio de entrada e saída;
- caracteres sintetizados, quando a cobrança usar essa unidade;
- pesquisas ou outras chamadas cobradas separadamente;
- tabela de preço e versão usadas no cálculo;
- custo estimado em dólares;
- funcionalidade da Jana que originou o consumo.

A interface deve oferecer totais por dia, mês, modelo, provedor e categoria, como
raciocínio textual, transcrição, síntese, embeddings e pesquisa. Deve ser possível
comparar custo e uso para decidir sobre modelos melhores, mudança de provedor ou
otimização de contexto.

Custos calculados localmente são estimativas e devem ser identificados como tal.
Os dados de uso retornados pelo provedor devem ser preservados para conferência.

## 4. Modelo de interação

### 4.1. Uma única entidade conversacional global

**Estado: Confirmado**

O usuário conversa com uma única Jana. Não haverá um modelo de uso baseado em
criar, nomear, selecionar ou administrar chats separados.

A segregação de informações acontece internamente. O sistema deve organizar e
recuperar contexto por entidades, relações, tempo, relevância e significado sem
transferir ao usuário a responsabilidade de escolher a conversa correta.

Quando necessário, Jana pode consultar internamente o contexto de uma tarefa,
projeto, objetivo, evento ou período. Essa recuperação não cria fronteiras na sua
consciência global.

Agrupamentos internos de interações podem existir para desempenho,
rastreabilidade ou sumarização, mas não devem aparecer como chats que o usuário
precisa gerenciar.

### 4.2. Contexto conversacional e referências

**Estado: Confirmado**

Jana deve resolver referências naturais usando, entre outros sinais:

- a ação ou entidade mencionada mais recentemente;
- a tela ou item atualmente aberto;
- o assunto predominante da interação;
- entidades e relações armazenadas;
- proximidade temporal;
- histórico global relevante.

Exemplo esperado:

1. Jana informa: "Marquei o evento X para a data Y."
2. Usuário responde: "Era no sábado da semana que vem."
3. Jana identifica o evento referido, altera sua data e confirma a alteração.

### 4.3. Execução, correção e feedback

**Estado: Confirmado**

- Pedido explícito e completo: executar e informar o resultado.
- Intenção local clara: executar e oferecer uma forma de desfazer.
- Ambiguidade relevante: apontar a incerteza de maneira específica.
- Exclusão comum: arquivar ou usar exclusão recuperável por padrão.
- Ação externa, irreversível ou de maior impacto: exigir permissão compatível
  com o risco.
- Correção conversacional: alterar o item correto e registrar a mudança no
  histórico.

Toda alteração feita por conversa deve produzir feedback textual e visual. A
interface deve mostrar pelo menos a entidade afetada, a mudança aplicada e ações
contextuais apropriadas, como desfazer ou abrir o item. Corrigir e desfazer também
devem ser possíveis por voz.

### 4.4. Extração proativa e múltiplos resultados

**Estado: Confirmado**

O usuário não precisa pedir explicitamente que cada elemento vire uma tarefa ou
outro registro. Jana deve analisar relatos naturais, inclusive falas longas depois
de reuniões, e transformar abstrações em elementos concretos quando houver base
suficiente.

Uma mesma entrada pode produzir, entre outros resultados:

- tarefas e próximos passos;
- atualizações de progresso;
- decisões e suas justificativas;
- bloqueios e dependências;
- hipóteses ou abordagens descartadas;
- ideias, notas e pontos que merecem acompanhamento;
- relações com tarefas, projetos, objetivos ou agrupamentos existentes.

Quando uma fala estiver relacionada a uma tarefa ou outro contexto já
catalogado, Jana deve preferir atualizar e enriquecer esse contexto em vez de
criar registros desconectados ou duplicados.

Confirmações continuam sendo permitidas quando a interpretação for ambígua,
quando existirem várias decomposições plausíveis ou quando a quantidade de
mudanças justificar uma revisão conjunta. Nesses casos, Jana deve apresentar uma
proposta concreta, preferencialmente em bloco, em vez de conduzir um formulário
pergunta por pergunta.

O grau de autonomia deve variar com a confiança e o impacto da interpretação:

- confiança insuficiente: apresentar a ação proposta e perguntar se deve aplicá-la;
- confiança intermediária: aplicar a ação, informar o resultado e pedir uma
  confirmação breve;
- confiança alta: aplicar, informar e oferecer correção ou desfazimento sem
  exigir resposta.

Essas faixas não devem depender apenas de uma pontuação declarada pelo modelo.
O backend deve considerar o tipo e o impacto da ação, a completude dos dados, a
qualidade da resolução de entidades e sinais de ambiguidade.

## 5. Voz

### 5.1. Experiência do primeiro release oficial

**Estado: Confirmado**

A experiência de voz do primeiro release oficial deve se aproximar de uma
ligação, incluindo:

- sessão de conversa iniciada explicitamente pelo usuário;
- captura contínua em turnos, sem exigir novo clique para cada fala;
- detecção automática do fim da fala;
- resposta falada com baixa latência;
- transmissão progressiva quando suportada pela tecnologia escolhida;
- possibilidade de interromper Jana enquanto ela fala (*barge-in*);
- encerramento explícito da sessão;
- alternativa de entrada e saída textual na mesma interação.

Uma implementação por turnos discretos, inicialmente com botão para falar,
poderá ser usada como incremento intermediário, mas não satisfaz sozinha o
primeiro release oficial.

Palavra de ativação e escuta permanente não fazem parte do escopo inicial.

### 5.2. Relação entre voz e texto

**Estado: Confirmado**

- Respostas faladas também devem existir como texto.
- O usuário poderá conversar apenas por voz ou acompanhar a conversa visualmente.
- Voz e texto pertencem à mesma interação global.
- O usuário poderá alternar entre modalidades sem iniciar outro contexto.
- A fala de Jana deve poder ser interrompida imediatamente.

A identidade vocal específica de Jana será definida posteriormente.

### 5.3. Pipeline e retenção

**Estado: Confirmado**

A arquitetura deve separar conceitualmente:

1. captura de áudio;
2. detecção de atividade e fim de fala;
3. transcrição;
4. raciocínio e execução pela Jana;
5. geração textual da resposta;
6. síntese e reprodução de voz.

Essa separação também é uma fronteira de responsabilidade:

- o serviço de transcrição converte a fala do usuário em texto e sinais de turno;
- o núcleo da Jana recupera contexto, raciocina, consulta dados, escolhe e executa
  ações e produz a resposta textual;
- o serviço de síntese converte a resposta textual aprovada em áudio.

Serviços de STT e TTS não decidem ações de domínio e não são a memória ou a
inteligência central de Jana. O texto persistido e o estado validado pelo backend
são canônicos. A síntese pode controlar prosódia, ritmo e expressividade, mas não
deve alterar o conteúdo semântico da resposta.

O *feeling* de ligação deve ser produzido com transcrição incremental, detecção
de turnos, geração textual em streaming, síntese em streaming e cancelamento
coordenado quando houver interrupção. Isso não exige delegar o raciocínio a um
modelo nativo de voz.

Um serviço que combine etapas de áudio só poderá ser usado se preservar essa
fronteira, a autoridade do backend e o registro textual auditável.

Política padrão de retenção:

- preservar a transcrição;
- preservar interpretações, decisões e ações resultantes;
- descartar o áudio depois do processamento;
- permitir preservação explícita do áudio em casos futuros que a justifiquem.

### 5.4. Personalidade conversacional

**Estado: Confirmado**

Jana deve falar como uma secretária brasileira natural, levemente informal e
adaptável ao contexto. Ela pode ocasionalmente:

- usar ironia;
- ser mais direta ou ríspida;
- cobrar o usuário quando houver falta de progresso ou compromissos negligenciados;
- oferecer opiniões próprias e justificadas.

Esses traços não são obrigações em toda resposta. Jana deve modular tom,
formalidade, profundidade e atitude conforme a situação. Uma sessão técnica, um
brainstorm, um planejamento diário e uma conversa casual pedem comportamentos
diferentes.

Naturalidade e adequação contextual têm precedência sobre bordões, ironia forçada
ou uma persona rígida. A voz concreta será escolhida por testes auditivos entre os
provedores selecionados.

### 5.5. Provedores iniciais de áudio

**Estado: Confirmado**

O pipeline inicial terá os seguintes papéis independentes:

- transcrição em tempo real: Google Cloud Speech-to-Text;
- raciocínio, recuperação e decisão: núcleo da Jana com Gemini textual;
- síntese em streaming: Gemini 3.1 Flash TTS ou seu sucessor compatível de baixo
  custo.

A API multimodal comum do Gemini pode processar gravações em fluxos não
interativos, mas não será usada como substituta da transcrição incremental na
sessão de conversa.

STT, TTS e modelo textual devem permanecer atrás de interfaces independentes. Se
a voz ou a transcrição não forem satisfatórias, será possível testar e selecionar
outro provedor sem alterar o domínio, a memória ou o mecanismo de ações.

## 6. Persistência, organização e memória

### 6.1. Registro original e interpretação estruturada

**Estado: Confirmado**

Toda entrada relevante deve manter duas camadas relacionadas:

1. o registro original digitado ou transcrito;
2. a interpretação estruturada e as ações derivadas.

A interpretação pode ser corrigida sem apagar ou reescrever retroativamente a
entrada original. Entradas ainda não classificadas podem permanecer registradas
para organização posterior.

O histórico deve permitir reconstruir o que foi dito, o que Jana entendeu, o que
foi aplicado e o que foi corrigido depois.

### 6.2. Entidades organizacionais

**Estado: Confirmado**

As entidades centrais incluem, no mínimo:

- eventos e recorrências de agenda;
- lembretes;
- tarefas e subtarefas;
- projetos;
- objetivos;
- registros de progresso;
- decisões, bloqueios, tentativas e caminhos descartados;
- notas e materiais de conhecimento;
- interações e ações da Jana.

Não existirão áreas fixas obrigatórias como Trabalho, Pessoal ou Estudos.
Agrupamentos, etiquetas ou outras estruturas adicionais poderão ser definidos de
forma orgânica pelo usuário em conjunto com Jana. Projetos, objetivos e tarefas
continuam sendo conceitos distintos.

### 6.3. Agenda própria

**Estado: Confirmado**

A agenda pertence à Jana e não depende de Google Calendar, Outlook ou outro
aplicativo externo. Eventos, tarefas planejadas e prazos devem ser relacionados,
mas não reduzidos a uma única entidade.

A primeira versão oficial deve compreender e aplicar comandos conversacionais de
recorrência e exceções, incluindo casos equivalentes a:

- "Toda quinta às 14h tenho reunião de X."
- "Lembre duas horas antes."
- "Altere os próximos três encontros."
- "Cancele somente o evento desta semana."

### 6.4. Convenções temporais iniciais

**Estado: Confirmado**

- Idioma padrão: português brasileiro.
- Fuso horário padrão: `America/Sao_Paulo`.
- Primeiro dia da semana: segunda-feira.
- Exibição de datas: formato brasileiro.
- Uma referência como "sábado" aponta normalmente para o próximo sábado futuro.
- Expressões temporais insuficientemente precisas devem gerar uma pergunta
  específica quando a imprecisão impedir a ação correta.

Essas convenções poderão se tornar configuráveis posteriormente.

### 6.5. Estados iniciais de tarefas

**Estado: Confirmado**

Tarefas terão inicialmente os seguintes estados:

- pendente;
- em andamento;
- aguardando;
- concluída;
- cancelada;
- arquivada.

Estado, prioridade, prazo e planejamento para um dia são dimensões distintas.
Jana poderá inferir uma mudança de estado a partir de linguagem natural, como
"agora depende da resposta do João", aplicá-la conforme as regras de confiança e
mostrar feedback sobre a alteração.

### 6.6. Recuperação híbrida de memória

**Estado: Confirmado**

A recuperação de contexto deve combinar:

- relações estruturadas entre entidades;
- busca textual;
- busca semântica por significado;
- filtros e ordenação temporal;
- contexto de interface e contexto conversacional recente;
- sinais de relevância, atividade e importância.

O histórico completo não deve ser enviado ao modelo em toda interação. O
backend deve selecionar um conjunto justificável de entidades e trechos
relevantes, preservando referências que permitam rastrear cada informação até a
sua fonte.

O uso de um provedor externo para gerar embeddings dos textos está autorizado.
A escolha da tecnologia de indexação e do algoritmo de recuperação será feita
posteriormente e deverá ser substituível.

### 6.7. Memória em camadas e resumos derivados

**Estado: Confirmado**

A memória deve manter camadas com responsabilidades diferentes:

1. entradas originais digitadas ou transcritas;
2. histórico auditável de interpretações e ações;
3. estado estruturado atual das entidades e de suas relações;
4. índices textuais, semânticos e temporais para recuperação;
5. resumos derivados e atualizados pela IA;
6. contexto de trabalho montado para cada interação.

Jana poderá criar e atualizar automaticamente resumos de projetos, tarefas,
objetivos, períodos e outros contextos. Esses resumos podem destacar estado
atual, progresso, decisões, questões abertas e próximos passos.

Resumos são dados derivados: não substituem as fontes originais e devem manter
referências para as evidências que sustentam suas afirmações. Uma correção nas
fontes deve invalidar ou regenerar os resumos afetados.

### 6.8. Resolução de entidades e duplicatas

**Estado: Confirmado**

Jana deve identificar o contexto correto mesmo quando o usuário não nomear uma
tarefa específica. Uma referência ampla, como "o laboratório", pode ser resolvida
usando projetos, tarefas ativas, assunto da fala, histórico recente e relações já
registradas.

O sistema deve:

- vincular automaticamente quando houver evidência forte;
- pedir esclarecimento específico quando houver mais de um destino plausível;
- evitar criar uma nova entidade quando uma existente representar o mesmo item;
- permitir unir entidades duplicadas posteriormente sem perder seus históricos;
- preservar a justificativa ou os sinais usados para uma vinculação automática.

### 6.9. Progresso como linha temporal

**Estado: Confirmado**

Progresso é acumulativo e não deve ser representado por um único campo
sobrescrito. Tarefas, projetos e objetivos devem expor uma linha temporal que
possa incluir:

- relatos originais do usuário;
- trabalho realizado;
- decisões e mudanças de direção;
- bloqueios e dependências;
- mudanças de estado;
- resultados produzidos por Jana;
- correções posteriores.

Uma declaração clara como "terminei isso" pode concluir a entidade referida. Se
a conclusão for apenas inferida, Jana deve perguntar ou sugerir a mudança.

### 6.10. Ciclo de vida de projetos e objetivos

**Estado: Confirmado**

Projetos terão os estados: ativo, pausado, concluído, cancelado e arquivado.

Objetivos terão os estados: ativo, pausado, alcançado, abandonado e arquivado.

Arquivamento controla a visibilidade cotidiana e não substitui o estado que
descreve o resultado real. Tarefas, relações e histórico permanecem recuperáveis
depois do encerramento.

### 6.11. Relações múltiplas de contexto

**Estado: Confirmado**

Registros de progresso, decisões, notas, arquivos e outras evidências não devem
ser forçados a pertencer a um único pai. Uma entrada pode estar simultaneamente
relacionada a uma tarefa, projeto, objetivo, evento ou outro agrupamento.

Se Jana reconhecer apenas um contexto amplo, como um projeto, deve preservar e
vincular a informação nesse nível. Ela pode procurar, propor ou criar tarefas
relacionadas posteriormente, sem perder a procedência do relato original.

### 6.12. Exclusão permanente e direito de esquecimento

**Estado: Confirmado**

Arquivar e excluir de forma recuperável continuam sendo os comportamentos comuns.
O usuário também deve poder solicitar por linguagem natural a exclusão permanente
de tudo que disse sobre um assunto ou de tudo que esteja relacionado a uma
entidade.

Antes de executar, Jana deve:

1. resolver o assunto ou a entidade referida;
2. calcular o alcance da exclusão;
3. apresentar ou explicar uma prévia compreensível do que será apagado;
4. destacar efeitos potencialmente amplos ou ambíguos;
5. solicitar confirmação explícita.

A exclusão confirmada deve abranger originais, entidades cujo escopo foi
selecionado, relações aplicáveis, arquivos, embeddings, resumos e demais dados
derivados. O comportamento para registros compartilhados com contextos não
selecionados e para backups anteriores ainda precisa ser especificado.

O detalhamento de purga de backups foi explicitamente adiado e não bloqueia o
primeiro incremento. Até essa política ser implementada, a interface não deve
prometer remoção imediata de todas as cópias de backup.

### 6.13. Backup, restauração e exportação

**Estado: Confirmado**

A versão oficial deve oferecer:

- snapshots automáticos e versionados do banco;
- política de retenção configurável;
- exportação completa em formato portátil;
- representações legíveis em JSON e Markdown;
- restauração validada pela aplicação;
- escolha do diretório de destino, inclusive uma pasta sincronizada por outro
  serviço sem criar dependência funcional desse serviço;
- opção de proteger pacotes exportados com criptografia.

Os procedimentos de backup devem incluir os arquivos preservados e os metadados
necessários para reconstruir relações e índices derivados.

A retenção de backups não limita a idade do histórico da Jana. Um backup é uma
cópia pontual da base inteira, que pode conter anos de contexto. Expirar um
arquivo de backup antigo remove apenas aquela cópia redundante; não apaga dados
antigos que continuam presentes na base ativa e nos backups mais novos.

### 6.14. Arquivos como entradas de primeira classe

**Estado: Confirmado**

A primeira versão oficial deve aceitar como entrada:

- PDF;
- texto simples e Markdown;
- imagens;
- áudio;
- links da internet.

Jana deve extrair representações pesquisáveis, preservar procedência e relacionar
o material a tarefas, projetos, objetivos, eventos, notas ou outros contextos
aplicáveis. O arquivo original deve ser preservado de acordo com a política de
retenção do seu tipo.

Formatos de documentos de escritório, planilhas e outros formatos especializados
não são requisitos do primeiro release.

### 6.15. Documentos internos e versionamento

**Estado: Confirmado**

Conteúdo produzido por Jana que tenha valor além de uma resposta transitória
deve poder ser preservado como documento interno. Isso inclui resumos,
relatórios, rascunhos, textos de estudo, pesquisas e outros artefatos.

Um documento interno deve:

- ter histórico de versões;
- ser editável pelo usuário e por Jana;
- manter as fontes e entradas que fundamentaram sua produção;
- relacionar-se a tarefas, projetos, objetivos e demais contextos relevantes;
- aparecer no histórico do trabalho que o originou;
- poder ser exportado, pelo menos, em Markdown e PDF.

### 6.16. Procedência de informações

**Estado: Confirmado**

Fatos e afirmações recuperáveis devem preservar sua procedência. O sistema deve
distinguir, quando aplicável:

- entradas originais do usuário;
- entidades e relações estruturadas pela Jana;
- documentos fornecidos pelo usuário;
- resultados de ações e trabalhos executados;
- informações obtidas de fontes externas;
- inferências e resumos produzidos por IA.

A memória da Jana pertence ao sistema como um todo, e não a uma conversa ou
janela de contexto do Gemini. Toda informação recuperada de interações anteriores
deve poder ser rastreada até registros persistentes da aplicação.

Respostas que combinem memória pessoal, documentos, inferências e pesquisa
externa devem deixar clara a origem das informações quando isso for relevante
para confiança, verificação ou tomada de decisão.

### 6.17. Preferências, rotinas e regras pessoais

**Estado: Confirmado**

Jana deve aprender progressivamente preferências, rotinas e modos de trabalho do
usuário. Essa personalização deve distinguir:

- preferências ou regras declaradas explicitamente;
- preferências inferidas e provisórias;
- observações contextuais que ainda não representam um padrão.

Regras explícitas podem modificar o comportamento futuro. Por exemplo, o usuário
pode determinar que Jana sempre consulte na internet o preço atual do Bitcoin ao
tratar de investimentos. Essas regras devem ser persistentes, recuperáveis,
explicáveis e corrigíveis por linguagem natural.

Preferências inferidas devem ter peso menor do que instruções explícitas e devem
poder ser corrigidas sem apagar os registros que levaram à inferência. O objetivo
é tornar Jana progressivamente mais adequada ao usuário, e não cristalizar
suposições ocasionais como regras definitivas.

Uma regra permanente clara pode ser registrada diretamente, com feedback que
explique o comportamento salvo e informe que ele pode ser alterado ou removido.
Regras ambíguas, muito abrangentes ou capazes de provocar custo ou impacto
relevante devem ser apresentadas para confirmação antes de se tornarem ativas.

### 6.18. Precedência de instruções e personalizações

**Estado: Confirmado**

Conflitos devem ser resolvidos inicialmente pela seguinte ordem:

1. limites de segurança e permissões;
2. pedido explícito da interação atual;
3. regras persistentes específicas para o contexto;
4. preferências gerais explicitamente declaradas;
5. preferências inferidas;
6. padrões gerais de Jana.

Entre instruções do mesmo nível, a mais específica deve prevalecer. Quando a
precedência não resolver um conflito material, Jana deve explicar a incompatibilidade
e perguntar como proceder.

Preferências inferidas podem influenciar ordenação de sugestões, detalhamento,
horários sugeridos, apresentação e estratégias previamente aprovadas. Sozinhas,
não podem apagar informações, elevar permissões, assumir custos relevantes,
alterar compromissos confirmados ou executar ações externas de impacto.

### 6.19. Transparência da personalização

**Estado: Confirmado**

A primeira versão oficial deve incluir uma visão funcional equivalente a "O que
Jana sabe sobre mim". Ela deve permitir consultar:

- preferências declaradas;
- preferências inferidas;
- rotinas percebidas;
- regras permanentes;
- informações pessoais usadas com frequência;
- origem e justificativa dos itens.

Consultar, corrigir, limitar o escopo e remover esses itens também deve ser
possível por linguagem natural. A existência dessa visão não transfere ao usuário
a obrigação de administrar manualmente a memória para que Jana funcione.

## 7. Proatividade inicial

### 7.1. Superfícies proativas

**Estado: Confirmado**

Na primeira versão, a proatividade ficará dentro da aplicação. Notificações
globais do sistema operacional não são requisito inicial.

A interface poderá apresentar uma região concisa de sugestões, pendências
relevantes e itens que mereçam atenção. Ela não substitui a interação com Jana.

O usuário deve poder perguntar por voz ou texto o que fazer hoje, no que trabalhar
ou por que determinada atividade deveria ser priorizada. Jana deve responder de
forma conversacional e detalhada, usando agenda, tarefas, objetivos, progresso,
tempo e demais contextos relevantes, em vez de apenas ler uma lista.

### 7.2. Dimensões de prioridade

**Estado: Confirmado**

A priorização deve separar pelo menos:

- importância declarada ou inferida e posteriormente confirmável;
- urgência derivada de prazos e compromissos próximos;
- recomendação contextual calculada para o momento atual.

A recomendação contextual deve considerar objetivos, compromissos, progresso,
dependências, tempo disponível e demais sinais relevantes. Ela não altera a
importância intrínseca da tarefa e deve vir acompanhada de uma explicação breve.

Prioridade não será reduzida a um campo fixo único como baixa, média ou alta.

### 7.3. Pesquisa autônoma na internet

**Estado: Confirmado**

Jana pode pesquisar na internet quando o usuário pedir explicitamente, quando
uma regra pessoal aplicável determinar a pesquisa ou quando julgar que uma
resposta depende de informação externa ou atualizada.

Pesquisas comuns e de baixo impacto podem ser iniciadas sem confirmação
adicional. Uma pesquisa ampla, demorada ou potencialmente cara deve ser
apresentada ao usuário antes da execução. Resultados devem preservar endereços,
datas de acesso e demais metadados necessários para identificar as fontes.

Jana deve evitar pesquisas externas desnecessárias quando a resposta puder ser
fundamentada adequadamente na memória pessoal, salvo quando houver necessidade
de verificar atualidade ou uma regra persistente mandar pesquisar.

### 7.4. Processamento em segundo plano

**Estado: Confirmado**

A primeira versão não precisa manter atividade autônoma relevante enquanto a
aplicação estiver fechada. Atualização de resumos, reindexação e outras rotinas
adiáveis podem ser executadas ao iniciar ou usar a aplicação.

Isso não impede tarefas assíncronas enquanto o backend estiver ativo, nem uma
evolução futura para um serviço continuamente executado.

## 8. Direção da interface

### 8.1. Estrutura conceitual

**Estado: Confirmado**

A interface deverá oferecer:

- acesso permanente à Jana por texto ou voz;
- visões próprias para Agenda, Tarefas, Projetos e Objetivos;
- busca global;
- contexto visual e conversacional quando uma entidade estiver aberta;
- nenhuma lista de chats que precise ser administrada pelo usuário.

Ao abrir Jana dentro da visão de um projeto, tarefa ou outra entidade, o item
atual ganha peso contextual, mas não limita a memória global.

### 8.2. Cockpit holográfico

**Estado: Confirmado**

Decidido em 17 de agosto de 2026, substituindo o palco único descrito abaixo em
8.2.1. O usuário pediu um rebrand total: a direção anterior foi considerada
simples demais para o produto pretendido.

- A tela é um instrumento. A Jana ocupa o centro; ao redor dela, trilhos de
  telemetria mostram agenda, tarefas, projetos e objetivos de forma permanente e
  viva. Em repouso a tela informa, em vez de ficar quase vazia.
- Os trilhos não são abas nem navegação: não trocam de visão nem hospedam
  assistentes próprias. São leitura contínua do estado, e a Jana continua sendo
  uma entidade única e global, conforme a seção 11.3 dos princípios.
- Cada painel é resumo. Clicar nele — ou pedir falando — abre a superfície
  expandida correspondente, que continua aparecendo sobre tudo e desaparecendo
  com `Esc` ou clique fora.
- A conversa continua sem forma de chat. O histórico completo permanece como a
  superfície Registro, alcançável por um ícone discreto na barra superior.
- O alvo continua sendo um programa de computador: composição fixa, sem rolagem
  na moldura, sem barra de navegação de site. Só os painéis rolam por dentro.

Identidade visual: campo profundo (`#04060c`) com painéis de vidro translúcido
(`backdrop-filter`) sobre gradientes atmosféricos animados. Dois acentos: ciano
(`#4de8ff`) para o presente e o que está vivo, violeta (`#a78bfa`) para
profundidade e para o par de gradiente. Âmbar (`#ffb454`) continua sinalizando
pendência e atraso, nunca decoração.

O movimento é parte da identidade, não enfeite acidental: parallax do ponteiro
em camadas com profundidades diferentes, núcleo com anéis e órbitas que reagem à
fase da voz, entrada escalonada dos painéis e realce no hover. Todo esse
movimento é neutralizado por `prefers-reduced-motion`.

Para não gastar re-render do React a cada movimento do mouse, o parallax escreve
as custom properties `--px`/`--py` no elemento raiz do cockpit e o CSS decide
quanto cada camada se desloca.

#### 8.2.1. Direções visuais anteriores

Registrado para que não sejam repropostas. Foram rejeitadas, nesta ordem:

1. **Ateliê pessoal** — rejeitada por lembrar um site com abas.
2. **Duas colunas** — rejeitada porque a coluna fixa de conversa lia como chat.
3. **Palco único** — em repouso apenas o núcleo, a última fala, os recibos e uma
   linha de resumo; agenda e tarefas só existiam como superfícies chamadas.
   Paleta azul-noite (`#0a0e14`) com acento único (`#8fbee6`). Funcionou e foi
   usada, mas foi rejeitada por ser simples demais.

O que sobreviveu a todas as rejeições, e portanto deve ser preservado: nenhuma
lista de chats administrada pelo usuário, superfícies que aparecem e somem em vez
de navegação permanente, e o acento reservado ao que está vivo.

### 8.3. Intenção de apresentação no contrato da IA

**Estado: Confirmado**

Pedir para *ver* algo não é uma ação de domínio: não altera dados e não deve
entrar no histórico auditável de ações. O plano devolvido pela IA carrega um
campo `open_view` separado de `actions`, com um conjunto fechado de superfícies
válidas. Valores fora desse conjunto são descartados pelo backend, para que o
modelo não consiga inventar telas.

Quando `open_view` estiver preenchido, a resposta falada deve ser breve e não
recitar os itens, porque a tela já os mostra.

## 9. Escopo da versão 1 oficial

**Estado: Confirmado**

- conversa textual e por voz em tempo real;
- agenda própria, incluindo eventos, recorrências, prazos e lembretes;
- tarefas e subtarefas;
- projetos flexíveis;
- objetivos e relações muitos-para-muitos;
- registros de progresso, decisões, bloqueios e caminhos descartados;
- notas e material de estudo capturados por texto ou áudio;
- entrada e organização de PDFs, textos, imagens, áudios e links;
- memória persistente;
- busca textual, semântica e por período;
- recuperação de contexto histórico;
- conhecimento da tela atual sem perda da consciência global;
- transformação de ideias abstratas em ações;
- sugestão explicável de prioridades;
- reaparecimento moderado de pendências;
- geração, revisão e síntese de conteúdo;
- pesquisa na internet com registro das fontes;
- histórico auditável das ações de Jana;
- correção, edição e desfazimento por conversa e pela interface;
- funcionamento local para um único usuário.

### 9.1. Fora do escopo inicial

**Estado: Confirmado**

- múltiplos usuários;
- sincronização entre dispositivos;
- acesso remoto;
- integração com calendários externos;
- palavra de ativação e escuta permanente;
- notificações globais do sistema operacional;
- agentes externos e acesso a terminal;
- orquestração autônoma de fluxos complexos;
- aplicativos nativos.

## 10. Incremento funcional inicial

**Estado: Confirmado**

O primeiro incremento para validação implementará o ciclo textual completo:

1. o usuário escreve livremente;
2. Jana interpreta a entrada;
3. identifica uma ou mais categorias e entidades relevantes;
4. determina se pode agir ou se precisa esclarecer uma ambiguidade;
5. registra a informação estruturada;
6. apresenta feedback sobre o que fez;
7. permite consultar e corrigir o que foi registrado;
8. preserva a entrada original e a rastreabilidade da interpretação.

O incremento deve validar a arquitetura vertical, do frontend ao banco e ao
provedor de IA. Ele não representa o escopo completo da versão oficial.

### 10.1. Fundação estrutural — corte de 17 de agosto de 2026

**Estado: Confirmado**

Quatro mudanças de schema feitas deliberadamente enquanto o banco ainda estava
quase vazio. Todas ficam mais caras a cada dia de uso real, porque passam a
exigir migrar memória pessoal em vez de tabelas vazias.

#### Migrações formais (Alembic)

`create_all` foi removido. O schema passa a pertencer às migrações: com
`create_all`, um modelo alterado e uma migração esquecida produziriam bancos
diferentes em máquinas diferentes, sem aviso.

- as revisões vivem em `backend/src/jana/migrations`, **dentro do pacote**, para
  serem encontradas independentemente do diretório de execução;
- as migrações são aplicadas no *startup*. É adequado enquanto houver um único
  processo escrevendo; com mais de um, isso precisará virar passo explícito de
  implantação;
- `render_as_batch` é obrigatório: o SQLite não implementa `ALTER TABLE` para
  alterar ou remover coluna, e o modo batch recria a tabela e copia os dados;
- `render_item` traduz os tipos próprios da Jana para o tipo SQL equivalente na
  autogeração. Sem isso, a revisão gerada importaria `jana.sqltypes.UTCDateTime`
  e deixaria de ser reproduzível quando esse tipo mudasse;
- um teste compara o schema migrado com o metadata dos modelos. Sem essa
  comparação, um modelo alterado sem migração correspondente passaria
  despercebido — exatamente o risco que remover `create_all` pretendia eliminar.

**Colapso do histórico.** Em 17 de agosto de 2026, com o produto ainda a caminho
da primeira versão, foi decidido descartar os dados de teste acumulados e
colapsar as cinco revisões num baseline único, gerado por autogeração a partir
dos modelos. Junto saíram a adoção de bancos pré-Alembic, a conversão de dados
legados e a limpeza de tabelas `_alembic_tmp_*`: tudo isso servia a estados que
deixaram de existir.

A justificativa é de janela, não de preguiça. Enquanto não há memória pessoal no
banco, migrações descrevem uma história que ninguém vai reproduzir. A partir do
momento em que houver, elas viram história permanente e toda mudança de schema
passará a ter de preservar dados. Este foi o último momento em que colapsar era
gratuito. O histórico das decisões permanece aqui, nesta seção, que é o lugar
certo para ele.

#### DDL transacional no SQLite

Descoberto ao aplicar a migração 0004, que falhou no meio e **deixou dois bancos
com a tabela criada e a versão ainda na revisão anterior**. A causa é conhecida:
o driver `pysqlite` só emite `BEGIN` antes de DML, deixando todo DDL em
autocommit. A correção é a receita documentada pelo SQLAlchemy — anular o
`isolation_level` do driver e emitir `BEGIN` explicitamente no evento `begin`.
Sem isso, nenhuma migração é atômica.

#### Fim do efeito colateral de importação

`main.py` não cria mais a aplicação no nível do módulo. Importar `jana.main`
abria o banco, rodava migrações e criava `data/jana.db` como efeito colateral —
inclusive durante a coleta dos testes, que passaram a criar um banco paralelo em
`backend/data`. O servidor usa a fábrica:
`uvicorn jana.main:create_app --factory`.

#### Fuso: instante e hora civil

A distinção que organiza a correção:

- **instante** — um ponto na linha do tempo (`created_at`, `expires_at`).
  Pertence a UTC;
- **hora civil** — o que o usuário quis dizer com "quinta às 14h"
  (`starts_at`, `due_at`, `scheduled_for`). Só existe em relação a um fuso.

`DateTime(timezone=True)` não guarda fuso no SQLite: o deslocamento é descartado
e sobra a hora de parede. Como `utc_now()` produzia UTC e o coercitor do contrato
produzia `America/Sao_Paulo`, **duas colunas da mesma tabela passaram a guardar
bases diferentes sem marcação**. A seção 13.2 registrava que a exibição estava
correta; estava errada: a superfície Registro mostrava cada turno três horas
adiantado, porque o JSON saía sem deslocamento e o navegador lê data sem
deslocamento como hora local.

A correção não é converter nos pontos de uso, o que dependeria de todo código
futuro lembrar de fazê-lo. A invariante passa a ser imposta pelo tipo de coluna
`UTCDateTime`: entra apenas datetime consciente, normalizado para UTC; um valor
ingênuo agora é erro alto e imediato. Eventos passam a guardar também o fuso
IANA pretendido, porque um instante sozinho não sustenta recorrência quando as
regras do fuso mudam.

A migração 0003 trata a assimetria real: desloca as horas civis e **não toca**
nos carimbos de auditoria, que já eram UTC. Converte por regra de fuso, não por
constante de três horas — o Brasil já teve horário de verão e pode voltar a ter.
Os `inverse_payload` legados também são normalizados, senão desfazer uma ação
antiga gravaria a hora errada.

#### Relações muitos-para-muitos

`progress_entries` tinha `task_id`, `project_id` e `objective_id` anuláveis — o
padrão *exclusive arc*, que obriga cada registro a no máximo um pai e que a
seção 6.11 proíbe explicitamente. Foram substituídos por `context_links`, uma
tabela de arestas tipadas e atribuídas.

Cada aresta guarda `role`, `origin`, `rationale` e `confidence`. Isso não é
excesso: a seção 6.8 exige preservar a justificativa de uma vinculação
automática, e a seção 22 exige que a ação da Jana seja auditável. Sem esses
campos não há como responder depois por que a Jana achou que aquele relato era
do laboratório. O histórico migrado recebe `origin='migrated'`, porque a
justificativa original não existe e registrar isso é mais honesto que inventá-la.

Limitação assumida: o alvo é polimórfico, então o SQLite não impõe integridade
referencial sobre ele. A validação acontece na aplicação, contra o registro de
tipos vinculáveis, e `detach` limpa arestas órfãs porque não há `ON DELETE
CASCADE`. A alternativa que preservaria integridade — uma tabela supertipo que
todas as entidades referenciassem — foi considerada e adiada por custo
desproporcional para um produto local monousuário.

#### Recorrência (RFC 5545)

O defeito mais enganoso do incremento anterior está corrigido. A regra agora é
um **RRULE do RFC 5545**, o padrão que calendários reais falam, expandido por
`dateutil.rrule`.

- **ocorrências não são materializadas**: uma regra sem fim gera infinitas
  datas. O mestre guarda a regra e a expansão acontece sob demanda para a janela
  consultada, como fazem CalDAV e os calendários de mercado;
- **só o desvio vira linha**: `calendar_event_overrides` implementa o
  `RECURRENCE-ID`/`EXDATE`. "Cancele somente o evento desta semana" é uma
  sobrescrita daquela data, com a regra intacta;
- **a expansão ocorre na hora civil do evento**, não em UTC. "Toda quinta às
  14h" significa 14h no relógio de parede; expandir em UTC faria o horário
  escorregar na virada do horário de verão. Há teste cobrindo exatamente isso;
- **a descrição é derivada da regra**, nunca copiada da fala do modelo. É o que
  garante que a interface e a resposta digam apenas o que o backend cumpre;
- **repetição que não vira regra é pendência**. O modelo propõe campos
  estruturados (`recurrence_freq`, `recurrence_byday`, …), o backend valida e
  converte; há uma rede de segurança que interpreta frases brasileiras comuns.
  Se nada disso produzir uma regra válida, a ação vira `needs_input` e a resposta
  não pode afirmar que o compromisso se repete.

## 11. Decisões em aberto

As próximas decisões incluem:

- modelo conceitual e relacional detalhado;
- calibração e avaliação da recuperação de contexto;
- mecanismo de busca textual, temporal e semântica;
- contrato entre o modelo de IA e as ações determinísticas do backend;
- desenho técnico da sessão de voz, detecção de turno, streaming e cancelamento;
- identidade vocal de Jana;
- desenho das telas e navegação;
- modelo de priorização e explicação;
- regras de reaparecimento de pendências e controle de ruído;
- tecnologia de pesquisa, seleção de fontes e limites de custo;
- detalhes de retenção, criptografia e tratamento de exclusões em backups;
- observabilidade, testes, segurança e empacotamento do primeiro release.

## 12. Histórico resumido de decisões

| Decisão | Estado |
|---|---|
| Produto inicialmente monousuário | Confirmado |
| Execução local e foco inicial em desktop | Confirmado |
| Interface web responsiva | Confirmado |
| FastAPI, React/TypeScript e SQLite | Confirmado |
| Gemini como primeiro provedor, atrás de uma interface interna | Confirmado |
| Agenda própria da Jana | Confirmado |
| Jana como entidade global, sem chats gerenciados pelo usuário | Confirmado |
| Entrada original preservada separadamente da interpretação | Confirmado |
| Sem áreas organizacionais fixas | Confirmado |
| Correção e desfazimento por linguagem natural | Confirmado |
| Proatividade inicialmente restrita ao aplicativo | Confirmado |
| Voz em tempo real e com interrupção no release oficial | Confirmado |
| Áudio descartado e transcrição preservada por padrão | Confirmado |
| Escopo detalhado da versão 1 oficial | Confirmado |
| Interface sem chats, com Jana sempre acessível e visões especializadas | Confirmado |
| Recuperação híbrida de memória e uso de embeddings externos | Confirmado |
| Extração proativa de tarefas e outros registros em falas naturais | Confirmado |
| Uma entrada pode produzir múltiplas entidades e atualizações relacionadas | Confirmado |
| Prioridade separada em importância, urgência e recomendação contextual | Confirmado |
| Resumos derivados automáticos, rastreáveis até suas fontes | Confirmado |
| Autonomia gradual conforme confiança, completude e impacto | Confirmado |
| Resolução contextual e união recuperável de duplicatas | Confirmado |
| Progresso acumulativo como linha temporal auditável | Confirmado |
| Ciclos de vida distintos para projetos e objetivos | Confirmado |
| Registros podem estar relacionados a múltiplos contextos | Confirmado |
| Exclusão permanente com prévia, confirmação e remoção de derivados | Confirmado |
| Backups versionados e exportação portátil em JSON e Markdown | Confirmado |
| PDF, texto, Markdown, imagem, áudio e links como entradas | Confirmado |
| Documentos internos versionados, editáveis e exportáveis | Confirmado |
| Procedência preservada entre memória, documentos, inferências e web | Confirmado |
| Pesquisa autônoma quando necessária ou determinada por regra pessoal | Confirmado |
| Aprendizado persistente de preferências, rotinas e regras explícitas | Confirmado |
| Precedência entre segurança, pedido atual, regras e preferências | Confirmado |
| Preferências inferidas não autorizam ações de impacto | Confirmado |
| Visão transparente e conversacional do que Jana aprendeu | Confirmado |
| Senha inicial para acesso local | Confirmado |
| Personalidade brasileira, natural, adaptável, opinativa e ocasionalmente irônica | Confirmado |
| Sem atividade autônoma relevante com a aplicação fechada na V1 | Confirmado |
| Google STT, Gemini textual e Gemini Flash TTS como pipeline inicial separado | Confirmado |
| Contabilidade detalhada de tokens, áudio, chamadas e custo estimado | Confirmado |
| Schema de structured output escrito à mão, não derivado do Pydantic | Confirmado |
| Ação incompleta vira pendência de esclarecimento, nunca falha do turno | Confirmado |
| Uma ação inválida não pode descartar a resposta nem as demais ações | Confirmado |
| Timeout e retentativas explicáveis nas chamadas ao provedor | Confirmado |
| Agenda, tarefas e projetos como superfícies chamadas, não como navegação | Confirmado |
| Chamada primária por fala, com ícones discretos como caminho secundário | Confirmado |
| Intenção de apresentação (`open_view`) separada das ações de domínio | Confirmado |
| Palco único, com acento azul-noite único | Substituído em 17/08/2026 |
| Cockpit holográfico: telemetria viva ao redor da Jana, vidro e parallax | Confirmado |
| Schema pertence às migrações do Alembic; `create_all` removido | Confirmado |
| Histórico colapsado num baseline único, com descarte dos dados de teste | Confirmado |
| Migrações autocontidas: nunca importam código da aplicação | Confirmado |
| Teste compara o schema migrado com o metadata dos modelos | Confirmado |
| Migrações aplicadas no startup enquanto houver um só processo escritor | Confirmado |
| DDL transacional no SQLite pela receita documentada do SQLAlchemy | Confirmado |
| Aplicação criada por fábrica, sem efeito colateral de importação | Confirmado |
| Instante em UTC e hora civil com fuso nomeado são conceitos distintos | Confirmado |
| Invariante de fuso imposta pelo tipo de coluna, não pelos pontos de uso | Confirmado |
| Arestas de contexto tipadas no lugar de chaves estrangeiras exclusivas | Confirmado |
| Procedência da vinculação automática preservada na própria aresta | Confirmado |
| Integridade do alvo polimórfico validada na aplicação; supertipo adiado | Confirmado |
| Recorrência como RRULE do RFC 5545, expandida sob demanda | Confirmado |
| Apenas exceções e sobrescritas de ocorrência são persistidas | Confirmado |
| Expansão na hora civil do evento, estável no horário de verão | Confirmado |
| Descrição da recorrência derivada da regra, nunca da fala do modelo | Confirmado |
| Repetição que não vira regra válida é pendência, nunca afirmação | Confirmado |
| Ciano para o presente, violeta para profundidade, âmbar só para pendência | Confirmado |
| Movimento como identidade, sempre neutralizável por `prefers-reduced-motion` | Confirmado |

## 13. Estado da implementação

### 13.1. Incremento local atual

**Estado: Em desenvolvimento**

Implementado em 16 de agosto de 2026:

- backend FastAPI com configuração por ambiente;
- persistência SQLite e modelos iniciais de tarefas, eventos, projetos, objetivos,
  progresso, interações, ações e consumo de APIs;
- configuração de senha local e sessão por cookie `HttpOnly`;
- preservação da entrada original;
- contrato estruturado para o plano proposto pelo Gemini;
- validação e execução de ações pelo backend;
- registro auditável de ações aplicadas ou aguardando confirmação;
- captura inicial do uso textual retornado pelo provedor;
- endpoints protegidos de interação, histórico e tarefas;
- interface React responsiva com acesso por senha, conversa global, feedback de
  ações e painel de tarefas;
- build de produção do frontend;
- testes automatizados do fluxo principal.

Ainda não implementado no primeiro corte:

- confirmação e desfazimento efetivo de ações propostas;
- atualização contextual de entidades existentes;
- relações muitos-para-muitos;
- busca e memória semântica;
- voz;
- agenda e demais visões completas da interface;
- cálculo monetário do consumo registrado;
- backups e exportação;
- empacotamento da aplicação.

Implementado no segundo corte de 16 de agosto de 2026:

- ações determinísticas para atualizar, concluir, cancelar e arquivar entidades;
- confirmação e desfazimento pela interface e pelo contrato conversacional;
- restauração dos cartões de ações junto ao histórico carregado;
- contexto ampliado com conversa recente, eventos, objetivos e propostas pendentes;
- resolução inicial por identificador ou nome e deduplicação exata de tarefas,
  projetos e objetivos ativos;
- associação inicial de progresso à tarefa, projeto ou objetivo resolvido;
- endpoints e telas funcionais para agenda, tarefas, projetos e objetivos;
- atualização direta de estado pela interface com registro auditável;
- voz por turnos: gravação no navegador, detecção local de silêncio, transcrição
  multimodal com Gemini, núcleo textual compartilhado e resposta com Gemini TTS;
- Google Cloud Speech-to-Text V2 mantido como alternativa configurável para teste
  antecipado do provedor dedicado previsto na sessão de voz futura;
- migração aditiva das novas colunas de ações para bancos SQLite do primeiro corte;
- identidade visual “Ateliê pessoal”, responsiva e distinta de uma tela de chat;
- teste de contrato real do Gemini separado e opt-in.

Implementado na evolução de latência do mesmo corte:

- protocolo WebSocket de sessão de voz com eventos de sessão, turno, transcrição,
  raciocínio, resposta, áudio, conclusão, erro e interrupção;
- captura PCM contínua por `AudioWorklet`, sem `MediaRecorder`, arquivo WebM ou
  conversão posterior no fluxo principal;
- VAD local reduzido para aproximadamente 900 ms de silêncio após fala detectada;
- turnos com identificadores e sinais de cancelamento propagados até o TTS;
- transcrição curta com `gemini-3.1-flash-lite`, separada do modelo de raciocínio;
- TTS migrado para Interactions API com entrega progressiva de PCM;
- reprodução progressiva por `AudioWorklet`, iniciada antes do término da geração;
- interrupção manual cancela o turno e limpa imediatamente o áudio em reprodução;
- rota HTTP anterior preservada temporariamente como fallback de compatibilidade.

O fluxo de voz com chave única foi validado contra o serviço real em 16 de agosto
de 2026: geração TTS, encapsulamento PCM em WAV e retranscrição multimodal
produziram a frase original. Uma indisponibilidade transitória `503` observada no
TTS motivou retentativas curtas e limitadas a três tentativas.

Correção de 17 de agosto de 2026: essas retentativas nunca chegaram a executar,
porque o `except` usava uma hierarquia de exceção diferente da que a API de
Interactions lança. O comportamento descrito acima só passou a ser real depois
da extração de `provider_errors.py`.

Depois da evolução de streaming, uma medição real curta obteve primeiro fragmento
de TTS em 1,364 s, geração completa em 2,682 s e transcrição Flash-Lite em 2,389 s.
São medições pontuais, não garantias de latência do provedor.

A integração real foi validada em 16 de agosto de 2026 com uma chamada ao
`gemini-3.6-flash`. A chamada retornou resposta estruturada e métricas de entrada,
saída e pensamento. O SDK `google-genai` deve permanecer na versão 2 ou superior,
pois o formato legado da API de Interactions deixou de ser aceito. Os testes
automatizados continuam usando um interpretador controlado e não consomem
serviços externos.

Implementado no corte de 17 de agosto de 2026 — contrato de ações e interface:

- **Correção do agendamento.** O modelo devolvia `create_event` sem `starts_at`
  enquanto afirmava na resposta ter agendado o compromisso. O validador do
  Pydantic lançava exceção, o plano inteiro falhava e a interação inteira era
  perdida: nenhum evento, nenhuma ação registrada e nenhuma resposta para o
  usuário. Todo agendamento por voz ou texto estava quebrado, e toda data
  mencionada era descartada em silêncio.
- Schema explícito para o Gemini, com campos obrigatórios e convenção `""`,
  substituindo o schema derivado do Pydantic.
- Interpretação tolerante do plano: uma ação malformada não descarta mais a
  resposta nem as demais ações. O que não puder ser lido vira um registro
  `invalid_action` para preservar a rastreabilidade da seção 22.
- Ação incompleta agora vira pendência de esclarecimento (`needs_input`) com o
  campo que faltou, em vez de erro fatal, conforme a seção 4.4.
- A resposta apresentada ao usuário não pode mais afirmar que algo foi agendado
  quando o backend não conseguiu aplicar a ação.
- Datas aceitam formatos variados e recebem o fuso `America/Sao_Paulo` quando
  vierem sem fuso, conforme a seção 6.4.
- Salvaguarda contra degeneração do modelo: títulos são truncados. Foi observada
  uma resposta com um título de milhares de palavras repetidas.
- Timeout de 60 s e três tentativas com respeito à janela informada pelo
  provedor. Sem o timeout, uma chamada pendurada deixava o turno "organizando"
  indefinidamente.
- Erros de cota e indisponibilidade viram mensagem explicável em vez de exceção
  crua. A classificação usa o status HTTP porque o SDK expõe duas hierarquias de
  erro distintas.
- Direção visual reconstruída duas vezes no mesmo dia. O "Ateliê pessoal" e a
  versão seguinte, de duas colunas, foram ambas rejeitadas: a coluna fixa de
  conversa lia como chat e as abas permanentes liam como site. A direção aceita
  é o palco único descrito na seção 8.2, com superfícies sob demanda e paleta
  azul-noite.
- Campo `open_view` no contrato da IA, permitindo que pedir para ver algo abra a
  superfície correspondente. Validado contra o serviço real: "me mostra a
  agenda", "quais são minhas tarefas" e "abre os projetos" abrem a tela certa,
  enquanto registrar algo ou fazer uma pergunta comum não abre nada.
- **Retentativa do TTS estava morta.** `voice.py` capturava `errors.ServerError`,
  mas a API de Interactions lança `InternalServerError`, que não herda dessa
  classe. O 503 registrado neste documento nunca foi retentado de fato. A
  classificação foi extraída para `provider_errors.py` e passou a valer para
  raciocínio, transcrição e síntese.
- A sessão de voz agora propaga a causa real da falha. Antes, cota estourada e
  provedor instável viravam "problema temporário", e a voz falhava sem
  explicação possível.
- Transcrição e síntese ganharam o mesmo timeout de 60 s do raciocínio.
- Retentativa passou a ter orçamento de tempo: uma janela de cota longa falha
  imediatamente com explicação, em vez de deixar o turno pendurado por mais de
  um minuto.
- Correção do scroll: os painéis roláveis são itens de grid e não tinham
  `min-height: 0`, então estouravam o contêiner com `overflow: hidden` e o
  conteúdo ficava inacessível. Era impossível ler as mensagens de erro.

Implementado no corte de 17 de agosto de 2026 — rebrand da interface:

- direção visual substituída por completo, a pedido do usuário, conforme a nova
  seção 8.2. O palco único foi para o histórico de direções rejeitadas em 8.2.1;
- trilhos de telemetria permanentes para agenda, tarefas, projetos e objetivos,
  cada painel resumindo até seis itens e abrindo a superfície expandida ao clique;
- tarefas ordenadas por urgência real no painel — vencidas primeiro, depois prazo
  mais próximo, depois as sem prazo — em vez da ordem de criação;
- barra superior com relógio vivo, farol de fase da voz, resumo do dia e acesso
  ao Registro;
- núcleo reconstruído: halo, anel cônico rotativo, anel tracejado contrário, duas
  órbitas e um orbe com gradiente ciano-violeta, todos reagindo às quatro fases;
- parallax do ponteiro por camadas, escrito em custom properties para não
  re-renderizar o React a cada movimento do mouse;
- `prefers-reduced-motion` neutraliza toda animação e transição, inclusive o
  parallax, que sequer registra o listener;
- frontend dividido em `core.tsx` (primitivos visuais), `format.ts` (formatação
  compartilhada), `panels.tsx` (trilhos e recibos) e `surfaces.tsx` (superfícies
  expandidas), com `App.tsx` restando como orquestrador;
- `.fatal-error` do `ErrorBoundary` ganhou estilo: antes o React renderizava a
  tela de falha sem CSS nenhum, porque a classe nunca existiu na folha de estilo.

Medição de modelos em 17 de agosto de 2026, com o contrato real de ações e cinco
casos (agendar, tarefa com prazo, correção com referência, progresso e consulta):

| Modelo | Contratos | Latência média |
|---|---|---|
| `gemini-3.1-flash-lite` | 5/5 | 2,0 s |
| `gemini-3.5-flash-lite` | 5/5 | 13,7 s (uma chamada isolada de 62 s) |
| `gemini-3.5-flash` | 5/5 | 6,0 s |
| `gemini-3.6-flash` | 5/5 | 6,4 s |

`gemini-3.1-flash-lite` repetiu 15/15 contratos em três rodadas, entre 1,8 s e
2,1 s, e por isso virou o padrão. Todos os modelos testados cumpriram o contrato,
o que indica que a falha anterior era do schema, não da capacidade do modelo.

Latência do caminho de voz com a mesma chave: síntese com primeiro fragmento em
1,22 s e conclusão em 2,83 s; transcrição de volta em 2,12 s, recuperando a frase
original. `gemini-2.5-flash-preview-tts` ficou mais lento no primeiro fragmento
(3,28 s) e foi descartado.

O ciclo textual completo foi validado contra o serviço real: criar evento,
corrigir o horário por referência conversacional ("na verdade era às 15h") e
criar tarefa com prazo, todos aplicados, com o evento correto ao final. Esse é o
comportamento previsto na seção 4.2.

### 13.2. Limites concretos do incremento atual

O estado atual é um incremento local integrado, mas ainda não é a V1 oficial nem
deve ser tratado como memória pessoal plenamente confiável. As seguintes
limitações são especialmente importantes para testes e continuidade:

- o contexto enviado ao modelo é limitado às 30 tarefas ativas, 15 projetos, 15
  objetivos, 30 eventos, 12 interações recentes e 10 propostas pendentes;
- a recuperação ainda é recente e relacional simples; busca textual e semântica
  ainda não participam da montagem de contexto;
- referências são resolvidas por ID ou correspondência de nome. Ambiguidades entre
  itens com nomes semelhantes ainda exigem que o modelo peça esclarecimento;
- deduplicação automática é exata e cobre tarefas, projetos e objetivos ativos;
  eventos semelhantes e duplicatas semânticas ainda não são unidos;
- atualização, conclusão, reagendamento, cancelamento, arquivamento, confirmação e
  desfazimento estão disponíveis; exclusão permanente e relações ainda não;
- progresso aceita relações simultâneas muitos-para-muitos desde o corte de
  fundação; o que ainda falta é a interface para consultá-las e editá-las;
- agenda, tarefas, projetos e objetivos possuem visões funcionais, mas ainda não
  têm formulários completos de edição, recorrências ou páginas de detalhe;
- busca visual continua não implementada;
- voz funciona em uma sessão WebSocket e transmite entrada PCM e saída TTS em
  fragmentos. O adaptador Gemini atual ainda finaliza a transcrição somente ao
  fim do turno; transcrição parcial exigirá o adaptador Google STT streaming;
- interrupção manual e cancelamento já existem, mas detecção automática de fala
  durante a reprodução (*barge-in*) e captura contínua entre turnos ainda não;
- o uso bruto de tokens é armazenado, mas não há cálculo de preço nem painel;
- a chave passou a ser de conta com faturamento em 17 de agosto de 2026, o que
  removeu o limite de cota do plano gratuito. O tratamento de `429` continua
  implementado e testado, mas deixou de ser o caminho comum;
- o modelo padrão é o mais rápido disponível, escolhido para acelerar a
  validação do sistema. Casos que exijam raciocínio mais profundo — priorização
  explicável, decomposição de ideias abstratas, síntese longa — ainda não foram
  medidos e podem justificar um modelo maior por capacidade;
- recorrência real existe desde o corte de fundação, como RRULE expandido sob
  demanda, com cancelamento de ocorrência única. O que ainda falta é a interface
  para editar a regra e para "alterar os próximos três encontros" — hoje isso
  exige uma sobrescrita por data;
- lembretes ("lembre duas horas antes") da seção 6.3 continuam não implementados;
- o fuso foi normalizado; o que ainda não existe é a possibilidade de o usuário
  escolher um fuso diferente do padrão, embora a coluna já exista nos eventos;
- sem internet ou em erro do provedor, não há ainda um modo restrito bem acabado;
- as migrações do Alembic são aplicadas no startup. Isso pressupõe um único
  processo escritor. Durante o desenvolvimento com `--reload`, uma edição em
  migração é aplicada imediatamente ao banco real — foi assim que a 0004 chegou
  ao banco de trabalho antes de estar pronta.

### 13.3. Execução e continuidade em outra máquina

O backend usa Python 3.12+, FastAPI, SQLAlchemy, `google-genai>=2,<3` e
`google-cloud-speech>=2.34,<3`. O frontend usa React 19, TypeScript e Vite 6. Em
desenvolvimento:

- backend: `http://127.0.0.1:8010`;
- frontend: `http://127.0.0.1:5173`;
- o proxy `/api` do Vite aponta para a porta 8010;
- configuração sensível: `.env` na raiz, criado a partir de
  `backend/.env.example`;
- banco padrão: `data/jana.db` relativo à raiz de execução.

A voz por turnos exige somente a mesma chave Gemini usada no raciocínio textual.
O navegador transmite PCM continuamente; o backend encapsula o turno finalizado
para a transcrição multimodal e devolve o TTS progressivamente.
`JANA_GOOGLE_CLOUD_PROJECT` e Application Default Credentials são opcionais e
ativam o Google Cloud Speech-to-Text dedicado para testes antecipados.

O `.env`, o ambiente virtual, dependências Node, builds, caches e bancos SQLite
são deliberadamente ignorados pelo Git. Em uma nova máquina, a chave deve ser
configurada novamente. O banco só deve ser transportado separadamente, por meio
privado e com a aplicação parada; publicá-lo exporia senha derivada, conversas e
memória pessoal.

A senha inicial só pode ser criada uma vez em cada banco. Existem endpoints de
login e logout, mas ainda não há recuperação ou redefinição de senha pela
interface. A sessão padrão dura 168 horas.

Comandos de verificação antes de continuar o desenvolvimento:

```text
cd backend
../.venv/bin/ruff check .
../.venv/bin/pytest -q

cd ../frontend
npm run build
```

### 13.4. Próximo incremento recomendado

A fundação estrutural da seção 10.1 está concluída: migrações formais, fuso
normalizado, relações muitos-para-muitos e recorrência real. A sequência
seguinte, acordada em 17 de agosto de 2026, é:

**Memória que responde**

1. busca textual e temporal com FTS5 do próprio SQLite, sem dependência externa
   e coerente com o funcionamento local;
2. substituir o construtor de contexto, hoje limitado a "as 30 tarefas ativas
   mais recentes". Esse teto rígido limita tudo que depende de memória, e é a
   busca que destrava a seção 14 dos princípios;
3. progresso tipado — decisão, bloqueio e caminho descartado da seção 6.9 — sobre
   a coluna `kind` que a fundação já criou;
4. preço no consumo. A coluna `estimated_cost_usd` existe e nada a preenche. É
   uma tabela de preços e uma multiplicação, e torna mensurável o custo do
   contexto que as fases seguintes vão inflar.

**Jana que pensa**

5. priorização explicável, com importância, urgência e recomendação contextual
   separadas conforme a seção 7.2;
6. reaparecimento moderado de pendências (seção 15 dos princípios);
7. contexto de tela (seção 18): o modelo hoje não recebe nada sobre o que o
   usuário está olhando;
8. medir o contrato real em correção, referência ambígua e progresso. É aqui que
   o modelo mais rápido pode deixar de bastar, e a medição é entrada desta fase.

**Voz de verdade**

9. transcrição em streaming, interrupção automática durante a fala da Jana e
   captura contínua entre turnos.

Depois disso: documentos internos versionados, entrada de arquivos e links,
pesquisa na web com fontes, backup e exportação, exclusão permanente e a visão
"o que Jana sabe sobre mim".

### 13.5. Risco registrado: ausência de arnês de avaliação

**Estado: Em aberto**

A partir da fase "Jana que pensa", quase toda capacidade é julgamento de um
modelo. Sem um conjunto repetível de casos com resultado esperado, "a priorização
melhorou?" é uma pergunta sem resposta e trocar de modelo vira aposta. As
medições feitas até aqui foram pontuais e manuais.

`backend/contract_tests/`, hoje opt-in e restrito ao contrato de ações, é a
semente certa: deve crescer para uma suíte permanente que ganhe casos a cada
capacidade nova. Este é, na avaliação registrada em 17 de agosto de 2026, o maior
risco silencioso do projeto, e não estava previsto em nenhum dos documentos.
