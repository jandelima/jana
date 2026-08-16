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
- Modelo textual padrão do primeiro incremento: `gemini-3.6-flash`, substituível
  pela variável `JANA_GEMINI_MODEL` sem alteração do domínio.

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

- uma página inicial com agenda próxima, sugestões e atividades recentes;
- acesso permanente à Jana por texto ou voz;
- visões próprias para Agenda, Tarefas, Projetos e Objetivos;
- busca global;
- contexto visual e conversacional quando uma entidade estiver aberta;
- nenhuma lista de chats que precise ser administrada pelo usuário.

Ao abrir Jana dentro da visão de um projeto, tarefa ou outra entidade, o item
atual ganha peso contextual, mas não limita a memória global.

O desenho exato das telas, a navegação e a identidade visual permanecem em
aberto. A estrutura acima é uma direção funcional, não um layout definitivo.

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

## 13. Estado da implementação

### 13.1. Primeiro incremento textual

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

Ainda não implementado neste incremento:

- confirmação e desfazimento efetivo de ações propostas;
- atualização contextual de entidades existentes;
- relações muitos-para-muitos;
- busca e memória semântica;
- voz;
- agenda e demais visões completas da interface;
- cálculo monetário do consumo registrado;
- backups e exportação;
- empacotamento da aplicação.

A integração real foi validada em 16 de agosto de 2026 com uma chamada ao
`gemini-3.6-flash`. A chamada retornou resposta estruturada e métricas de entrada,
saída e pensamento. O SDK `google-genai` deve permanecer na versão 2 ou superior,
pois o formato legado da API de Interactions deixou de ser aceito. Os testes
automatizados continuam usando um interpretador controlado e não consomem
serviços externos.

### 13.2. Limites concretos do incremento atual

O estado atual é um protótipo vertical textual, não uma versão utilizável como
agenda ou memória pessoal confiável. As seguintes limitações são especialmente
importantes para testes e continuidade do desenvolvimento:

- o contexto enviado ao modelo contém apenas até 20 tarefas ativas, até 10
  projetos ativos, data atual e fuso horário;
- o histórico de conversa, eventos, objetivos e progresso ainda não participa da
  recuperação de contexto;
- as únicas ações aceitas são `create_task`, `create_event`, `create_project`,
  `create_objective`, `add_progress` e `no_action`;
- não existem ações de atualizar, concluir, reagendar, excluir, relacionar ou
  desfazer, portanto correções conversacionais podem gerar duplicatas;
- ações com `requires_confirmation` são registradas como propostas e não são
  executadas, mas ainda não há mecanismo para confirmá-las depois;
- progresso é persistido sem resolução efetiva do projeto, objetivo ou tarefa
  mencionado;
- somente tarefas têm listagem visual; eventos, projetos, objetivos e progresso
  podem ser criados no banco, mas não possuem visões funcionais;
- os botões de agenda, tarefas, projetos, objetivos, busca, conclusão de tarefa e
  voz presentes na interface são ainda não funcionais;
- os cartões de ação aparecem na resposta recém-criada, mas a rota de histórico
  não restaura esses cartões depois de recarregar a página;
- o uso bruto de tokens é armazenado, mas não há cálculo de preço nem painel;
- sem internet ou em erro do provedor, não há ainda um modo restrito bem acabado;
- o banco é criado com `create_all`; não existe infraestrutura de migrações.

### 13.3. Execução e continuidade em outra máquina

O backend usa Python 3.12+, FastAPI, SQLAlchemy e `google-genai>=2,<3`. O frontend
usa React 19, TypeScript e Vite 6. Em desenvolvimento:

- backend: `http://127.0.0.1:8010`;
- frontend: `http://127.0.0.1:5173`;
- o proxy `/api` do Vite aponta para a porta 8010;
- configuração sensível: `.env` na raiz, criado a partir de
  `backend/.env.example`;
- banco padrão: `data/jana.db` relativo à raiz de execução.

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

Antes da voz, o próximo corte deve completar a semântica conversacional textual:

1. definir ações determinísticas de atualização, conclusão, reagendamento,
   exclusão e desfazimento;
2. implementar confirmação de propostas por conversa e interface;
3. recuperar histórico recente e resolver referências a entidades existentes;
4. impedir ou unir duplicatas de modo recuperável;
5. expor visões mínimas de agenda, projetos e objetivos;
6. adicionar testes reais de contrato do Gemini separados da suíte sem custo.

Esse corte valida a promessa de que Jana entende correções e continuidade. A voz
deve então transportar o mesmo fluxo, sem criar um segundo núcleo de raciocínio.
