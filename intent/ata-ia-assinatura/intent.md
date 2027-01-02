# Intent: Feature `ata-ia-assinatura` — Ata com IA pela assinatura própria (Claude ou ChatGPT); sem IA, só a transcrição

Autor: André (@afcc2000) · Origem: pedido direto + guia anexado (não versionado) · Status: draft

Refs #28 (ata extrativa), #50 (`ata-confiavel`) · Issue de acompanhamento: [#105](https://github.com/afcc2000/cras-atas/issues/105)

> **Pedido do André (23/12/2026), depois de testar o app no celular:** a transcrição está okay, mas a geração da ata deve processar a transcrição com uma IA para ficar mais precisa; ele quer, no aplicativo, a possibilidade de conectar a **assinatura dele (ChatGPT ou Claude/Anthropic)** para gerar a ata. Esta feature nova entra em paralelo às ondas do backlog com **`risk:high`**: mexe em privacidade, credenciais, política de uso de assinaturas e qualidade da ata.
>
> **Decisão do André (30/12/2026), emenda deste intent:** "a ata NÃO deve ser gerada se não tiver IA conectada. Só deve ser gerada com IA. Caso contrário vai fazer só a transcrição da reunião". Onde o texto abaixo falar em motor local como padrão ou plano B para gerar ata, vale a emenda ([ADR-0021](../../Docs/adr/0021-a-ata-so-e-gerada-com-ia.md)).

## Emenda de 30/12/2026

| Antes (23/12) | Agora (30/12) |
| --- | --- |
| De fábrica, ata do motor local | De fábrica, só a transcrição |
| Falha da IA: ata do motor local | Falha da IA: só a transcrição, com o motivo |
| Desligar: volta ao motor local | Desligar: nenhuma ata nova |
| Motor local: padrão e plano B | Motor local: só referência de avaliação |

- Atas que já existem não são apagadas e continuam para ler, editar e exportar.
- Critérios novos na spec: CA-ATA-41 a CA-ATA-50.
- **Risco novo:** sem uma IA que dê para conectar pelo app, o app fica sem ata. A mudança só entra depois do login pelo app.
- **Conflito registrado:** a emenda reescreve RF-ATA-01, 03, 07, 08, 10 e 11 e CA-ATA-01, 03, 06, 07 e 08.

## Problema
O Cras Atas gera a ata hoje com o motor **extrativo local** (`local_extractive`), determinístico e 100% offline, que seleciona trechos literais e aplica regras léxicas. Ele é confiável e serve de padrão, mas a prosa fica literal e deixa passar decisões, ações, responsáveis ou prazos que estão na transcrição de forma menos explícita. O dono de PME não-técnico espera uma ata mais bem redigida e precisa, sem perder a fidelidade ao que foi dito.

O código já tem um adaptador **`openai_compatible`** opcional, mas ele é estático e de operador: só é ligado por `.env` (com `CRAS_MINUTES_PROVIDER=openai_compatible` e `CRAS_ALLOW_EXTERNAL_LLM=true`), exige modelo/URL/chave configurados manualmente, não tem tela de configurações, não conecta conta por assinatura, não mostra por reunião qual motor gerou a ata e não trata status de sessão, login, limite de uso ou desconexão. Não existe integração com a assinatura Claude ou ChatGPT do André.

