# Intent: Onda 3 — Confiança na Captação e Processamento, Ergonomia e Acessibilidade da UI

Autor: André (@afcc2000) · Origem: ticket · Status: draft

Refs #31, #34, #39, #40, #41, #43, #46 (Issue de acompanhamento da onda: #83)

> **Escopo aprovado por `@afcc2000` (21/12/2026):** entrega dos itens restantes do backlog em ondas. Esta é a **Onda 3**, consolidando as 7 issues de UI/UX e acompanhamento ainda abertas (#31, #34, #39, #40, #41, #43, #46) mais **um item pequeno pendente da revisão do PR #80** (opções avançadas que reabrem ao voltar à aba). A **demo interativa em 1 clique da #29** continua **fora de escopo**, assim como **#27, #35, #36, #37, #48 e #51**.

## Problema
Depois das Ondas 1 (`ata-confiavel`, qualidade extrativa e falhas silenciosas) e 2 (`hierarquia-ata-ui`, ata no topo, padrões seguros e linguagem sem jargão de motor), o Cras Atas já entrega a ata pronta primeiro e evita downloads ou exclusões acidentais no fluxo principal. Ainda assim, o uso real em reuniões presenciais (avaliação de 17–18/12/2026, nota 6,5/10) mostra que o usuário continua **sem confiança e sem retorno claro durante a captação e o processamento**, e esbarra em atritos de ergonomia e acessibilidade na primeira tela e na conferência da transcrição:

1. **Não dá para saber se o áudio está sendo captado (#39 — `P0`):** durante a gravação a tela mostra apenas "Gravando" e o cronômetro; não há medidor de nível do microfone nem aviso de silêncio/captação nula. Descobrir no fim que gravou baixo ou mudo é a falha que mais destrói confiança no produto. Além disso, `"Descartar"` tem o mesmo peso visual de `"Pausar"` e `"Encerrar e enviar"`, empilhado no mesmo grupo de botões (`frontend/index.html:224-229`).
2. **Processamento longo sem ETA e sem aviso de conclusão (#31 — `P1`):** há barra de progresso por etapa (`frontend/js/views.js:342-390` e atualização em `:453-477`), mas nenhuma estimativa de tempo restante e nenhum aviso visual ou do navegador quando a ata fica pronta. No teste real, `37,9 s` de áudio levaram `~14,5 s` no motor tiny em 4 CPUs; extrapolando, uma reunião de `1 h` leva `~23+ min` no tiny e mais no small padrão. Sem ETA e notificação, o usuário fecha a tela e esquece, ou acha que travou.
3. **Importar áudio (caminho confiável para reuniões longas) aparece como plano B (#34 — `P1`):** a gravação exige manter a tela aberta e desbloqueada, mas é a ação em destaque no bloco escuro (`Nova gravação`, `frontend/index.html:225`); importar arquivo fica abaixo, num segundo cartão (`frontend/index.html:247-272`).
4. **Ações primárias parecem disponíveis com o PC local fora do ar (#43 — `P1`):** o topo avisa em vermelho "PC local inacessível. Verifique a conexão." (`frontend/js/views.js:222-227`), porém gravar, importar, reprocessar e excluir continuam ativos e só falham quando tocados.
5. **Controles nativos em inglês e foco de teclado invisível no fundo escuro (#41 e #40 — `P1`):** o campo de importação é o `<input type="file">` nativo (`frontend/index.html:252`), que exibe "Choose File / No file chosen" em inglês no meio de uma interface 100% PT-BR, com alvo pequeno. E a regra global de foco usa `currentColor` (`frontend/css/app.css:64-67`); em botões invertidos sobre o fundo Preto Corvo (ex.: `Nova gravação`), o contorno computado fica preto sobre preto, invisível para quem navega por teclado.
6. **Transcrição sem player e com ruído técnico "trecho N" (#46 — `P2`):** a transcrição é legível e já tem falante e horários, mas não há player do áudio na tela da reunião concluída, os tempos não são clicáveis e cada bloco exibe o rótulo técnico `trecho N` (`frontend/js/views.js:631-637`), repetido no título do acordeão (`:703`).
7. **Pendência da Onda 2 na revisão do PR #80 (item pequeno):** as **Opções avançadas** reabrem sozinhas ao voltar à aba. `syncAsrSelect` abre o `<details>` quando o motor pré-selecionado exige download (`frontend/js/app.js:280-302`, em especial `:299-300`), e essa função é chamada de novo por `refreshHealth()` a cada retorno de aba (`frontend/js/app.js:261-275` e `:1322-1327`), mesmo sem escolha do usuário.

## Resultado esperado
Fechar a experiência de ponta a ponta do Cras Atas para o uso presencial real, com retorno visível em cada momento incerto:
- Durante a gravação, o usuário **vê o nível do microfone reagindo à voz** e recebe um alerta claro quando não há captação; `"Descartar"` fica visualmente discreto e separado das ações principais (#39);
- Durante o processamento, a tela mostra uma **estimativa de tempo restante** coerente com a duração do áudio e o motor/modelo selecionado, e o usuário é **avisado quando a ata fica pronta** sem precisar ficar olhando a tela — por notificação do navegador quando permitido e por destaque visual na lista de reuniões (#31);
- Na tela inicial, **Importar áudio** passa a ser a ação principal, com gravar como alternativa acompanhada do aviso de manter a tela aberta (#34);
- Com o backend inacessível, **as ações que dependem do servidor ficam desabilitadas com explicação junto à ação**, e um botão `"Tentar de novo"` revalida a conexão e reabilita tudo sem recarregar a página (#43);
- A importação usa **controle próprio em PT-BR** (`"Escolher arquivo de áudio"`), com nome do arquivo visível e opção de trocar ou remover antes de enviar (#41);
- O **foco de teclado é visível nos dois fundos** (claro sobre escuro e escuro sobre claro) e os checkboxes com rótulo somam alvo tocável `>= 44 px` (#40);
- Na reunião concluída, há **player do áudio**, os **tempos da transcrição são clicáveis** para pular ao trecho e os rótulos `"trecho N"` somem da transcrição (#46);
- As **Opções avançadas** permanecem fechadas quando o usuário as fecha, inclusive ao voltar à aba ou após nova consulta de saúde sem escolha explícita de motor (item pequeno da Onda 2).

### Priorização WSJF da Onda 3 (consolidado e por item)
Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`. Sem estimativa formal do Arquiteto (reservada ao Gate G2), adota-se esforço `3 (est.)` para todos os itens, conforme governança de Produto.

| Escopo / Item | Título resumido | Valor (1–5) | Urgência (1–5) | Redução de risco (1–5) | Esforço (1–5) | WSJF | Ordem interna |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Onda 3 (`confianca-e-ergonomia-ui`)** | **Consolidado Onda 3 (#39, #31, #43, #34, #40, #41, pendência PR #80, #46)** | **4** | **4** | **4** | **3 (est.)** | **4.00** | **—** |
| Issue **#39** (`P0`) | Medidor de nível de áudio ao vivo e `"Descartar"` com peso menor | 5 | 5 | 5 | 3 (est.) | **5.00** | 1º |
| Issue **#31** (`P1`) | ETA de processamento e aviso de conclusão | 4 | 4 | 4 | 3 (est.) | **4.00** | 2º |
| Issue **#43** (`P1`) | Backend inacessível: ações desabilitadas com explicação e `"Tentar de novo"` | 4 | 4 | 4 | 3 (est.) | **4.00** | 3º |
| Issue **#34** (`P1`) | Importar áudio como ação primária da tela | 4 | 3 | 3 | 3 (est.) | **3.33** | 4º |
| Issue **#40** (`P1`) | Foco de teclado visível nos dois fundos e checkbox com alvo `>= 44 px` | 3 | 3 | 4 | 3 (est.) | **3.33** | 5º |
| Issue **#41** (`P1`) | Botão próprio em PT-BR `"Escolher arquivo de áudio"` | 3 | 3 | 3 | 3 (est.) | **3.00** | 6º |
| Pendência PR #80 (item pequeno) | Opções avançadas não reabrem ao voltar à aba sem escolha do usuário | 3 | 3 | 2 | 3 (est.) | **2.67** | 7º |
| Issue **#46** (`P2`) | Player do áudio, tempos clicáveis e remoção de `"trecho N"` | 3 | 2 | 2 | 3 (est.) | **2.33** | 8º |

> Os empates em `4.00` (#31 antes de #43) e `3.33` (#34 antes de #40) foram desempatados por impacto direto na confiança do usuário durante reuniões longas. O esforço de #46 e #31 pode subir no G2 se o Arquiteto confirmar mudança de backend/API (ver seção de dependências).

## Usuários e sistemas afetados
- **Anfitrião / dono ou gestor de PME não-técnico (persona primária):** grava ou importa reuniões presenciais, precisa de certeza de que o microfone está captando, de saber quanto falta e ser avisado quando a ata fica pronta, e de conferir um trecho duvidoso ouvindo o próprio áudio.
- **Pessoas que navegam por teclado, usam leitor de tela ou têm baixa visão:** passam a enxergar o foco em qualquer fundo, alcançar checkbox e rótulo com alvo confortável e ouvir/entender rótulos em português claro.
- **Superfícies de produto afetadas em `afcc2000/cras-atas` (base `3581989f`, linhagem Onda 2):**
  - Tela de captação/gravação e `MeetingRecorder` (#39, #34);
  - Tela de processamento, polling de status e lista de Histórico (#31);
  - Tela inicial de importação e formulário de upload (#34, #41, #43);
  - Estilos globais de foco e alvos de toque (#40);
  - Tela da reunião concluída / acordeão de transcrição e, possivelmente, API de áudio (#46);
  - Controles de conectividade global e ações dependentes do servidor (#43);
  - Formulário de importação/consentimento que usa `syncAsrSelect` (pendência PR #80).
- **Documentação/estado:** `intent/BACKLOG.md` e `Docs/STATE.md` desta onda.

## Estado atual na base (`3581989f`) — o que as Ondas 1 e 2 já entregam
Esta onda parte da linhagem da Onda 2 (`release/hierarquia-ata-ui` @ `3581989f021445ee9ca709326f34166981143f9d`, que já contém `mvp-cras-atas`, `cohere-transcribe-asr`, `ata-confiavel` e `hierarquia-ata-ui`). Referências abaixo são para **não reespecificar** o que já existe:

| Issue | O que já existe na base | O que ainda falta (escopo desta onda) |
| --- | --- | --- |
| **#39** | Botões de captação e `"Descartar"` em `frontend/index.html:224-229`; `MeetingRecorder` sem análise de nível em `frontend/js/recorder.js` (usa `getUserMedia` em `:168`, `stop()` em `:259`, `discard()` em `:301`). | Medidor ao vivo com sinal de silêncio/sem captação; separar e rebaixar visualmente `"Descartar"` (o rebaixamento de ações destrutivas da Onda 2 cobriu apenas Histórico e processamento, não a captação). |
| **#31** | Progresso por etapa em texto + `<progress>` (`frontend/js/views.js:342-390`), atualização incremental do card (`:453-477`), polling a cada etapa (`frontend/js/app.js:495-550`) e anúncio apenas para leitor de tela quando a tela da reunião está aberta (`loadMeeting(... announceResult)`, `:569-590`). Item excluído explicitamente da Onda 2. | ETA de tempo restante por etapa/duração/engine; aviso de conclusão por notificação do navegador (quando permitido) e destaque visual na lista de reuniões. |
| **#43** | Status de saúde no topo com `is-error` e texto `"PC local inacessível…"` (`frontend/js/views.js:218-246`), `refreshHealth()` (`frontend/js/app.js:261-275`). | Desabilitar ações dependentes do servidor com explicação junto à ação e `"Tentar de novo"` que revalida a conexão sem reload. **Sobreposição com #51:** ver seção específica abaixo. |
| **#34** | Bloco de captação em destaque (`Nova gravação` primário, `frontend/index.html:212-240`) e importação em cartão separado abaixo (`:246-273`). | Promover `"Importar áudio"` a ação primária, mantendo gravar como alternativa com o aviso de tela aberta (`:215`, `:230`). |
| **#40** | **Parte já atendida:** `.check-row` já tem `min-height: var(--target-primary)` (`56 px`) com checkbox e rótulo dentro do mesmo `<label>` clicável (`frontend/index.html:77-85`, usado em `:341-344` e em `frontend/js/views.js:983-986`), além de `min-height: 44px` global para controles (`frontend/css/app.css:37-44`). | **Foco:** a regra `:focus-visible { outline: 2px solid currentColor }` (`frontend/css/app.css:64-67`) torna o contorno invisível sobre o fundo escuro em botões invertidos (`.capture-tile .btn-primary` e `.tab-bar .btn-primary`, `frontend/index.html:54-56`). Falta contorno contrastante nos dois fundos; validar em G4 que o alvo real de cada checkbox + rótulo é `>= 44 px` em mobile. |
| **#41** | `<input id="import-file" type="file">` nativo (`frontend/index.html:251-252`), regra de aparência em `frontend/index.html:65`. | Substituir visualmente o controle nativo por botão próprio PT-BR, alvo `>= 56 px`, com nome do arquivo, troca e remoção antes de enviar. |
| **#46** | Transcrição já rebaixada para acordeão de apoio pela Onda 2 (`frontend/js/views.js:626-646`, `:702-708`), com falante e horário `start–end` renderizados (`:635`) e `formatClock` (`:88`). | Player de áudio, tempos clicáveis e remoção dos rótulos `trecho N` (`frontend/js/views.js:636`, `:703` e contagem em `:725`). |
| **Pendência #80** | `syncAsrSelect` abre `details.open = true` quando `!select.dataset.userChoice && requiresAsrDownload(...)` (`frontend/js/app.js:299-300`); `visibilitychange` chama `refreshHealth()` (`:1322-1327`) que chama `syncAsrControls()` (`:273-274`). | Impedir reabertura automática após o usuário fechar as Opções avançadas, mantendo a abertura automática apenas no carregamento/reset inicial quando o motor padrão exigir download. |

## Sobreposição com a frente paralela `sandbox/acesso-mobile` (#51)
A iniciativa **#51 (`acesso-mobile`, branch `sandbox/acesso-mobile`, SHA atual `9f21978`, derivada de `a3c1fb61`)** especificou e já implementou em G4 um pacote de UI mobile que **toca vários itens desta onda**. Esta Onda 3 **não altera nem depende de `sandbox/acesso-mobile`**; o mapa abaixo define o que fica em cada frente para evitar retrabalho e conflito:

| Issue | O que já está na frente #51 (`intent/acesso-mobile/intent.md`, `spec.md`, `plan.md`) | O que fica nesta Onda 3 (`confianca-e-ergonomia-ui`) |
| --- | --- | --- |
| **#43** (backend inacessível) | **Cobertura total em #51 (`RF-M04`, `CA-M02`):** estado `checking/online/offline`, banner offline, bloqueio de todas as ações servidor-dependentes, `"Tentar de novo"` revalidando `/health` sem reload, **mais** o diálogo `"Conexão com o PC"`, `API_BASE` configurável, CORS opt-in e QR de pareamento (`frontend/js/api.js`, `frontend/js/app.js`, `frontend/index.html`). | **Na linhagem desta onda (sem #51):** entregar apenas o mínimo da #43 — desabilitar gravar/importar/reprocesar/gerar ata/salvar/excluir quando o backend estiver inacessível, explicação junto à ação e `"Tentar de novo"` revalidando a conexão sem recarregar a página. **Não entram** `API_BASE`, CORS, QR, pareamento ou o diálogo de conexão (pertencem à #51). **Se #51 for integrada antes**, este item vira somente verificação/regressão do comportamento `CA-43` contra a tela de conexão/offline final, sem reimplementação. |
| **#39** (medidor + descartar) | **Cobertura total em #51 (`RF-M06`, `CA-M04`):** `AnalyserNode`/RMS em `frontend/js/recorder.js` (evento `level`, alerta de silêncio `>= 4 s`) e `"Descartar"` discreto (`.btn-subtle-danger`) separado das ações principais. | **Sem #51:** entregar o medidor ao vivo com aviso de silêncio/sem captação e o peso visual menor/afastamento de `"Descartar"`. **Com #51 integrada antes:** validar os critérios e encerrar a issue sem retrabalho. |
| **#40** (foco + checkbox `44 px`) | **Cobertura total em #51 (`RF-M07`, `CA-M04`):** foco contrastante por superfície mantendo a regra base que o verificador estático exige (`app.css`) e `.check-row >= 44 px`. | **Sem #51:** corrigir o foco nos dois fundos e validar o alvo do checkbox com rótulo (`index.html:77-85`, já com `56 px` de linha). **Com #51 integrada antes:** validar por teclado e encerrar a issue sem retrabalho. |
| **#41** (botão de arquivo PT-BR) | **Cobertura total em #51 (`RF-M07`, `CA-M04`):** botão `"Escolher arquivo de áudio"` (`min-height: 56px`), nome/tamanho em PT-BR, `"Trocar arquivo"` e `"Remover"`, com `<input type="file">` visualmente oculto e acessível. | **Sem #51:** implementar o controle próprio em PT-BR com troca/remoção antes de enviar. **Com #51 integrada antes:** validar o critério e encerrar a issue sem retrabalho. |
| **#31, #34, #46, pendência #80** | **Fora do escopo de #51** por decisão expressa na `spec.md` da iniciativa (Pergunta aberta 2: `#34`, `#29`, `#31` e `#46` permanecem em ondas seguintes). | **Permanecem integralmente nesta Onda 3**, sem sobreposição de requisitos. |

> **Conflito de arquivos a coordenar pelo Arquiteto/Maestro:** `#51` e esta onda alteram os mesmos arquivos de frontend (`frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`, `frontend/js/recorder.js`, `frontend/css/app.css`, `frontend/sw.js`), com cache `cras-atas-shell-v3` em ambas. Quem integrar por último reconcilia o cache para `cras-atas-shell-v4` e roda a suíte full-stack. O ideal é que o G2 desta onda diga explicitamente se `#51` será a única dona de #39/#40/#41/#43 na integração final, caso em que estas fatias da Onda 3 só entram se #51 não for promovida antes.

## Dependências de backend e permissões do navegador (para o Arquiteto no G2 — sem solução escolhida)
- **#31 — ETA de processamento:**
  - Hoje o polling de status (`GET /api/v1/meetings/{id}/status`, `backend/cras_atas/routes/meetings.py:217-224`) devolve apenas `id`, `status`, `progress_pct`, `stage_label`, `error_code`, `error_message` e `updated_at` (`MeetingStatusOut`, `backend/cras_atas/schemas.py:277-286`). **Não** expõe duração do áudio, motor/modelo em uso nem tempo decorrido por etapa; `duration_sec` só é gravado quando a decodificação começa (`backend/cras_atas/services/worker.py:409-425`) e aparece no resumo da reunião (`MeetingSummaryOut`, `schemas.py:244-262`). `/health` informa motores e modelos disponíveis/`ready` (`schemas.py:377-398`), mas **não** uma velocidade de referência por modelo/CPU.
  - O Arquiteto deve definir se o ETA usa taxa histórica local, constante configurável, benchmark de startup ou outra fonte; o que exibir quando não houver base confiável ("estimando…"/faixa), e se o contrato de status/health muda. Sem isso, a estimativa não pode "considerar duração do áudio e motor/modelo selecionado" de forma confiável.
- **#31 — Aviso de conclusão:**
  - Notificação do navegador (`Notification API`) exige **permissão explícita do usuário** e contexto seguro (HTTPS/localhost); navegadores móveis variam no suporte e a entrega depende da página/Service Worker estar ativo e do polling em andamento. Hoje o processamento só avança a UI enquanto há polling na tela da reunião ou ao recarregar (`frontend/js/app.js:495-550`, `:1322-1327`). **Não existe notificação com o app fechado nem push de servidor neste escopo.**
  - O Arquiteto deve definir: quando pedir a permissão (sem sequestrar a primeira visita), fallback quando negada/não suportada, e como marcar/destacar na lista de reuniões uma ata concluída e ainda não vista (estado só no cliente ou campo/`updated_at` no backend). O **destaque visual na lista de reuniões** (`frontend/js/views.js:298-328`) deve funcionar mesmo sem permissão de notificação.
- **#46 — Player do áudio:**
  - **Não existe endpoint que sirva o áudio da reunião hoje:** as rotas de `routes/meetings.py` cobrem criação (`:126`), listagem (`:192`), detalhe (`:208`), status (`:217`), reprocessamento (`:227`), falantes (`:269`), ata (`:287`), regeneração (`:307`), exportação (`:341`) e exclusão (`:379`). O áudio bruto fica preservado no PC para reprocessamento, mas não é exposto.
  - Para o player e o "pular para o tempo" funcionarem, o Arquiteto deve definir a leitura autenticada do áudio (com suporte a *range*/seek para não baixar o arquivo inteiro) sem expor `audio_path` nem caminhos locais, respeitando `CRAS_ACCESS_TOKEN`/pareamento e `no-store`. Enquanto o backend não fornecer isso, os tempos clicáveis e o player não fecham o critério da #46.
- **#43 — Conexão:** depende apenas do `/health` já existente (`GET /api/v1/health`, `routes/health.py:45`) e não exige backend novo; a versão completa de conexão/offline é da #51.
- **#39 — Medidor de nível:** usa o microfone já solicitado por `getUserMedia` (`frontend/js/recorder.js:168`); a permissão de microfone continua sendo a mesma, e o medidor precisa degradar com aviso quando o navegador não suportar a análise. Nenhuma permissão nova.
- **#34, #41, #40, pendência #80:** frontend/HTML/CSS, sem dependência de backend; preservar a regra base `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }` exigida por `scripts/verify-frontend-static.ps1` (o teste de #40 deve adicionar sobrescritas por superfície, não removê-la).

## Requisitos funcionais e não funcionais desta onda

### 1. Confiança na captação e no processamento
- **RF-O3-01 (#39):** durante gravação ativa, exibir medidor de nível de áudio ao vivo (acessível, com papel/valor semântico) atualizado a partir do sinal do microfone; após silêncio/captação nula contínua, exibir aviso textual claro em PT-BR; quando a análise de áudio não estiver disponível, degradar com mensagem sem impedir a gravação.
- **RF-O3-02 (#39):** `"Descartar"` na captação tem peso visual terciário e fica afastado das ações principais (`"Encerrar e enviar"` e `"Pausar"`/`"Retomar"`), mantendo confirmação antes de descartar e alvo `>= 44 px`.
- **RF-O3-03 (#31):** durante o processamento, exibir estimativa de tempo restante (texto, opcionalmente acompanhado da barra de progresso), deixando explícito quando não houver estimativa disponível; a estimativa considera duração do áudio, etapa atual e motor/modelo selecionado, conforme contrato definido no G2.
- **RF-O3-04 (#31):** ao concluir (com sucesso ou falha), disparar aviso de conclusão fora da tela: notificação do navegador quando a permissão tiver sido concedida e houver suporte, e destaque visual persistente na lista de reuniões do Histórico enquanto a ata concluída não for aberta; a conclusão também continua anunciada de forma acessível na tela.
- **RF-O3-05 (#34):** `"Importar áudio"` é a ação primária/destacada da tela inicial; gravar permanece disponível como alternativa, acompanhada do aviso de manter a tela aberta/desbloqueada; o fluxo de importação mantém o mesmo número de passos atual (nenhum passo extra).

### 2. Resiliência de conexão e controles em PT-BR
- **RF-O3-06 (#43):** quando o PC local estiver inacessível (`network_error` em `/health` ou falha de rede equivalente), desabilitar todas as ações que dependem do servidor (`Nova gravação`, `Enviar arquivo`, reprocessar, gerar ata novamente, salvar nomes/ata, excluir definitivamente) com explicação textual junto às ações; oferecer `"Tentar de novo"` que revalida `/health` e reabilita as ações sem recarregar a página quando o servidor volta. Ações locais (ex.: salvar áudio no aparelho / descartar gravação pendente) permanecem utilizáveis.
- **RF-O3-07 (#41):** substituir visualmente o controle nativo de arquivo por botão próprio estilizado `"Escolher arquivo de áudio"` com alvo `>= 56 px`, estado inicial em PT-BR (`"Nenhum arquivo escolhido"` ou equivalente), exibição do nome (e tamanho, se definido no G2) do arquivo escolhido, e ações `"Trocar arquivo"` e `"Remover"` antes de enviar; manter o `<input type="file">` acessível por teclado/leitor de tela e zero texto nativo em inglês visível.

### 3. Acessibilidade, conferência da transcrição e regressão da Onda 2
- **RF-O3-08 (#40):** o foco de teclado `:focus-visible` deve ser visível e contrastante em todos os elementos interativos sobre fundo escuro (claro sobre escuro) e sobre fundo claro (escuro sobre claro), inclusive botões invertidos; checkbox e rótulo de `"Confirmo que todas as pessoas…"` e `"Incluir a transcrição…"` devem somar alvo tocável `>= 44 px`, validado no navegador.
- **RF-O3-09 (#46):** na tela da reunião concluída, exibir player do áudio da reunião; transformar cada tempo de início (`mm:ss`) da transcrição em controle clicável que posiciona e reproduz o áudio a partir daquele ponto; remover os rótulos `"trecho N"` de cada bloco e do título do acordeão, substituindo a contagem por linguagem natural (ex.: `"Transcrição completa (12 falas)"`), sem alterar o conteúdo textual da transcrição nem a exportação.
- **RF-O3-10 (pendência PR #80):** depois que o usuário fecha manualmente `"Opções avançadas de transcrição"` (sem escolher outro motor), as opções não podem reabrir ao voltar à aba, ao recuperar foco na janela ou a cada nova consulta de `/health`; a abertura automática continua permitida apenas no carregamento inicial/reset quando o motor padrão pré-selecionado exigir download.
- **RNF-O3-01 — Design System Cras, segurança e privacidade:** manter a identidade *"O Amanhecer do Corvo"* (monocromático Preto Corvo + Branco Gelo frio, carmim apenas para gravação ativa e falhas reais, sem cores quentes/gradientes), zero `innerHTML`/`eval`, contraste WCAG 2.2 AA (`>= 4.5:1` em texto), ordem de foco igual à ordem visual, `prefers-reduced-motion` respeitado, alvos `>= 44 px` e nenhum dado real de reunião, segredo ou IP privado no repositório público.
- **RNF-O3-02 — Compatibilidade local e testes:** nenhuma nova dependência nativa incompatível com Windows 11 Smart App Control (`av=None`, `torch=None`); `scripts/verify-hygiene.ps1` com `exit 0`; `scripts/verify-frontend-static.ps1 -Stage all` sem regressão; cobertura unitária/full-stack proporcional às mudanças (incluindo regressão da pendência #80) e teste de backend se o G2 aprovar mudança de contrato para #31/#46.

## Critérios de sucesso (mensuráveis)

### Issue #39 — Medidor de nível de áudio e `"Descartar"` com peso menor (`P0`)
- **CA-39.1 (Reação ao vivo):** falando perto do microfone durante a gravação, o medidor de nível se move visivelmente de forma proporcional à voz em `<= 1 s`; em silêncio ou microfone mudo, permanece no mínimo.
- **CA-39.2 (Sinalização de silêncio/sem captação):** com silêncio contínuo ou captação nula por um limiar definido no G2 (referência da #51: `>= 4 s`), a tela exibe aviso textual claro em PT-BR de que não há captação, acessível a leitor de tela; o aviso some quando o sinal volta.
- **CA-39.3 (Sem captura de áudio disponível):** se o navegador não permitir analisar o áudio, a gravação continua funcionando e a UI informa a indisponibilidade do medidor, sem travar nem lançar erro no console.
- **CA-39.4 (Hierarquia do descartar):** `"Encerrar e enviar"` é o único botão primário cheio durante a gravação; `"Pausar"`/`"Retomar"` é secundário; `"Descartar"` tem estilo terciário/discreto, separado visualmente do grupo principal, com alvo `>= 44 px` e confirmação preservada.

### Issue #31 — ETA de processamento e aviso de conclusão (`P1`)
- **CA-31.1 (ETA visível):** durante o processamento, a tela exibe estimativa de tempo restante junto ao progresso; o valor acompanha a evolução das etapas (não fica congelado num placeholder).
- **CA-31.2 (ETA sensível a duração e motor):** para o mesmo motor/modelo, um áudio mais longo exibe estimativa proporcionalmente maior que um curto; trocar o motor/modelo (ex.: padrão vs. alternativo) altera a estimativa de acordo com a base de velocidade usada. Quando não houver estimativa confiável, a tela mostra estado explícito de indisponibilidade/estimativa em vez de um número inventado.
- **CA-31.3 (Aviso de conclusão fora da tela):** ao concluir com a permissão de notificação concedida, o usuário recebe uma notificação do navegador com identificação da reunião/ata pronta; com a permissão negada ou sem suporte, o fluxo não quebra e nenhuma permissão é pedida de forma coercitiva.
- **CA-31.4 (Destaque no Histórico):** a reunião concluída e ainda não aberta aparece destacada na lista do Histórico de forma perceptível (não só por cor); o destaque permanece até a reunião ser aberta e não reaparece para atas já vistas.
- **CA-31.5 (Falha também avisa):** quando o processamento falha, o desfecho é sinalizado nos mesmos canais (notificação/destaque na lista, sem destacar como "ata pronta").

### Issue #43 — Backend inacessível: ações desabilitadas com explicação e `"Tentar de novo"` (`P1`)
- **CA-43.1 (Nenhuma ação disponível parece ativa):** com o backend parado, `Nova gravação`, `Enviar arquivo`, reprocessar, gerar ata novamente, salvar e excluir definitivamente ficam desabilitados (`disabled` real, não só aparência) e cada um tem explicação textual associada (visível e via `aria-describedby`).
- **CA-43.2 (Reconexão sem reload):** ao religar o backend e acionar `"Tentar de novo"`, o app revalida `/health`, reabilita as ações e atualiza a tela sem `location.reload()`.
- **CA-43.3 (Ações locais preservadas):** com backend fora do ar, salvar áudio no aparelho e descartar gravação pendente continuam funcionando quando aplicável.
- **CA-43.4 (Coordenação com #51):** se a frente `acesso-mobile` já estiver integrada na base, os critérios acima são verificados na tela de conexão/offline dela, sem duplicar banner/diálogo nem sobrescrever `API_BASE`/CORS/QR.

### Issue #34 — Importar áudio como ação primária da tela (`P1`)
- **CA-34.1 (Destaque na entrada):** na tela inicial em `390x844` e desktop, `"Importar áudio"` é o controle primário de maior destaque visual (botão cheio/primeiro na hierarquia) e leva diretamente ao fluxo de escolha do arquivo.
- **CA-34.2 (Gravar como alternativa avisada):** `"Gravar reunião"`/`Nova gravação` continua disponível e visível na mesma tela, acompanhado do aviso de manter a tela aberta/desbloqueada.
- **CA-34.3 (Zero passos extras):** importar um arquivo continua exigindo exatamente os mesmos campos e envios do fluxo atual (nenhum clique/passo adicional obrigatório).

### Issue #40 — Foco de teclado visível e checkbox com alvo `>= 44 px` (`P1`)
- **CA-40.1 (Foco nos dois fundos):** tabulando pelos elementos da tela inicial, cada controle focado tem contorno visível e com contraste `>= 3:1` em relação à superfície (claro sobre Preto Corvo na captação/abas e escuro sobre fundo claro no restante), inclusive `Nova gravação`/`Importar áudio` invertidos; a regra base `:focus-visible` de `app.css` permanece presente e compatível com o verificador estático.
- **CA-40.2 (Checkbox `>= 44 px`):** a área clicável de cada `.check-row` (input + rótulo) tem altura e largura contínuas `>= 44 px` em `390x844` e `360x800`, com clique no rótulo alternando o checkbox; validar o que já existe na base (`frontend/index.html:77-85`) e corrigir se o alvo real medido no navegador ficar abaixo disso.

### Issue #41 — Botão próprio em PT-BR `"Escolher arquivo de áudio"` (`P1`)
- **CA-41.1 (Zero inglês nativo):** nenhum texto do controle nativo (`Choose File`, `No file chosen` ou equivalente) fica visível em mobile ou desktop; o botão `"Escolher arquivo de áudio"` é estilizado conforme a marca e tem alvo `>= 56 px`.
- **CA-41.2 (Escolher, ver e trocar/remover):** ao escolher um arquivo, o nome é exibido em PT-BR; `"Trocar arquivo"` abre o seletor novamente e `"Remover"` limpa a seleção antes do envio; o envio volta a ficar indisponível quando não há arquivo.
- **CA-41.3 (Acessível por teclado):** o controle é alcançável por Tab, acionável por Enter/Espaço e tem rótulo/nome acessível associado; o `<input type="file">` continua no formulário de forma acessível.

### Issue #46 — Player do áudio, tempos clicáveis e remoção de `"trecho N"` (`P2`)
- **CA-46.1 (Player presente):** na reunião concluída, existe um player de áudio funcional (tocar/pausar, posição/duração) para o áudio daquela reunião, carregado apenas sob autenticação e sem expor caminho local do arquivo.
- **CA-46.2 (Tempos clicáveis):** acionar o tempo de um bloco da transcrição posiciona o player naquele instante e inicia/prossegue a reprodução a partir dali, em mobile e desktop; funciona com o seek do backend ou, se o G2 definir outra estratégia, com a mesma precisão comprovada em teste.
- **CA-46.3 (Sem `"trecho N"`):** a lista de transcrição e o título do acordeão não exibem mais `"trecho N"`/`"trecho 1, 2"` como rótulo técnico; a contagem, quando exibida, usa linguagem natural (ex.: `"12 falas"`), e nenhum conteúdo textual dos segmentos ou da exportação é alterado.
- **CA-46.4 (Reunião sem áudio/erro de mídia):** se o áudio não puder ser carregado, a tela mostra erro recuperável em PT-BR e mantém transcrição e ata utilizáveis.

### Pendência da Onda 2 (item pequeno) — Opções avançadas não reabrem ao voltar à aba
- **CA-P80.1 (Estado manual preservado):** com `"Opções avançadas de transcrição"` fechadas pelo usuário (sem alterar o motor), alternar de aba/janela e voltar (disparando `visibilitychange` → `refreshHealth`) mantém o `<details>` fechado.
- **CA-P80.2 (Abertura automática só quando cabe):** no carregamento inicial/reset, se o motor padrão pré-selecionado exigir download, o comportamento atual de abrir para dar visibilidade à escolha é preservado; com motor padrão já pronto, permanece fechado.
- **CA-P80.3 (Regressão automatizada):** existe teste unitário/estático ou full-stack que cobre a reabertura indevida (referência `frontend/js/app.js:280-306` e `:1322-1327`).

## Fora de escopo
- **Fora desta onda e desta rodada:** **#27** (instalador/inicializador em 1 clique), **#35** (decisão de nome do produto com Hodius), **#36** (fontes da marca locais e título da aba, além do ajuste pontual já tratado), **#37** (seleção rápida `2, 3, 4+` de participantes), **#48** (avaliação de Nemotron 3/TitaNet-Large) e **#51** (frente paralela `acesso-mobile`, que segue em `sandbox/acesso-mobile`; aqui só se mapeia a sobreposição).
- **Corte explícito da #29:** permanece fora de escopo a demo interativa em 1 clique / reunião de exemplo com ata pronta na primeira tela.
- **Notificação com o app fechado / push de servidor (#31):** fora de escopo; o aviso depende de página ativa/polling e da permissão do navegador, cabendo ao G2 o recorte exato.
- **Mudança de qualidade da ata extrativa, formato de exportação ou diarização:** já consolidados nas Ondas 1 e 2 / `cohere-transcribe-asr`.
- **Item futuro registrado no BACKLOG (não entra nesta onda):** mensagens de `error_message` do backend que ainda citam nomes técnicos de motor — `asr_cohere.py:60-64` (`"Modelo Cohere Transcribe … ou use o faster-whisper"` e `"Falha ao transcrever … com o Cohere Transcribe"`) e `worker.py:78-83` (`ASR_MODEL_UNAVAILABLE_MESSAGE` cita `-IncludeCohere` e `motor padrao`; `ASR_FAILED_MESSAGE`). Essas mensagens aparecem ao usuário em `frontend/js/views.js:365`. Fica apenas registrado em `intent/BACKLOG.md` como item futuro, sem estimativa nem compromisso nesta onda.

## Premissas e riscos
- **Premissa de base:** a branch `sandbox/confianca-e-ergonomia-ui` sai de `3581989f` (release da Onda 2), sem `sandbox/acesso-mobile`; portanto os itens #39, #40, #41 e #43 são especificados para essa linhagem, com a regra de "não retrabalhar" caso a #51 seja integrada antes (ver mapa acima).
- **Risco de colisão com #51:** os dois fluxos editam os mesmos arquivos de frontend e o mesmo cache do Service Worker (`cras-atas-shell-v3`); o G2/G3 deve prever fatias sem sobreposição e uma única reconciliação final.
- **Risco de escopo do #31 e #46:** ambos podem exigir mudança de contrato/rota de backend; se o G2 confirmar esse custo, o esforço formal e o WSJF devem ser recalculados (regra da esteira).
- **Risco de permissões/contexto:** notificações e medição de áudio dependem de APIs do navegador e de HTTPS/localhost; a degradação precisa ser explícita e testada.
- **Risco de quebra de contrato visual:** a regra global de foco e os seletores/dados de teste existentes em `verify-frontend-static.ps1` e nos testes da Onda 2 devem continuar verdes; mudanças de DOM da transcrição (#46) não podem quebrar os acordeões/ordem de foco entregues pela Onda 2 (#38).

## Perguntas abertas
1. **Contrato do ETA (#31 — decisão do Arquiteto no G2):** qual fonte de velocidade por motor/modelo usar (histórico local, constante, medição de startup) e o que exibir quando não houver estimativa? O endpoint de status precisa passar a expor duração/motor/etapa?
2. **Escopo real do aviso de conclusão (#31 — decisão do Arquiteto no G2):** confirmar que o aviso cobre página/PWA ativa com permissão concedida + destaque no Histórico, sem push com o app fechado; e como o destaque de "não vista" é representado (cliente ou backend).
3. **Leitura do áudio para o player (#46 — decisão do Arquiteto no G2):** qual rota autenticada servirá o áudio (com seek/range) sem expor `audio_path`, e qual o impacto em LGPD/`no-store` e em reuniões que já estejam sem áudio?
4. **Interpretação de `"trecho N"` (#46):** confirmar se a remoção vale só para os rótulos da lista/título do acordeão ou também para as referências de evidência da ata (`frontend/js/views.js:725`, ex.: `"(trecho 3)"`), mantendo a rastreabilidade exigida pela Onda 1.
5. **Coordenação de propriedade com #51:** quando `sandbox/acesso-mobile` for integrada, #39/#40/#41/#43 devem ser considerados atendidos por ela, com a Onda 3 apenas validando, ou haverá um dono único definido pelo Maestro?
