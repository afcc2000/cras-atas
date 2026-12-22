# Especificação Técnica (G2): Onda 2 — Hierarquia da Ata na UI, Padrões Seguros e Linguagem sem Jargão (`hierarquia-ata-ui`)

- **Slug:** `hierarquia-ata-ui`
- **Issue viva:** [#69](https://github.com/afcc2000/cras-atas/issues/69) (`Refs #38, #45, #47, #42, #44, #29`)
- **Intent aprovado (G1):** [`intent/hierarquia-ata-ui/intent.md`](intent.md) (PR #70 mergeado em `sandbox/hierarquia-ata-ui` · SHA `2cd1b9e10756677af23c3ab32acdb21d671ae898`)
- **Branch base isolada:** `sandbox/hierarquia-ata-ui` (ramificada de `sandbox/ata-confiavel` · `9489eb51909dd13809a7ea2bdc05e63c7c9ad34f`; `main` preservada em `e43f12bd` sob trava G5)
- **ADRs relacionados:** [ADR-0001](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md), [ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md), [ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md)
- **Data:** 2026-12-22 · **Autor:** Arquiteto (Gate G2)

> **Corte explícito de escopo:** Entra nesta especificação apenas o escopo aprovado para a Onda 2 (`#38`, `#45`, `#47`, `#42`, `#44` e o corte de `#29` para ocultar jargão técnico de motores ASR em opções avançadas recolhidas). **Não entra** a *"demo interativa em 1 clique / reunião de exemplo na primeira tela"* (`#29`), nem `#27`, `#35`, `#36` (além do título), `#37`, `#48`, `#51` ou itens da Onda 3 (`#31`, `#34`, `#39`, `#40`, `#41`, `#43`, `#46`).

---

## Requisitos funcionais

| ID | Requisito | Rastreabilidade (`intent.md`) | Critério de verificação objetivo |
| --- | --- | --- | --- |
| **RF-01** | **Ata primeiro na tela da reunião concluída (`#38`):** Quando `meeting.status === "completed"` e `detail.minutes` existir, a tela da reunião renderiza em ordem real de DOM (sem CSS `order`): (1) cabeçalho compacto com título, selo visual `"Ata pronta"` (ou `"Ata pronta · editada"` se `minutes.is_edited`) e linha única de metadados (`data · duração · origem`), sem exibir nome técnico do motor no cabeçalho; (2) superfície da ata pronta (`.delivery-surface`, `#F2F5F7`) com barra de ações no topo + `Resumo executivo`, `Tópicos e decisões` e `Ações e próximos passos`, eliminando a seção duplicada `"Cabeçalho"` em tela (mantendo data/duração apenas em `.print-only` para impressão PDF); (3) seção de apoio abaixo da ata com três acordeões `<details class="card support-card">` fechados por padrão: `Participantes (N) · Renomear falantes`, `Transcrição completa (N trechos)` e `Opções avançadas da reunião`. Quando `meeting.status !== "completed"` (inclusive `failed` com `error_code === "no_speech_detected"`, `#30`), `#entrega` permanece oculto e `#processamento` aparece no topo sem exibir seções vazias enganosas. | Problema 1 · `CA-38.1`..`CA-38.5` · Pergunta aberta 1 | Em `390×844` e `1280×800`, reunião concluída exibe selo `"Ata pronta"`, início do entregável e barra de ações na primeira dobra (`0` rolagem), `0` formulários acima da ata, `0` repetição de data/duração em tela e ordem de foco de teclado igual à ordem visual (WCAG 2.4.3). Reunião sem fala (`#30`) mantém o card orientativo no topo. |
| **RF-02** | **Hierarquia mobile pró-compartilhamento e download em PT-BR claro (`#45`):** Na barra de ações da ata pronta: (1) em viewports mobile (`<= 768px`), **`"Compartilhar"`** é o primeiro botão e o botão primário de maior destaque (`.btn-primary`), enquanto **`"Copiar texto"`** fica como botão secundário; (2) em desktop (`> 768px`), quando `navigator.share` estiver indisponível, `"Copiar texto"` assume o destaque primário e `"Compartilhar"` mantém fallback imediato para área de transferência com mensagem clara; (3) o botão de download exibe o rótulo **`"Baixar arquivo de texto"`** (e o feedback após download exibe `"Arquivo de texto baixado."`), com `0` ocorrências de `".md"`, `"Markdown"` ou `"JSON"` nos botões e mensagens de leitura/envio rápido; (4) o conteúdo exportado permanece idêntico ao Markdown limpo em `pt-BR` consolidado na Onda 1 (`#32`). | Problema 2 · `CA-45.1`..`CA-45.3` · Pergunta aberta 2 | Em `390×844`, `"Compartilhar"` tem `.btn-primary` e precede `"Copiar texto"`; `"Baixar .md"` e `"Arquivo .md gerado."` têm `0` ocorrências na UI; `GET /api/v1/meetings/{id}/export` e `export.js` preservam 100% o formato `pt-BR` da Onda 1. |
| **RF-03** | **Edição da ata com barra fixa/sticky de Salvar e Cancelar (`#47`):** No modo de edição estruturada (`minutesEditor`), os controles **`"Cancelar edição"`** e **`"Salvar ata"`** (`.btn-primary`) e a região de status ficam agrupados em `#editor-sticky-bar` (`.editor-sticky-bar`, `position: sticky; bottom: 0;`) dentro do `<form>`, permanecendo visíveis e acionáveis na viewport independentemente da posição de rolagem em atas longas. O formulário reserva espaçamento inferior e `scroll-margin-bottom: 6.5rem` nos campos para que a barra nunca obstrua o campo em foco/edição. | Problema 3 · `CA-47.1`..`CA-47.3` | Em ata longa que excede `2×` a altura da tela (`390×844` e `1280×800`), ao focar campos no topo, meio e fim, `#editor-sticky-bar` permanece dentro da viewport clicável sem cobrir o campo focado; `Salvar ata` persiste via `PATCH /api/v1/meetings/{id}/minutes` e `Cancelar edição` descarta sem chamar API. |
| **RF-04** | **Reprocessamento com padrão seguro sem download involuntário (`#42`):** No bloco de reprocessamento (`#reprocessar-motor`, dentro de `Opções avançadas da reunião`), a pré-seleção usa a função determinística `safeDefaultReprocessProvider(meeting, health)`: seleciona o motor atual da reunião **se** estiver pronto localmente (`ready === true`), senão o motor padrão pronto do servidor (`is_default && ready`), senão o primeiro motor pronto (`ready === true`), com fallback final para `"faster_whisper"`. Nunca pré-seleciona um motor com `ready === false` (ex.: `cohere_transcribe` sem pesos baixados). Selecionar manualmente um motor com `ready === false` exibe aviso inline claro do volume de download (`~340 MB`, de `download_size_mb`) e altera o rótulo do botão para `"Baixar (~340 MB) e reprocessar"`. O reprocessamento continua preservando `expected_speakers` (`#33`) e pedindo confirmação se houver edições manuais/renomeações. | Problema 4 · `CA-42.1`..`CA-42.3` | Com `cohere_transcribe.ready === false`, abrir `#reprocessar-motor` e clicar confirmar imediatamente dispara `0` downloads e envia `asr_provider: "faster_whisper"` preservando `expected_speakers`; trocar manualmente para a opção alternativa exibe aviso de `~340 MB` antes da confirmação. |
| **RF-05** | **Ações destrutivas com menor peso visual no Histórico, no processamento e na ata (`#44`):** Introduz estilo discreto `.btn-tertiary-danger` (sem preenchimento, borda transparente até hover/focus, contraste `>= 4.5:1`, alvo `>= 44×44 px`). (1) No **Histórico** (`renderHistoryItem`), `"Excluir"` usa `.btn-tertiary-danger`, afastado à direita (`margin-left: auto`), deixando o título clicável da reunião como foco dominante da linha. (2) Durante o **processamento** (`renderProcessingCard`), exibe ação segura **`"Voltar ao histórico"`** (`href="#/historico"`) na linha de ações e move `"Excluir definitivamente"` para rodapé separado `.danger-footer` com `.btn-tertiary-danger` (também aplicado na seção de exclusão da reunião concluída dentro das opções avançadas). (3) Todos os fluxos de exclusão preservam confirmação obrigatória em `#confirm-dialog` e chamada `DELETE /api/v1/meetings/{id}` (LGPD `RF-10`). | Problema 5 · `CA-44.1`..`CA-44.3` | No Histórico, `"Excluir"` é visualmente discreto e separado do título; durante processamento ativo, `"Voltar ao histórico"` aparece como ação principal/segura e `"Excluir definitivamente"` fica rebaixado no `.danger-footer`; cancelar `#confirm-dialog` não apaga a reunião, confirmar executa `DELETE` sem regressão LGPD. |
| **RF-06** | **Primeira tela e fluxos principais sem jargão técnico de motor ASR (`#29` — *escopo cortado*):** (1) Em `#import-form` (tela inicial `Nova reunião`) e `#consent-dialog`, o seletor de motor de transcrição e sua dica ficam recolhidos dentro de `<details class="advanced-options">` (`#import-advanced-options` e `#consent-advanced-options`) **fechados por padrão**, preservando integralmente os IDs (`#import-asr-provider`, `#consent-asr-provider`) e valores de API (`faster_whisper`, `cohere_transcribe`) sem alterar nenhum endpoint backend. (2) Os rótulos visíveis nos seletores, dicas e recuperação de falha usam linguagem de benefício para não-técnicos (`"Padrão rápido (já pronto no PC)"` vs. `"Alternativo para português (baixa ~340 MB no 1º uso)"` ou `"Alternativo para português (já pronto no PC)"` quando `ready === true`), eliminando termos como `"ASR"`, `"faster-whisper"` e `"Cohere Transcribe 2 Nano (450M)"` do caminho principal. (3) **Corte de escopo:** não adiciona demo interativa em 1 clique nem reunião fictícia pré-carregada. | Problema 6 · Nota de corte `#29` · `CA-29.1`..`CA-29.3` | Na tela inicial fechada, `0` seletores de motor visíveis e `0` ocorrências de `"ASR"` / `"faster-whisper"` / `"Cohere"` no caminho principal; abrir `"Opções avançadas de transcrição"` mostra os dois modos em linguagem clara mantendo submissão de `asr_provider` à API intacta; `0` demo pré-carregada. |

---

## Requisitos não funcionais

| Categoria | Requisito | Critério de verificação |
| --- | --- | --- |
| **Desempenho e peso do App Shell** | Zero dependências novas, zero bundler/framework (preserva ADR-0001: HTML5 + CSS3 + Vanilla JS ESM). Nenhuma requisição de rede adicional ao abrir uma reunião ou entrar em edição. | `pyproject.toml` e `uv.lock` com zero diff; App Shell total inalterado em ordem de grandeza (`< 150 KB`), sem timers ou listeners vazados ao trocar de rota. |
| **Segurança (XSS e confirmação destrutiva)** | Zero `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` ou `eval` em todo `frontend/` (construção exclusivamente via `el()` / `createElement` + `textContent`). Confirmação explícita obrigatória em `#confirm-dialog` antes de qualquer `DELETE /api/v1/meetings/{id}` ou reprocessamento sobre edições manuais. | `scripts/verify-frontend-static.ps1 -Stage all` e `tests/unit/test_frontend_static_and_contracts.py` com `exit 0`. |
| **LGPD e cache PWA** | `frontend/sw.js` eleva `CACHE_NAME` de `"cras-atas-shell-v2"` para `"cras-atas-shell-v3"` para invalidar o shell antigo sem reter dados, mantendo a lista fechada `APP_SHELL` e bypass absoluto de `/api/` e métodos não-GET. Nenhuma informação de reunião é gravada em `localStorage` ou cache. | `test_service_worker_bypasses_cache_for_api_and_non_get_requests` e `verify-frontend-static.ps1` com `exit 0`; `scripts/verify-hygiene.ps1` com `exit 0`. |
| **Observabilidade e contratos de API** | **Zero alteração de contrato backend** (`/api/v1/health`, `/api/v1/meetings`, `/reprocess`, `/speakers`, `/minutes`, `/export`, `DELETE`) e zero alteração nos logs estruturados (`logging_utils.py`). Estados de UI anunciam ações relevantes via `aria-live="polite"` (`#announcer` e `role="status"` locais). | Suíte `tests/unit` e `tests/integration/test_fullstack_e2e.py` 100% verdes sem regressão. |
| **Acessibilidade WCAG 2.2 AA e Marca Cras** | Fidelidade estrita a *"O Amanhecer do Corvo"*: `#07080A` / `#E4E8EB` / `#F2F5F7`, carmim `#9E2F1B` / `#E86A54` restrito a gravação ativa e erros reais, sem gradientes/glassmorphism/tons quentes. Contraste `>= 4.5:1` inclusive em `.btn-tertiary-danger` (`#43494F` sobre `#E4E8EB` = `7.4:1`, sobre `#F2F5F7` = `8.4:1`). Alvos `>= 44×44 px` (primários `56 px`), foco visível (`outline: 2px solid currentColor; outline-offset: 4px`), ordem de foco igual à ordem visual (WCAG 2.4.3), `prefers-reduced-motion: reduce`, e `0` overflow horizontal em `390×844` e `1280×800`. | `scripts/verify-frontend-static.ps1 -Stage all` + auditoria visual e de DOM em `openbot_browser` (`390×844` e `1280×800`). |
| **Compatibilidade Windows 11 Smart App Control** | Zero novas bibliotecas Python ou DLLs nativas (`av=None`, `torch=None`). | `pyproject.toml` e `uv.lock` sem alterações; `uv run pytest tests/unit -v` executa normalmente sob Smart App Control. |

---

## Design

### 1. Arquitetura de componentes e fluxo de visualização da reunião (`#38`)

Hoje (`sandbox/hierarquia-ata-ui` · `2cd1b9e1`), `<section id="entrega" class="delivery-surface">` reside **após** `<main id="conteudo">` em `frontend/index.html`, obrigando o usuário a percorrer cabeçalho, Participantes, Reprocessar e toda a Transcrição antes de alcançar a ata pronta.

Nesta especificação, a ordem real do DOM para a rota `#/reuniao/:id` passa a colocar o entregável no topo **dentro de `<main id="conteudo">`** (preservando o skip-link `href="#conteudo"`, a ordem de foco WCAG 2.4.3 e a separação de superfícies Cras `#F2F5F7` vs. `#E4E8EB`):

```mermaid
flowchart TD
    ROUTE["Rota #/reuniao/:id"] --> CHECK{"meeting.status === 'completed'\nE detail.minutes != null?"}
    CHECK -- "Não (processando / falhou / no_speech #30)" --> PROC["#view-reuniao\n1. Cabeçalho compacto (título + metadados)\n2. #processamento (progresso ou aviso #30)\n3. Ações seguras ('Voltar ao histórico' / reprocessar)\n4. .danger-footer ('Excluir definitivamente' discreto #44)"]
    CHECK -- "Sim (ata pronta)" --> DONE["#view-reuniao\n1. Cabeçalho compacto: título + selo 'Ata pronta' + 'data · duração · origem'\n2. #entrega (.delivery-surface #F2F5F7):\n   - Modo leitura: Barra de ações no topo (#45) + Resumo / Decisões / Ações (sem cabeçalho duplicado)\n   - Modo edição: Formulário + #editor-sticky-bar (Salvar / Cancelar fixo #47)\n3. .support-section (#E4E8EB, 3 <details> fechados por padrão):\n   - Participantes (N) · Renomear falantes\n   - Transcrição completa (N trechos)\n   - Opções avançadas da reunião (Reprocessar seguro #42, Gerar ata novamente, .danger-footer #44)"]
```

- **Mudança estrutural em `frontend/index.html`:**
  - Remover o `<section id="entrega">` solto depois de `</main>`; a superfície `.delivery-surface` (`id="entrega"`) passa a ser montada dentro de `#view-reuniao` (logo após o cabeçalho compacto da reunião quando `completed`, ou mantida como sub-região dedicada gerenciada por `renderCurrentMeeting()` em `app.js` / `views.js`).
  - **Vantagem imediata:** elimina o hack `@media print { #entrega { order: 1; } #conteudo { order: 2; } }`, pois a ata já precede os blocos de apoio na ordem natural do DOM tanto em tela quanto na impressão.
- **Zero duplicação de metadados em tela vs. impressão completa (`CA-38.4`):**
  - Em tela, `meetingHeader(meeting)` mostra apenas: `h2[data-meeting-title]`, `.meeting-ready-badge` (`"Ata pronta"` ou `"Ata pronta · editada"` quando `completed` com ata) e `<p class="meeting-meta-compact">` com `"<data> · <duração> · <origem>"`.
  - Em `minutesArticle(detail)`, a seção redundante `minutesSection("Cabeçalho", ...)` e a seção repetida `minutesSection("Participantes", ...)` deixam de ocupar a primeira dobra em tela: a informação de cabeçalho (`Data e hora`, `Duração`, `Participantes`) fica marcada com classe **`.print-only`** (`display: none` em `@media screen`, `display: block` em `@media print`), garantindo primeira dobra limpa no celular **e** PDF impresso completo com cabeçalho e participantes!
- **Sincronização do acordeão de Transcrição com impressão (`#apoio-transcricao`):**
  - `<details id="apoio-transcricao" class="card support-card">` inicia fechado (`open = false`) e envolve `<section id="transcricao">`.
  - Em `handleToggleTranscript(checked)` (`app.js`): quando o usuário marca `"Incluir a transcrição completa no texto, no arquivo e na impressão"`, além de alternar `transcript.classList.toggle("is-hidden", !checked)`, define `details.open = true` se `checked === true` (para garantir conferência imediata e visibilidade total em `@media print`, já que `<details>` fechado oculta filhos na impressão em Chromium/WebKit). A abertura manual do `<details>` em tela permite ler a transcrição a qualquer momento sem obrigar a incluí-la na exportação.

### 2. Hierarquia de compartilhamento e nomenclatura sem `.md` (`#45`)

- **Ordem e estilo dos botões na barra `.delivery-actions-bar` (topo da ata):**
  - **Botões da barra:**
    1. **`"Compartilhar"`** (`data-export-action="share"`): recebe classe `.btn-primary-mobile` (ativa estilo primário em `@media (max-width: 768px)` e permanece primeiro no DOM para mobile; em desktop `> 768px`, recebe `.btn-primary` se `typeof navigator.share === "function"`, senão estilo secundário).
    2. **`"Copiar texto"`** (`data-export-action="copy"`): secundário em mobile (`<= 768px`); em desktop (`> 768px`) sem `navigator.share`, recebe `.btn-primary-desktop-fallback` (estilo primário).
    3. **`"Editar ata"`** (abre `minutesEditor`).
    4. **`"Baixar arquivo de texto"`** (`data-export-action="download"`): chama `triggerMarkdownDownload(markdown, "${title}.md")` preservando integralmente o arquivo e o conteúdo limpo da Onda 1 (`#32`), exibindo feedback `"Arquivo de texto baixado."`.
    5. **`"Imprimir / PDF"`** (`data-export-action="print"`).
  - Logo abaixo da linha de botões (ainda discreto na área de entrega): checkbox `.check-row` `#include-transcript` (`"Incluir a transcrição completa no envio, no arquivo e na impressão"`) e `<p role="status">` de feedback.
- **Comportamento de fallback em `shareMinutes` / `handleExport`:**
  - Mantém `shareMinutes()` em `frontend/js/export.js` intacto (chama `navigator.share` quando disponível; senão cai em `copyMinutesToClipboard`).
  - Quando `navigator.share` não estiver disponível, o status anuncia: `"Compartilhamento nativo indisponível neste navegador; o texto da ata foi copiado."`.

### 3. Edição da ata com barra sticky (`#47`)

- Em `minutesEditor(detail, handlers)` (`frontend/js/views.js`):
  - Substituir o bloco final solto de botões por:
    ```html
    <div id="editor-sticky-bar" class="editor-sticky-bar">
      <div class="btn-row">
        <button type="button" id="btn-cancel-edit">Cancelar edição</button>
        <button type="submit" id="btn-save-minutes" class="btn-primary">Salvar ata</button>
      </div>
      <p id="editor-status" class="field-hint" role="status" aria-live="polite"></p>
    </div>
    ```
  - CSS em `frontend/css/app.css`:
    - `.editor-sticky-bar`: `position: sticky; bottom: 0; z-index: 10; margin-top: var(--space-4); padding: var(--space-3) 0 max(var(--space-3), env(safe-area-inset-bottom)); background: var(--bg-snow); border-top: var(--border-width) solid var(--border-light);`
    - `.minutes-editor`: `padding-bottom: var(--space-4);`
    - `.minutes-editor input, .minutes-editor textarea, .minutes-editor select`: `scroll-margin-bottom: 6.5rem;`
  - Em `frontend/css/print.css`: ocultar `.editor-sticky-bar` e `.delivery-actions-bar`.

### 4. Regra determinística do padrão seguro de reprocessamento (`#42`)

Em `frontend/js/views.js`, exportar função pura testável:

```js
export function safeDefaultReprocessProvider(meeting, health) {
  const providers = Array.isArray(health?.asr_providers) ? health.asr_providers : [];
  const isReady = (id) => {
    const entry = providers.find((item) => item && item.id === id);
    if (entry) return Boolean(entry.ready);
    return id === DEFAULT_ASR_PROVIDER; // sem /health, só faster_whisper é assumido seguro
  };

  const current = isAsrProvider(meeting?.asr_provider) ? meeting.asr_provider : DEFAULT_ASR_PROVIDER;
  if (isReady(current)) {
    return current;
  }
  const readyDefault = providers.find((item) => item && isAsrProvider(item.id) && item.is_default && item.ready);
  if (readyDefault) {
    return readyDefault.id;
  }
  const anyReady = providers.find((item) => item && isAsrProvider(item.id) && item.ready);
  return anyReady ? anyReady.id : DEFAULT_ASR_PROVIDER;
}
```

- **Regra de aviso e rótulo dinâmico em `reprocessWithEngine`:**
  - `select.value = safeDefaultReprocessProvider(meeting, health)` (nunca pré-seleciona motor com `ready === false`).
  - Se `requiresDownload(select.value, health)` for `true` (`status && !status.ready`):
    - Exibe aviso inline `.notice` (`id="reprocess-download-warning"`, `role="status"`): `"Atenção: esta opção ainda não está baixada neste PC. Ao confirmar, será feito um download único de ~340 MB antes da transcrição."`
    - Botão de confirmação exibe: `"Baixar (~340 MB) e reprocessar"`.
  - Caso contrário (`ready === true`):
    - Aviso de download permanece `hidden`.
    - Botão de confirmação exibe: `"Reprocessar reunião"` (sem estilo `.btn-primary` agressivo em largura total se dentro de opções avançadas, ou estilo secundário claro com `min-height: var(--target-min)`).
  - Ao confirmar, `handleReprocess` continua enviando `{ expectedSpeakers: meeting.expected_speakers ?? null, asrProvider: select.value }` (preservando `#33`) e pedindo confirmação em `#confirm-dialog` quando `hasManualChanges(meeting.id)` for verdadeiro.

### 5. Rebaixamento visual de ações destrutivas (`#44`)

- **Nova classe CSS em `frontend/css/app.css`:**
  - `.btn-tertiary-danger`: `border-color: transparent; background: transparent; color: var(--ink-muted-light); font-weight: 400; font-size: 0.9375rem; min-height: var(--target-min); min-width: var(--target-min); padding: var(--space-2) var(--space-3);`
  - Hover/focus: `text-decoration: underline; border-color: var(--border-light); color: var(--ink-dark);` (preserva `:focus-visible` e contraste `>= 7.4:1`).
  - `.danger-footer`: `margin-top: var(--space-6); padding-top: var(--space-4); border-top: var(--border-width) solid var(--border-light); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-2);`
- **Aplicação:**
  - **Histórico (`renderHistoryItem`):** `.history-item` mantém `.history-link` ocupando a largura principal (`flex: 1 1 14rem`) e botão `"Excluir"` com `.btn-tertiary-danger` + `margin-left: auto`, preservando `aria-label="Excluir definitivamente: <título>"`.
  - **Processamento (`renderProcessingCard`):**
    - Em processamento ativo (`!failed`): `.btn-row` exibe `<a class="button-link" href="#/historico">Voltar ao histórico</a>`; `"Excluir definitivamente"` sai do `.btn-row` principal e vai para `.danger-footer` com `.btn-tertiary-danger` (com texto curto de apoio `"Apaga áudio e dados do PC."`).
    - Em falha (`failed`, incluindo `no_speech_detected` `#30`): ações de recuperação (`"Processar novamente"` / `"Gravar ou importar outro áudio"` / fallback 1-clique) permanecem no `.btn-row` principal; `"Excluir definitivamente"` fica no `.danger-footer` com `.btn-tertiary-danger`.
  - **Reunião concluída:** `"Excluir definitivamente"` fica no `.danger-footer` dentro de `<details id="opcoes-avancadas-reuniao">` com `.btn-tertiary-danger`.

### 6. Ocultação de jargão técnico do motor ASR sem alterar API (`#29` — *escopo cortado*)

- **Contratos de API 100% preservados:**
  - `POST /api/v1/meetings` continua aceitando `asr_provider` com os valores literais `"faster_whisper"` | `"cohere_transcribe"`.
  - `POST /api/v1/meetings/{id}/reprocess` continua aceitando `{ "asr_provider": "faster_whisper" | "cohere_transcribe", "expected_speakers": int | null }`.
  - `GET /api/v1/health` mantém exatamente os 11 campos atuais e `asr_providers[*].id` inalterados.
- **Mapeamento de rótulos na UI (linguagem de benefício para não-técnicos):**
  - `frontend/index.html` (`#import-form` e `#consent-dialog`):
    - Envolver `<label>`, `<select>` e `<p class="field-hint">` em:
      - `<details id="import-advanced-options" class="advanced-options"><summary>Opções avançadas de transcrição</summary>...</details>`
      - `<details id="consent-advanced-options" class="advanced-options"><summary>Opções avançadas de transcrição</summary>...</details>`
    - Ambos iniciam **fechados** (sem atributo `open`).
    - Manter `id="import-asr-provider"`, `id="import-asr-hint"`, `id="consent-asr-provider"`, `id="consent-asr-hint"` e `option[value="faster_whisper"][selected]` / `option[value="cohere_transcribe"]`.
  - `frontend/js/views.js` (`asrProviderLabel(provider, health)` e `asrProviderHint(provider, health)`):
    - `faster_whisper` → **`"Padrão rápido (já pronto no PC)"`**
    - `cohere_transcribe` → **`"Alternativo para português (já pronto no PC)"`** quando `status?.ready === true`, ou **`"Alternativo para português (baixa ~340 MB no 1º uso)"`** quando `ready === false`.
    - `syncAsrSelect` em `app.js` atualiza os rótulos das `<option>` ao receber `/api/v1/health`, refletindo imediatamente quando o modo alternativo já foi baixado no PC.
    - Mensagens de fallback e preparo em `views.js`:
      - `PREPARING_MODEL_HINT`: `"Primeiro uso do modo alternativo: baixando o modelo (~340 MB) para o PC. Acontece uma única vez; depois tudo roda 100% local."`
      - Fallback 1-clique em falha de `cohere_transcribe`: botão primário **`"Processar no modo padrão (já pronto no PC)"`** (`asrProvider: "faster_whisper"`) e botão secundário **`"Tentar novamente no modo alternativo"`** (`asrProvider: "cohere_transcribe"`).
      - Texto explicativo da falha: `"O áudio original continua guardado no PC. Processe agora no modo padrão, que já está pronto no PC, ou tente o modo alternativo de novo."`
    - Na aba **Privacidade** (`renderPrivacyRuntime`): manter rótulos claros em português (`"Transcrição padrão"`, `"Modo de transcrição"`), sem expor jargão críptico como decisão de entrada.

### 7. Modelo de dados e armazenamento

- **Zero alteração no schema SQLite** (`meetings`, `speakers`, `segments`, `minutes`, `processing_jobs` intactas).
- **Zero alteração em `backend/`** (todas as informações necessárias, incluindo `health.asr_providers[*].ready` e `download_size_mb`, já existem na API desde `v0.2.0`).

---

## Decisões e alternativas descartadas

1. **Reordenar o DOM real da tela de reunião em vez de usar CSS `order: -1` (`#38`):**
   - *Decisão:* Renderizar cabeçalho compacto → ata pronta (`#entrega`) → acordeões de apoio na ordem natural do DOM dentro de `#view-reuniao`.
   - *Alternativa descartada:* Manter `#entrega` após `</main>` e invertê-lo visualmente com `display: flex; order: -1`. Descartada porque quebra WCAG 2.4.3 (foco de teclado percorreria formulários invisíveis no fim da página antes da ata visível no topo) e falha na navegação por leitor de tela.
2. **Acordeões nativos `<details>` fechados por padrão para blocos de apoio em vez de sistema de abas secundárias (`#38`):**
   - *Decisão:* Três `<details class="card support-card">` abaixo da ata (`Participantes`, `Transcrição completa`, `Opções avançadas da reunião`).
   - *Alternativa descartada:* Criar uma segunda barra de abas (`Ata | Participantes | Transcrição | Opções`) dentro da reunião. Descartada porque compete com a barra de navegação principal (`Gravar | Histórico | Privacidade`) no mobile (`390px`), adiciona complexidade de estado/ARIA `tablist` e dificulta imprimir ou escanear quantos participantes/trechos existem de relance.
3. **Barra sticky única dentro do `<form>` de edição em vez de barra fixa `position: fixed` no viewport (`#47`):**
   - *Decisão:* `#editor-sticky-bar` com `position: sticky; bottom: 0;` + `scroll-margin-bottom: 6.5rem`.
   - *Alternativa descartada:* `position: fixed` fora do formulário ou botões duplicados no topo e rodapé. Descartada porque `position: fixed` frequentemente conflita com teclado virtual mobile e sobrepõe o rodapé da página, enquanto botões duplicados geram redundância para teclado/leitor de tela.
4. **Esconder jargão ASR apenas na camada de apresentação preservando 100% do contrato da API (`#29`):**
   - *Decisão:* Manter `asr_provider = "faster_whisper" | "cohere_transcribe"` na API e traduzir rótulos na camada de UI dentro de `<details>` recolhidos.
   - *Alternativa descartada:* Renomear enums da API ou criar novo campo/endpoint backend. Descartada por violar retrocompatibilidade, aumentar risco sem ganho para o usuário e quebrar testes backend existentes.
5. **Nenhum ADR novo necessário nesta entrega:**
   - Todas as decisões respeitam integralmente [ADR-0001](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md) (HTML5 + CSS3 + Vanilla JS ESM sem bundler), [ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md) e [ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md), sem alteração de stack, protocolo, segurança ou modelo de dados.

---

## Pontos de atenção

1. **Testes estritos existentes que precisam de atualização coordenada no G3/G4:**
   - `tests/integration/test_fullstack_e2e.py` (`_assert_pwa_ships_engine_ui`): atualmente verifica literalmente `CACHE_NAME = "cras-atas-shell-v2"` em `sw.js` e rótulos antigos em `views.js` (`"Processar com faster-whisper (padrão)"`, `"Tentar novamente com Cohere"`, `"Reprocessar com outro motor de transcrição"`, `"Reprocessar com este motor"`). Como `#29` e `#42` atualizam esses rótulos para linguagem sem jargão e o bump de cache atualiza `sw.js` para `cras-atas-shell-v3`, `_assert_pwa_ships_engine_ui` deverá ser atualizado na mesma fatia para validar os novos marcadores (mantendo as asserções de `id="import-asr-provider"`, `value="faster_whisper" selected`, `value="cohere_transcribe"`, `preparing_model`, `confirmIfEdited`, etc.).
   - `tests/integration/test_fullstack_e2e.py` (`test_fullstack_wave1_contracts_and_no_speech_recovery`): valida marcadores literais dentro de `renderProcessingCard` (`no_speech_detected`, `"Nenhuma fala detectada"`, `"Processar novamente"`, `"Gravar ou importar outro áudio"`, `href: "#/gravar"`, `"Excluir definitivamente"`, `className: "notice"`, `role: "status"`). **Todos esses marcadores devem ser preservados** na implementação de `#44` (mudando apenas a posição/classe CSS de `"Excluir definitivamente"` para `.danger-footer` / `.btn-tertiary-danger`).
   - `scripts/verify-frontend-static.ps1` e `tests/unit/test_frontend_static_and_contracts.py`: exigem manutenção literal de `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`, `.capture-tile { box-shadow: ... }`, todos os tokens Cras, zero `innerHTML`/`eval`, e todos os exports de `api.js` e `export.js`.
2. **Consistência de impressão (`@media print`) com `<details>` fechado:**
   - Em Chromium/WebKit, conteúdo dentro de `<details>` sem o atributo `open` não aparece na impressão. O comportamento definido na seção de Design (`handleToggleTranscript(true)` abre `#apoio-transcricao`) deve ser verificado em teste para garantir que marcar `"Incluir a transcrição completa"` sempre imprima a transcrição.
3. **Coordenação de merge futuro com a frente paralela `sandbox/acesso-mobile` (`#51`):**
   - `sandbox/hierarquia-ata-ui` evolui a partir de `sandbox/ata-confiavel` (`9489eb51`), enquanto `sandbox/acesso-mobile` evolui em paralelo a partir de `a3c1fb61` e também toca `frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js`, `frontend/css/app.css` e `frontend/sw.js`.
   - Para facilitar a reconciliação futura antes do G5, manter os seletores CSS semânticos alinhados (`.meeting-ready-badge`, `.meeting-meta-compact`, `.delivery-actions-bar`, `.support-section`, `.support-card`, `.editor-sticky-bar`, `.btn-tertiary-danger`, `.danger-footer`, `.advanced-options`) e funções bem isoladas em `views.js`.
4. **Higiene de repositório público e escopo estrito:**
   - Proibido incluir código da demo 1-clique (`#29`) ou itens fora de escopo (`#27`, `#35`, `#36`, `#37`, `#48`, `#51`, Onda 3). `scripts/verify-hygiene.ps1` deve terminar com `exit 0`.

---

## Perguntas abertas do intent

1. **Organização exata dos blocos de apoio abaixo da ata (`#38`):** **Respondida.** Adotados três acordeões nativos `<details class="card support-card">` fechados por padrão logo abaixo da superfície da ata pronta: `Participantes (N) · Renomear falantes`, `Transcrição completa (N trechos)` e `Opções avançadas da reunião` (agrupando Reprocessar seguro `#42`, Gerar ata novamente e `.danger-footer` com Excluir `#44`). Garante zero formulários acima da ata, acessibilidade nativa e descoberta imediata pela contagem no `<summary>`.
2. **Comportamento de `"Compartilhar"` em navegadores desktop sem `navigator.share` (`#45`):** **Respondida.** Em mobile (`<= 768px`), **`"Compartilhar"`** é sempre o primeiro botão e o botão primário (`.btn-primary`), usando `navigator.share` nativo com fallback automático para área de transferência + aviso claro se indisponível. Em desktop (`> 768px`) onde `typeof navigator.share !== "function"`, **`"Copiar texto"`** assume o destaque primário visual e `"Compartilhar"` fica secundário com o mesmo fallback para área de transferência, evitando um botão principal enganoso no desktop.
3. **Coordenação futura de merge com `sandbox/acesso-mobile` (`#51`):** **Carregada adiante (G5 / integração entre sandboxes).** Esta onda permanece estritamente isolada em `sandbox/hierarquia-ata-ui` (sobre `sandbox/ata-confiavel`), adotando classes CSS e estrutura de `views.js` compatíveis com os nomes semânticos usados na outra frente para minimizar atrito de merge na consolidação de release pelo Maestro / `@afcc2000`.

---

## Risco

- **Classificação:** **`baixo` (`risk:low`)**
- **Justificativa:** Alteração 100% restrita à camada de apresentação da PWA (`frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js`, `frontend/css/app.css`, `frontend/css/print.css`, `frontend/sw.js`) e testes de contrato/E2E correspondentes. **Não** altera autenticação, permissões, CORS, schema SQLite, contratos de API `/api/v1/*`, pipeline de ML, fluxos de exclusão LGPD nem dependências (`pyproject.toml`/`uv.lock`). Todas as mudanças são auditáveis por testes automatizados + inspeção visual em `openbot_browser` e 100% reversíveis por `git revert`.

---

## Esforço

- **Esforço consolidado da Onda 2:** **`2`** (escala `1–5`)
- **WSJF recalculado (G2):** `(5 + 4 + 4) / 2 = 6.50` (anteriormente `4.33` com esforço estimado `3 (est.)`)
- **Detalhamento calibrado por item:**

| Item | Escopo técnico | Valor | Urgência | Redução de risco | Esforço (G2) | WSJF (G2) |
| --- | --- | --- | --- | --- | --- | --- |
| **Onda 2 (`hierarquia-ata-ui`)** | **Consolidado (`#38`, `#42`, `#45`, `#44`, `#29` corte, `#47`)** | **5** | **4** | **4** | **2** | **6.50** |
| `#42` | Função pura `safeDefaultReprocessProvider` + aviso `~340 MB` em `reprocessWithEngine` | 4 | 4 | 5 | 1 | 13.00 |
| `#45` | Hierarquia mobile/desktop de `"Compartilhar"` vs. `"Copiar texto"` + `"Baixar arquivo de texto"` | 5 | 4 | 3 | 1 | 12.00 |
| `#44` | Classe `.btn-tertiary-danger` + `.danger-footer` + `"Voltar ao histórico"` | 3 | 4 | 5 | 1 | 12.00 |
| `#29` (corte) | `<details>` fechados para opções avançadas + rótulos sem jargão ASR | 4 | 4 | 4 | 1 | 12.00 |
| `#47` | `#editor-sticky-bar` (`position: sticky; bottom: 0`) + `scroll-margin-bottom` | 4 | 3 | 3 | 1 | 10.00 |
| `#38` | Reordenação real do DOM da reunião + eliminação de metadados duplicados + 3 acordeões de apoio | 5 | 5 | 4 | 2 | 7.00 |