Na base `6deca3ce` (`sandbox/confianca-e-ergonomia-ui`):
- `backend/cras_atas/config.py:21,174-179,260-272` só conhece `MinutesProviderName = "local_extractive" | "openai_compatible"`, com `allow_external_llm=False`, `llm_base_url` apontando para loopback, `llm_model` vazio e `llm_timeout_sec=45`; `is_external_llm_active()` só reconhece `openai_compatible` externo.
- `backend/cras_atas/services/minutes.py:595-733` tem `OpenAICompatibleMinutesGenerator` (POST `/chat/completions`, temperatura 0, `json_object`, validação de `evidence_segment_ids`, fallback para o local em erro/schema inválido) e `create_minutes_generator(settings)`, que só escolhe entre `local_extractive` e `openai_compatible`.
- `backend/cras_atas/services/worker.py:402-409,561` guarda o gerador em cache (`_minutes_generator`) e o usa na geração automática; `backend/cras_atas/routes/meetings.py:319-347` usa o mesmo gerador em `POST /api/v1/meetings/{id}/minutes/regenerate`, respondendo `409`/`minutes_edited` sem `force`. O SQLite guarda `minutes.provider` como `TEXT` (`backend/cras_atas/db.py:97-105`), e `MinutesProvider` (`schemas.py:63-65`) só tem os dois valores atuais.
- `frontend/js/views.js:289-295` e o diálogo de Privacidade mostram "Gerador da ata" apenas a partir de `/health`; `views.js:895-944` (ata na tela da reunião) não exibe qual motor gerou aquela ata.
- Não há tela de configurações de integrações/contas no app: as abas são Gravar, Histórico e Privacidade (`frontend/index.html:225-227`), e "Configurar conexão" é só o endereço do PC (`:220-235,447`).
- `Docs/PRIVACY.md` (seção "Provedor de LLM opcional") já admite que, com LLM externo habilitado, texto da transcrição e contexto da geração podem sair do PC; isso exige nova avaliação de privacidade e aviso ao usuário se virar opção de tela.
- `Docs/adr/0001-*` fixa stack Python + PWA sem Node.js; `Docs/adr/0003-*` fixa o motor local como padrão e o adaptador LLM opcional com guardrails anti-alucinação.

## Resultado esperado
O André consegue, no app, **ligar com opt-in explícito a própria assinatura Claude ou ChatGPT**, gerar uma **ata mais precisa que a do motor local** a partir da transcrição, ver **qual motor gerou cada ata** e desligar a qualquer momento — sem que o áudio saia do PC e sem que credenciais fiquem no app, no repositório ou nos logs. Sem IA conectada, ou se a IA falhar, a reunião fica com a transcrição e sem ata; a reunião nunca falha por causa da IA.

## Usuários e sistemas afetados
- **André, dono e operador local (persona primária e única nesta fase):** computador Windows 11 já usado para rodar o Cras Atas; assina Claude e/ou ChatGPT e quer usar a própria conta para gerar atas melhores. Também pode usar o app pelo celular pareado (ver pergunta aberta sobre quem aciona a IA nesse caso).
- **Participantes da reunião (titulares dos dados):** a transcrição e o contexto da reunião passam a poder sair do PC para a Anthropic ou a OpenAI quando a IA estiver ligada; precisam de aviso claro e coerente com o consentimento existente. O áudio continua sempre local.
- **Superfícies afetadas na base `6deca3ce`:**
  - Tela de **configurações/integrações de IA** (nova área ou seção a definir no G2) e dados de status;
  - **Privacidade** (`frontend/index.html:342-365`, `frontend/js/views.js:259-315`) e textos de consentimento/aviso;
  - **Tela da reunião** (`frontend/js/views.js:895-944`) para indicar o motor real da ata e eventual fallback;
  - **Backend:** `config.py`, `services/minutes.py`, `services/worker.py`, `routes/meetings.py` (geração/regeneração), `routes/health.py`, `schemas.py`, `db.py` (se precisar de estado/migração aditiva), autenticação/loopback (`auth.py`, `main.py`) e logs (`logging_utils.py`);
  - **Documentação:** `Docs/PRIVACY.md`, `README.md` e, se aplicável, `Docs/ACESSO-MOBILE.md`;
  - **Testes:** unitários de minutos/exportação, autenticação, health e frontend estático; integração/E2E com dublês de provedor.

## Requisitos funcionais

