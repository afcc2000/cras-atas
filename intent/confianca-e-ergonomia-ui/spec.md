# Especificação Técnica (G2): Onda 3 — Confiança na Captação e no Processamento, Ergonomia e Acessibilidade da UI (`confianca-e-ergonomia-ui`)

- **Slug:** `confianca-e-ergonomia-ui`
- **Issue viva:** [#83](https://github.com/afcc2000/cras-atas/issues/83) (`Refs #31, #34, #39, #40, #41, #43, #46` e pendência do PR #80)
- **Intent aprovado (G1):** [`intent/confianca-e-ergonomia-ui/intent.md`](intent.md) (PR #84 mergeado em `sandbox/confianca-e-ergonomia-ui` · SHA `6c1573ac5fcb9933869edc376a0b9894bb6412fd`)
- **Branch base isolada:** `sandbox/confianca-e-ergonomia-ui` @ `6c1573ac` (contém Ondas 1 e 2; `main` intocada em `e43f12bd` sob trava G5)
- **Frente integrada como primeiro passo:** `sandbox/acesso-mobile` @ `9f21978f80210a14ed6fb4214ef0085e6d12dc1f` (Issue [#51](https://github.com/afcc2000/cras-atas/issues/51); PR [#78](https://github.com/afcc2000/cras-atas/pull/78) só docs, ainda aberto)
- **ADRs novos:** [ADR-0009](../../Docs/adr/0009-integracao-acesso-mobile-na-onda-3-resolucao-por-area.md) (integração da `#51` por área), [ADR-0010](../../Docs/adr/0010-leitura-autenticada-do-audio-com-range-sem-handle-persistente.md) (áudio autenticado com `Range`), [ADR-0011](../../Docs/adr/0011-eta-por-historico-local-e-aviso-de-conclusao-nao-vista.md) (ETA e aviso de conclusão)
- **ADRs relacionados:** ADR-0001, ADR-0004, ADR-0005, ADR-0006; ADR-0007 e ADR-0008 chegam com a `#51` (a ADR-0008 fica em parte superada pela ADR-0009)
- **Data:** 2026-12-22 · **Autor:** Arquiteto (Gate G2)

> **Decisão do Maestro (pergunta aberta 5 do intent):** a `#51` é a dona de `#39`, `#40`, `#41` e `#43`. Ela entra **primeiro** na sandbox da Onda 3; esses quatro itens são só **validados** contra os CAs do intent, corrigindo apenas o que falta (tabela em [D2](#d2-tabela-dos-cas-de-39-40-41-e-43-contra-o-código-da-51)). **Trabalho novo:** `#31`, `#34`, `#46` e a pendência do PR #80.
>
> **Correções do G3 (2026-12-22):** o plano encontrou lacunas nesta spec e as corrigiu aqui mesmo (eventos de log, estado `measuring`, `Range` inválido, export e LLM sem `result_unseen`, resposta ASGI própria, aparelho real no G5). Lista e motivos em [`plan.md`](plan.md#correções-na-spec-feitas-neste-pr).
>
> **Fora de escopo:** `#27`, `#35`, `#36`, `#37`, `#48`, a demo em 1 clique da `#29`, push com o app fechado e as mensagens `error_message` com nome de motor (item futuro já registrado no BACKLOG).

## 0. Viabilidade da ordem "#51 primeiro"

**Viável.** Merge de teste de `9f21978` sobre `6c1573ac` (worktree descartável, sem commit):

- Conflito textual em exatamente 6 arquivos: `Docs/STATE.md` (3 blocos), `intent/BACKLOG.md` (1), `frontend/index.html` (1), `frontend/js/app.js` (7), `frontend/js/views.js` (16, ~440 linhas) e `tests/integration/test_fullstack_e2e.py` (2).
- **Backend sem conflito:** `auth.py`, `config.py`, `logging_utils.py`, `main.py`, `routes/auth.py`, `schemas.py`, `.env.example`, `scripts/start-local.ps1`, `pairing.py` (novo) e testes unitários auto-mesclam.
- O custo é **semântico**: a tela da reunião existe duas vezes (Onda 2 e PR #74). Há trechos auto-mesclados sem marcador que quebram em runtime (lista em [D1.3](#d13-armadilhas-fora-dos-marcadores-de-conflito)). Por isso a integração é resolvida **por área**, não por bloco, e tem fatia própria de risco alto.

Nada impede a ordem; ela só exige que a integração seja a primeira fatia e que nenhuma outra fatia da onda comece antes do merge dela.

## Requisitos funcionais

| RF | Requisito | Rastreabilidade no intent |
| --- | --- | --- |
| **RF-01** | Integrar `sandbox/acesso-mobile` na sandbox da Onda 3 por merge `--no-ff`, com resolução por área ([D1](#d1-integração-da-51)), sem regressão das duas frentes e com Service Worker `cras-atas-shell-v4`. | "Sobreposição com a frente paralela `sandbox/acesso-mobile`"; pergunta aberta 5; `CA-43.4` |
| **RF-02** | Medidor de nível ao vivo, aviso de silêncio e hierarquia do descartar (`#39`) entregues pela `#51`; completar `CA-39.3` com texto visível de medidor indisponível. | `RF-O3-01`, `RF-O3-02`, `CA-39.1`–`CA-39.4` |
| **RF-03** | Ações que dependem do servidor desabilitadas com explicação **visível** junto de cada grupo de ações e `aria-describedby`; `"Tentar de novo"` sem reload; ações locais preservadas (`#43`). Inclui marcar os botões da Onda 2 que chamam a API. | `RF-O3-06`, `CA-43.1`–`CA-43.4` |
| **RF-04** | Foco visível nos dois fundos e `.check-row` `>= 44 px` (`#40`); corrigir o foco invisível no banner offline. | `RF-O3-08`, `CA-40.1`, `CA-40.2` |
| **RF-05** | Seletor de arquivo próprio em PT-BR (`#41`); `"Enviar arquivo"` indisponível sem arquivo. | `RF-O3-07`, `CA-41.1`–`CA-41.3` |
| **RF-06** | Durante o processamento, exibir tempo restante estimado pelo histórico local do PC ou estado explícito sem estimativa (`#31`). | `RF-O3-03`, `CA-31.1`, `CA-31.2` |
| **RF-07** | Ao concluir ou falhar: anúncio na tela, destaque com texto no Histórico até abrir a reunião e notificação do navegador quando o usuário pediu e permitiu (`#31`). | `RF-O3-04`, `CA-31.3`–`CA-31.5` |
| **RF-08** | `"Importar áudio"` como ação primária da entrada; gravar como alternativa avisada; mesmo número de passos (`#34`). | `RF-O3-05`, `CA-34.1`–`CA-34.3` |
| **RF-09** | Rota autenticada `GET /api/v1/meetings/{id}/audio` com `Range`, sem expor caminho, sem token na URL e sem segurar o arquivo aberto (`#46`). | `RF-O3-09`, `CA-46.1`, pergunta aberta 3 |
| **RF-10** | Player com controles próprios na reunião concluída, tempos `mm:ss` clicáveis, sem `"trecho N"` na lista e no título, evidências da ata clicáveis por tempo, erro de mídia recuperável (`#46`). | `RF-O3-09`, `CA-46.1`–`CA-46.4`, pergunta aberta 4 |
| **RF-11** | `"Opções avançadas de transcrição"` só abrem sozinhas uma vez por ciclo do formulário (pendência do PR #80). | `RF-O3-10`, `CA-P80.1`–`CA-P80.3` |
| **RF-12** | Manter os testes das duas frentes; asserções de UI da `#51` que contradizem a Onda 2 são trocadas por equivalentes listadas em [D1.4](#d14-testes-dos-dois-lados). | `RNF-O3-02` |

## Requisitos não funcionais

- **Desempenho:**
  - `GET /status` continua leve: o cálculo do ETA usa no máximo 10 linhas de `processing_jobs` por chamada (índice `idx_jobs_meeting_id` já existe; consulta por `asr_model` em tabela pequena e local). Meta: `< 20 ms` no PC de referência com 500 jobs.
  - Observador do Histórico: no máximo 1 `GET /api/v1/meetings` a cada ~10 s, **só** enquanto houver reunião ativa conhecida e a página estiver aberta; o *polling* de 2 s da reunião aberta não muda.
  - Áudio: blocos de 256 KiB a 1 MiB; `preload="none"`; nada é baixado antes de o usuário tocar.
- **Segurança:**
  - Rota de áudio atrás do middleware existente (cookie `cras_session` ou `X-Cras-Token`); **sem token, ticket ou caminho na URL**; caminho resolvido confinado a `audio_root_dir/<id>` (id UUID); `nosniff`, `no-store`, `Cross-Origin-Resource-Policy: same-origin`, `Content-Disposition: inline` sem nome.
  - Nenhuma mudança em CORS: `GET` e `POST` já estão em `CORS_ALLOW_METHODS` da `#51`; `Range` de um intervalo é cabeçalho seguro para CORS; mídia não precisa de cabeçalho exposto.
  - `POST /{id}/seen` segue a mesma proteção dos demais `POST` autenticados; o impacto máximo de um uso indevido é apagar um destaque visual.
  - Zero `innerHTML`/`eval`; notificação montada com texto simples.
  - O ticket `#pair=` continua saindo da URL na hora (`history.replaceState`), também no `hashchange` combinado da integração.
- **LGPD:**
  - Áudio é dado pessoal sensível de terceiros: só sai com sessão válida, nunca em cache (`no-store`; Service Worker continua *network-only* para `/api/`), nunca em log (uvicorn já roda com `--no-access-log`; nenhum log por intervalo; nunca `audio_path`).
  - A exclusão definitiva continua apagando a pasta do áudio: leitura por blocos sem handle aberto ([ADR-0010](../../Docs/adr/0010-leitura-autenticada-do-audio-com-range-sem-handle-persistente.md)) e o cliente para o player antes de excluir.
  - `result_unseen` é metadado técnico da reunião, apagado em cascata com ela. Nenhum id ou título de reunião vai para `localStorage`/`IndexedDB`.
  - Notificação mostra data e hora da reunião, não o título (privacidade na tela de bloqueio).
  - `Docs/PRIVACY.md` ganha um parágrafo sobre a reprodução do áudio e a notificação (na implementação).
- **Observabilidade:**
  - Eventos novos, sem PII e sem caminho: `meeting_audio_opened` (uma vez por resposta `200/206` iniciada em posição 0, com `meeting_id` e `status_code`), `meeting_audio_unavailable` (404 por arquivo ausente), `meeting_seen`, `processing_eta_learning` (uma vez por job sem amostras suficientes).
  - `meeting_processed` e `meeting_failed` (eventos que já existem) mantêm `duration_ms` total e ganham `processing_ms` (sem download do modelo); `processing_ms` entra em `SAFE_FIELDS` de `logging_utils.py`.
- **Design System, acessibilidade e compatibilidade:** mantidos todos os itens do `RNF-O3-01` (Preto Corvo + Branco Gelo, carmim só para gravação e falha real, WCAG 2.2 AA, foco na ordem visual, `prefers-reduced-motion`, alvos `>= 44 px`). Zero dependência nova; `av=None` e `torch=None`; `verify-hygiene.ps1` e `verify-frontend-static.ps1 -Stage all` sem regressão.

## Design

### D1. Integração da `#51`

#### D1.1 Procedimento de merge (preserva histórico)

```mermaid
flowchart LR
  A[sandbox/acesso-mobile 9f21978] -->|git merge --no-ff| B[integ/acesso-mobile-na-onda-3]
  C[sandbox/confianca-e-ergonomia-ui 6c1573ac + esta spec] --> B
  B -->|PR com merge commit| C2[sandbox/confianca-e-ergonomia-ui]
  C2 --> D[fatias #31 #34 #46 #80 e correções de #39 #40 #41 #43]
```

1. Criar `integ/acesso-mobile-na-onda-3` a partir da `sandbox/confianca-e-ergonomia-ui` atualizada (já com esta spec mergeada).
2. `git merge --no-ff --no-commit origin/sandbox/acesso-mobile` (SHA conferido no momento; hoje `9f21978`).
3. Resolver por área ([D1.2](#d12-regra-de-resolução-por-área)), limpar órfãos ([D1.3](#d13-armadilhas-fora-dos-marcadores-de-conflito)), subir `sw.js` para `cras-atas-shell-v4` e ajustar os testes ([D1.4](#d14-testes-dos-dois-lados)).
4. Commit único de merge com mensagem que cite `#51`, `#83` e a ADR-0009; PR para `sandbox/confianca-e-ergonomia-ui`, label `risk:high`, revisão sênior e QA das duas frentes; **merge com merge commit** (sem *squash*, sem *rebase*).
5. **Commits futuros da `#51`** (hoje o PR #78, só docs: `Docs/ACESSO-MOBILE.md`, `README.md`, `Docs/PRIVACY.md`): depois de mergeados em `sandbox/acesso-mobile`, entram por **novo** `git merge --no-ff origin/sandbox/acesso-mobile` numa branch `integ/acesso-mobile-sync-<data>`, com a mesma regra por área. Nunca *cherry-pick* (duplica commits e quebra o `merge-base`). Se o PR #78 for mergeado **antes** da integração, ele já entra no passo 2.
6. `sandbox/acesso-mobile`, `release/hierarquia-ata-ui`, PR #82, `main` e `dev` não são alterados.

#### D1.2 Regra de resolução por área

| Área | Lado que prevalece | O que entra do outro lado | Justificativa |
| --- | --- | --- | --- |
| Tela da reunião (`renderMeetingMain`, `#entrega` dinâmico, acordeões `apoio-participantes`, `apoio-transcricao`, `opcoes-avancadas-reuniao`) | **Onda 2** | Da `#51`: `applyConnectivityLock()` depois de cada render; manter a ata carregada em erro de rede; `data-requires-server` nos botões que chamam a API | Onda 2 tem `qa:pass` e está no pacote do G5 (PR #82) |
| Barra de ações da ata (Compartilhar primário no mobile, "Copiar texto", "Baixar arquivo de texto", "Imprimir / PDF") | **Onda 2** | `data-requires-server` em Compartilhar, Copiar e Baixar (chamam `/export`); Imprimir fica livre | Idem; `#45` já validada |
| Editor com barra fixa (`#editor-sticky-bar`) | **Onda 2** | `data-requires-server` em "Salvar ata" | `#47` já validada |
| Modos de transcrição e reprocesso (`safeDefaultReprocessProvider`, `requiresAsrDownload`, `asrDownloadSizeMb`, rótulos "Modo", "Reprocessar reunião", "Baixar (~340 MB) e reprocessar", "Opções avançadas da reunião") | **Onda 2** | Nada; saem `isAsrProviderReady`, `safeReprocessProvider`, `reprocessButtonLabel` da `#51` | `#29`/`#42` da Onda 2 |
| Impressão (`print.css`, `beforeprint → prepareTranscriptForPrint`) | **Onda 2** | Saem `beforeprint`/`afterprint` da `#51`; regras de impressão da `#51` só se não contradizem os testes `H1-print` | `H1-print` com `qa:pass` |
| Processamento (`renderProcessingCard`) | **Onda 2** | Um único "Voltar ao histórico"; botão "Processar novamente" de sem-fala e "Excluir" com `data-requires-server` | Evita botão duplicado |
| Conexão/offline (banner `#offline-banner`, "Tentar de novo", diálogo "Conexão com o PC", `retryConnection`, eventos `online`/`offline`, `applyConnectivityLock`) | **#51** | — | Dona de `#43` |
| `API_BASE`, CORS opt-in, cookie `SameSite=None` cross-origin | **#51** | — | ADR-0007 |
| QR e pareamento (`#pair=`, `handlePairHashChange`, `hideQr()` em `applyRoute`) | **#51** | `bindShell` combinado: `hashchange` da `#51` **e** `beforeprint` da Onda 2 | Ticket precisa sair da URL |
| Medidor de nível e silêncio (`recorder.js`, `renderAudioLevel`) | **#51** | — | Dona de `#39` |
| Seletor de arquivo (`#btn-choose-file`, "Trocar arquivo", "Remover") | **#51** | — | Dona de `#41` |
| Foco visível por superfície (`app.css:65-83` da `#51`) | **#51** | Regra base `:focus-visible` mantida | Dona de `#40` |
| `handleExport` (download) | **Onda 2** | Mensagem única via variável `message` (o `status.textContent = message` auto-mesclado não pode limpar a mensagem) | Evita status vazio |
| CSS inline do `index.html` vindo da `#51` (~175–223 no merge) | **Onda 2** (`app.css`) | Só cabeçalho compacto e `tab-bar` se os testes de layout da Onda 2 passarem | Evita estilos duplicados |
| `Docs/STATE.md`, `intent/BACKLOG.md` | **Onda 3** (superconjunto) | Linhas e histórico da `#51` preservados | Docs vivos |
| Service Worker | Novo: `cras-atas-shell-v4` | `APP_SHELL` com os arquivos novos das duas frentes | As duas usam `v3` |

#### D1.3 Armadilhas fora dos marcadores de conflito

1. `index.html`: `#meeting-main`, `<section id="entrega" … hidden>` e `#meeting-support` entram **sem conflito** e violam o contrato da Onda 2 (`id="entrega"` não existe no shell) → remover.
2. `app.js`: `dom.delivery`, `dom.meetingMain`, `dom.meetingSupport` usados por `clearMeetingDom()`, pelo ramo de erro de `loadMeeting` e por `renderCurrentMeeting` → trocar por `dom.meetingView` da Onda 2.
3. `views.js` `renderDelivery`: texto auto-mesclado mantém `const { minutes } = detail;` e usa `...deliveryHead(meeting, …)` com `meeting` indefinido; `deliveryHead`/`originLabel` duplicam o `meetingHeader` da Onda 2 → remover.
4. `views.js` `renderMeetingSupport`, `openPanels` (`app.js` `9f21978`: 152, 836, 1049, 1124) → remover.
5. `renderProcessingCard`: dois "Voltar ao histórico" → manter um.
6. Botões da Onda 2 sem `dataset.requiresServer` (Excluir no card de processamento, "Gerar ata", "Gerar ata novamente", confirmar reprocesso, "Salvar ata", "Salvar nomes", Compartilhar/Copiar/Baixar, excluir nas opções avançadas) → marcar.
7. Critério de pronto: `grep` sem `<<<<<<<`, sem `meeting-main`, `meeting-support`, `deliveryHead`, `renderMeetingSupport`, `openPanels`, `safeReprocessProvider` no `frontend/`. Lista completa e comando em [`plan.md` §4.1.2](plan.md#412-lista-verificável-do-d13-termos-que-não-podem-sobrar-em-frontend).

#### D1.4 Testes dos dois lados

- Mantidos integralmente: unitários da Onda 2 (`test_frontend_wave2_css.py`, `test_frontend_wave2_layout.py`, `test_frontend_wave2_safety.py`) e da `#51` (`test_pairing_qr.py`, `test_auth_and_config.py`, `test_health_and_auth_routes.py`, `test_frontend_static_and_contracts.py`), além de `test_fullstack_pairing_contract_used_by_pwa`, `test_fullstack_pair_ticket_qr_flow_used_by_pwa`, `test_fullstack_cors_opt_in_for_pwa_on_other_origin` e `test_fullstack_pwa_offline_event_and_pairing_review_fixes`.
- Conflitos no `test_fullstack_e2e.py` (docstring e asserções de `<details>` fechado da Onda 2): **Onda 2 prevalece**, mantendo as asserções. Um dos dois blocos está em `_assert_pwa_ships_engine_ui`: fica a versão da Onda 2, com o cache em `v4`.
- Cache: `test_fullstack_e2e.py` e `test_frontend_wave2_safety.py:6,279` passam a exigir `cras-atas-shell-v4` e ausência de `v3`.
- Asserções da `#51` em `test_fullstack_pwa_ships_mobile_ui` (`9f21978` linhas 562–590) que contradizem a Onda 2, com equivalente:

| Asserção da `#51` | Substituída por | Motivo |
| --- | --- | --- |
| `shell.index('id="entrega"') < shell.index('id="meeting-support"')` | `main.index('id: "entrega"') < main.index('"support-section"')` (já na Onda 2) | `#entrega` é dinâmico |
| `'class="support-section"'` no shell | `"support-section"` em `views.js` | Idem |
| `"Imprimir ou salvar PDF"` | `"Imprimir / PDF"` | Rótulo da Onda 2 |
| `"Baixar ~340 MB e reprocessar"` | `"Baixar (~"` + `"MB) e reprocessar"` em `views.js` | Rótulo da Onda 2 |
| `"export function renderMeetingSupport"` | `"export function renderMeetingMain"` | Uma só tela |

  As demais asserções desse teste ficam como estão. Nenhuma asserção de segurança (`#pair=`, `history.replaceState`, `location.reload` ausente, CORS) é removida.

### D2. Tabela dos CAs de `#39`, `#40`, `#41` e `#43` contra o código da `#51`

Linhas em `sandbox/acesso-mobile` @ `9f21978`.

| CA | Situação | Evidência | Correção na Onda 3 |
| --- | --- | --- | --- |
| **CA-39.1** reação ao vivo `<= 1 s` | Atendido (prova ao vivo no G4) | `frontend/js/recorder.js:16-18` (`LEVEL_INTERVAL_MS = 120`, `SILENCE_THRESHOLD_RMS = 0.015`), `:396-430`, `:438-468`; `frontend/js/app.js:1623-1643`; `frontend/index.html:293-297` (`role="meter"`) | — |
| **CA-39.2** aviso de silêncio `>= 4 s` | Atendido | `recorder.js:18` (`SILENCE_ALERT_MS = 4000`), `:460-466`; `app.js:1639-1642` (só na transição); `index.html:298` (`role="status" aria-live="polite"`); pausa/retomada zera o silêncio `recorder.js:247-273` | — |
| **CA-39.3** sem análise de áudio | **Parcial** | Gravação continua (`recorder.js:396-420`, `:470` `_emitUnsupportedLevel`), mas `app.js:1624-1628` só esconde o medidor | Texto visível no lugar do medidor: "Medidor de nível indisponível neste navegador. A gravação continua normalmente." (`role="status"`, sem erro no console) |
| **CA-39.4** hierarquia do descartar | Atendido | `index.html:299-307` (`btn-stop` primário, `btn-pause` secundário, `#capture-secondary` com `.btn-subtle-danger`); `app.css:295-307` (`min-height: 44px`); confirmação `app.js:1679-1691` | Com `#34`, "Importar áudio" some durante a gravação ([D5](#d5-34-importar-áudio-como-ação-primária)) |
| **CA-40.1** foco nos dois fundos | **Parcial** | `app.css:65-83` (regra base + por superfície), mas `.offline-banner` (`index.html:273`, fora de `.main-content`, fundo `--bg-snow`) não está no grupo claro: o primário "Tentar de novo" (`index.html:276`) recebe contorno `currentColor` claro sobre fundo claro | Incluir `.offline-banner :focus-visible` no grupo de superfície clara; conferir `.skip-link` sobre o cabeçalho escuro; medir `>= 3:1` no G4 |
| **CA-40.2** `.check-row >= 44 px` | Atendido | `app.css:247-263` (`min-height: var(--target-min)`), `index.html:449`; 65 px medidos no PR #74 | Medir de novo em `390x844` e `360x800` após a integração |
| **CA-41.1** zero inglês nativo, alvo `>= 56 px` | Atendido | `index.html:331-337` (input nativo `visually-hidden`), `app.css:362-365` (`--target-primary`) | — |
| **CA-41.2** escolher, ver, trocar/remover | **Parcial** | Nome · tamanho, "Trocar arquivo" e "Remover" ok (`app.js:1725-1743`, `:1801-1811`), mas "Enviar arquivo" fica habilitado sem arquivo (`app.js:424-433` `syncImportLock` ignora a seleção; recusa só no envio ~`:1757`) | `disabled` real em "Enviar arquivo" sem arquivo, com `aria-describedby="import-file-name"` |
| **CA-41.3** teclado e leitor de tela | Atendido com ressalva | Botão próprio alcançável, Enter/Espaço, `aria-describedby`; input nativo no formulário com `tabindex="-1" aria-hidden="true"` (`index.html:331`) | Leitura aceita: o controle acessível é o botão; o input continua no formulário para o envio. QA confirma com leitor de tela no G4 |
| **CA-43.1** ações desabilitadas com explicação visível | **Parcial** | `disabled` real + `aria-describedby` (`app.js:387-433`; `views.js:271,340,346,355,371,458,519,630,639,876,916,969`), mas a explicação `#server-offline-hint` é `visually-hidden` (`index.html:323`); `#btn-retry-upload` (`app.js:422`) sem `describedby`; `#consent-start` não trava se o PC cai com o diálogo aberto | `.offline-action-hint` visível junto de cada grupo de ações; `describedby` no reenvio; travar `#consent-start`; marcar os botões da Onda 2 ([D1.3](#d13-armadilhas-fora-dos-marcadores-de-conflito) item 6) |
| **CA-43.2** reconexão sem reload | Atendido | `app.js:436-471` (`retryConnection` → `/health` → `ensurePaired` → `reloadCurrentView`), `:584-587` (`online`/`offline`); teste garante ausência de `location.reload` | — |
| **CA-43.3** ações locais preservadas | Atendido | `app.js:1604-1607` (`btnSaveRecording` nunca desabilitado), `:1679-1714` (descartar/soltar local) | — |
| **CA-43.4** sem banner/diálogo duplicado | Atendido por construção | Banner único `index.html:273-279`; diálogo de conexão único | Integração não cria outro banner |

Cobertura automatizada atual desses marcadores: só `tests/integration/test_fullstack_e2e.py` da `#51`. As correções acima ganham teste unitário estático no mesmo padrão dos testes da Onda 2.

Nit conhecido da `#51`, fora destes CAs: o fallback em memória de `X-Cras-Token` descrito na spec da `#51` não foi implementado (só cookie); o PR #78 documenta o caminho de mesma origem HTTPS. Isso afeta o player ([D4](#d4-46-player-tempos-clicáveis-e-leitura-autenticada-do-áudio)).

### D3. `#31`: ETA e aviso de conclusão

#### D3.1 Origem dos dados do ETA

- **Fonte:** histórico local do próprio PC. Para o job atual, pegar os últimos ≤10 `processing_jobs` com `status = completed`, mesmo `asr_model` e reunião com `duration_sec >= 60`; razão por job = `processing_ms / 1000 ÷ duration_sec`; usar a **mediana**. Mínimo de **2 amostras**.
- **Cálculo:** `restante = razão × duration_sec − decorrido`, com `decorrido` contado desde o início do job sem o tempo de `preparing_model`. `duration_sec` existe a partir de `preparing_model`/`transcribing` (`worker.py:413-425` na base).
- **Registro do tempo:** o worker guarda em memória, por reunião ativa, o instante de início e o tempo gasto em `preparing_model`. `finish_job` passa a gravar em `duration_ms` o tempo **sem** download do modelo; os logs `meeting_processed` e `meeting_failed` mantêm o total e ganham `processing_ms`. Jobs antigos (com download incluso) são raros e a mediana absorve.
- **Sem constante nem benchmark.** Motor/modelo diferente usa histórico próprio (CA-31.2).

#### D3.2 Contrato do status (aditivo)

`GET /api/v1/meetings/{id}/status` ganha um campo opcional; os sete campos atuais não mudam; `/health` não muda.

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "status": "transcribing",
  "progress_pct": 45,
  "stage_label": "Transcrevendo",
  "error_code": null,
  "error_message": null,
  "updated_at": "2026-12-22T10:00:00+00:00",
  "eta": { "state": "estimated", "remaining_sec": 240 }
}
```

| `eta.state` | Quando | `remaining_sec` | Texto na tela |
| --- | --- | --- | --- |
| `queued` | `received` aguardando o worker | `null` | "Na fila. A estimativa aparece quando o processamento começar." |
| `preparing_model` | baixando o modelo | `null` | Texto atual de `PREPARING_MODEL_HINT` (sem número) |
| `learning` | menos de 2 amostras | `null` | "Ainda sem estimativa neste PC. Ela aparece depois das primeiras reuniões." |
| `measuring` | há amostras, mas `duration_sec` ainda não é conhecida (só durante a decodificação da primeira vez) | `null` | "Calculando a estimativa…" |
| `estimated` | estimativa válida, `remaining_sec > 0` | inteiro ≥ 1 | "Faltam cerca de N min" (arredondado para cima); "Falta cerca de 1 min"; abaixo de 30 s: "Terminando" |
| `overrun` | decorrido já passou da estimativa | `null` | "Está demorando mais que o previsto. O processamento continua." |
| `null` | reunião terminal (`completed`/`failed`) ou job ativo sem relógio em memória (corrida de um *polling*) | — | Linha escondida |

O texto fica junto da barra de progresso; `aria-live` anuncia só **mudança de estado**, não cada número.

#### D3.3 Aviso de conclusão

```mermaid
sequenceDiagram
  participant W as Worker
  participant DB as SQLite
  participant P as PWA aberta
  participant SW as Service Worker
  W->>DB: status completed/failed + result_unseen = 1
  P->>DB: GET /meetings (a cada ~10 s só com reunião ativa)
  P-->>P: detecta transição para terminal
  P->>SW: showNotification (se pedido e permitido)
  P-->>P: anúncio na tela + destaque no Histórico
  Note over P: usuário abre a reunião
  P->>DB: POST /meetings/{id}/seen (result_unseen = 0)
```

- **"Não vista" no backend:** `meetings.result_unseen` ([D7](#d7-contratos-de-api-modelo-de-dados-e-dependências)). O worker liga ao concluir (`completed`) e ao falhar (`failed`, inclusive `recover_interrupted_jobs` no startup). `POST /{id}/seen` desliga quando a reunião é aberta e a tela fica visível. Reprocessar também zera a marca, para uma falha antiga não continuar "nova" durante o novo processamento. Exposto em `MeetingSummaryOut.result_unseen` (`bool`), `true` só em reunião terminal.
- **Destaque no Histórico (CA-31.4/31.5):** selo com texto, não só cor: "Ata pronta · nova" ou "Falhou · nova"; falha nunca usa o selo de ata pronta. Some ao abrir; reuniões antigas não ganham destaque.
- **Observador:** com a página aberta e pelo menos uma reunião ativa conhecida, consulta a lista a cada ~10 s fora da tela da reunião aberta; para quando não há ativas; refaz a checagem no `visibilitychange`. Navegadores reduzem timers em aba de fundo (atraso de 1 min ou mais é esperado).
- **Notificação (CA-31.3):** botão "Avisar quando terminar" no card de processamento, mostrado só se `Notification` existe, contexto seguro e permissão `default`; o pedido de permissão acontece **só nesse clique**. Permissão `denied` ou sem suporte: botão some, nada é pedido de novo. Envio por `registration.showNotification()` com `tag` por reunião; `notificationclick` no `sw.js` foca ou abre `#/reuniao/<id>`. Conteúdo: "Ata pronta: reunião de 22/12 às 10:00" / "Falha no processamento: reunião de 22/12 às 10:00" (sem título, por privacidade na tela de bloqueio).
- **Limites (registrar no texto de ajuda e em `Docs/PRIVACY.md`; o guia `Docs/ACESSO-MOBILE.md` só existe no PR #78 e recebe o texto depois dele):**
  - **App fechado:** nenhum aviso; não há push de servidor (fora de escopo). O destaque no Histórico aparece ao reabrir.
  - **iPhone/iPad:** notificação só com o Cras Atas instalado na Tela de Início (iOS/iPadOS 16.4+), pedida após toque, e só enquanto o app está aberto ou recém-suspenso; no Safari comum, não há notificação. Com o app suspenso por muito tempo, o aviso chega ao voltar.
  - **HTTP na LAN:** sem contexto seguro, sem notificação; o destaque funciona.
  - **Desktop:** funciona com a aba aberta, mesmo em segundo plano (sujeito à redução de timers).

### D4. `#46`: player, tempos clicáveis e leitura autenticada do áudio

#### D4.1 Contrato `GET /api/v1/meetings/{id}/audio`

| Pedido | Resposta |
| --- | --- |
| Sem `Range` | `200`, corpo inteiro, `Content-Length`, `Accept-Ranges: bytes` |
| `Range: bytes=a-b` / `bytes=a-` / `bytes=-n` válido | `206`, `Content-Range: bytes a-b/N`, `Content-Length` do intervalo |
| Intervalo fora do arquivo (`a >= N`, `bytes=-0`) | `416`, `Content-Range: bytes */N`, corpo vazio |
| Vários intervalos, `If-Range`, sintaxe inválida, `b < a` ou outra unidade | `200` completo (ignora `Range`, RFC 9110) |
| Reunião inexistente, sem `audio_path`, arquivo ausente ou caminho fora da pasta da reunião | `404` envelope `not_found` |
| Sem sessão | `401` do middleware (como hoje) |

Cabeçalhos sempre: `Content-Type` = `audio_mime` gravado (de `AUDIO_MIME_TYPES`), `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`, `Content-Disposition: inline`. Sem `ETag`/`Last-Modified`. Implementação por blocos abrir → `seek` → ler → fechar ([ADR-0010](../../Docs/adr/0010-leitura-autenticada-do-audio-com-range-sem-handle-persistente.md)); se o arquivo sumir no meio, encerra o envio. A resposta é **ASGI própria** e escuta a desconexão do cliente: `StreamingResponse` gera traceback quando o áudio é excluído no meio, e sem a escuta o servidor lê o arquivo inteiro depois que o celular fecha (medições em [`plan.md` §4.3](plan.md#43-b2-get-apiv1meetingsidaudio)). Disponível em qualquer estado em que o áudio exista no disco; a UI só cria o player em reunião `completed`.

#### D4.2 Segurança e LGPD

| Risco | Mitigação |
| --- | --- |
| `<audio>` não envia `X-Cras-Token` | Autenticação pelo cookie `cras_session` do pareamento; mesma origem é o caminho recomendado (PR #78) |
| Token/ticket na URL | Proibido; URL só tem o id da reunião (já presente em outras rotas) |
| Caminho do arquivo exposto | Caminho só no servidor, confinado a `audio_root_dir/<id>`; nunca em resposta, erro ou log |
| Áudio em cache | `no-store`; Service Worker não intercepta `/api/` |
| Log de acesso | uvicorn com `--no-access-log`; sem evento por intervalo |
| Exclusão definitiva bloqueada por handle aberto (Windows) | Leitura por blocos sem handle persistente; cliente para o player (`pause()`, remove `src`, `load()`) antes de excluir, trocar de rota ou desconectar; `DELETE` mantém `remove_audio_dir(attempts=20)` |
| Cross-origin (`API_BASE` de outra origem, ADR-0007) | `crossorigin="use-credentials"` só quando `API_BASE` é de outra origem; CORS da `#51` já permite `GET` com credenciais; `Cross-Origin-Resource-Policy: same-origin` não bloqueia pedido em modo CORS autorizado |
| Safari com bloqueio de cookie cross-origin, ou HTTP cross-origin | Player não abre; mensagem recuperável indica abrir pela URL HTTPS de mesma origem |
| Reunião sem áudio (ex.: arquivo removido manualmente) | `404` → erro recuperável, transcrição e ata seguem utilizáveis (CA-46.4) |

#### D4.3 Cliente

- **Lugar:** topo do acordeão "Transcrição completa" (`#apoio-transcricao`), fixo dentro dele ao rolar; não muda a primeira dobra nem a ordem da Onda 2. Um player por tela; oculto na impressão.
- **Controles próprios** (botão tocar/pausar, controle deslizante `role="slider"` com `aria-valuetext` "1 min 05 s de 12 min", posição/duração `mm:ss`), com duração total de `meeting.duration_sec`. Motivo: arquivos `webm/opus` gravados no navegador trazem `duration = Infinity` (experimento no Chromium); o *seek* por `Range` funciona.
- **Tempos clicáveis (CA-46.2):** o `mm:ss` de início de cada fala vira `<button>` "Ouvir a partir de 01:05"; posiciona (`currentTime = start_sec`) e toca. Os ids `trecho-${seq_index + 1}` continuam como âncoras internas.
- **Sem `"trecho N"` (CA-46.3):** some o rótulo de cada bloco e o título vira "Transcrição completa (12 falas)" ("1 fala"). Texto dos segmentos e exportação não mudam (o export do backend não usa "trecho").
- **Evidências da ata (pergunta aberta 4):** na tela, "(trecho 3)" vira o tempo da fala, clicável ("em 01:05"): abre o acordeão, foca a fala e toca. `evidence_segment_ids` e a rastreabilidade da Onda 1 ficam intactos.
- **Impressão:** `print.css:22` esconde todo `button`; o tempo precisa de texto paralelo só de impressão (ou regra própria) para continuar no PDF.
- **Erro (CA-46.4):** no `error` do elemento, chamar `GET /{id}/status`: `401` → fluxo de pareamento da `#51`; falha de rede → banner offline; outro caso → "Não foi possível abrir o áudio desta reunião. A transcrição e a ata continuam disponíveis." + "Tentar de novo".
- **Offline:** player desabilitado com a explicação da `#43`.

### D5. `#34`: importar áudio como ação primária

- No bloco escuro de captação (`#captacao`), entra o botão **cheio** "Importar áudio" antes de "Nova gravação". Clique: abre direto o seletor de arquivo (`importFile.click()` no mesmo gesto) e, escolhido o arquivo, o foco vai para o card `#importar`, já com nome e tamanho e o botão "Enviar arquivo".
- "Nova gravação" (`#btn-record`) vira secundário contornado no mesmo bloco, com o aviso de manter a tela aberta (CA-34.2).
- **Passos (CA-34.3):** hoje = escolher arquivo → (título/participantes opcionais) → "Enviar arquivo". Depois = "Importar áudio" (abre o seletor) → mesmos campos → "Enviar arquivo". Mesmo número de cliques obrigatórios.
- Durante gravação/pausa, "Importar áudio" fica oculto: "Encerrar e enviar" continua o único primário cheio (CA-39.4).
- Escolher arquivo funciona offline; o envio segue travado pela `#43`.
- "Escolher arquivo de áudio" da `#51` continua no card (dono da `#41`).

### D6. Pendência do PR #80: opções avançadas não reabrem sozinhas

- `syncAsrSelect` (base `frontend/js/app.js:280-306`) abre `<details>` (`details.open = true`, `:300`) sempre que o motor pré-selecionado exige download, e é chamada a cada `refreshHealth` (inclusive `visibilitychange`, `:1322-1327`; e, após a integração, `online`/"Tentar de novo" da `#51`).
- **Regra:** a abertura automática é avaliada **uma vez por ciclo do formulário** (carga inicial ou reset depois de um envio), no primeiro `/health` bem-sucedido. Chamadas seguintes só atualizam rótulo e dica. Fechar manualmente ou escolher outro modo encerra a abertura automática do ciclo.
- CA-P80.2 preservado: no início do ciclo, motor padrão que precisa de download → abre; motor pronto → fica fechado.
- **Teste (CA-P80.3):** regressão unitária estática sobre `app.js` (padrão dos testes da Onda 2) que prova a trava por ciclo, mais caso no full-stack se o Plan julgar necessário.

### D7. Contratos de API, modelo de dados e dependências

**Contratos novos/alterados (todos aditivos, versão `/api/v1` mantida):**

| Rota | Mudança | Resposta |
| --- | --- | --- |
| `GET /api/v1/meetings/{id}/status` | Campo opcional `eta` | `200` como hoje |
| `GET /api/v1/meetings` e `GET /api/v1/meetings/{id}` | Campo `result_unseen: bool` em `MeetingSummaryOut`; **excluído** do export JSON (`render_minutes_json`) e do contexto enviado ao LLM, que ficam idênticos aos de hoje | `200` como hoje |
| `POST /api/v1/meetings/{id}/seen` | **Nova**, idempotente, sem corpo | `204` com `no-store`; `404` envelope |
| `GET /api/v1/meetings/{id}/audio` | **Nova**, com `Range` | `200`/`206`/`416`/`404` |
| `GET /api/v1/health` | Sem mudança (11 campos travados) | — |

**Modelo de dados (migração SQLite: 1 coluna aditiva):**

- `meetings.result_unseen INTEGER NOT NULL DEFAULT 0`, adicionada no fim da tabela por `init_db` com `PRAGMA table_info` + `ALTER TABLE … ADD COLUMN` (mesmo padrão idempotente da ADR-0006, `db.py:212-229`). Banco novo e banco legado terminam com a mesma ordem de colunas.
- Sem *backfill*: reuniões existentes ficam `0`.
- `INSERT` de `create_meeting` usa colunas nomeadas (`db.py:342-346`), então o código anterior convive com a coluna (rollback de código sem rollback de banco funciona; a coluna sobra sem efeito).
- `processing_jobs.duration_ms` muda de semântica para jobs novos (sem download do modelo); sem mudança de esquema.
- Testes que travam o esquema (`tests/unit/test_db_and_lgpd.py:86` `EXPECTED_COLUMNS`, `:120` e `:138` migração de legado) são atualizados com a coluna nova e ganham caso de banco da Onda 2 sem `result_unseen`.
- Exclusão definitiva: a coluna some com a linha (cascata e `secure_delete` existentes).

**Dependências novas: zero.** Python: só biblioteca padrão e Starlette já presente. Frontend: sem biblioteca; se surgir arquivo JS novo (ex.: `player.js`), ele entra no `APP_SHELL` do `sw.js` junto com `cras-atas-shell-v4`. Nenhum modelo, binário ou serviço externo.

**Componentes afetados (indicativo; o detalhe por fatia fica para o G3):** `backend/cras_atas/{db.py,schemas.py,logging_utils.py,main.py,routes/meetings.py,routes/meeting_audio.py,services/eta.py,services/worker.py,services/export.py,services/minutes.py}`, `frontend/{index.html,sw.js,css/app.css,css/print.css,js/app.js,js/views.js,js/api.js,js/player.js}`, `Docs/PRIVACY.md`, testes unitários e full-stack.

## Decisões e alternativas descartadas

| Decisão | Alternativas descartadas | ADR |
| --- | --- | --- |
| Integrar a `#51` por merge `--no-ff` com resolução por área (Onda 2 na tela da ata; `#51` em conexão, QR, medidor, seletor, foco) | Rebase/squash (perde histórico e `qa:pass`); resolver por bloco (deixa duas arquiteturas e quebra em runtime); `#51` prevalecer na tela da ata (invalida o QA da Onda 2 no G5); reimplementar `#39/#40/#41/#43` | [ADR-0009](../../Docs/adr/0009-integracao-acesso-mobile-na-onda-3-resolucao-por-area.md) |
| Áudio por rota autenticada com `Range` em blocos sem handle persistente, cookie de sessão, sem token na URL | `FileResponse` (handle aberto bloqueia exclusão LGPD no Windows); token na URL (vaza); `fetch` + `Blob`/MSE (memória/compatibilidade iPhone); remux `ffmpeg` (cópia extra de dado pessoal) | [ADR-0010](../../Docs/adr/0010-leitura-autenticada-do-audio-com-range-sem-handle-persistente.md) |
| ETA por mediana do histórico local do PC, com estado `learning` | Constante por motor; benchmark no startup; progresso por segmento (futuro) | [ADR-0011](../../Docs/adr/0011-eta-por-historico-local-e-aviso-de-conclusao-nao-vista.md) |
| "Não vista" como coluna aditiva no backend + `POST /seen` | `localStorage`/`IndexedDB` (guarda id de reunião no aparelho, contra a política das specs anteriores; não sincroniza PC ↔ celular) | [ADR-0011](../../Docs/adr/0011-eta-por-historico-local-e-aviso-de-conclusao-nao-vista.md) |
| Notificação local via Service Worker, pedida só por clique | Web Push (serviço externo, fora de escopo); pedir permissão na carga (coercitivo, viola CA-31.3) | [ADR-0011](../../Docs/adr/0011-eta-por-historico-local-e-aviso-de-conclusao-nao-vista.md) |
| Controles próprios do player com duração do backend | `<audio controls>` nativo (mostra duração infinita/errada em `webm` gravado no navegador) | ADR-0010 |
| `"Importar áudio"` no bloco de captação abrindo o seletor direto | Trocar a ordem das seções (mexe na primeira dobra da Onda 2); novo passo intermediário (viola CA-34.3) | — |

## Pontos de atenção

1. **Integração é o passo mais arriscado da onda.** ~440 linhas de `views.js` com duas arquiteturas da mesma tela e armadilhas sem marcador ([D1.3](#d13-armadilhas-fora-dos-marcadores-de-conflito)). Fatia sênior, sozinha na primeira leva, com QA das duas frentes (Onda 2 `H1`–`H3` e `#51` `M1`–`M5`). Nenhuma outra fatia começa antes do merge dela.
2. **Promoção à `main`:** a Onda 3 passa a conter todo o código da `#51` (CORS, `API_BASE`, cookie `SameSite=None`, ticket de pareamento). Ela **só vai à `main` junto com a `#51` ou depois dela**, e depois da Onda 2 (pacote G5 do PR #82). Promover a Onda 3 antes promoveria a `#51` sem o G5 próprio dela.
3. **Commits futuros da `#51`:** o PR #78 (docs) ainda está aberto; entra por novo merge `--no-ff` ([D1.1](#d11-procedimento-de-merge-preserva-histórico)). Se a `#51` receber mudança de código depois da integração, o merge segue a mesma regra por área e roda os testes das duas frentes.
4. **iPhone:** sem notificação no Safari comum nem com o app fechado; reprodução de `webm/opus` e *seek* no iPhone não foram testados; cookie cross-origin pode ser bloqueado. Validação em aparelho real é **manual, de André, no G5**, e não bloqueia o G4 (roteiro em [`plan.md` §5.4](plan.md#54-só-em-aparelho-real-verificação-manual-de-andré-no-g5)); o caminho recomendado continua sendo HTTPS de mesma origem.
5. **Migração SQLite aditiva** (1 coluna): irreversível no arquivo de banco sem ferramenta, mas inofensiva para código anterior. Testar banco da Onda 2 → Onda 3 e rollback de código.
6. **Exclusão LGPD com o player:** o teste de exclusão deve cobrir "áudio sendo lido" (pedido `Range` em andamento) e confirmar que a pasta some.
7. **Primeiras reuniões sem ETA:** esperado e explícito na tela; não é defeito.
8. **Conflito de política:** nenhum encontrado. A única tensão (guardar "não vista" no aparelho × política de `localStorage` sem dados de reunião) foi evitada com a coluna no backend.

## Perguntas abertas do intent

| # | Pergunta | Resposta |
| --- | --- | --- |
| 1 | Contrato do ETA | **Respondida:** histórico local do PC (mediana, mesmo `asr_model`, ≥ 2 amostras), campo aditivo `eta` no `/status`, estados `queued`, `preparing_model`, `measuring`, `learning`, `estimated`, `overrun` ([D3.1](#d31-origem-dos-dados-do-eta), [D3.2](#d32-contrato-do-status-aditivo)) |
| 2 | Escopo do aviso e "não vista" | **Respondida:** página/PWA aberta + permissão concedida por clique + destaque no Histórico; sem push com o app fechado; "não vista" no backend (`result_unseen`) ([D3.3](#d33-aviso-de-conclusão)) |
| 3 | Rota do áudio, LGPD e reuniões sem áudio | **Respondida:** `GET /{id}/audio` com `Range` por blocos, cookie de sessão, `no-store`, sem caminho nem token; sem áudio → `404` e erro recuperável ([D4](#d4-46-player-tempos-clicáveis-e-leitura-autenticada-do-áudio)) |
| 4 | `"trecho N"` e evidências da ata | **Respondida:** sai da lista e do título; na ata, "(trecho 3)" vira o tempo clicável da fala; `evidence_segment_ids` intactos; export sem mudança ([D4.3](#d43-cliente)) |
| 5 | Dono de `#39/#40/#41/#43` | **Respondida pelo Maestro:** `#51` é a dona; a Onda 3 valida e corrige o que falta ([D2](#d2-tabela-dos-cas-de-39-40-41-e-43-contra-o-código-da-51)) |

## Risco: alto

- A onda passa a carregar a `#51`: **autenticação** (pareamento por ticket, cookie `SameSite=None` cross-origin, CORS opt-in, `API_BASE`).
- **Dado pessoal:** nova rota que entrega o áudio da reunião (voz de terceiros) e notificação na tela de bloqueio.
- **Migração de dados:** coluna nova no SQLite.
- Integração semântica de duas implementações da tela principal.
- **Efeito na promoção:** a Onda 3 só vai à `main` junto com a `#51` ou depois dela (e depois da Onda 2). Label `risk:high`.

## Esforço: 4

| Parte | Esforço |
| --- | --- |
| Integração da `#51` (RF-01, RF-12) | 3 |
| `#31` ETA + aviso + coluna (RF-06, RF-07) | 4 |
| `#46` rota de áudio + player (RF-09, RF-10) | 3 |
| Correções de `#39/#40/#41/#43` (RF-02 a RF-05) | 1 a 2 |
| `#34` e pendência do PR #80 (RF-08, RF-11) | 1 cada |

Consolidado da onda: **4** (era `3 (est.)`), `WSJF = (4 + 4 + 4) / 4 = 3.00`. Detalhe por item em `intent/BACKLOG.md`.
