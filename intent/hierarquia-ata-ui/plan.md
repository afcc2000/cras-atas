# Plano de Implementação (G3): Onda 2 — Hierarquia da Ata na UI, Padrões Seguros e Linguagem sem Jargão (`hierarquia-ata-ui`)

- **Slug:** `hierarquia-ata-ui`
- **Issue viva:** [#69](https://github.com/afcc2000/cras-atas/issues/69) (`Refs #38, #45, #47, #42, #44, #29`)
- **Base aprovada (G2):** `sandbox/hierarquia-ata-ui` · SHA `9081f89aab66275c7079fe8fccc8eb4e0f1c665e` (PR #71 mergeado)
- **Artefatos vinculantes:** [`intent.md`](intent.md), [`spec.md`](spec.md), [`spec-kit.yaml`](spec-kit.yaml), [ADR-0001](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md), [ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md), [ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md)
- **Risco:** `baixo` (`risk:low`) · **Esforço:** `2` · **WSJF:** `6.50` · **Zero alteração em `backend/`, zero migração SQLite e zero novas dependências** (`pyproject.toml` e `uv.lock` permanecem **inalterados**)
- **Data:** 2026-12-22 · **Autor:** Arquiteto (Gate G3)
- **Revisão:** G3 rev. 2 (2026-12-22, base `7c67e027`): inclui `tests/unit/test_frontend_wave2_safety.py` nos arquivos da `H3` e fixa as 2 únicas alterações permitidas nele (§4.4). Escopo funcional, `spec.md`, `H1` e `H2` inalterados.

> **Corte explícito de escopo:** Entra exclusivamente a Onda 2 (`#38`, `#45`, `#47`, `#42`, `#44` e o corte de `#29` para ocultar jargão técnico de motores ASR em opções avançadas recolhidas). **Fora de escopo:** demo interativa em 1 clique (`#29`), `#27`, `#35`, `#36` (além do título), `#37`, `#48`, `#51` (`acesso-mobile`, conduzida em `sandbox/acesso-mobile`) e itens da Onda 3 (`#31`, `#34`, `#39`, `#40`, `#41`, `#43`, `#46`). Os nomes de classes CSS semânticos abaixo apenas preservam alinhamento preventivo para facilitar um merge futuro no G5, sem incorporar nada de `#51` nesta onda.

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia(s) | Responsabilidade resumida |
| --- | --- | --- | --- |
| `frontend/css/app.css` | alterado | `H1` | Adiciona estilos semânticos Cras da Onda 2 (`.meeting-ready-badge`, `.meeting-meta-compact`, `.delivery-actions-bar`, `.btn-primary-mobile`, `.btn-primary-desktop-fallback`, `.support-section`, `.support-card`, `.editor-sticky-bar`, `.minutes-editor` + `scroll-margin-bottom: 6.5rem`, `.btn-tertiary-danger`, `.danger-footer`, `.advanced-options`, `.print-only`) respeitando WCAG 2.2 AA e tokens de *"O Amanhecer do Corvo"* |
| `frontend/css/print.css` | alterado | `H1` | Suporta `.print-only` (`display: block !important`), oculta `.delivery-actions-bar`, `.editor-sticky-bar`, `.danger-footer`, `.advanced-options`, `.support-card.print-exclude`, `.support-card:not(#apoio-transcricao)` e `.support-card > summary`, e garante impressão limpa de `#apoio-transcricao:not(.print-exclude)` sem hack de flexbox `order` |
| `tests/unit/test_frontend_wave2_css.py` | novo | `H1` | Valida contratos CSS/print da Onda 2 (classes semânticas, tokens Cras preservados, `position: sticky`, `scroll-margin-bottom: 6.5rem`, `.btn-tertiary-danger`, `.print-only`/`.print-exclude`, ausência de cor quente/gradiente/glassmorphism) |
| `frontend/sw.js` | alterado | `H2` | Eleva `CACHE_NAME` de `"cras-atas-shell-v2"` para `"cras-atas-shell-v3"` para invalidar o App Shell antigo preservando bypass estrito de `/api/` e métodos não-GET |
| `frontend/index.html` | alterado | `H2`, `H3` (sequencial) | Em `H2`: recolhe seletores ASR em `<details id="import-advanced-options" class="advanced-options">` e `<details id="consent-advanced-options" class="advanced-options">` fechados por padrão com rótulos sem jargão (`#29`). Em `H3`: remove `<section id="entrega">` solto após `</main>` e remove o hack `@media print { #entrega { order: 1; } #conteudo { order: 2; } }` do `<style>` inline (`#38`) |
| `frontend/js/views.js` | alterado | `H2`, `H3` (sequencial) | Em `H2`: rótulos/dicas sem jargão ASR (`#29`), `safeDefaultReprocessProvider` + aviso `~340 MB` (`#42`), `.btn-tertiary-danger` no Histórico e `"Voltar ao histórico"` + `.danger-footer` no processamento (`#44`, preservando 100% os marcadores de `#30`). Em `H3`: DOM real da reunião concluída com ata no topo + 3 `<details class="card support-card">` fechados (`#38`), `.delivery-actions-bar` pró-compartilhamento sem `.md` (`#45`) e `#editor-sticky-bar` (`#47`) |
| `tests/unit/test_frontend_wave2_safety.py` | novo (`H2`), alterado (`H3`) | `H2`, `H3` (sequencial) | Em `H2`: valida contratos estáticos de `#29`, `#42` (`safeDefaultReprocessProvider`, `requiresAsrDownload`, aviso `~340 MB`), `#44` (`.btn-tertiary-danger`, `.danger-footer`, `"Voltar ao histórico"`) e `sw.js` (`cras-atas-shell-v3`). Em `H3`: somente as 2 alterações listadas em §4.4 |
| `frontend/js/app.js` | alterado | `H3` | Atualiza rótulos das `<option>` via `syncAsrSelect`, fecha `#import-advanced-options`/`#consent-advanced-options` no reset, renderiza `#entrega` dentro de `#view-reuniao`, abre `#apoio-transcricao` (`details.open = true`) e limpa `.print-exclude` ao marcar `#include-transcript` (e no `beforeprint` / `action === "print"`), reabre `#apoio-participantes` antes de focar após renomear, e atualiza feedbacks de exportação sem `.md` (`#38`, `#45`, `#47`, `#29`) |
| `tests/unit/test_frontend_wave2_layout.py` | novo | `H3` | Valida contratos de `#38`, `#45` (zero `"Baixar .md"` / `"Arquivo .md gerado."`), `#47` (`#editor-sticky-bar`), ordem real de DOM em `renderMeetingMain`, `#entrega` dinâmica e ausente do shell estático (§4.4) e contrato Chromium/WebKit de `#apoio-transcricao` em `handleToggleTranscript`/`beforeprint` |
| `tests/integration/test_fullstack_e2e.py` | alterado | `H2`, `H3` (sequencial) | Em `H2`: atualização coordenada de `_assert_pwa_ships_engine_ui` para `cras-atas-shell-v3` e novos rótulos/marcadores sem jargão (`#29`, `#42`), preservando intacto `test_fullstack_wave1_contracts_and_no_speech_recovery` (`#30`). Em `H3`: acrescenta validação E2E dos contratos da Onda 2 servidos pelo `uvicorn` real (`#38`, `#45`, `#47`, `#apoio-transcricao`) |

> **Invariante de paralelismo:** na **Leva 1**, `H1 ∩ H2 = ∅` (**zero arquivos em comum**). Na **Leva 2**, `H3` roda isoladamente com `depende de: H1, H2`, evitando qualquer conflito de edição paralela em `frontend/index.html`, `frontend/js/views.js`, `tests/unit/test_frontend_wave2_safety.py` ou `tests/integration/test_fullstack_e2e.py`. Após cada fatia mergeada, a aplicação permanece 100% funcional (sem estado intermediário quebrado).

---

## 2. Ordem do trabalho (DAG em 2 Levas)

```mermaid
flowchart LR
    subgraph L1["Leva 1 (2 fatias em paralelo · 0 arquivos em comum)"]
        H1["H1 · Padrao (Dev-2)<br/>CSS semantico + print.css<br/>app.css + print.css + test_frontend_wave2_css.py"]
        H2["H2 · Senior (Dev-1)<br/>#29 + #42 + #44 + SW v3<br/>index.html + views.js + sw.js + test_fullstack_e2e.py"]
    end
    subgraph L2["Leva 2 (Integracao de layout, exportacao e print)"]
        H3["H3 · Senior (Dev-1 ou Dev-3)<br/>#38 + #45 + #47 + Print Chromium/WebKit<br/>index.html + views.js + app.js + testes"]
    end

    H1 --> H3
    H2 --> H3
```

---

## 3. Fatias

| Fatia | Leva | Perfil do Dev | Depende de | Risco | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **H1** | 1 | `padrão` (Dev-2) | — | baixo | `frontend/css/app.css`, `frontend/css/print.css`, `tests/unit/test_frontend_wave2_css.py` (novo) | Implementar todas as classes CSS semânticas da spec em `app.css` (`.meeting-ready-badge`, `.meeting-meta-compact`, `.delivery-actions-bar`, `.btn-primary-mobile` em `@media (max-width: 768px)`, `.btn-primary-desktop-fallback` em `@media (min-width: 769px)`, `.support-section`, `.support-card`, `.editor-sticky-bar`, `.minutes-editor` com `padding-bottom` e `scroll-margin-bottom: 6.5rem`, `.btn-tertiary-danger`, `.danger-footer`, `.advanced-options`, `.print-only`) e consolidar `print.css` (`.print-only`, `.print-exclude`, `#apoio-transcricao:not(.print-exclude)`, ocultação de barras/acordeões de tela), mantendo 100% os tokens Cras, `:focus-visible`, `.capture-tile box-shadow`, `prefers-reduced-motion` e zero cor quente/gradiente/glassmorphism. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py tests/unit/test_frontend_wave2_css.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` |
| **H2** | 1 | `sênior` (Dev-1) | — | baixo | `frontend/index.html`, `frontend/js/views.js`, `frontend/sw.js`, `tests/unit/test_frontend_wave2_safety.py` (novo), `tests/integration/test_fullstack_e2e.py` | Entregar `#29` (corte: recolher seletores ASR em `#import-advanced-options` e `#consent-advanced-options` fechados por padrão + rótulos/dicas/fallback em linguagem de benefício sem alterar API), `#42` (exportar `safeDefaultReprocessProvider` + `requiresAsrDownload`, aviso inline `#reprocess-download-warning` e botão dinâmico `"Baixar (~340 MB) e reprocessar"` / `"Reprocessar reunião"`), `#44` (`.btn-tertiary-danger` no Histórico + `"Voltar ao histórico"` e `.danger-footer` em `renderProcessingCard` preservando **todos** os marcadores de `#30`), bump de `frontend/sw.js` para `cras-atas-shell-v3`, e **atualização coordenada de `_assert_pwa_ships_engine_ui` em `test_fullstack_e2e.py` na mesma fatia**. **Não** remover `#entrega` de `index.html` nesta fatia (mantém compatibilidade com `app.js` até `H3`). | `uv run ruff check backend tests`; `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **H3** | 2 | `sênior` (Dev-1 ou Dev-3) | `H1`, `H2` | baixo | `frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js`, `tests/unit/test_frontend_wave2_layout.py` (novo), `tests/unit/test_frontend_wave2_safety.py` (só §4.4), `tests/integration/test_fullstack_e2e.py` | Entregar `#38` (remover `<section id="entrega">` pós-`</main>` e hack `@media print` de `order` em `index.html`; renderizar cabeçalho compacto com `.meeting-ready-badge` + `.meeting-meta-compact` → `#entrega` → `.support-section` com 3 `<details class="card support-card">` fechados: `#apoio-participantes`, `#apoio-transcricao`, `#opcoes-avancadas-reuniao`; mover Cabeçalho/Participantes internos de `minutesArticle` para `.print-only`), `#45` (`.delivery-actions-bar` no topo da ata com `"Compartilhar"` primário mobile / fallback desktop, `"Copiar texto"`, `"Editar ata"`, `"Baixar arquivo de texto"`, `"Imprimir / PDF"`, zero `.md`/`Markdown`/`JSON` na UI), `#47` (`#editor-sticky-bar` em `minutesEditor`), atualização de `app.js` (`syncAsrSelect` atualizando `<option>`, fechamento dos `<details>` avançados no reset, `handleRename` reabrindo `#apoio-participantes` antes do foco, e sincronização de `#apoio-transcricao` em `handleToggleTranscript`, `beforeprint` e `action === "print"`), e **validação explícita de `@media print` + checkbox `"Incluir transcrição"` em Chromium e WebKit na mesma fatia**. | `uv run ruff check backend tests`; `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1`; validação visual/DOM/print (`390×844`, `1280×800`, `@media print`) em `openbot_browser` (Chromium) + matriz de verificação WebKit |

---

## 4. Contratos e assinaturas exatas entre fatias

### 4.1 `frontend/css/app.css` e `frontend/css/print.css` (`H1`)
- **Nomes de classes semânticos obrigatórios (alinhamento preventivo com `spec.md`; `#51` permanece fora do escopo):**
  - `.meeting-ready-badge`: selo discreto de alto contraste (borda `var(--ink-dark)`, texto `var(--ink-dark)`, sem cor SaaS/verde/amarelo; fidelidade a *"O Amanhecer do Corvo"*).
  - `.meeting-meta-compact`: `margin: 0 0 var(--space-4); color: var(--ink-muted-light); font-size: 0.9375rem;`.
  - `.delivery-actions-bar`: barra no topo de `#entrega` (`margin: 0 0 var(--space-6); padding-bottom: var(--space-4); border-bottom: var(--border-width) solid var(--border-light);`).
  - Hierarquia responsiva de botões (`#45`):
    - `@media (max-width: 768px) { .delivery-actions-bar .btn-primary-mobile { border-color: var(--ink-dark); background: var(--ink-dark); color: var(--bg-snow); } }`
    - `@media (min-width: 769px) { .delivery-actions-bar .btn-primary-desktop-fallback { border-color: var(--ink-dark); background: var(--ink-dark); color: var(--bg-snow); } }`
  - `.support-section`: `margin-top: var(--space-6);`.
  - `.support-card`: acordeão `<details class="card support-card">` com `<summary>` de alvo `min-height: var(--target-min)` (`44px`), alinhado aos tokens `--bg-ice` e `--border-light`.
  - `.editor-sticky-bar`: `position: sticky; bottom: 0; z-index: 10; margin-top: var(--space-4); padding: var(--space-3) 0 max(var(--space-3), env(safe-area-inset-bottom)); background: var(--bg-snow); border-top: var(--border-width) solid var(--border-light);`.
  - `.minutes-editor`: `padding-bottom: var(--space-4);` e `.minutes-editor input, .minutes-editor textarea, .minutes-editor select { scroll-margin-bottom: 6.5rem; }`.
  - `.btn-tertiary-danger`: `border-color: transparent; background: transparent; color: var(--ink-muted-light); font-weight: 400; font-size: 0.9375rem; min-height: var(--target-min); min-width: var(--target-min); padding: var(--space-2) var(--space-3);` (hover/focus: `text-decoration: underline; border-color: var(--border-light); color: var(--ink-dark);`; contraste `>= 7.4:1` sobre `--bg-ice` e `>= 8.4:1` sobre `--bg-snow`).
  - `.history-item .btn-tertiary-danger { margin-left: auto; }`.
  - `.danger-footer`: `margin-top: var(--space-6); padding-top: var(--space-4); border-top: var(--border-width) solid var(--border-light); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-2);`.
  - `.advanced-options`: `<details class="advanced-options">` com `margin-top: var(--space-4); border-top: var(--border-width) solid var(--border-light); padding-top: var(--space-3);` e `<summary>` `min-height: var(--target-min)`.
  - `.print-only { display: none; }` (fora de `@media print`).
- **Contratos em `frontend/css/print.css`:**
  - `.print-only { display: block !important; }`
  - `.delivery-actions-bar, .editor-sticky-bar, .danger-footer, .advanced-options, .support-card.print-exclude, .support-card:not(#apoio-transcricao), .support-card > summary { display: none !important; }`
  - `#apoio-transcricao:not(.print-exclude) { display: block !important; border: 0 !important; padding: 0 !important; margin: 0 !important; background: #FFFFFF !important; }`
  - Preservar integralmente as regras existentes (`@page`, `.screen-only`, `.transcript.is-hidden`, `orphans`/`widows`, `break-after: avoid`).
- **Invariantes verificados por `scripts/verify-frontend-static.ps1`:** preservar literalmente `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`, `.capture-tile { ... box-shadow: ... }`, `prefers-reduced-motion: reduce`, `--target-min: 44px`, `--target-primary: 56px`, zero `#EDE8DD`/`#F3EEE4`/`linear-gradient`/`radial-gradient`/`backdrop-filter`.

### 4.2 `frontend/index.html`, `frontend/js/views.js`, `frontend/sw.js` e `test_fullstack_e2e.py` (`H2`)
- **`frontend/sw.js`:** alterar apenas `const CACHE_NAME = "cras-atas-shell-v3";` (mantendo `APP_SHELL`, `SHELL_PATHS`, bypass de `/api/` e non-GET intactos).
- **`frontend/index.html` (parte `H2`):**
  - Envolver o seletor de motor em `#import-form` dentro de `<details id="import-advanced-options" class="advanced-options"><summary>Opções avançadas de transcrição</summary>...</details>` (sem atributo `open`).
  - Envolver o seletor de motor em `#consent-dialog` dentro de `<details id="consent-advanced-options" class="advanced-options"><summary>Opções avançadas de transcrição</summary>...</details>` (sem atributo `open`).
  - Manter `id="import-asr-provider"`, `id="import-asr-hint"`, `id="consent-asr-provider"`, `id="consent-asr-hint"`, `value="faster_whisper" selected` e `value="cohere_transcribe"`.
  - Rótulos iniciais das `<option>`:
    - `faster_whisper`: `"Padrão rápido (já pronto no PC)"`
    - `cohere_transcribe`: `"Alternativo para português (baixa ~340 MB no 1º uso)"`
  - **Não** alterar `<section id="entrega">` nem o `<style>` inline em `H2` (reservados a `H3`).
- **`frontend/js/views.js` (parte `H2`):**
  - `export function asrProviderLabel(provider, health = null)`:
    - `"faster_whisper"` (ou falsy) → `"Padrão rápido (já pronto no PC)"`.
    - `"cohere_transcribe"` → se `asrProviderStatus("cohere_transcribe", health)?.ready === true`, retorna `"Alternativo para português (já pronto no PC)"`; caso contrário, retorna `` `Alternativo para português (baixa ~${size} MB no 1º uso)` `` (com `size = Number(status?.download_size_mb || COHERE_DOWNLOAD_SIZE_MB)`).
    - Retrocompatível quando chamada com 1 argumento (`asrProviderLabel(provider)`).
  - `export function requiresAsrDownload(provider, health = null)`:
    - Retorna `true` quando `status = asrProviderStatus(provider, health)` existir e `!status.ready`, ou quando `provider === "cohere_transcribe"` e `health` não confirmar `ready: true`. Caso contrário `false`.
  - `export function safeDefaultReprocessProvider(meeting, health = null)`:
    - Implementação exata da spec: `current` se `isReady(current)`, senão `is_default && ready`, senão primeiro `ready`, senão `"faster_whisper"` (quando `health` ausente, apenas `"faster_whisper"` é assumido seguro).
  - `PREPARING_MODEL_HINT`: `"Primeiro uso do modo alternativo: baixando o modelo (~340 MB) para o PC. Acontece uma única vez; depois tudo roda 100% local."`.
  - `renderProcessingCard`:
    - **Preservar literalmente os marcadores exigidos por `test_fullstack_wave1_contracts_and_no_speech_recovery` (`#30`):**
      - `const noSpeech = failed && meeting.error_code === "no_speech_detected";`
      - `"Nenhuma fala detectada"`
      - `text: "Processar novamente"`
      - `text: "Gravar ou importar outro áudio"`
      - `href: "#/gravar"`
      - `text: "Excluir definitivamente"`
      - `className: "notice"`
      - `role: "status"`
    - Quando `!failed` (em processamento ativo): `.btn-row` exibe `<a class="button-link" href="#/historico">Voltar ao histórico</a>`.
    - Quando `cohereFailed`: mensagem `"O áudio original continua guardado no PC. Processe agora no modo padrão, que já está pronto no PC, ou tente o modo alternativo de novo."`, botão primário `"Processar no modo padrão (já pronto no PC)"` (`asrProvider: "faster_whisper"`) e botão secundário `"Tentar novamente no modo alternativo"` (`asrProvider: "cohere_transcribe"`).
    - Em todos os estados, mover `"Excluir definitivamente"` para `<div class="danger-footer">` com `<span class="field-hint">Apaga áudio e dados do PC.</span>` e `<button type="button" class="btn-tertiary-danger">Excluir definitivamente</button>`.
  - `renderHistoryItem`: botão `"Excluir"` usa `className: "btn-tertiary-danger"` (mantendo `aria-label="Excluir definitivamente: <título>"`).
  - `reprocessWithEngine`: pré-seleciona `safeDefaultReprocessProvider(meeting, health)`; adiciona aviso inline `<p id="reprocess-download-warning" class="notice" role="status" aria-live="polite">` visível apenas quando `requiresAsrDownload(select.value, health)` for `true`; botão `#btn-reprocess-confirm` (sem `.btn-primary` agressivo) exibe `"Baixar (~340 MB) e reprocessar"` quando requer download ou `"Reprocessar reunião"` quando pronto.
  - `renderPrivacyRuntime`: substitui rótulos com jargão por `"Transcrição padrão"` e `"Modo: ${asrProviderLabel(item.id, health)}"`.
- **`tests/integration/test_fullstack_e2e.py` (atualização coordenada em `H2` — Risco 1):**
  - Atualizar `_assert_pwa_ships_engine_ui(client)` **na mesma fatia `H2`**:
    - `assert 'const CACHE_NAME = "cras-atas-shell-v3"' in client.get("/sw.js").text`
    - Em `/`: manter `id="import-asr-provider"`, `id="import-asr-hint"`, `id="consent-asr-provider"`, `id="consent-asr-hint"`, `value="faster_whisper" selected`, `value="cohere_transcribe"`, e adicionar `id="import-advanced-options"` e `id="consent-advanced-options"` (sem atributo `open`).
    - Em `/js/views.js`: substituir os marcadores antigos pelas novas strings sem jargão (`'"preparing_model"'`, `"Processar no modo padrão (já pronto no PC)"`, `"Tentar novamente no modo alternativo"`, `"export function safeDefaultReprocessProvider"`, `"export function asrProviderHint"`, `"Reprocessar reunião"`, `"reprocess-download-warning"`).
    - **Não alterar** as asserções de `#30` em `test_fullstack_wave1_contracts_and_no_speech_recovery` — todas devem continuar passando 100%.

### 4.3 `frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js` e `test_fullstack_e2e.py` (`H3`)
- **`frontend/index.html` (parte `H3`):**
  - Remover `<section id="entrega" class="delivery-surface" aria-label="Ata da reunião" hidden></section>` após `</main>`.
  - No `<style>` inline `@media print`: remover `body { display: flex; flex-direction: column; }`, `#entrega { order: 1; }` e `#conteudo { order: 2; }`, preservando `.tab-bar, .notice, .health-status, #processamento { display: none !important; }`.
- **`frontend/js/views.js` (parte `H3`):**
  - `meetingHeader(meeting, { minutes = null } = {})`:
    - Renderiza `h2[data-meeting-title][tabindex="-1"]`.
    - Se `meeting.status === "completed" && minutes`: renderiza `<p class="meeting-ready-badge">` com `"Ata pronta · editada"` (se `minutes.is_edited`) ou `"Ata pronta"`.
    - Renderiza `<p class="meeting-meta-compact">` com `"<data> · <duração> · <origem>"` (zero nome de motor ASR).
  - `minutesArticle(detail)`:
    - Seções `"Cabeçalho"` e `"Participantes"` recebem `className: "print-only"` (eliminando repetição em tela e preservando PDF completo).
    - Mantém `Resumo executivo`, `Tópicos e decisões` e `Ações e próximos passos` visíveis normalmente.
  - `deliveryActionsBar(detail, { includeTranscript }, handlers)` (substitui o bloco inferior de exportação/edição no modo leitura, renderizado no **topo** de `#entrega` antes de `minutesArticle`):
    - `const canNativeShare = typeof navigator !== "undefined" && typeof navigator.share === "function";`
    - 5 botões em `.btn-row` na ordem exata:
      1. `"Compartilhar"` (`data-export-action="share"`, `className: canNativeShare ? "btn-primary btn-primary-mobile" : "btn-primary-mobile"`)
      2. `"Copiar texto"` (`data-export-action="copy"`, `className: canNativeShare ? "" : "btn-primary-desktop-fallback"`)
      3. `"Editar ata"` (`type="button"`, `on: { click: () => handlers.onEditMinutes() }`)
      4. `"Baixar arquivo de texto"` (`data-export-action="download"`)
      5. `"Imprimir / PDF"` (`data-export-action="print"`)
    - Checkbox `.check-row` `#include-transcript`: `"Incluir a transcrição completa no envio, no arquivo e na impressão"` + `<p role="status" aria-live="polite">`.
    - Zero ocorrências de `".md"`, `"Markdown"` ou `"JSON"` nos rótulos visíveis.
  - `minutesEditor(detail, { onSaveMinutes, onCancelEdit })`:
    - Substitui o rodapé de botões por `<div id="editor-sticky-bar" class="editor-sticky-bar">` contendo `<div class="btn-row">` (`#btn-cancel-edit` `"Cancelar edição"`, `#btn-save-minutes` `.btn-primary` `"Salvar ata"`) e `#editor-status` (`role="status"`, `aria-live="polite"`).
  - `renderMeetingMain(container, detail, handlers, { editing = false, includeTranscript = false, health = null } = {})`:
    - Adiciona `meetingHeader(meeting, { minutes: detail.minutes })`.
    - Se `meeting.status !== "completed"`: adiciona `renderProcessingCard(meeting, handlers)` e retorna.
    - Se `meeting.status === "completed"`:
      1. Cria `<section id="entrega" class="delivery-surface" aria-label="Ata da reunião">` e popula via `renderDelivery(deliveryNode, detail, handlers, { editing, includeTranscript })`.
      2. Cria `<div class="support-section">` com 3 `<details class="card support-card">` fechados por padrão:
         - `#apoio-participantes` (`.screen-only`): `<summary>` `"Participantes (${detail.speakers.length}) · Renomear falantes"`, contendo `speakersForm(detail.speakers, handlers)` (sem classe `card` duplicada).
         - `#apoio-transcricao` (`className: includeTranscript ? "card support-card" : "card support-card print-exclude"`, `props: { open: Boolean(includeTranscript) }`): `<summary class="screen-only">` `"Transcrição completa (${detail.segments.length} ${detail.segments.length === 1 ? "trecho" : "trechos"})"`, contendo `transcriptSection(detail.segments, detail.speakers, { includeTranscript })`.
         - `#opcoes-avancadas-reuniao` (`.screen-only`): `<summary>` `"Opções avançadas da reunião"`, contendo `<section id="reprocessar-motor">` (reprocessamento seguro de `H2`, sem `<details>` aninhado), ação `"Gerar ata novamente"` (quando `detail.minutes` existir) e `.danger-footer` com `"Excluir definitivamente"` (`.btn-tertiary-danger`).
- **`frontend/js/app.js` (parte `H3`):**
  - Adicionar `importAdvanced: $("import-advanced-options")` e `consentAdvanced: $("consent-advanced-options")` em `dom`; remover `delivery: $("entrega")` estático (agora montado dentro de `dom.meetingView` por `views.renderMeetingMain`).
  - `syncAsrSelect`: atualizar `option.textContent = views.asrProviderLabel(option.value, state.health)` para cada `<option>` do `<select>`.
  - No reset de `importForm` e ao abrir `askConsent`: fechar `dom.importAdvanced.open = false` / `dom.consentAdvanced.open = false`.
  - `renderCurrentMeeting`: chamar apenas `views.renderMeetingMain(dom.meetingView, detail, meetingHandlers, { editing: state.editing, includeTranscript: state.includeTranscript, health: state.health })`.
  - `leaveMeeting` e `purgeMeetingState`: limpar `dom.meetingView` (sem tocar em `dom.delivery` inexistente).
  - `handleRename`: após `renderCurrentMeeting()`, reabrir `$("apoio-participantes").open = true` antes de `focusElement($("speakers-heading"))`, evitando foco perdido em `<details>` fechado.
  - **Sincronização de `#apoio-transcricao` em `@media print` (Risco 2 — Chromium e WebKit):**
    - `handleToggleTranscript(checked)`:
      ```js
      state.includeTranscript = checked;
      const transcript = $("transcricao");
      if (transcript) {
        transcript.classList.toggle("is-hidden", !checked);
      }
      const details = $("apoio-transcricao");
      if (details) {
        details.classList.toggle("print-exclude", !checked);
        if (checked) {
          details.open = true;
        }
      }
      ```
    - Helper `prepareTranscriptForPrint()` chamado em `handleExport` (`action === "print"`, antes de `triggerPrintPdf()`) **e** em `window.addEventListener("beforeprint", prepareTranscriptForPrint)` dentro de `bindShell()`:
      ```js
      function prepareTranscriptForPrint() {
        const details = $("apoio-transcricao");
        const transcript = $("transcricao");
        if (!details || !transcript) {
          return;
        }
        const include = Boolean(state.includeTranscript);
        transcript.classList.toggle("is-hidden", !include);
        details.classList.toggle("print-exclude", !include);
        if (include) {
          details.open = true;
        }
      }
      ```
  - `handleExport`:
    - `action === "download"` → status `"Arquivo de texto baixado."` (preservando `triggerMarkdownDownload(markdown, "${title}.md")`).
    - `action === "share"` sem `navigator.share` → status `"Compartilhamento nativo indisponível neste navegador; o texto da ata foi copiado."`.
  - `handleReprocess`: passar `state.health` para `views.asrProviderLabel(provider, state.health)`.
- **Zero `innerHTML`:** todo o código JS de `H2` e `H3` usa exclusivamente `el()` / `createElement` + `textContent`.

### 4.4 Asserções de `H2` que a `H3` pode alterar (G3 rev. 2)
O §4.3 contradiz 2 asserções de `tests/unit/test_frontend_wave2_safety.py`. A `H3` altera **somente** estas duas, no mesmo PR que muda o código:

| Teste | Alteração permitida | Motivo |
| --- | --- | --- |
| `test_reprocess_preselects_ready_mode_and_warns_before_download` | Trocar apenas o literal da última asserção, de `'return el("details"'` para `'return el("section"'`. As demais asserções do teste ficam idênticas. | `#reprocessar-motor` passa de `<details>` a `<section>`. A garantia continua a mesma: `sync()` calcula o aviso antes de o bloco ser devolvido. |
| `test_h2_keeps_delivery_surface_for_h3` | Remover o teste inteiro. | Protegia a `#entrega` estática só até a `H3`. O contrato invertido abaixo o substitui. |

- **Contrato invertido, obrigatório em `tests/unit/test_frontend_wave2_layout.py`:**
  - `frontend/index.html` não contém `id="entrega"` nem `#entrega`.
  - `frontend/js/app.js` não contém `$("entrega")`.
  - O corpo de `renderMeetingMain` em `frontend/js/views.js` contém `id: "entrega"`, `"delivery-surface"` e `"aria-label": "Ata da reunião"`, e `id: "entrega"` aparece uma única vez no arquivo.
  - Em `renderMeetingMain`, `id: "entrega"` vem antes de `"support-section"`.
- **Forma exigida em `reprocessWithEngine`:** devolver o bloco com `return el("section", ...)`, sem variável intermediária, para que a asserção de ordem continue válida.
- **Intocáveis:** todos os outros testes de `tests/unit/test_frontend_wave2_safety.py`, `tests/unit/test_frontend_wave2_css.py`, `tests/unit/test_frontend_static_and_contracts.py`, `scripts/verify-frontend-static.ps1` e as asserções existentes de `tests/integration/test_fullstack_e2e.py` (a `H3` só acrescenta). Se outra asserção quebrar, a `H3` para e o plano volta ao G3.
- **Varredura (base `7c67e027`):** o §4.3 foi simulado em cópia descartável contra `tests/unit`, `tests/integration/test_fullstack_e2e.py` (sem o caso `ml_e2e`, que exige modelos baixados) e `scripts/verify-frontend-static.ps1 -Stage all`. Só as 2 asserções acima quebraram.

---

## 5. Testes que provam

| RF / CA | Teste | Comando (Windows PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- |
| `RF-01` (`#38`: `CA-38.1`..`CA-38.5`) | Contrato de ordem real do DOM (`meetingHeader` → `#entrega` → `.support-section` com 3 `<details>` fechados), `.print-only` para Cabeçalho/Participantes, remoção do hack `order`, preservação de `#30` no topo + auditoria visual `390×844` e `1280×800` | `uv run pytest tests/unit/test_frontend_wave2_css.py tests/unit/test_frontend_wave2_layout.py tests/integration/test_fullstack_e2e.py -v` + inspeção em `openbot_browser` (`390×844` e `1280×800`) | Exit 0; selo `"Ata pronta"`, início da ata e barra de ações visíveis na primeira dobra (`0` rolagem), `0` formulários acima da ata, `0` duplicação de data/duração em tela, `0` overflow horizontal, `#30` preservado no topo. |
| `RF-02` (`#45`: `CA-45.1`..`CA-45.3`) | Ordem e classes de `"Compartilhar"` vs. `"Copiar texto"`, zero `"Baixar .md"` / `"Arquivo .md gerado."`, preservação integral de `export.js` e exportação Markdown `pt-BR` da Onda 1 (`#32`) | `uv run pytest tests/unit/test_frontend_static_and_contracts.py tests/unit/test_frontend_wave2_layout.py tests/unit/test_minutes_and_export.py -v` + checagem em `openbot_browser` (`390×844` e `1280×800`) | Exit 0; em `390×844`, `"Compartilhar"` é o 1º botão com destaque primário; em desktop sem `navigator.share`, `"Copiar texto"` assume destaque primário; `0` ocorrências de `".md"` / `"Markdown"` / `"JSON"` na barra da ata; exportação `#32` intacta. |
| `RF-03` (`#47`: `CA-47.1`..`CA-47.3`) | Presença de `#editor-sticky-bar` (`position: sticky; bottom: 0`), `scroll-margin-bottom: 6.5rem`, persistência via `PATCH /minutes` e descarte em `"Cancelar edição"` em ata longa (`> 2×` viewport) | `uv run pytest tests/unit/test_frontend_wave2_css.py tests/unit/test_frontend_wave2_layout.py -v` + teste interativo em `openbot_browser` (`390×844` e `1280×800`) | Exit 0; ao focar campos no topo, meio e fim da ata longa, `#editor-sticky-bar` permanece visível e clicável dentro da viewport sem obstruir o campo focado; Salvar persiste e Cancelar descarta sem chamar API. |
| `RF-04` (`#42`: `CA-42.1`..`CA-42.3`) | Lógica de `safeDefaultReprocessProvider` e `requiresAsrDownload`, aviso inline `~340 MB` (`#reprocess-download-warning`), rótulo dinâmico `"Baixar (~340 MB) e reprocessar"` vs. `"Reprocessar reunião"` e preservação de `expected_speakers` (`#33`) | `uv run pytest tests/unit/test_frontend_wave2_safety.py tests/integration/test_fullstack_e2e.py -v` + teste em `openbot_browser` com `cohere_transcribe.ready === false` | Exit 0; abrir reprocessar e confirmar imediatamente envia `faster_whisper` com `0` downloads preservando `expected_speakers`; selecionar modo alternativo exibe aviso `~340 MB` antes da confirmação. |
| `RF-05` (`#44`: `CA-44.1`..`CA-44.3`) | `.btn-tertiary-danger` com contraste `>= 4.5:1` e alvo `>= 44×44 px` no Histórico, `"Voltar ao histórico"` + `.danger-footer` no processamento, confirmação obrigatória em `#confirm-dialog` e preservação literal dos marcadores de `#30` | `uv run pytest tests/unit/test_frontend_wave2_css.py tests/unit/test_frontend_wave2_safety.py tests/integration/test_fullstack_e2e.py -v` | Exit 0; `"Excluir"` discreto à direita no Histórico; durante processamento, `"Voltar ao histórico"` é ação segura e `"Excluir definitivamente"` fica no `.danger-footer`; cancelar `#confirm-dialog` preserva a reunião, confirmar executa `DELETE`. |
| `RF-06` (`#29` corte: `CA-29.1`..`CA-29.3`) | `#import-advanced-options` e `#consent-advanced-options` fechados por padrão, rótulos sem jargão ASR no caminho principal, `_assert_pwa_ships_engine_ui` atualizado para `cras-atas-shell-v3`, zero demo 1-clique | `uv run pytest tests/unit/test_frontend_wave2_safety.py tests/integration/test_fullstack_e2e.py -v` | Exit 0; `0` seletores de motor visíveis com opções avançadas fechadas; `0` ocorrências de `"ASR"`/`"faster-whisper"`/`"Cohere"` no caminho principal; contrato `asr_provider` à API 100% intacto; `0` demo pré-carregada. |
| **Risco 2 — Print Chromium + WebKit (`#apoio-transcricao`)** | Checkbox `#include-transcript` controla `details#apoio-transcricao.open`, `.print-exclude` e `#transcricao.is-hidden` em `change`, `beforeprint` e `action === "print"` (sem `order` flexbox nem `::details-content`) | Em `H3`: `uv run pytest tests/unit/test_frontend_wave2_layout.py -v` + roteiro em `openbot_browser` (Chromium `@media print` / `beforeprint`) + verificação do contrato WebKit (`details.open = true` antes de `window.print()`, sem `::details-content`/`order` em print) | Exit 0; com checkbox marcado (mesmo após fechar manualmente o `<details>` e disparar `beforeprint`), `#apoio-transcricao` está com `open === true`, sem `.print-exclude`, e `#transcricao` visível na impressão; com checkbox desmarcado, `#apoio-transcricao` fica oculto na impressão mesmo se expandido em tela. |
| **Emenda G3 rev. 2 (§4.4)** | `#entrega` só dinâmica e `#reprocessar-motor` como `<section>`, sem perder as garantias de `#42` | `uv run pytest tests/unit/test_frontend_wave2_safety.py tests/unit/test_frontend_wave2_layout.py -v; git diff origin/sandbox/hierarquia-ata-ui -- tests/unit/test_frontend_wave2_safety.py` | Exit 0; o diff mostra apenas 1 literal trocado e 1 teste removido. |
| **Regressão geral, segurança e higiene** | Lint, suíte unitária + full-stack E2E, auditoria estática Cras/XSS e higiene de repositório público | `uv run ruff check backend tests; uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v; powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all; powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` | Exit 0 em todos os 4 comandos; `git diff --check` limpo; `backend/`, `pyproject.toml` e `uv.lock` com 0 alterações. |

---

## 6. Riscos, mitigações e alternativas não escolhidas

| Risco | Severidade | Fatia | Mitigação |
| --- | --- | --- | --- |
| **1. `_assert_pwa_ships_engine_ui` em `test_fullstack_e2e.py` trava strings antigas de ASR e `cras-atas-shell-v2`** | Médio | `H2` | Atualização coordenada de `_assert_pwa_ships_engine_ui` ocorre **na mesma fatia `H2`** que altera as strings em `views.js`/`index.html` e faz o bump de `sw.js` para `cras-atas-shell-v3`, preservando integralmente todos os marcadores de `#30` em `test_fullstack_wave1_contracts_and_no_speech_recovery`. |
| **2. Checkbox `"Incluir transcrição"` com `<details id="apoio-transcricao">` fechado em `@media print` (Chromium e WebKit)** | Médio | `H1`, `H3` | Em `H1`, `print.css` controla visibilidade via `.print-exclude` (sem depender de `:has()` nem `::details-content`). Em `H3`, `handleToggleTranscript(true)`, `beforeprint` e `handleExport("print")` forçam `details.open = true` antes de `window.print()`, removendo também o hack `order` flexbox em print (fonte conhecida de falhas de paginação no WebKit). Validado na mesma fatia `H3` em Chromium (`openbot_browser`) + contrato WebKit; se não houver Safari nativo no host Windows 11, o PR de `H3` registra explicitamente a checagem de Safari/iOS físico para o G5. |
| **3. Foco de teclado perdido ao renomear participantes dentro de `<details>` fechado** | Baixo | `H3` | Após `renderCurrentMeeting()` em `handleRename`, `app.js` define `$("apoio-participantes").open = true` antes de `focusElement($("speakers-heading"))`. |
| **4. Estado intermediário quebrado se `#entrega` fosse removido de `index.html` antes de `app.js`** | Baixo | `H2` → `H3` | `H2` altera apenas os dois `<details>` avançados em `index.html`, mantendo `#entrega` intacto até `H3` atualizar `index.html`, `views.js` e `app.js` juntos no mesmo PR. |
| **5. Conflito futuro de merge com a frente paralela `sandbox/acesso-mobile` (`#51`)** | Baixo | `H1`–`H3` | Mantidos os nomes de classes CSS semânticos da spec (`.meeting-ready-badge`, `.delivery-actions-bar`, `.support-card`, `.editor-sticky-bar`, `.btn-tertiary-danger`, `.danger-footer`, `.advanced-options`) e funções isoladas em `views.js`. **Nota:** `#51` permanece estritamente fora do escopo desta onda. |
| **6. Afrouxar os testes de segurança da `H2` ao editá-los na `H3`** | Baixo | `H3` | §4.4 limita a edição a 1 literal e 1 remoção, com contrato invertido obrigatório no mesmo PR. QA e Revisor conferem pelo diff do arquivo. |

- **Alternativas não escolhidas:**
  - *Manter `#entrega` estática ou `#reprocessar-motor` como `<details>` para não tocar nos testes (G3 rev. 2):* descartado porque contraria a ordem real de DOM da `spec.md` (`#38`) e cria `<details>` aninhado.
  - *Criar novo arquivo JS separado só para paralelizar `#38`/`#45`/`#47` na Leva 2:* descartado porque exigiria alterar `APP_SHELL` em `sw.js`, fragmentaria `views.js` desnecessariamente e aumentaria conflitos futuros com `sandbox/acesso-mobile`.
  - *Separar `#38`, `#45` e `#47` em 3 fatias sequenciais extras (4 levas):* descartado porque os três requisitos compartilham exatamente o mesmo bloco de renderização de `#entrega` em `views.js` e `app.js`; agrupá-los em `H3` mantém `2` levas limpas com risco baixo e revisão mais coerente.
  - *Usar `::details-content` ou CSS `order` em `@media print`:* descartado por suporte inconsistente em WebKit/Safari e quebra de ordem de foco WCAG 2.4.3.

---

## 7. Rollback

- **Por fatia em `sandbox/hierarquia-ata-ui`:**
  ```powershell
  git revert -m 1 <sha-do-merge-da-fatia>
  ```
- **Rollback integral da Onda 2 ao estado pós-G2 (`9081f89aab66275c7079fe8fccc8eb4e0f1c665e`):**
  ```powershell
  git revert --no-commit 9081f89aab66275c7079fe8fccc8eb4e0f1c665e..HEAD; git commit -m "revert: rollback hierarquia-ata-ui wave 2 slices"
  ```
- **Observação de cache PWA no rollback:** como `H2` eleva `CACHE_NAME` para `cras-atas-shell-v3`, qualquer rollback que retorne a `v2` substitui o cache anterior automaticamente no evento `activate` do Service Worker na próxima recarga do navegador. Zero migração de banco de dados e zero alteração em `backend/`, `pyproject.toml` ou `uv.lock`.