### 1. Configurações e conexão das assinaturas
- **RF-ATA-01 (de fábrica, sem IA e sem ata):** o comportamento de fábrica não envia texto a ninguém nem pede conta, login ou permissão: a reunião fica só com a transcrição. A ata só é gerada depois de o dono **ligar explicitamente** uma integração.
- **RF-ATA-02 (escolher Claude ou ChatGPT):** em uma área de **Configurações** acessível no app (aba, seção ou diálogo definidos no G2), o dono vê as opções **Claude** e **ChatGPT**, escolhe uma quando disponível, vê o **status da conexão** (conectado, desconectado, sessão expirada, limite de uso, erro etc.), pode **testar a conexão** e pode **desligar** (e sair/remover a conexão, conforme o modo aprovado no G2).
- **RF-ATA-03 (opt-in e aviso de privacidade):** ligar a IA exige confirmação explícita em linguagem clara de que **o texto da transcrição, o título, nomes/rótulos de participantes e o contexto necessário à ata serão enviados** ao provedor escolhido (Anthropic ou OpenAI), com link/indicação da política desse provedor, e de que **o áudio da reunião nunca sai do PC**. Desligar vale imediatamente: nenhuma nova transcrição é enviada ao provedor e nenhuma ata nova é gerada.
- **RF-ATA-04 (status e teste sem exposição):** o status e o teste da conexão reportam em PT-BR claro o que está acontecendo (ex.: sem login, sessão expirada, limite de uso, conexão ok) sem exibir, registrar ou devolver token, senha, identificador da conta ou prompt/resposta. Quando um teste real for possível, ele é mínimo e não gera ata nem persiste conteúdo.
- **RF-ATA-05 (modo de conexão a decidir no G2):** a forma de conectar — login pela interface com o **CLI oficial** (se permitido) e/ou **API key própria** configurada localmente — fica para o Arquiteto no G2, considerando política e segurança. Seja qual for o caminho, o app **não lê, não guarda e não repassa o token da assinatura**; quando houver API key própria, ela fica somente na configuração local fora do Git, nunca no navegador.

### 2. Geração da ata, qualidade e fidelidade
- **RF-ATA-06 (gerar ata com IA):** com a IA ligada e a conexão válida, a geração da ata (no processamento e na regeneração pedida pelo usuário) usa o provedor escolhido, recebendo a transcrição e o contexto necessário (título, participantes, segmentos com ids), e devolve a mesma estrutura de ata já existente (`summary`, `topics_and_decisions`, `action_items` com `owner`, `due_context` e `evidence_segment_ids`), sem mudar o formato de exportação.
- **RF-ATA-07 (motor real visível):** cada ata registra **qual motor realmente a gerou** (local, Claude ou ChatGPT), e a tela da reunião mostra isso em PT-BR. Atas antigas feitas no PC continuam marcadas assim; se a IA falhar, não há ata e a tela diz o motivo.
- **RF-ATA-08 (anti-alucinação):** continuam obrigatórios os guardrails da ADR-0003: saída JSON estrita, itens de decisão/ação só com `evidence_segment_ids` existentes na transcrição, itens sem evidência ou com schema inválido são rejeitados: a resposta inteira é descartada e nenhuma ata é gravada; a ata nunca deve apresentar como fato algo que não esteja na transcrição (nomes, números, prazos, decisões, ações ou participantes inventados).
- **RF-ATA-09 (qualidade mensurável):** em um corpus de **transcrições fictícias em PT-BR com gabarito**, o modo IA deve ser **mais preciso que o `local_extractive`** na identificação de decisões, ações, responsáveis e prazos corretos, mantendo **zero fato sem suporte**. O corpus, o gabarito, a rubrica e o tamanho mínimo ficam definidos no G2 e versionados como dados fictícios.

### 3. Fallback, proteção de edição e experiência
- **RF-ATA-10 (falha sem ata de reserva):** quando a IA está sem login/sessão expirada, quando o provedor recusa, quando o limite/uso da assinatura é atingido, em timeout, indisponibilidade, erro de rede, erro de schema ou evidência inválida, a reunião **não falha**: a transcrição é salva, **nenhuma ata é gerada pelo motor local**, o usuário é informado do motivo, pode pedir a ata de novo depois e não há repetição infinita de chamadas.
- **RF-ATA-11 (ata editada à mão protegida):** gerar de novo nunca sobrescreve uma ata com `is_edited` sem **confirmação explícita**; cancelar preserva o texto editado exatamente como estava. A confirmação já existente no fluxo de regeneração deve continuar valendo, inclusive quando o provedor for externo. Se a IA falhar, a ata existente continua.
- **RF-ATA-12 (experiência mobile/PT-BR):** Configurações, status, avisos de privacidade, botões de testar/desligar, mensagem de fallback e rótulo do motor devem ser em português claro, operáveis por toque e teclado, com alvos `>= 44 px`, foco visível, estado não dependente só de cor e leitor de tela; seguir o Design System Cras e não usar `innerHTML`.

