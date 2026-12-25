# plan.md: `confianca-e-ergonomia-ui` (Onda 3, gate G3)

- **Slug:** `confianca-e-ergonomia-ui`
- **Issue vinculada:** [#83](https://github.com/afcc2000/cras-atas/issues/83) (consolida #39, #31, #43, #34, #40, #41, #46 e a pendência do PR #80)
- **Base aprovada (G2):** `sandbox/confianca-e-ergonomia-ui` @ `7b987ec18fea0a95d7ad2fcf135db3b25bb7732a` ([PR #85](https://github.com/afcc2000/cras-atas/pull/85))
- **Frente a integrar:** `sandbox/acesso-mobile` @ `9f21978f80210a14ed6fb4214ef0085e6d12dc1f` (#51)
- **Artefatos vinculantes:** `intent/confianca-e-ergonomia-ui/{intent.md,spec.md,spec-kit.yaml}` · `Docs/adr/0009`, `0010` e `0011`
- **Risco:** `alto` (`risk:high`) · **Esforço:** `4` · **WSJF:** `3.00`
- **Data / autoria:** 2026-12-22 · Arquiteto (IA), para aprovação no G3

> **Uso deste plano:** quem implementa precisa só deste arquivo, do `spec-kit.yaml` e da fatia que recebeu. Contratos em §4, testes em §5, rollback em §7. Se algo aqui não bater com o código, pare e devolva ao Maestro: o G3 roda de novo.

### Números da onda

`8` fatias em `4` levas: `O0` → (`B1`, `B2`, `F1`) → (`F2`, `P1`, `E1`) → `F3`. No máximo `3` por leva, `0` arquivos repetidos dentro de uma leva.

### Correções na spec feitas neste PR

O plano encontrou erros e lacunas na `spec.md`. Todos foram corrigidos na própria spec neste PR, para não haver duas verdades. Nenhum afrouxa segurança ou LGPD.

| # | O que estava na spec | O que o código ou o experimento mostrou | Correção |
| --- | --- | --- | --- |
| 1 | Evento `job_finished` | Não existe. O worker emite `meeting_processed` e `meeting_failed` | `duration_ms` (total) e `processing_ms` (sem download) nesses dois eventos |
| 2 | Campos de log novos sem dizer onde | `logging_utils.SAFE_FIELDS` descarta campo fora da lista | `processing_ms` entra em `SAFE_FIELDS` (`B1`). O evento de áudio usa `status_code`, que já existe |
| 3 | `learning` também quando `duration_sec` é desconhecida | Durante `decoding` a duração ainda é `NULL`; um PC com histórico mostraria "Ainda sem estimativa neste PC", que é falso | Estado novo `measuring`: "Calculando a estimativa…". `learning` fica só para menos de 2 amostras |
| 4 | `MeetingSummaryOut.result_unseen` sem efeitos colaterais | O mesmo modelo é serializado em `render_minutes_json` (export JSON) e no contexto enviado ao LLM local (`minutes.py`) | Os dois excluem `result_unseen`. Export e prompt ficam idênticos aos de hoje |
| 5 | `Range` com sintaxe inválida não especificado | Só havia "fora do arquivo → 416" | Sintaxe inválida ou outra unidade → `Range` ignorado, `200` completo (RFC 9110). Fora do arquivo → `416` |
| 6 | "Blocos sem handle aberto", sem dizer como responder | `StreamingResponse` apaga o arquivo, mas gera traceback no servidor; resposta que não escuta a desconexão lê o arquivo inteiro depois que o celular fecha | Resposta ASGI própria com escuta de `http.disconnect` (medições em §4.3) |
| 7 | Reprocesso com `result_unseen` em aberto | Uma falha antiga não vista continuaria marcada durante o novo processamento | `prepare_reprocess` zera a coluna |
| 8 | Conflito em `_assert_pwa_ships_engine_ui` fora do D1.4 | São 2 blocos de conflito no `test_fullstack_e2e.py`, um deles nessa função | Onda 2 prevalece, com cache `v4` (§4.1.4) |
| 9 | "Validação em aparelho real no G4" | O QA não tem iPhone; travaria o G4 | Verificação manual de André no G5, sem bloquear o G4 (§5.4). Mesma mudança na ADR-0010 |
| 10 | Limites "no guia" | `Docs/ACESSO-MOBILE.md` só existe no PR #78, ainda aberto | Limites no texto de ajuda da tela e em `Docs/PRIVACY.md`; o guia entra depois do PR #78 |

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia(s) | Responsabilidade |
| --- | --- | --- | --- |
| `backend/cras_atas/{auth,config,logging_utils,main,pairing,schemas}.py`, `backend/cras_atas/routes/auth.py`, `frontend/js/{api,recorder}.js`, `scripts/start-local.ps1`, `.env.example`, `Docs/adr/0007*`, `Docs/adr/0008*`, `intent/acesso-mobile/*`, `tests/unit/{test_auth_and_config,test_frontend_static_and_contracts,test_health_and_auth_routes,test_pairing_qr}.py` | novo ou alterado **pelo merge** | `O0` | Entram da #51 sem edição manual. Se o Git pedir edição em algum deles, pare e avise |
| `frontend/index.html` | alterado | `O0`, `F1` | `O0`: resolução por área. `F1`: "Importar áudio" primário, textos visíveis de offline e medidor |
| `frontend/js/app.js` | alterado | `O0`, `F1`, `F2`, `F3` | Gargalo da onda, sempre em sequência |
| `frontend/js/views.js` | alterado | `O0`, `F1`, `F2`, `F3` | Gargalo da onda, sempre em sequência |
| `frontend/js/api.js` | alterado | `F2`, `F3` | `F2`: `markMeetingSeen`. `F3`: `meetingAudioUrl` |
| `frontend/js/player.js` | novo | `P1` | Player isolado, sem depender de `app.js` |
| `frontend/sw.js` | alterado | `O0`, `F2`, `F3` | `O0`: cache `v4`. `F2`: `notificationclick`. `F3`: `/js/player.js` no `APP_SHELL` |
| `frontend/css/app.css` | alterado | `O0`, `F1`, `F2`, `F3` | Resolução por área e estilos de cada fatia |
| `frontend/css/print.css` | alterado | `O0`, `F3` | `F3`: tempos continuam no PDF, player não |
| `backend/cras_atas/db.py` | alterado | `B1` | Coluna `result_unseen`, amostras do ETA, `mark_meeting_seen` |
| `backend/cras_atas/schemas.py` | alterado | `B1` | `EtaState`, `MeetingEtaOut`, campos aditivos |
| `backend/cras_atas/services/eta.py` | novo | `B1` | Cálculo puro do ETA |
| `backend/cras_atas/services/worker.py` | alterado | `B1` | Relógio do job em memória, `eta_for`, `processing_ms` |
| `backend/cras_atas/services/export.py`, `backend/cras_atas/services/minutes.py` | alterado | `B1` | Uma linha em cada: excluir `result_unseen` da serialização |
| `backend/cras_atas/routes/meetings.py` | alterado | `B1` | `eta` no `/status`, `POST /{id}/seen` |
| `backend/cras_atas/logging_utils.py` | alterado | `B1` | `processing_ms` em `SAFE_FIELDS` |
| `backend/cras_atas/routes/meeting_audio.py` | novo | `B2` | `GET /{id}/audio` |
| `backend/cras_atas/main.py` | alterado | `B2` | `include_router` da rota nova |
| `tests/integration/test_fullstack_e2e.py` | alterado | `O0`, `E1` | `O0`: §4.1.4. `E1`: ciclo HTTP real da onda |
| `tests/unit/test_frontend_wave2_safety.py` | alterado | `O0` | Só `v3` → `v4` |
| `tests/unit/test_frontend_wave2_layout.py` | alterado | `F3` | Só um literal de título |
| `tests/unit/test_db_and_lgpd.py` | alterado | `B1` | Esquema com a coluna nova e migrações |
| `tests/unit/test_frontend_wave3_{integration,capture,progress,player,transcript}.py` | novo | `O0`, `F1`, `F2`, `P1`, `F3` | Um arquivo por fatia |
| `tests/unit/test_eta_and_unseen.py`, `tests/unit/test_meeting_audio.py` | novo | `B1`, `B2` | Um arquivo por fatia |
| `Docs/PRIVACY.md` | alterado | `E1` | Reprodução do áudio, notificação e limites |
| `Docs/STATE.md`, `intent/BACKLOG.md` | alterado | `O0` | Conflitam no merge. Depois da `O0`, só PRs de docs do Maestro ou do Release mexem neles |

**Fora da lista = não mexe.** `pyproject.toml`, `uv.lock`, `frontend/js/export.js`, `routes/health.py` e `print.css` fora de `O0`/`F3` ficam intactos. Zero dependência nova.

> **Invariante de paralelismo:** nenhum arquivo aparece em duas fatias da mesma leva, contando testes. Conferido por script contra o `spec-kit.yaml` (§5.5).

---

## 2. Ordem do trabalho

```mermaid
flowchart TD
  O0["O0 · Integração da #51<br/>sênior · Dev-1 · sozinha"]
  B1["B1 · ETA + não vista + /seen<br/>sênior · Dev-2"]
  B2["B2 · GET /audio com Range<br/>sênior · Dev-1"]
  F1["F1 · Captação, importar, offline, foco, #80<br/>Dev-3"]
  F2["F2 · Tela do ETA, aviso e destaque<br/>Dev-3"]
  P1["P1 · Módulo player.js isolado<br/>Dev-1"]
  E1["E1 · E2E da onda + PRIVACY.md<br/>Dev-2"]
  F3["F3 · Player na ata, tempos e evidências<br/>sênior · Dev-1"]
  O0 --> B1 & B2 & F1
  F1 --> F2
  O0 --> P1
  B1 & B2 --> E1
  F2 & P1 & B2 --> F3
```

1. **Leva 0:** `O0` sozinha. Nenhuma branch de fatia nasce antes do merge dela.
2. **Leva 1:** `B1`, `B2` e `F1` em paralelo, todas criadas da sandbox já com `O0`.
3. **Leva 2:** `F2` (depois da `F1`), `P1` e `E1` (depois de `B1` e `B2`). `P1` só cria arquivos, então pode começar na leva 1 se houver Dev livre.
4. **Leva 3:** `F3`.
5. **G4 final** na sandbox consolidada e pacote do G5.

**Regras de branch e merge:** `feat/onda3-<fatia>` a partir da ponta da sandbox; PR para `sandbox/confianca-e-ergonomia-ui`; merge sempre com **merge commit** (`gh pr merge --merge`), nunca squash ou rebase, porque o rollback usa `git revert -m 1`.

**PR #78 (docs da #51):** continua fora deste plano. Quando for mergeado em `sandbox/acesso-mobile`, entra por `integ/acesso-mobile-sync-<data>`. Ele altera `Docs/PRIVACY.md`: **não rodar com a `E1` aberta**.

---

## 3. Fatias

Dev sugerido considera que Dev-1, Dev-2 e Dev-3 rodam Opus 5.5.

| Fatia | Leva | Arquivos | Depende de | RFs / CAs | Risco | Nível | Dev |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **O0** Integração da #51 | 0 | `frontend/{index.html,sw.js}`, `frontend/js/{app,views}.js`, `frontend/css/{app,print}.css`, `tests/integration/test_fullstack_e2e.py`, `tests/unit/{test_frontend_wave2_safety,test_frontend_wave3_integration}.py`, `Docs/STATE.md`, `intent/BACKLOG.md` + auto-mesclados | — | RF-01, RF-12; CA-43.2, CA-43.3, CA-43.4, CA-39.1, CA-39.2, CA-40.2, CA-41.1, CA-41.3 | alto | **sênior** | **Dev-1** |
| **B1** ETA, "não vista", `/seen` | 1 | `backend/cras_atas/{db,schemas,logging_utils}.py`, `backend/cras_atas/routes/meetings.py`, `backend/cras_atas/services/{eta,worker,export,minutes}.py`, `tests/unit/{test_db_and_lgpd,test_eta_and_unseen}.py` | O0 | RF-06, RF-07 (backend); CA-31.1, CA-31.2, CA-31.4, CA-31.5 | alto (migração) | **sênior** | Dev-2 |
| **B2** Áudio autenticado | 1 | `backend/cras_atas/routes/meeting_audio.py`, `backend/cras_atas/main.py`, `tests/unit/test_meeting_audio.py` | O0 | RF-09; CA-46.1 (backend), CA-46.4 (backend) | alto (dado sensível) | **sênior** | **Dev-1** |
| **F1** Captação e ergonomia | 1 | `frontend/index.html`, `frontend/js/{app,views}.js`, `frontend/css/app.css`, `tests/unit/test_frontend_wave3_capture.py` | O0 | RF-02, RF-03, RF-04, RF-05, RF-08, RF-11; CA-39.3, CA-39.4, CA-43.1, CA-40.1, CA-41.2, CA-34.1–3, CA-P80.1–3 | baixo | padrão | Dev-3 |
| **F2** ETA na tela, aviso, destaque | 2 | `frontend/js/{app,views,api}.js`, `frontend/sw.js`, `frontend/css/app.css`, `tests/unit/test_frontend_wave3_progress.py` | F1 (arquivos), B1 (contrato) | RF-06, RF-07 (tela); CA-31.1–5 | baixo | padrão | Dev-3 |
| **P1** Módulo do player | 2 | `frontend/js/player.js`, `tests/unit/test_frontend_wave3_player.py` | O0 | RF-10 (módulo); CA-46.1, CA-46.4 | baixo | padrão | Dev-1 |
| **E1** E2E e privacidade | 2 | `tests/integration/test_fullstack_e2e.py`, `Docs/PRIVACY.md` | B1, B2 | RF-06, RF-07, RF-09, RF-12; CA-31.4, CA-31.5, CA-46.1, CA-46.4 | baixo | padrão | Dev-2 |
| **F3** Player na ata | 3 | `frontend/js/{app,views,api}.js`, `frontend/sw.js`, `frontend/css/{app,print}.css`, `tests/unit/{test_frontend_wave2_layout,test_frontend_wave3_transcript}.py` | F2, P1, B2 | RF-10; CA-46.1–4 | alto (exclusão com áudio aberto) | **sênior** | **Dev-1** |

**Conflito de política a decidir no G3.** As instruções da squad mandam toda fatia sênior para o Dev-1, mas `B1` e `B2` são sênior e cabem na mesma leva.

- **Opção A (recomendada):** `B2` no Dev-1 e `B1` no Dev-2. Mesmo modelo nos três Devs, revisão sênior obrigatória nas duas. Mantém 4 levas.
- **Opção B:** Dev-1 faz `B2` e depois `B1`. Cumpre a regra ao pé da letra, mas `E1` espera e a onda passa a 5 levas.

---

## 4. Contratos e passos por fatia

### 4.1 `O0`: integração da #51

#### 4.1.1 Passos

```powershell
git fetch origin
git switch -c integ/acesso-mobile-na-onda-3 origin/sandbox/confianca-e-ergonomia-ui
git merge --no-ff --no-commit origin/sandbox/acesso-mobile
git diff --name-only --diff-filter=U
```

Conflitos esperados, exatamente estes 6: `Docs/STATE.md`, `intent/BACKLOG.md`, `frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`, `tests/integration/test_fullstack_e2e.py`. Se aparecer outro, ou se `origin/sandbox/acesso-mobile` não for `9f21978`, avise o Maestro antes de seguir.

1. Resolver **por área** com a tabela [D1.2 da spec](spec.md#d12-regra-de-resolução-por-área). Onda 2 na tela da reunião; #51 em conexão, pareamento, medidor, seletor de arquivo e foco.
2. Remover os órfãos da lista §4.1.2 e marcar os botões da §4.1.3.
3. `frontend/sw.js`: `CACHE_NAME = "cras-atas-shell-v4"`.
4. Ajustar os testes exatamente como na §4.1.4 e criar `tests/unit/test_frontend_wave3_integration.py`.
5. `handleExport`: a mensagem vai por uma variável única. O teste da Onda 2 exige `status.textContent = "Arquivo de texto baixado.";`; o `status.textContent = message` da #51 não pode limpar esse texto depois.
6. `bindShell` fica com os **dois** ouvintes: `hashchange` → `handlePairHashChange` (#51) e `beforeprint` → `prepareTranscriptForPrint` (Onda 2).
7. Um commit de merge, mensagem citando #51, #83 e ADR-0009. PR com `risk:high`.

#### 4.1.2 Lista verificável do D1.3: termos que não podem sobrar em `frontend/`

Na Onda 2 (`7b987ec`) cada termo tem `0` ocorrências; na #51 (`9f21978`) os símbolos listados existem. Portanto qualquer ocorrência depois do merge é resto da #51 ou marcador de conflito.

| Termo | Origem | Destino |
| --- | --- | --- |
| `<<<<<<<`, linha começando com `=======`, `>>>>>>>` | marcador do Git | resolver |
| `meeting-main`, `meeting-support` | ids do shell da #51 | remover |
| `id="entrega"` em `index.html` | seção estática da #51 | remover (a Onda 2 cria `#entrega` em `views.js`) |
| `dom.delivery`, `dom.meetingMain`, `dom.meetingSupport` | `app.js` da #51 (`clearMeetingDom`, erro de `loadMeeting`, `renderCurrentMeeting`) | trocar por `dom.meetingView` |
| `deliveryHead`, `originLabel` | `views.js` da #51 | remover (`meetingHeader` já cobre) |
| `renderMeetingSupport` | `views.js` da #51 | remover (`renderMeetingMain` já cobre) |
| `openPanels`, `data-panel` | `app.js` e `views.js` da #51 | remover |
| `safeReprocessProvider`, `isAsrProviderReady`, `reprocessButtonLabel` | `views.js` da #51 | remover (`safeDefaultReprocessProvider` e `requiresAsrDownload` ficam) |
| `afterprint`, `openedForPrint` | impressão da #51 | remover |
| `cras-atas-shell-v3` | `sw.js` das duas frentes | `v4` |

Comando do Dev e do QA (exit `0` e nenhuma linha antes de `OK`):

```powershell
$t = '<<<<<<<|^=======|>>>>>>>|meeting-main|meeting-support|deliveryHead|originLabel|renderMeetingSupport|openPanels|data-panel|safeReprocessProvider|isAsrProviderReady|reprocessButtonLabel|dom\.delivery|dom\.meetingMain|dom\.meetingSupport|afterprint|openedForPrint|cras-atas-shell-v3'
git grep -nE -e $t -- frontend; if ($LASTEXITCODE -ne 1) { throw 'Sobrou termo da lista D1.3' }
git grep -n 'id=.entrega.' -- frontend/index.html; if ($LASTEXITCODE -ne 1) { throw 'id="entrega" no shell' }
'OK'; exit 0
```

**O que precisa continuar existindo:** `offline-banner`, `btn-retry-connection`, `retryConnection`, `applyConnectivityLock`, `handlePairHashChange`, `hideQr`, `connection-dialog`, `audio-meter`, `audio-silence-alert`, `btn-choose-file` (#51); `renderMeetingMain`, `prepareTranscriptForPrint`, `safeDefaultReprocessProvider`, `requiresAsrDownload`, `editor-sticky-bar`, `meeting-ready-badge` (Onda 2).

Conferir também a olho, porque não há marcador: em `renderDelivery` não pode restar uso de `meeting` sem desestruturar, e `renderProcessingCard` tem **um** "Voltar ao histórico".

#### 4.1.3 Botões que precisam de `dataset: { requiresServer: "" }`

Usar `dataset`, nunca `attrs`: os blocos `attrs` são comparados literalmente nos testes da Onda 2.

| Função em `views.js` | Botões |
| --- | --- |
| `renderHistoryItem` | "Excluir" |
| `renderProcessingCard` | "Processar novamente" (os dois, inclusive o de sem fala), "Processar no modo padrão (já pronto no PC)", "Tentar novamente no modo alternativo", "Excluir definitivamente" |
| Reprocesso | botão de confirmar ("Reprocessar reunião" / "Baixar (~N MB) e reprocessar") |
| Participantes | "Salvar nomes" |
| Opções avançadas | "Gerar ata novamente", "Excluir definitivamente" |
| Editor | "Salvar ata" |
| Barra da ata | "Compartilhar", "Copiar texto", "Baixar arquivo de texto" (via `exportButton`) |
| Sem ata | "Gerar ata" |

**Ficam livres offline:** "Imprimir / PDF", "Editar ata", "Cancelar edição", adicionar e remover itens no editor, "Voltar ao histórico", salvar e descartar gravação local. Depois de cada render da reunião e do Histórico, chamar `applyConnectivityLock()`.

#### 4.1.4 Asserts trocados do D1.4 (lista exaustiva)

| Arquivo e teste | De | Para | Motivo |
| --- | --- | --- | --- |
| `test_fullstack_e2e.py` · `test_fullstack_pwa_ships_mobile_ui` | `shell.index('id="entrega"') < shell.index('id="meeting-support"')` | `views_js.index('id: "entrega"') < views_js.index('"support-section"')`, depois de ler `views_js` | `#entrega` é dinâmico |
| idem | `'class="support-section"'` na lista do shell | sai da lista do shell; `'"support-section"'` entra na lista de `views_js` | idem |
| idem | `"Imprimir ou salvar PDF"` | `"Imprimir / PDF"` | rótulo da Onda 2 |
| idem | `"Baixar ~340 MB e reprocessar"` | `"Baixar (~"` e `"MB) e reprocessar"` | rótulo da Onda 2 |
| idem | `"export function renderMeetingSupport"` | `"export function renderMeetingMain"` | uma só tela |
| `test_fullstack_e2e.py` · `_assert_pwa_ships_engine_ui` | versão da #51 (`"Reprocessar com este motor"` e demais) | versão da Onda 2, com a checagem de `<details>` fechado | Onda 2 prevalece |
| idem | `'const CACHE_NAME = "cras-atas-shell-v3"'` e docstring `v3` | `v4` | cache novo |
| `test_frontend_wave2_safety.py` · `test_service_worker_cache_bumped_to_v3_and_guards_kept` | nome com `v3`, assert `v3`, ausência de `v2` | nome com `v4`, assert `v4`, ausência de `v3` | cache novo |
| `test_frontend_wave2_safety.py` · docstring do módulo | `v3` | `v4` | texto |

Nenhum outro assert muda. São proibidas mudanças em asserts de `#pair=`, `history.replaceState`, ausência de `location.reload`, CORS, rate limiting e exclusão LGPD.

#### 4.1.5 Regressão que o QA roda na `O0`

Cada linha cobre uma fatia das duas frentes. Automático: `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`, com todos os testes abaixo presentes na saída. Navegador: `390x844`, `360x800` e `1280x800`, **perfil limpo** (o Service Worker é *cache-first*), dados fictícios.

| Fatia | Testes que têm de passar | Conferência no navegador |
| --- | --- | --- |
| **H1** (inclui H1-print e H1-mobile) | `test_frontend_wave2_css.py` inteiro | Início da ata e barra de ações na primeira dobra; botões da barra quebram linha em `360x800`; sem rolagem horizontal |
| **H2** | `test_frontend_wave2_safety.py` inteiro; `test_fullstack_cohere_selection_failure_fallback_and_lgpd_delete` | "Opções avançadas" fechadas; reprocesso pré-seleciona modo pronto; excluir cancela e confirma |
| **H3** | `test_frontend_wave2_layout.py` inteiro; `test_fullstack_wave2_meeting_layout_contract_and_api_fields`; `test_fullstack_wave1_contracts_and_no_speech_recovery` | Ata no topo, 3 acordeões fechados, editor com barra fixa, impressão com e sem transcrição |
| **M1** (inclui M1b) | `test_pairing_qr.py`, `test_auth_and_config.py`, `test_health_and_auth_routes.py`; `test_fullstack_pairing_contract_used_by_pwa`; `test_fullstack_pair_ticket_qr_flow_used_by_pwa`; `test_fullstack_cors_opt_in_for_pwa_on_other_origin` | QR aparece e some ao trocar de rota; `#pair=` sai da URL na hora |
| **M2** | `test_api_base_is_configurable_and_mobile_pairing_helpers_are_exported`; `test_recorder_exposes_graceful_web_audio_level_and_silence_meter` | Medidor reage em até 1 s; aviso de silêncio em cerca de 4 s |
| **M3** | `test_cras_tokens_and_print_stylesheet_are_present` | Alvos `>= 44 px`; foco visível nas duas superfícies |
| **M4** | `test_fullstack_pwa_ships_mobile_ui` (com a tabela acima); `test_fullstack_pwa_offline_event_and_pairing_review_fixes` | Parar o backend: banner aparece e ações travam; religar + "Tentar de novo" volta sem reload; ata aberta continua na tela |
| **M5** | sem teste automatizado: `start-local.ps1` sem erro de sintaxe e `-ExposeLan -ExposeTailscale` recusado com a mensagem do script | Abrir com `-ExposeLan` e ver o QR. **Não colar IP nem hostname no PR** |

### 4.2 `B1`: ETA, "não vista" e `/seen`

**`schemas.py`** (tudo aditivo):

```python
class EtaState(StrEnum):
    QUEUED = "queued"
    PREPARING_MODEL = "preparing_model"
    MEASURING = "measuring"
    LEARNING = "learning"
    ESTIMATED = "estimated"
    OVERRUN = "overrun"

class MeetingEtaOut(_Model):
    state: EtaState
    remaining_sec: int | None = None      # só em ESTIMATED, sempre >= 1

class MeetingStatusOut(_Model):           # os 7 campos atuais não mudam
    eta: MeetingEtaOut | None = None

class MeetingSummaryOut(_Model):          # campos atuais não mudam
    result_unseen: bool = False
```

**`services/eta.py`** (puro, sem banco e sem relógio):

```python
MIN_SAMPLES = 2
MAX_SAMPLES = 10
MIN_SAMPLE_DURATION_SEC = 60.0

def compute_eta(
    status: MeetingStatus,
    ratios: Sequence[float],
    duration_sec: float | None,
    elapsed_sec: float,
) -> MeetingEtaOut | None: ...
```

Ordem das regras, a primeira que casar vence:

| Condição | Resultado |
| --- | --- |
| `completed` ou `failed` | `None` |
| `received` | `queued` |
| `preparing_model` | `preparing_model` |
| menos de 2 amostras | `learning` |
| `duration_sec` ausente ou `<= 0` | `measuring` |
| `median(ratios) × duration_sec − elapsed_sec > 0` | `estimated`, `remaining_sec = max(1, ceil(restante))` |
| caso contrário | `overrun` |

**`db.py`:**

- `SCHEMA_SQL`: `result_unseen INTEGER NOT NULL DEFAULT 0` como **última** coluna de `meetings`, depois de `asr_provider`.
- `init_db`: mesmo padrão de `asr_provider` (`PRAGMA table_info` + `ALTER TABLE meetings ADD COLUMN result_unseen INTEGER NOT NULL DEFAULT 0`). Primeiro `asr_provider`, depois `result_unseen`, para a ordem final ser igual à de um banco novo. Sem backfill.
- `update_meeting_status`: status terminal grava `result_unseen = 1` **no mesmo `UPDATE`**.
- `recover_interrupted_jobs`: o `UPDATE` direto para `failed` também grava `1`.
- `prepare_reprocess`: os **dois** `UPDATE` gravam `0`.
- `_meeting_out`: `result_unseen = bool(coluna) and status terminal`.
- `recent_processing_ratios(asr_model: str, *, limit: int = 10, min_duration_sec: float = 60.0) -> list[float]`: jobs `completed`, mesmo `asr_model`, `duration_ms > 0`, `meetings.duration_sec >= min_duration_sec`, mais recentes primeiro; razão = `duration_ms / 1000 / duration_sec`.
- `mark_meeting_seen(meeting_id: str) -> bool`: `False` só se a reunião não existe. **Não altera `updated_at`.**

**`services/worker.py`:**

- Relógio por reunião ativa em memória, protegido por `self._lock`: início (`time.perf_counter`), tempo acumulado em `preparing_model`, `duration_sec` conhecida e `ratios` lidas **uma vez** no início do job. Criado em `_process` depois do `create_job`, descartado no `finally`.
- `duration_sec` inicial vem do `record` (reprocesso já tem) e é atualizada em `_advance(duration_sec=…)`.
- `eta_for(meeting_id: str, status: MeetingStatus) -> MeetingEtaOut | None`: `received` → `queued` mesmo sem relógio; outro estado ativo sem relógio (corrida no fim do job) → `None`.
- `finish_job(..., duration_ms)` passa a receber o tempo **sem** `preparing_model`. Os logs `meeting_processed` e `meeting_failed` mantêm `duration_ms` total e ganham `processing_ms`.
- `processing_eta_learning` uma vez por job com menos de 2 amostras, campos `meeting_id`, `job_id`, `asr_model`.
- **Não segurar `self._lock` durante consulta ao banco.**

**`routes/meetings.py`:**

- `GET /{id}/status`: `status.model_copy(update={"eta": worker.eta_for(...)})`. Sem consulta extra ao banco.
- `POST /{id}/seen` → `204` sem corpo, `no-store`; inexistente → `404` com o envelope atual (`_not_found()`); idempotente; loga `meeting_seen` com `meeting_id` só quando a coluna muda de `1` para `0`.

**`services/export.py` e `services/minutes.py`:** `meeting.model_dump(mode="json", exclude={"result_unseen"})`.

**`logging_utils.py`:** `processing_ms` em `SAFE_FIELDS`.

**Mudanças permitidas em `tests/unit/test_db_and_lgpd.py` (lista exaustiva):**

| Onde | De | Para |
| --- | --- | --- |
| `EXPECTED_COLUMNS["meetings"]` | termina em `asr_provider` | termina em `asr_provider`, `result_unseen` |
| `_legacy_mvp_schema` | remove 1 linha (`asr_provider`) e corrige a vírgula de `updated_at` | remove 2 linhas (`asr_provider`, `result_unseen`), mesma correção de vírgula |
| `test_init_db_migrates_legacy_mvp_database` | `EXPECTED_COLUMNS["meetings"][:-1]` | `[:-2]` |
| testes novos | — | `test_init_db_migrates_wave2_database_adds_result_unseen`; `test_wave2_statements_work_on_migrated_database` |

### 4.3 `B2`: `GET /api/v1/meetings/{id}/audio`

Módulo novo `routes/meeting_audio.py`, `APIRouter(prefix="/api/v1/meetings")`, incluído em `main.py` ao lado dos outros. Importa `NOT_FOUND_MESSAGE` e `ApiError`; **não** edita `routes/meetings.py`.

**Contrato HTTP:**

| Pedido | Status | Cabeçalhos específicos | Corpo |
| --- | --- | --- | --- |
| sem `Range` | `200` | `Content-Length: N` | arquivo |
| `bytes=a-b` (`b` além do fim é cortado), `bytes=a-`, `bytes=-n` | `206` | `Content-Range: bytes a-b/N`, `Content-Length` do intervalo | intervalo |
| `a >= N`, `bytes=-0`, ou arquivo vazio com `Range` | `416` | `Content-Range: bytes */N`, `Content-Length: 0` | vazio |
| sintaxe inválida, `b < a`, outra unidade, vários intervalos, ou `If-Range` presente | `200` | `Content-Length: N` | arquivo |
| reunião inexistente, sem `audio_path`, arquivo ausente, ou caminho fora de `audio_root_dir/<id>` | `404` | envelope `{"error":{"code":"not_found","message":…}}` | JSON |
| sem sessão | `401` | middleware atual | envelope atual |

Em `200`, `206` e `416`: `Content-Type` = `audio_mime` gravado, `Accept-Ranges: bytes`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`, `Content-Disposition: inline` **sem nome**. Nunca `ETag` nem `Last-Modified`.

**Implementação obrigatória: resposta ASGI própria.** Medido no Windows 11 com uvicorn `0.57.0`:

| Alternativa | Excluir durante a leitura (40 MB) | Cliente fecha no meio (100 MB) |
| --- | --- | --- |
| `FileResponse` | **falha** após ~2 s (`PermissionError`), pasta fica no disco | não medido |
| `StreamingResponse` com gerador de blocos | apaga em ~5 ms, mas o servidor registra traceback de `Content-Length` | não medido |
| Resposta própria **sem** escutar desconexão | apaga em ~5 ms, sem traceback | lê 400 de 400 blocos à toa |
| **Resposta própria com escuta de `http.disconnect`** | apaga em ~5 ms, sem traceback | lê 1 de 400 blocos |

```python
class AudioBlockResponse(Response):
    async def __call__(self, scope, receive, send):
        async with anyio.create_task_group() as tg:
            async def watch():
                while (await receive())["type"] != "http.disconnect":
                    pass
                tg.cancel_scope.cancel()
            tg.start_soon(watch)
            await self._send_blocks(send)   # abrir -> seek -> ler -> fechar, 1 bloco por vez
            tg.cancel_scope.cancel()
```

- Bloco de 256 KiB, lido em `run_in_threadpool`. **Nenhum handle aberto durante `await send(...)`.**
- Arquivo sumiu ou veio vazio no meio: retornar sem o último corpo. O uvicorn escreve uma linha genérica, sem caminho nem id.
- Caminho: `Path(audio_path).resolve()` precisa estar dentro de `(audio_root_dir / meeting_id.lower()).resolve()`.
- **Log:** `meeting_audio_opened` só quando a resposta `200`/`206` começa no byte 0 (`meeting_id`, `status_code`); `meeting_audio_unavailable` no `404` por arquivo ausente ou fora da pasta (`meeting_id`). Nenhum evento para intervalos que começam depois do byte 0. Nunca caminho, nome de arquivo, token ou cabeçalho `Range`.

### 4.4 `F1`: captação, importar, offline, foco e pendência do PR #80

1. **#34 (`index.html`, `app.js`):** em `#captacao`, `<button type="button" id="btn-import-audio" class="capture-action btn-primary">Importar áudio</button>` **antes** de `#btn-record`. O clique chama `dom.importFile.click()` direto, sem `await` antes (o navegador exige o mesmo gesto). No `change` com arquivo, foco em `#importar`. `#btn-record` vira contornado, mantém o aviso de tela aberta. `updateRecorderUi`: `btnImportAudio.hidden = capturing || stopping`. O seletor funciona offline; "Enviar arquivo" continua travado.
2. **CA-39.3:** `#audio-meter-unavailable` com `role="status"`: "Medidor de nível indisponível neste navegador. A gravação continua normalmente." Aparece no lugar de `#audio-meter-wrap` quando `renderAudioLevel` recebe nível não suportado. Sem `console.error`.
3. **CA-41.2:** `syncImportLock` desabilita "Enviar arquivo" quando não há arquivo **ou** quando está offline; sem arquivo, `aria-describedby="import-file-name"`. Reavaliar ao escolher, trocar, remover e depois do envio.
4. **CA-43.1:** texto **visível** `.offline-action-hint` ("Conecte ao PC local para gravar ou enviar" na captação; "Conecte ao PC local para usar esta ação." nos demais) junto de cada grupo: captação, importar, reenvio, Histórico, processamento, barra da ata, editor, participantes e opções avançadas. Cada botão travado aponta para o texto do próprio grupo por `aria-describedby`. `#btn-retry-upload` e `#consent-start` passam a travar quando o PC cai, inclusive com o diálogo aberto.
5. **CA-40.1 (`app.css`):** `.offline-banner :focus-visible` no grupo de superfície clara. Conferir `.skip-link` sobre o cabeçalho escuro. **Manter a regra base `:focus-visible` literal**: há teste e verificador estático.
6. **CA-P80 (`app.js`, `syncAsrSelect`):** a abertura automática acontece uma vez por ciclo do formulário, no primeiro `/health` com sucesso. Manter literal a condição travada pelo teste da Onda 2 e envolvê-la:

```js
if (reset) {
  delete select.dataset.userChoice;
  if (details) { details.open = false; delete details.dataset.autoOpenDone; }
}
// ... rótulos e dica como hoje ...
if (state.health && details && !details.dataset.autoOpenDone) {
  details.dataset.autoOpenDone = "true";
  if (details && !select.dataset.userChoice && views.requiresAsrDownload(select.value, state.health)) {
    details.open = true;
  }
}
```

Os testes da Onda 2 passam **sem edição** nesta fatia. O trecho acima foi aplicado em worktree descartável e `test_frontend_wave2_layout.py` + `test_frontend_wave2_safety.py` passaram (33 testes).

### 4.5 `F2`: ETA na tela, aviso e destaque

**`api.js`:** `export function markMeetingSeen(meetingId, { signal } = {})` → `POST /api/v1/meetings/{id}/seen`.

**`views.js`:** `export function etaText(eta)`:

| `eta` | Texto |
| --- | --- |
| `null` ou ausente | `""` (linha escondida) |
| `queued` | "Na fila. A estimativa aparece quando o processamento começar." |
| `preparing_model` | `""` (o texto atual `PREPARING_MODEL_HINT` já aparece) |
| `measuring` | "Calculando a estimativa…" |
| `learning` | "Ainda sem estimativa neste PC. Ela aparece depois das primeiras reuniões." |
| `estimated`, `>= 61 s` | `` `Faltam cerca de ${Math.ceil(s / 60)} min` `` |
| `estimated`, 30 a 60 s | "Falta cerca de 1 min" |
| `estimated`, `< 30 s` | "Terminando" |
| `overrun` | "Está demorando mais que o previsto. O processamento continua." |
| estado desconhecido | `""` |

- `renderProcessingCard` cria `<p id="processing-eta" class="processing-eta">`; `updateProcessingCard` só troca `textContent`. O anúncio ao leitor de tela usa o `announce()` existente e só quando `eta.state` muda.
- `renderHistoryItem`: com `result_unseen === true`, selo textual "Ata pronta · nova" (`completed`) ou "Falhou · nova" (`failed`), classe `history-item-unseen`. Sem `btn-primary` no item.

**`app.js`:**

- **Vista:** depois de renderizar uma reunião terminal com `result_unseen`, chamar `markMeetingSeen(id)` se `document.visibilityState === "visible"`; se não, no próximo `visibilitychange`. Falha ou `404` é ignorada em silêncio e não vira erro na tela.
- **Observador:** `startFinishWatcher()` / `stopFinishWatcher()`. Consulta a lista a cada 10 s só com reunião ativa conhecida e fora da tela da própria reunião; para quando não há ativas, offline, sem sessão ou em `purgeAllState`; refaz a checagem em `visibilitychange`. Guarda ids **só em memória**.
- **Transição para terminal:** `announce()`, atualização do Histórico e notificação se permitida. Um `Set` em memória evita aviso repetido.
- **Notificação:** botão "Avisar quando terminar" no card, só se `"Notification" in window`, `window.isSecureContext`, `navigator.serviceWorker` e `Notification.permission === "default"`. `Notification.requestPermission()` só dentro desse clique. Envio por `registration.showNotification(texto, { tag: "reuniao-" + id, data: { id } })` dentro de `try/catch`. Texto ao lado: "Funciona com o Cras Atas aberto. No iPhone, só com o app instalado na Tela de Início."
- **Conteúdo:** `Ata pronta: reunião de 22/12 às 10:00` ou `Falha no processamento: reunião de 22/12 às 10:00`. Data e hora locais de `created_at`. **Nunca o título.**

**Toque na notificação (`sw.js` e `app.js`):** texto alinhado ao que foi entregue nos PRs #96 e #97. O Service Worker nunca chama `navigate()` na janela aberta, porque isso recarrega a página e perde a ata em edição, a gravação e o envio pendente.

- **`sw.js`, ouvinte `notificationclick`:** fecha a notificação e valida o id com expressão de UUID. Id inválido leva ao Histórico (`#/historico`).
  - **Com janela do app aberta:** foca a janela e envia `{ type: "open-meeting", id }` por `postMessage`, com um `MessageChannel` para a confirmação (`id: null` se inválido). Falha no foco não impede o envio.
  - **Sem janela aberta:** `openWindow` em `/#/reuniao/<id>`, ou em `/#/historico` se o id for inválido.
- **`app.js`, `bindOpenMeetingMessages()`:** ligado antes do primeiro `await` do `init`. Valida o id de novo com a mesma expressão, responde `open-meeting-ack` e troca só o hash. Se a página já está na rota, não faz nada e a edição continua aberta. Se está em outra tela, vale o mesmo que um link do menu: sair de outra reunião fecha a edição dela.
- **Sem confirmação em 3 s (`OPEN_MEETING_ACK_MS`):** o Service Worker só para de esperar. A janela fica como está e a mensagem é tratada quando a página voltar a rodar. Uma página antiga, sem o ouvinte, só recebe o foco.
- Guardas de `/api/` e de não-GET intactas; `CACHE_NAME` continua `v4`.

**Tolerância obrigatória:** `eta` ausente, `result_unseen` ausente e `/seen` com `404` não geram erro. É o que permite reverter `B1` sem reverter `F2`.

### 4.6 `P1`: módulo `frontend/js/player.js`

```js
import { el, formatClock } from "./views.js";

export function spokenClock(seconds) {}   // 65 -> "1 min 05 s"

export function createMeetingPlayer({ audioUrl, crossOrigin, onMediaError }) {
  return {
    element,                        // <section class="audio-player screen-only" aria-label="Áudio da reunião">
    load(meetingId, durationSec),   // guarda dados, não baixa nada
    playFrom(seconds),              // posiciona e toca, no mesmo gesto
    toggle(),
    stop(),                         // pause(), removeAttribute("src"), load(); volta a 00:00
    setDisabled(disabled, hintId),
    showError(message),             // mostra texto + "Tentar de novo"
  };
}
```

- `audioUrl(meetingId)`, `crossOrigin()` e `onMediaError(meetingId)` são **injetados**. O módulo não importa `api.js` nem `app.js`.
- O `<audio>` é criado com `new Audio()` e **nunca entra no DOM**: `renderCurrentMeeting` recria a tela ao renomear, e tirar um `<audio>` do DOM pausa a reprodução. Só `element` é reanexado.
- `preload="none"`. `src` só é definido no primeiro tocar ou `playFrom`. `crossOrigin = "use-credentials"` só se `crossOrigin()` for verdadeiro, antes do `src`.
- Duração total vem de `durationSec`; **ignorar `audio.duration`** (é `Infinity` em `webm` gravado no navegador).
- `playFrom` antes dos metadados: guardar a posição e aplicá-la em `loadedmetadata`.
- `role="slider"`, `tabindex="0"`, `aria-valuemin/max/now` em segundos, `aria-valuetext` "1 min 05 s de 12 min"; setas ±5 s, `PageUp/PageDown` ±30 s, `Home/End`. Botão "Tocar"/"Pausar" com alvo `>= 44 px`.
- `play()` rejeitado: `AbortError` é ignorado; outro erro chama `onMediaError`.
- Zero `innerHTML`, zero estilo inline. O arquivo só entra no `APP_SHELL` na `F3`; até lá ninguém o importa.

### 4.7 `E1`: ciclo HTTP real e privacidade

- `test_fullstack_e2e.py` ganha `test_fullstack_wave3_eta_unseen_seen_and_audio` e `test_fullstack_wave3_delete_while_audio_is_streaming`, com `live_server_factory`, pareamento por cookie e motores *scripted*. Semear 2 jobs concluídos com reunião `>= 60 s` para provar `estimated`. Nenhum teste existente é editado.
- `Docs/PRIVACY.md`: o áudio é tocado direto do PC, só com sessão, sem cópia nem cache; a notificação mostra data e hora, não o título, e só existe se a pessoa pedir; limites do aviso (app fechado, iPhone só instalado na Tela de Início 16.4+, HTTP na rede local não tem notificação).

### 4.8 `F3`: player na ata, tempos e evidências

- **`api.js`:** `export function meetingAudioUrl(meetingId)`, com o mesmo `buildUrl` das outras rotas. Sem token na URL.
- **Sem mudar assinaturas travadas pelos testes da Onda 2.** `views.js` só cria botões com `dataset: { playFrom: String(start_sec), segmentAnchor: "trecho-3" }` e um `<div id="audio-player-slot">` no topo de `#apoio-transcricao`. `app.js` tem **um** ouvinte de clique em `dom.meetingView` para `[data-play-from]` e põe `player.element` no slot depois de cada render. `minutesArticle(detail)` e `transcriptSection(detail.segments, detail.speakers, { includeTranscript })` ficam como estão.
- **Transcrição:** o `mm:ss` inicial vira `<button class="time-link">` com nome acessível "Ouvir a partir de 01:05"; some "trecho N"; título "Transcrição completa (12 falas)" / "(1 fala)". Ids `trecho-${seq_index + 1}` ficam como âncora.
- **Evidências:** "(trecho 3)" vira "em 01:05". Clique: abre `#apoio-transcricao`, foca a fala e toca. Fala inexistente: sem botão, como hoje.
- **Impressão (`print.css`):** `button` já é escondido no PDF, então cada botão de tempo tem um `<span class="print-only">` com o mesmo tempo. O player não imprime.
- **Offline:** `player.setDisabled(true, …)` com o texto da `F1`.
- **Erro (`onMediaError`):** chamar `GET /{id}/status`. `401` → fluxo de pareamento; falha de rede → banner offline; outro caso → "Não foi possível abrir o áudio desta reunião. A transcrição e a ata continuam disponíveis." + "Tentar de novo".
- **Parar antes de tudo que apaga ou sai:** `player.stop()` **antes** do `DELETE` em `handleDelete`, e em `leaveMeeting`, `purgeMeetingState`, `purgeAllState`, desconectar e reprocessar.
- **`sw.js`:** `/js/player.js` no `APP_SHELL`; `CACHE_NAME` continua `v4`.

**Mudança permitida em `test_frontend_wave2_layout.py` (exaustiva):** em `test_render_meeting_main_puts_minutes_first_then_three_closed_accordions`, o literal `"trecho" : "trechos"` vira `"fala" : "falas"`. Nada mais.

---

## 5. Testes que provam

Bateria comum a **toda** fatia (tudo com exit `0`):

```powershell
uv run ruff check backend tests
uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
git diff --check origin/sandbox/confianca-e-ergonomia-ui...HEAD
```

O repositório não tem Node: teste unitário de frontend lê o código-fonte. Por isso todo CA de tela tem **também** um passo no navegador (`openbot_browser`, perfil limpo, dados fictícios) registrado pelo QA no PR.

### 5.1 Backend

| RF / CA | Teste | Comando | Resultado esperado |
| --- | --- | --- | --- |
| RF-06 / CA-31.1, CA-31.2 | `test_eta_and_unseen.py`: `test_compute_eta_state_table` (todas as linhas de §4.2); `test_ratios_use_last_ten_completed_jobs_of_same_model`; `test_longer_audio_and_other_model_change_the_estimate`; `test_preparing_model_time_is_not_counted` | `uv run pytest tests/unit/test_eta_and_unseen.py -v` | Exit 0; com menos de 2 amostras nunca há número; áudio 2× maior dá total 2× maior |
| RF-06 / contrato | `test_status_keeps_seven_fields_and_adds_eta`; `test_status_with_500_jobs_stays_light` (mediana de 50 chamadas; limite do teste 100 ms, meta da spec 20 ms informada pelo QA) | idem | Exit 0; `/health` continua com 11 campos |
| RF-07 / CA-31.4, CA-31.5 | `test_result_unseen_set_when_completed_failed_or_recovered`; `test_reprocess_clears_result_unseen`; `test_seen_is_idempotent_204_no_store_and_404`; `test_seen_requires_session` | idem | Exit 0; sem sessão → `401` |
| Correção 4 | `test_json_export_and_llm_context_do_not_carry_result_unseen` | idem | Exit 0; export igual ao de hoje |
| Observabilidade | `test_finished_logs_have_total_and_processing_ms`; `test_eta_learning_is_logged_once_without_pii` | idem | Exit 0 |
| Migração | `test_db_and_lgpd.py`: `test_init_db_migrates_legacy_mvp_database`; `test_init_db_migrates_wave2_database_adds_result_unseen` (banco da Onda 2 com reuniões e jobs, `init_db` duas vezes) | `uv run pytest tests/unit/test_db_and_lgpd.py -v` | Exit 0; dados preservados, coluna por último, valor `0`, `PRAGMA integrity_check` = `ok` |
| Código anterior abre o banco migrado | `test_wave2_statements_work_on_migrated_database` (os `INSERT`/`UPDATE` literais da Onda 2) **e** prova do QA com o código real (§5.3) | idem + §5.3 | Exit 0 nos dois |
| RF-09 / CA-46.1 `Range` | `test_meeting_audio.py`: `test_full_file_200_and_headers`; `test_valid_ranges_206` (`0-0`, `a-b`, `a-`, `-n`, `b` além do fim); `test_range_outside_file_416`; `test_invalid_multi_or_if_range_returns_full_200` | `uv run pytest tests/unit/test_meeting_audio.py -v` | Exit 0; bytes idênticos aos do arquivo; sem `ETag`/`Last-Modified`/nome de arquivo |
| RF-09 / autenticação | `test_audio_without_session_is_401`; `test_audio_works_with_cookie_and_with_header`; `test_audio_allows_only_listed_cors_origin` | idem | Exit 0; `401` sem bytes de áudio |
| RF-09 / CA-46.4 | `test_audio_404_when_missing_or_outside_folder` | idem | Exit 0; envelope `not_found`, sem caminho na resposta |
| RF-09 / log | `test_logs_have_no_path_token_or_per_range_event`: `bytes=0-`, meio e fim, com captura de `cras_atas` e `uvicorn` | idem | Exit 0; **um** `meeting_audio_opened`; nenhum registro para os outros intervalos; nenhum caminho, nome de arquivo ou token |
| RF-09 / LGPD Windows | `test_hard_delete_while_audio_is_being_read`: uvicorn real em porta efêmera, arquivo de 40 MB, cliente lê um pedaço e para, `DELETE` em seguida | idem | Exit 0 no Windows; `DELETE` com sucesso, pasta do áudio **não existe**, sem `deleted_audio_cleanup_pending`, sem traceback |
| RF-09 / desconexão | `test_client_disconnect_stops_reading`: uvicorn real, contador de blocos | idem | Exit 0; menos de 10% dos blocos lidos |
| RF-06, RF-07, RF-09 ponta a ponta | `test_fullstack_wave3_eta_unseen_seen_and_audio`; `test_fullstack_wave3_delete_while_audio_is_streaming` | `uv run pytest tests/integration/test_fullstack_e2e.py -k wave3 -v` | Exit 0 |

### 5.2 Frontend

| RF / CA | Teste unitário | Passo no navegador (G4) | Resultado esperado |
| --- | --- | --- | --- |
| RF-01, RF-12 / CA-43.4 | `test_frontend_wave3_integration.py`: `test_no_conflict_marker_or_orphan_symbol_left`; `test_server_buttons_are_marked_and_local_ones_are_free`; `test_shell_ids_are_unique`; `test_hashchange_and_beforeprint_coexist` | §4.1.5 | Exit 0; um só banner e um só diálogo de conexão |
| CA-39.1, CA-39.2 | `test_recorder_exposes_graceful_web_audio_level_and_silence_meter` | Gravar com entrada de áudio falsa do navegador; depois em silêncio | Medidor reage em até 1 s; aviso em cerca de 4 s e some com som |
| CA-39.3 | `test_frontend_wave3_capture.py`: `test_meter_unavailable_message_is_visible_text` | Apagar `AudioContext` e `webkitAudioContext` antes de carregar; gravar | Texto visível, gravação segue, console sem erro |
| CA-39.4 | `test_import_is_hidden_while_recording` | Gravar e pausar | "Encerrar e enviar" é o único primário cheio |
| CA-43.1 | `test_offline_hints_are_visible_and_linked`; `test_consent_start_and_retry_upload_lock_offline` | Parar o backend em cada tela e com o diálogo de consentimento aberto | Todos os botões de §4.1.3 e `#btn-record`, "Enviar arquivo", `#btn-retry-upload`, `#consent-start` com `disabled` e texto visível |
| CA-43.2, CA-43.3 | `test_fullstack_pwa_offline_event_and_pairing_review_fixes` | Religar e "Tentar de novo"; antes disso salvar e descartar gravação local | Volta sem reload; ações locais funcionam |
| CA-34.1, CA-34.2, CA-34.3 | `test_import_is_first_and_primary_and_record_is_outlined`; `test_import_click_opens_picker_in_same_gesture` | Tela inicial em `390x844` e `1280x800`; importar um arquivo contando cliques | Importar é o maior destaque; aviso de gravação visível; mesmos cliques de hoje |
| CA-40.1, CA-40.2 | `test_offline_banner_focus_uses_light_surface_color` | Tab por toda a tela inicial, com e sem banner; medir contraste e `.check-row` | Contraste `>= 3:1`; alvo `>= 44 px` em `390x844` e `360x800` |
| CA-41.1, CA-41.2, CA-41.3 | `test_submit_is_disabled_without_file_and_explains` | Escolher, trocar, remover por teclado | "Enviar arquivo" indisponível sem arquivo; nenhum texto em inglês |
| CA-P80.1, CA-P80.2, CA-P80.3 | `test_advanced_options_auto_open_once_per_form_cycle`; `test_preselected_mode_not_ready_opens_advanced_options` (Onda 2, sem edição) | Motor padrão sem modelo: abre 1 vez; fechar, trocar de aba e voltar 3 vezes | Continua fechado; depois de um envio, novo ciclo |
| CA-31.1, CA-31.2 | `test_frontend_wave3_progress.py`: `test_eta_text_covers_every_state`; `test_missing_eta_is_tolerated`; `test_eta_is_announced_only_on_state_change` | Processar com 0 e com 2 amostras no histórico | Texto explícito sem número; depois número que diminui |
| CA-31.3 | `test_permission_is_requested_only_on_click`; `test_notification_denied_or_unsupported_is_silent`; `test_notification_body_has_no_title`; `test_notification_click_opens_meeting` | Três rodadas: `granted`, `denied`, e `Notification` removido antes da carga | `granted`: aviso com data e hora; `denied` e sem suporte: botão some, nada é pedido, fluxo termina igual, console limpo |
| CA-31.4, CA-31.5 | `test_history_unseen_badges_are_textual`; `test_seen_is_sent_only_when_visible_and_ignores_404`; `test_watcher_runs_only_with_active_meetings`; `test_no_meeting_data_in_local_storage` | Concluir uma e falhar outra fora da tela; abrir cada uma; recarregar | "Ata pronta · nova" e "Falhou · nova" até abrir; não voltam |
| CA-46.1 | `test_frontend_wave3_player.py`: `test_player_uses_backend_duration_and_no_preload`; `test_player_slider_is_accessible`; `test_player_stop_releases_the_source` | Abrir reunião concluída, tocar, pausar, arrastar, usar setas | Nada baixado antes de tocar; posição e duração corretas |
| CA-46.2 | `test_frontend_wave3_transcript.py`: `test_segment_times_are_buttons_with_accessible_name`; `test_single_delegated_click_listener` | Tocar em 3 tempos (início, meio, fim) e numa evidência da ata | Toca a partir do tempo, erro máximo de 1 s |
| CA-46.3 | `test_no_visible_trecho_label_and_natural_count`; `test_print_keeps_times_as_text` | Ver lista, título e PDF | Sem "trecho N"; tempos no PDF; exportação idêntica |
| CA-46.4 | `test_media_error_checks_status_before_message`; `test_player_stops_before_delete_and_route_change` | Apagar o arquivo no disco e tocar; expirar a sessão e tocar; excluir com o áudio tocando | Mensagem certa em cada caso; ata utilizável; pasta some |

### 5.3 Prova do QA: código da Onda 2 abrindo banco migrado

Rodada neste G3 com o código real de `7b987ec` e a coluna criada à mão: `init_db` duas vezes, listar, status, criar, detalhar, concluir, reprocessar, recuperar e excluir passaram; `integrity_check` = `ok`. O QA repete na `B1` com o banco criado pela própria fatia. O script `abre-banco-anterior.py` fica fora do repositório:

```python
import sqlite3
import sys
from pathlib import Path

from cras_atas.db import Database
from cras_atas.schemas import MeetingSourceType, MeetingStatus

path, mode = Path(sys.argv[1]), sys.argv[2]
ID = "00000000-0000-4000-8000-00000000000"
db = Database(path)
db.init_db()
db.init_db()


def create(n: int) -> None:
    db.create_meeting(
        meeting_id=f"{ID}{n}", title=f"Reuniao ficticia {n}",
        source_type=MeetingSourceType.UPLOAD, audio_path="x.webm", audio_mime="audio/webm",
        audio_bytes=10, consent_confirmed_at=None, expected_speakers=None,
    )


if mode == "novo":
    create(1)
    db.update_meeting_status(f"{ID}1", MeetingStatus.COMPLETED, 100, duration_sec=60.0)
else:
    assert db.get_meeting_status(f"{ID}1").status == MeetingStatus.COMPLETED
    create(2)
    db.update_meeting_status(f"{ID}2", MeetingStatus.COMPLETED, 100, duration_sec=60.0)
    assert db.prepare_reprocess(f"{ID}1").status == MeetingStatus.RECEIVED
    db.recover_interrupted_jobs()
    db.delete_meeting_hard(f"{ID}1")
    assert db.list_meetings().total == 1
conn = sqlite3.connect(path)
assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
columns = [row[1] for row in conn.execute("PRAGMA table_info(meetings)")]
assert columns[-1] == "result_unseen", columns
print("PASS", mode)
```

```powershell
# na worktree da B1, com um banco temporário
uv run python C:\caminho\abre-banco-anterior.py C:\caminho\onda3.sqlite3 novo
git worktree add --detach ..\onda2-check 7b987ec18fea0a95d7ad2fcf135db3b25bb7732a
Push-Location ..\onda2-check; uv run python C:\caminho\abre-banco-anterior.py C:\caminho\onda3.sqlite3 anterior; Pop-Location
git worktree remove --force ..\onda2-check
```

Esperado: `PASS novo` e `PASS anterior`.

### 5.4 Só em aparelho real: verificação manual de André no G5

**Não bloqueia o G4.** O QA entrega o G4 com o que é possível em navegador de desktop e marca estes itens como pendentes no pacote do G5. O mesmo texto está na spec (Ponto de atenção 4) e na ADR-0010.

| # | O que fazer no iPhone | Esperado | Se falhar |
| --- | --- | --- | --- |
| **MV-1** | Gravar uma reunião curta no Chrome do PC (`webm/opus`); no iPhone, pela URL HTTPS de mesma origem, abrir a reunião e tocar | O áudio toca | A tela mostra o erro recuperável; ata e transcrição funcionam. Vira issue; não há conversão nesta onda |
| **MV-2** | Na mesma reunião, tocar num tempo do meio e num do fim | Toca a partir dali | Idem |
| **MV-3** | Instalar na Tela de Início (iOS 16.4+), pedir "Avisar quando terminar", permitir e sair da tela da reunião com o app aberto | Notificação com data e hora, sem título; tocar nela abre a reunião | O destaque no Histórico continua valendo. Vira issue |

Usar áudio fictício. Não colar IP, hostname ou captura com dado real no PR.

### 5.5 Conferência do plano

`spec-kit.yaml` carrega como YAML válido; nenhum arquivo repetido na mesma leva; toda CA do intent aparece em `covers_cas` de pelo menos uma fatia; toda dependência aponta para leva anterior. Verificado por script antes do commit deste PR.

---

## 6. Riscos, mitigações e alternativas não escolhidas

**Passo mais arriscado:** a `O0`. São duas versões da mesma tela em `views.js` (~440 linhas em conflito) e restos sem marcador que só quebram em runtime.

| Risco | Severidade | Fatia | Mitigação |
| --- | --- | --- | --- |
| Resto da #51 sem marcador de conflito | Alta | O0 | Lista §4.1.2 com comando, teste novo e regressão das duas frentes |
| Afrouxar teste para o merge passar | Alta | O0, B1, F3 | Listas exaustivas (§4.1.4, §4.2, §4.8). Revisor confere pelo diff dos arquivos de teste |
| Áudio aberto impede a exclusão LGPD no Windows | Alta | B2, F3 | Bloco sem handle aberto, teste com uvicorn real, cliente para o player antes do `DELETE` |
| Caminho, token ou padrão de escuta em log | Alta | B2 | Só um evento por abertura no byte 0; teste captura os loggers |
| Service Worker *cache-first* mostra versão velha a quem testou a fatia anterior | Média | F1, P1 | QA usa perfil limpo a cada fatia. Para o usuário final, `v3` → `v4` troca tudo |
| Jobs antigos do modo alternativo incluem o download no tempo | Baixa | B1 | Mediana e janela de 10; normaliza sozinho depois de algumas reuniões |
| Navegador reduz timers em aba de fundo | Baixa | F2 | Nova checagem ao voltar; destaque no Histórico sempre |
| #51 recebe código novo depois da O0 | Média | todas | Novo merge `--no-ff` com a mesma regra por área, nunca durante uma leva aberta |
| Promoção fora de ordem | Alta | G5 | Onda 3 só vai à `main` depois da Onda 2 e junto com a #51 ou depois dela |

**Alternativas não escolhidas:**

- *`B1` e `B2` numa fatia só:* junta migração e dado sensível na mesma revisão e tira o paralelismo.
- *Rota de áudio dentro de `routes/meetings.py`:* `B1` e `B2` disputariam o arquivo.
- *Player junto da `F3`:* a leva final ficaria com o dobro do tamanho. O módulo isolado pode ser revisado sozinho.
- *Passar `onPlayFrom` por parâmetro em `minutesArticle` e `transcriptSection`:* muda assinaturas travadas por testes da Onda 2. O ouvinte único em `dom.meetingView` evita isso.
- *Trocar o Service Worker para rede primeiro:* resolveria o cache velho nos testes, mas muda o comportamento offline fora do escopo.
- *Resolver a integração por bloco, ou rebase da #51:* ver ADR-0009.
- *`DROP COLUMN` no rollback:* reescreve a tabela de reuniões sem ganho (§7.3).

---

## 7. Rollback

Todas as fatias entram por merge commit, então o rollback exige `-m 1`: sem isso o Git recusa (`is a merge but no -m option was given`). Comandos ensaiados em worktree descartável com 8 merges simulados, um por fatia, tocando exatamente os arquivos do `spec-kit.yaml`.

Preparação, sempre em branch nova e PR (`revert/<fatia>`):

```powershell
git fetch origin; git switch -c revert/onda3-<fatia> origin/sandbox/confianca-e-ergonomia-ui
```

### 7.1 Por fatia

| Fatia | Comando | Precisa sair antes | Efeito |
| --- | --- | --- | --- |
| **F3** | `git revert -m 1 --no-edit <merge F3>` | — | Volta a tela sem player. A rota de áudio fica, sem uso |
| **E1** | `git revert -m 1 --no-edit <merge E1>` | — | Saem testes e texto de privacidade. Reverter junto com `B1` ou `B2` |
| **P1** | `git revert -m 1 --no-edit <merge F3> <merge P1>` | F3 | `F3` importa `player.js` |
| **F2** | `git revert -m 1 --no-edit <merge F3> <merge F2>` | F3 | Volta a tela sem ETA nem destaque |
| **B2** | `git revert -m 1 --no-edit <merge F3> <merge E1> <merge B2>` | F3, E1 | Sem rota de áudio. Em emergência, reverter só `E1` e `B2`: o player mostra o erro recuperável |
| **B1** | `git revert -m 1 --no-edit <merge E1> <merge B1>` | E1 | `F2` esconde ETA e destaque sozinha. Banco: §7.3 |
| **F1** | `git revert -m 1 --no-edit <merge F3> <merge F2> <merge F1>` | F3, F2 | Mesmos arquivos em sequência |
| **O0** | todas, §7.2 | todas | Tira a #51 da onda |

Fatia mais nova sempre primeiro na linha de comando. Se uma fatia recebeu PR de correção depois do merge, o merge da correção entra **antes** do dela no comando. Depois do revert, rodar a bateria da §5.

### 7.2 Onda inteira, em um comando

```powershell
git revert -m 1 --no-edit <F3> <E1> <P1> <F2> <F1> <B2> <B1> <O0>
```

Ordem inversa da de merge. No ensaio: exit `0` e árvore final **idêntica** à base.

**Para reintegrar a #51 depois:** repetir `git merge origin/sandbox/acesso-mobile` responde `Already up to date` e **não traz nada de volta**, porque o histórico continua lá. O caminho é reverter o revert: `git revert --no-edit <commit do revert da O0>`. Aqui não vai `-m 1`: é o commit de revert, não o merge do PR dele. Ensaiado: a árvore volta igual.

### 7.3 O que acontece com `result_unseen`

- **A coluna fica no banco.** Reverter `B1` tira o código, não o dado. Não rodar `DROP COLUMN`.
- O código anterior abre o banco normalmente: os `INSERT` têm colunas nomeadas e a coluna tem `DEFAULT 0` (provado em §5.3).
- Reuniões concluídas com o código antigo não são marcadas.
- Se a Onda 3 voltar, `init_db` encontra a coluna e não altera nada. No pior caso, uma reunião que estava "nova" aparece assim mais uma vez, até ser aberta.
- Não é dado pessoal e some junto com a reunião na exclusão definitiva.
- `processing_jobs.duration_ms` gravado sem o download continua válido; o código anterior só grava esse campo, não lê.

### 7.4 Cache do navegador

- Onda inteira (`v4` → `v3`): o `sw.js` muda e o navegador apaga o `v4` no `activate`.
- `F3` ou `F2`: o revert muda o `sw.js`, o que já força a atualização dos arquivos.
- **Revert que não toca o `sw.js` (`F1` isolada, `P1`) depois do G5:** subir `CACHE_NAME` para `cras-atas-shell-v5` no mesmo PR, com os dois testes de cache. Sem isso o navegador continua com o arquivo antigo.