## Requisitos de privacidade, segurança e uso
As **seções 8 e 9 do guia anexado** (não versionado) são requisitos desta feature, a pedido do próprio texto; o que segue é o resumo aplicável, sem copiar o guia:
- **RF-SEG-01 — sem credenciais no repositório ou no front:** nenhum token, senha, chave ou arquivo `.env` real no Git; `.env` ignorado (só `.env.example`); configuração sensível apenas em variável de ambiente/cofre local do PC; o navegador/celular nunca recebe token de provedor.
- **RF-SEG-02 — conta e login:** o login é ato do dono no ambiente oficial do provedor; nenhuma automação digita senha pelo usuário. O app não lê, não guarda e não repassa o token da assinatura; quando houver API key própria, ela é configurada localmente, nunca no repositório, no navegador ou nos logs.
- **RF-SEG-03 — subprocesso isolado (quando houver CLI/SDK):** executar com diretório de trabalho vazio e descartável, **sem ferramentas** (desligar de fato as ferramentas, não só listar vazio), **sem MCP**, **sem settings/CLAUDE.md do disco**, sandbox somente leitura quando aplicável e instrução de proteção no system prompt para o modelo não citar/ usar metadados de ambiente, diretório, shell, SO ou conta.
  - *Nota de 01/01/2027 (requisito inalterado):* o Codex `0.180.0` não cumpre o "sem ferramentas". `@afcc2000` decidiu manter o ChatGPT assim, só na sandbox ([ADR-0024](../../Docs/adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)).
- **RF-SEG-04 — ambiente e API keys:** remover do processo filho variáveis que façam uma API key herdada ganhar do login da assinatura; não herdar chaves de outros provedores; avisar na tela quando o status indicar que a conta está autenticada por outro método, sem exibir a chave.
- **RF-SEG-05 — logs e erros:** nunca logar prompt, transcrição, resposta da IA, token, identificador de conta ou e-mail; logs apenas de metadados operacionais (provedor/modelo, duração, status, código de erro); mensagens de erro ao usuário em PT-BR sem jargão de motor nem dados sensíveis.
- **RF-SEG-06 — superfície local (se houver bridge/serviço local):** escutar só em loopback, exigir Bearer nas rotas internas, se houver tela própria do serviço restringir Host/Origem ao loopback e usar cabeçalho próprio/CSP; nunca expor o serviço além do PC. No app, a rota de configuração de IA deve ser autenticada como as demais rotas privadas e só acessível por pessoa autorizada.
- **RF-SEG-07 — armadilhas do guia a tratar no G2/G4:** nomes de modelo neutros para evitar roteamento errado do cliente; tratamento correto de sessão expirada/limite/recusa; encerrar subprocesso e não deixar processo órfão na porta; timeout de chamada compatível com a latência real (o guia cita 5–10 s por chamada) e fila/concorrência baixa; falha de conexão do serviço não pode ser confundida com sessão do usuário; nenhum conteúdo de reunião em logs ou telemetria.
- **RF-SEG-08 — uso pessoal e local:** a feature é para a **conta do próprio André, no PC dele**, sem multiusuário, compartilhamento, oferta a terceiros ou ambiente hospedado. A UI deve deixar explícito o aviso de uso pessoal/local, e o `README`/`PRIVACY` devem registrar os limites e a política do provedor. Se o app for divulgado ou passar a atender outras pessoas, esta feature precisa ser reavaliada antes.

## Requisitos de privacidade e documentação
- **RF-PRIV-01:** com a IA ligada, **o áudio nunca sai do PC**; apenas o texto da transcrição e o contexto necessário à ata seguem para o provedor escolhido. Com a IA desligada, tudo continua 100% local.
- **RF-PRIV-02:** antes do primeiro uso da IA em uma reunião, o usuário vê o aviso de opt-in; o texto de consentimento de gravação e a tela de Privacidade devem explicar que, se a IA estiver ligada, a transcrição pode ser enviada à Anthropic ou à OpenAI, com link para a política do provedor.
- **RF-PRIV-03:** `Docs/PRIVACY.md` deve ser atualizado para refletir a integração, os provedores possíveis, o que sai e o que não sai, o caráter opcional, a retenção/tratamento pelo provedor (conforme a política dele), o uso pessoal e a ausência de telemetria própria; `README.md` deve explicar como ligar/desligar, o aviso de uso pessoal e o que fazer para desconectar. Nenhum e-mail, nome de projeto privado ou credencial entra no repositório público.

## Critérios de sucesso (mensuráveis)

### Padrão e configuração
- **CA-ATA-01 (de fábrica):** com configuração limpa, nenhuma chamada externa é feita e nenhuma ata é gerada: a reunião conclui com a transcrição, a tela explica como conectar uma IA, e a tela de Privacidade continua indicando processamento local.
- **CA-ATA-02 (escolher e ver status):** em Configurações, em `390x844` e desktop, aparecem Claude e ChatGPT com status legível em PT-BR; é possível escolher um, ver o status atualizado, acionar **Testar conexão** e ver o resultado (sucesso ou motivo da falha) sem token, senha, identificador de conta, prompt ou resposta na tela ou no DOM.
- **CA-ATA-03 (desligar):** desligar a IA remove a seleção ativa; depois de desligar, a próxima reunião ou reprocessamento não faz chamada ao provedor e fica só com a transcrição.
- **CA-ATA-04 (opt-in):** ligar a IA sem confirmar o aviso de privacidade não a ativa; ao confirmar, o aviso lista provedor escolhido, que o texto da transcrição/contexto sai do PC e que o áudio não sai; a confirmação pode ser recusada sem efeitos colaterais.

### Geração, motor real e fallback
- **CA-ATA-05 (IA gera e é identificada):** com uma integração válida, uma reunião fictícia gera ata com o provedor escolhido, no schema atual (resumo, tópicos/decisões, ações com responsável/prazo/evidência); a tela da reunião mostra que a ata foi gerada por Claude ou ChatGPT; os dados gravados/exportados mantêm a estrutura atual.
- **CA-ATA-06 (falha sem ata de reserva):** simulando sem login, sessão expirada, limite/429, timeout, indisponibilidade, erro de rede e resposta com schema/evidência inválida, a reunião **conclui** com a transcrição e sem ata, e o motivo aparece em PT-BR; não há laço de repetição nem chamada infinita; depois de corrigido, **Gerar ata** funciona.
- **CA-ATA-07 (ata editada):** com `is_edited=true`, pedir geração/regeneração com IA sempre pede confirmação antes de qualquer substituição; cancelar mantém exatamente o texto editado e o motor anterior; confirmar gera a nova ata com a IA; se a IA falhar, o texto editado permanece.
- **CA-ATA-08 (fidelidade):** nenhuma ata avaliada contém fato, nome, número, prazo, decisão ou ação sem suporte na transcrição; todo item de decisão/ação tem `evidence_segment_ids` válidos e existentes; saída inválida é rejeitada e não vira ata, nem parcial.

### Qualidade
- **CA-ATA-09 (avaliação comparativa com gabarito):** sobre corpus versionado de transcrições fictícias em PT-BR (mínimo de 5 casos, definido no G2), com o mesmo corpus e gabarito para os dois motores, o modo IA supera o `local_extractive` na taxa de acerto de decisões, ações, responsáveis e prazos corretos; a avaliação registra a precisão dos itens e o critério de "sem suporte" fica em **0 ocorrência** no conjunto avaliado. O resultado é reproduzível e registrado no G4.
- **CA-ATA-10 (ambos os provedores):** o protocolo de avaliação é aplicado a cada provedor oferecido como pronto; se um provedor não puder ser avaliado ou não atingir o critério, ele não é apresentado como opção pronta até a correção ou decisão do Maestro/Arquiteto.

### Segurança, privacidade e uso
- **CA-ATA-11 (segredos e logs):** varredura estática e testes confirmam zero token, senha, API key, `.env` real, prompt, transcrição ou resposta em código versionado, respostas de API, logs ou armazenamento do navegador; logs contêm apenas metadados operacionais; `verify-hygiene.ps1` passa.
- **CA-ATA-12 (subprocesso/ambiente, se aplicável):** testes com dublês comprovam diretório de trabalho vazio, ferramentas e MCP desligados de fato, settings não lidos, proteção de system prompt presente, variáveis de API key removidas do filho e nenhum processo órfão após timeout/cancelamento; erros de sessão/limite/recusa são mapeados sem confundir com erro do app.
- **CA-ATA-13 (uso pessoal/documentação):** tela e `README`/`PRIVACY` informam uso pessoal e local, o que sai do PC, como desligar/desconectar e os limites do provedor; o texto de consentimento/privacidade reflete a possibilidade de envio da transcrição quando a IA estiver ligada; nenhum dado real, e-mail ou nome de projeto privado no repositório.
- **CA-ATA-14 (experiência acessível):** fluxo de Configurações e avisos são navegáveis por teclado e leitor de tela, com foco visível nos dois fundos, alvos `>= 44 px`, textos em PT-BR claro, sem rolagem horizontal em `360x800`–`430x932`, sem `innerHTML` e com estados de carregamento/erro anunciados.

## WSJF (prévia com esforço `3 (est.)`)
| Item | Valor (1–5) | Urgência (1–5) | Redução de risco (1–5) | Esforço (1–5) | WSJF |
| --- | --- | --- | --- | --- | --- |
| `ata-ia-assinatura` — feature nova | 4 | 4 | 3 | 3 (est.) | **3.67** |

> Pedido direto do André, com impacto no valor central do produto (qualidade da ata). O esforço formal tende a subir no G2 por envolver integração de conta, segurança e política de uso, e o Arquiteto deve recalcular o WSJF na spec. A base `sandbox/confianca-e-ergonomia-ui` @ `6deca3ce` é a mesma da Onda 3, em paralelo à Onda 4 (`demo-e-acabamento-ui`, outra sandbox); a `main` permanece intacta sob a trava G5.

## Premissas e decisões em aberto (para o Arquiteto no G2 — sem solução escolhida)
1. **Modo de integração — Modo A do guia (bridge HTTP em Node) contra a ADR-0001 (stack sem Node) ou chamada do CLI oficial direto do Python:** o guia descreve dois modos (serviço Node separado ou runners em processo Node). A ADR-0001 diz que o projeto é Python + PWA sem Node.js. O G2 deve escolher entre: (a) aceitar um serviço Node separado e revisar a ADR-0001; (b) chamar o CLI oficial direto do backend Python por subprocesso, se isso atender às seções 8/9; (c) outra solução que preserve a ADR-0001. Nenhuma alternativa está escolhida aqui.
2. **Mudança na ADR-0003 e no contrato de minutos:** o motor de ata hoje tem dois provedores (`local_extractive`, `openai_compatible`) e `MinutesProvider` é um enum fechado; o `/health` e `MinutesOut.provider` expõem isso, e o worker guarda o gerador em cache. O G2 deve definir se surgem novos valores de provedor para Claude/ChatGPT (ou um provedor configurável), como persistir o motor real sem quebrar o SQLite existente, como invalidar o cache ao trocar a configuração e como atualizar `external_llm_active`, `/health` e os testes.
3. **Login pela interface × API key própria (risco de política):** a documentação oficial da Anthropic consultada em 23/12/2026 (`https://code.claude.com/docs/en/legal-and-compliance`) diz que não é permitido a desenvolvedores terceiros oferecer login Claude.ai dentro das próprias aplicações nem rotear credenciais de planos Free/Pro/Max/Ultra em nome de usuários; a mesma página também não impede o usuário final de entrar no binário oficial do Claude Code, sem modificação, com a própria assinatura; a documentação do Agent SDK (`https://code.claude.com/docs/en/agent-sdk/overview`) indica API key para produtos feitos com o SDK. A página de autenticação da OpenAI foi lida apenas por resumo automático, que recomenda API key para automação; **confirmar o texto original no G2**. As páginas não dizem se um app pessoal e local, usado só pelo dono da assinatura, é permitido ou proibido. Portanto: o **botão de login** do guia é ponto a decidir no G2, também porque o repositório é público; **API key própria** será avaliada como alternativa. Nenhuma das duas rotas está aprovada nem proibida neste intent.
4. **Quem pode acionar a IA a partir de um celular pareado:** o app pode ser acessado por um celular na mesma rede/tailnet com pareamento. O G2 deve definir se a IA pode ser ligada, testada, desconectada ou acionada por esse aparelho, ou somente pelo PC, considerando que o uso é pessoal e que a assinatura não pode atender outras pessoas. Não há decisão antecipada aqui.
5. **Onde ficam a tela de Configurações e a persistência das escolhas:** o app hoje não tem tela de configurações gerais; a escolha do provedor, o opt-in e o status devem viver no backend/local (não em `localStorage` como segredo ou token) e sobreviver a recarga/reinício sem expor segredo; o G2 define a navegação, o formato dos endpoints e o que o celular pareado pode ver.
6. **Contrato de status, erros, timeout e concorrência:** o guia cita latência de 5–10 s por chamada e fila baixa; o timeout atual de LLM é 45 s (`config.py:179`). O G2 deve definir timeout, tentativas, limite de concorrência/fila, mapeamento de erros (sem login, sessão expirada, limite/429, recusa, timeout, indisponibilidade, schema inválido) e como o app trata uma chamada em andamento quando o usuário desliga ou regenera.
7. **Fallback sobre ata editada:** confirmar que uma tentativa de regeneração com IA que caia em fallback local depois da confirmação do usuário pode substituir a ata editada ou se deve preservar a edição e apenas avisar; o critério mínimo é nunca substituir sem confirmação.
8. **Consentimento e privacidade:** como o aviso de gravação e a tela de Privacidade passam a comunicar o envio de transcrição ao provedor quando a IA está ligada, e quais textos legais/avisos entram no G4.
9. **Protocolo de avaliação de qualidade:** definir no G2 o corpus fictício mínimo (>= 5 transcrições), o gabarito de decisões/ações/responsáveis/prazos, a rubrica de "fato sem suporte" e como medir tempo/latência e falhas por provedor, sem usar dados reais nem credenciais no CI.
10. **Verificação real da conta:** testes automatizados usam dublês/fakes e nunca credenciais reais; a verificação com a assinatura do André (login/conexão real) é manual e, se necessária, ocorre no PC dele fora do CI — o G2 deve definir como isso entra na evidência de G4/G5 sem versionar segredo ou dado de conta.

## Fora de escopo
- **Transcrição/ASR e diarização:** o pedido diz que a transcrição está okay; não muda motor, alinhamento, qualidade ou tempo de transcrição.
- **Áudio:** o áudio nunca sai do PC; não há upload de áudio ao provedor de IA, nem mudança nas rotas de áudio/player.
- **Motor extrativo local:** não é reescrito nem otimizado nesta feature; não gera mais ata para o usuário (emenda de 30/12) e serve só de linha de base na avaliação (correções pontuais só se o G2 comprovar regressão causada pela integração).
- **Outros provedores e modelos locais:** Ollama, vLLM, embeddings, busca vetorial, outros provedores além de Claude e ChatGPT (e a alternativa API key própria, se aprovada) ficam fora; não há promessa de suporte a múltiplos modelos simultâneos.
- **Multiusuário, compartilhamento e hospedagem:** não é para equipe, clientes, bots ou ambientes compartilhados; não se oferece login de assinatura a terceiros nem se roteia credencial de plano em nome de usuários. O uso é pessoal e local, na conta do próprio André.
- **Publicação/distribuição:** não se altera a pronta-para Play Store, o modelo de distribuição nem a escolha de nome do produto; se o app for divulgado, a integração por assinatura precisa ser reavaliada antes.
- **Credenciais, login real e instalação de CLI neste G1:** este intent não instala CLI, não faz login, não pede nem usa credencial e não commita o guia anexado nem trechos dele.
- **Código, spec, ADR, mudanças no `main` ou nas outras sandboxes:** ficam para os próximos gates e outras frentes.

## Riscos
- **Política/termos dos provedores (alto):** usar a assinatura em um app próprio pode conflitar com os termos da Anthropic/OpenAI, dependendo do modo (login pela interface, SDK/CLI, API key) e de quem usa; a documentação não fecha o caso pessoal/local. Consequência possível: recusa de serviço ou suspensão da conta. Mitigação: decisão explícita no G2, aviso de uso pessoal/local, avaliar API key própria e registrar a conclusão antes de codar.
- **Privacidade e LGPD (alto):** a transcrição e o contexto podem conter dados pessoais e sensíveis e passam a sair do PC para um terceiro quando a IA é ligada. Mitigação: opt-in explícito, aviso por provedor, áudio sempre local, atualização de `PRIVACY`/consentimento, logs sem conteúdo, possibilidade de desligar/desconectar.
- **Vazamento de segredos ou de conteúdo (alto):** repositório público, capturas, logs, mensagens de erro, processo filho ou navegador podem expor token, chave, prompt, transcrição ou resposta. Mitigação: requisitos das seções 8 e 9, testes estáticos/dublês, nunca logar conteúdo, credenciais só no ambiente local.
- **Prompt injection e vazamento de metadados pelo modelo (médio/alto):** a transcrição é texto não confiável e pode conter instruções; o CLI pode anexar dados de ambiente/conta. Mitigação: subprocesso sem ferramentas/MCP/settings, cwd vazio, sandbox read-only, instrução de proteção, validação estrita de saída e revisão humana da opção de CLI.
  - *Nota de 01/01/2027:* no ChatGPT (Codex `0.180.0`) esta mitigação não tira as ferramentas. O que segura é o app abortar no primeiro evento, o que é uma corrida, e o `AGENTS.md` global vai no pedido ([ADR-0024](../../Docs/adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)).
- **Alucinação e regressão de qualidade (médio):** a IA pode inventar itens ou piorar a fidelidade em relação ao local. Mitigação: evidência obrigatória validada, rejeição em schema inválido, avaliação com gabarito fictício e critério comparativo explícito. A emenda de 30/12 muda o padrão por decisão do dono, sem avaliação formal concluída.
- **Conflito com a ADR-0001/arquitetura (médio):** o modo do guia pode exigir Node.js/serviço extra, contrariando a stack aprovada e trazendo mais superfície de ataque e manutenção; a decisão cabe ao Arquiteto no G2. A integração pode ainda exigir dependência nova no Windows 11/Smart App Control e política de atualização do CLI.
- **Operação e resiliência (médio):** latência de 5–10 s, limite de uso da assinatura, sessão expirada, processo órfão, fila/concorrência, timeout e mudança de config em runtime (gerador em cache) podem causar falha ou ata parada; mitigação com a transcrição preservada, timeout, fila e testes de erro.
- **Escopo e discrição no repositório público (médio):** o guia anexado cita outros projetos privados e não deve ser versionado nem citado; qualquer arquivo, issue, PR ou captura deve usar só dados fictícios e não expor conta, e-mail ou nome de projeto privado.
- **Verificação real depende da conta do André (baixo/médio):** sem login real no CI, o caminho externo é validado com dublês; a prova final com a assinatura exige o PC e a conta do André e precisa ser tratada como evidência manual no G4/G5.

## Dependências e perguntas abertas
1. **Integração:** Modo A (bridge Node) × ADR-0001 (sem Node) × CLI oficial chamado direto do Python; qual caminho o Arquiteto escolhe e qual ADR/documento precisa mudar?
2. **Contrato de ata/health/DB:** novos provedores no enum, persistência do motor real, invalidação do cache do worker e compatibilidade com o banco existente; precisa de migração aditiva?
3. **Política e credenciais:** login por CLI oficial e/ou API key própria; o que é permitido no repo público e para uso pessoal; qual aviso/limite entra na UI e no README?
4. **Celular pareado:** quem pode ligar, testar, desligar ou gerar ata com IA; só o PC ou também o aparelho pareado?
5. **Fluxo de fallback e edição:** o que é substituído quando a IA falha, como o usuário é avisado e como a confirmação de ata editada se comporta.
6. **Configuração e status:** tela, persistência, endpoints autenticados, dados exibidos sem PII e comportamento offline.
7. **Testes e avaliação:** corpus/gabarito/rubrica, dublês, verificação manual com a conta do André e critérios de evidência no G4/G5.
