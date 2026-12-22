# Changelog — Cras Atas

Todas as mudanças relevantes deste projeto são documentadas neste arquivo, seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [0.2.2-hierarquia-ata-ui] — 2026-12-22 *(Candidata ao Gate G5 — `sandbox/hierarquia-ata-ui`)*

### Resumo executivo

Entrega consolidada da **Onda 2 (`hierarquia-ata-ui`)** sobre o baseline `v0.2.1-ata-confiavel` (`9489eb51`), colocando o entregável principal no topo da tela da reunião e reduzindo atrito, jargão técnico e risco de toque acidental em toda a PWA Cras. Alterações 100% restritas à camada de apresentação (`frontend/`), testes e documentação: **zero alteração em backend, API `/api/v1/*`, schema SQLite, `pyproject.toml` ou `uv.lock`** (`av=None`, `torch=None`).

- **Issue de referência da onda:** [#69 (`feat: hierarquia-ata-ui`)](https://github.com/afcc2000/cras-atas/issues/69) (`Refs #38, #45, #47, #42, #44, #29` — somente o corte de jargão; demo em 1 clique fora de escopo)
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/hierarquia-ata-ui/intent.md) ([PR #70](https://github.com/afcc2000/cras-atas/pull/70)) · [`spec.md`](intent/hierarquia-ata-ui/spec.md) ([PR #71](https://github.com/afcc2000/cras-atas/pull/71)) · [`plan.md`](intent/hierarquia-ata-ui/plan.md) e [`spec-kit.yaml`](intent/hierarquia-ata-ui/spec-kit.yaml) ([PR #72](https://github.com/afcc2000/cras-atas/pull/72), rev. 2 [PR #77](https://github.com/afcc2000/cras-atas/pull/77))
- **Classificação de governança:** `risk:low` no delta isolado da Onda 2 (`WSJF = 6.50`, esforço `2`); promoção acumulada à `main` permanece sob governança `risk:high` do Gate humano **G5** (`@afcc2000`).
- **Versionamento:** `v0.2.2-hierarquia-ata-ui` dá sequência à linha `v0.2.x` de ondas empacotadas sobre `v0.2.0-cohere-asr` (`v0.2.1-ata-confiavel` → `v0.2.2-hierarquia-ata-ui`), sem mudança de contrato público (API, schema ou dependências) e com escopo estritamente de apresentação; `v0.3.0` fica reservado à próxima onda com nova capacidade (Onda 3).

### Adicionado (`Added`)

- **Ata primeiro na tela da reunião (`#38`, RF-01, CA-38.1..CA-38.5):**
  - `renderMeetingMain` (`frontend/js/views.js`) monta a tela em ordem real de DOM: cabeçalho compacto (título, selo `"Ata pronta"` / `"Ata pronta · editada"`, hora, duração e origem) → `section#entrega.delivery-surface` → `.support-section` com três `<details>` fechados por padrão (**Participantes**, **Transcrição completa** e **Opções avançadas da reunião**, que reúne reprocessar, gerar ata novamente e exclusão definitiva). O antigo `section#entrega` estático de `frontend/index.html` foi removido; zero `order` em CSS, preservando foco de teclado igual à ordem visual (WCAG 2.4.3).
  - Eliminação do cabeçalho interno duplicado da ata; estado `"Nenhuma fala detectada"` (`#30`) preservado em destaque, sem exibir seções vazias de ata pronta.
- **Barra de ações no topo e compartilhamento nativo como ação primária no mobile (`#45`, RF-02, CA-45.1..CA-45.3):**
  - Nova `.delivery-actions-bar` antes da ata com **Compartilhar**, **Copiar texto**, **Editar ata**, **Baixar arquivo de texto**, **Imprimir / PDF** e a caixa **Incluir a transcrição completa no envio, no arquivo e na impressão**; no celular com `navigator.share`, **Compartilhar** recebe o destaque primário e **Copiar texto** fica secundário; no desktop sem `navigator.share`, **Copiar texto** assume o fallback primário.
  - Rótulo `"Baixar arquivo de texto"` substitui `"Baixar .md"` e mensagens de status deixam de citar `.md`; conteúdo exportado permanece idêntico ao formato limpo em `pt-BR` da Onda 1 (`#32`).
- **Barra fixa de edição da ata (`#47`, RF-03, CA-47.1..CA-47.3):**
  - `#editor-sticky-bar` fixa no rodapé da viewport com **Cancelar edição**, **Salvar ata** e `#editor-status` (`role="status"`, `aria-live="polite"`), mantendo o fluxo de salvar/cancelar sem rolagem até o fim do formulário.
- **Estilos de hierarquia, mobile e impressão (`#38`, `#45`, `#47`):**
  - `frontend/css/app.css` (166 linhas novas) e `frontend/css/print.css` (27 linhas novas): barra de ações responsiva (botões da ata em 2 por linha no celular, PR #79), editor sticky, acordeões de apoio, `.btn-tertiary-danger`, reset de moldura aninhada de `#entrega` na impressão (PR #76) e sincronização de `details#apoio-transcricao.open` / `.print-exclude` / `#transcricao.is-hidden` com `#include-transcript`.
- **Cobertura automatizada da Onda 2:**
  - Novas suítes unitárias `tests/unit/test_frontend_wave2_css.py`, `tests/unit/test_frontend_wave2_layout.py` e `tests/unit/test_frontend_wave2_safety.py`, além do teste full-stack HTTP `test_fullstack_wave2_meeting_layout_contract_and_api_fields` em `tests/integration/test_fullstack_e2e.py`.

### Alterado (`Changed`)

- **Reprocessamento com padrão seguro (`#42`, RF-04, CA-42.1..CA-42.3):** `safeDefaultReprocessProvider` e o diálogo de reprocessamento só pré-selecionam motor já pronto no PC (o motor atual da reunião quando disponível, senão o padrão local); um motor que exige download (`~340 MB`) só é acionado por escolha explícita, com aviso de tamanho antes da confirmação e botão `"Baixar (~340 MB) e reprocessar"`. Confirmar sem alterar a seleção não dispara download. `handleReprocess` passa `state.health` a `asrProviderLabel`, evitando anunciar download de modelo já baixado.
- **Ações destrutivas com peso visual discreto (`#44`, RF-05, CA-44.1..CA-44.3):** `"Excluir"` no Histórico, `"Excluir definitivamente"` no processamento e no rodapé das opções avançadas passam a usar `.btn-tertiary-danger`, com hierarquia secundária e confirmação explícita em `#confirm-dialog` + `DELETE /api/v1/meetings/{id}` preservados (`RF-10` / LGPD).
- **Jargão técnico do motor ASR oculto do fluxo principal (`#29` — corte, RF-06, CA-29.1..CA-29.3):** seletores de motor na importação e no consentimento de gravação foram recolhidos em `<details>` **"Opções avançadas de transcrição"** (fechados por padrão), com rótulos orientados a benefício (`"Padrão rápido (já pronto no PC)"` e `"Alternativo para português (baixa ~340 MB no 1º uso)"`) e o padrão do servidor pré-selecionado. Se o modo pré-selecionado exigir download, o `<details>` abre para a escolha não ficar escondida. **Demo interativa em 1 clique / reunião de exemplo ficou fora de escopo.**
- **Service Worker e cache do App Shell:** `CACHE_NAME` elevado de `cras-atas-shell-v2` para **`cras-atas-shell-v3`** em `frontend/sw.js`, mantendo lista fechada `APP_SHELL` e bypass absoluto de `/api/` e métodos não-GET.

### Riscos conhecidos, pilha de sandboxes e pontos de atenção para o Gate G5

1. **Pilha acumulada de sandboxes pendentes de promoção à `main` (ordem de merge no G5):**
   - `main` permanece no commit inicial (`e43f12bd`). Quatro entregas formam hoje uma cadeia linear aguardando decisão humana de `@afcc2000`:
     1. `sandbox/mvp-cras-atas` (`85cbcdaa` · `v0.1.0-mvp`, Issue #1) → `main` via [PR #16](https://github.com/afcc2000/cras-atas/pull/16);
     2. `sandbox/cohere-transcribe-asr` (`a3c1fb61` · `v0.2.0-cohere-asr`, derivada de `85cbcdaa`, Issue #17) com pacote documental em [PR #49](https://github.com/afcc2000/cras-atas/pull/49);
     3. `sandbox/ata-confiavel` (`9489eb51` · `v0.2.1-ata-confiavel`, derivada de `a3c1fb61`, Issue #50) com pacote documental em [PR #66](https://github.com/afcc2000/cras-atas/pull/66);
     4. `sandbox/hierarquia-ata-ui` (`17b253fe` · `v0.2.2-hierarquia-ata-ui`, derivada de `9489eb51` **antes** do merge do PR #66, Issue #69) — este pacote de release.
   - **Conflitos documentais com o PR #66 (`release/ata-confiavel` @ `906be93e`):** `git merge-tree` aponta conflito de conteúdo em `Docs/STATE.md`, `CHANGELOG.md` e `intent/BACKLOG.md`. Como este pacote já incorpora o histórico de `v0.2.1-ata-confiavel` e `v0.2.0-cohere-asr` e mantém as entradas de `ata-confiavel` como `release (G5)`, a resolução é manter a versão desta onda nesses três arquivos (que é superset do PR #66) e conferir o diff antes de concluir. Nenhum arquivo de código conflita com o PR #66.
   - **Conflitos com a frente paralela `sandbox/acesso-mobile` (Issue #51, SHA atual `4f6d8d78`):** `git merge-tree` aponta conflito em `Docs/STATE.md`, `frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`, `intent/BACKLOG.md` e `tests/integration/test_fullstack_e2e.py`. As duas frentes usam o mesmo cache **`cras-atas-shell-v3`** em `frontend/sw.js`: o merge automático não acusa conflito nesse arquivo, por isso a integração deve elevar o cache para `cras-atas-shell-v4` (ou nome equivalente acordado) para evitar servir assets mistos de ondas diferentes. Resolução manual: manter os blocos de conexão/QR/offline da `acesso-mobile` e a ordem ata-primeiro/barra de ações/opções avançadas desta onda em `index.html`, `app.js` e `views.js`; preservar os dois conjuntos de testes em `test_fullstack_e2e.py`.
2. **Pontos manuais de UI para o G5 (`@afcc2000`):**
   - **Safari/iOS físico:** validar tela da reunião, folha nativa de **Compartilhar** (`navigator.share`), fallback de cópia e **impressão/PDF** (`@media print`, incluindo `details#apoio-transcricao` e a caixa "Incluir a transcrição").
   - **Primeira tela da ata em celular real:** o QA mediu em viewport `390×844` o título do resumo em `y=694` e o texto em `y=728–877`; com a barra do navegador reduzindo a altura útil, a primeira dobra real fica menor que `844px`. Conferir em aparelho físico se o selo `"Ata pronta"`, a barra de ações e o início do resumo continuam visíveis/acessíveis na primeira tela (ajuste de CSS, se necessário, em PR `fix/*` posterior).
3. **Pendências conhecidas registradas (não bloqueantes para G4, fora do escopo desta onda):**
   - **Nit do PR #80:** quando o modo pré-selecionado exige download e o usuário ainda não escolheu, as **opções avançadas reabrem ao voltar à aba** (`visibilitychange` → `refreshHealth()` → `syncAsrSelect`, `frontend/js/app.js:300`). Link: [review 6461272132](https://github.com/afcc2000/cras-atas/pull/80#pullrequestreview-6461272132).
   - **`error_message` do backend ainda cita `"Cohere"` e `"faster-whisper"`** (review do PR #75; ex.: `backend/cras_atas/services/asr_cohere.py:60-64` e `backend/cras_atas/services/worker.py:78-80`). A spec da Onda 2 proíbe alteração de backend; tratar em fatia futura.
   - **CI não roda nas bases `sandbox/*` desta onda:** `.github/workflows/ci.yml` segue monitorando apenas `sandbox/mvp-cras-atas`; incluir `main` (e, se desejado, as bases sandbox) nos gatilhos `push` e `pull_request` na promoção ou em PR `ci/*`.
4. **Mudanças de comportamento intencionais e compatibilidade:** `#38` remove o `#entrega` estático do HTML e o renderiza dinamicamente; `#44` mantém confirmação obrigatória antes de exclusão; `#29` só altera a apresentação (API `asr_provider`, `expected_speakers`, `reset_expected_speakers`, `/export`, `/minutes` e `DELETE` inalteradas). `#30` e `#33` da Onda 1 permanecem intactos.

### Procedimento de Rollback (`v0.2.2-hierarquia-ata-ui`)

- **Sem impacto em dados ou ambiente:** zero migração SQLite, zero alteração de API/backend e zero alteração em `pyproject.toml`/`uv.lock`.
- **Reversão integral da Onda 2 ao baseline `v0.2.1-ata-confiavel` (`9489eb51`):**
  ```powershell
  git revert --no-commit 9489eb51909dd13809a7ea2bdc05e63c7c9ad34f..HEAD
  git commit -m "revert: rollback hierarquia-ata-ui wave 2"
  ```
- **Reversão individual por PR/fatia:** `git revert -m 1 <SHA_DO_MERGE_DA_FATIA> --no-edit` (PRs #73, #76, #75, #79, #80; a emenda de plano #77 é documental).
- **Rollback só do cache PWA (se necessário em campo):** reverter `CACHE_NAME` em `frontend/sw.js` para `cras-atas-shell-v2` e republicar; o Service Worker limpa caches antigos com prefixo `cras-atas-shell-` automaticamente.
- **Nota:** como `main` permanece intacta em `e43f12bd`, antes do G5 basta não mergear o PR de promoção ou fechar o pacote.

### Checklist de Promoção Humana — Gate G5 (`@afcc2000`)

- [ ] Confirmar evidência verde da bateria final sobre `17b253fe` (`uv sync --locked`; `av=None`, `torch=None`; `ruff`; `407 passed, 1 skipped` em `tests/unit` + `test_fullstack_e2e.py`; `2 passed` em `ml_e2e` real com `faster-whisper` e `Cohere Transcribe 2 Nano`; `58 checks` em `verify-frontend-static.ps1 -Stage all`; `verify-hygiene.ps1` limpo).
- [ ] Promover na ordem: **PR #16 → PR #49 → PR #66 → esta onda** (`sandbox/hierarquia-ata-ui`), resolvendo os conflitos documentais do PR #66 conforme acima e conciliando `sandbox/acesso-mobile` (#51) com elevação do cache para `cras-atas-shell-v4`.
- [ ] **Manual em Safari/iOS físico:** tela da reunião, compartilhamento nativo e impressão/PDF.
- [ ] **Manual em celular real:** primeira tela da ata com a barra do navegador reduzindo a altura (referência QA em `390×844`: título do resumo em `y=694`, texto em `728–877`).
- [ ] Revisar as pendências conhecidas (nit do PR #80 em `app.js:300`, `error_message` do backend citando Cohere/faster-whisper, CI sem rodar nas bases sandbox) e decidir se entram em fatia/PR `ci/*` posterior.
- [ ] Incluir `main` nos gatilhos `push` e `pull_request` de `.github/workflows/ci.yml` na promoção à `main`.

---

## [0.2.1-ata-confiavel] — 2026-12-22 *(Candidata ao Gate G5 — `sandbox/ata-confiavel`)*

### Resumo executivo

Entrega consolidada da **Onda 1 (`ata-confiavel`)** sobre o baseline `v0.2.0-cohere-asr` (`a3c1fb61`), atacando as quatro falhas prioritárias identificadas na avaliação prática do **Cras Atas** (`#28`, `#33`, `#30`, `#32`): extração local determinística de decisões, ações reais e resumo em terceira pessoa em PT-BR; preservação de `expected_speakers` no reprocessamento; diagnóstico explícito e acionável para áudio sem fala; e exportação Markdown com data/hora em `pt-BR` no fuso local sem barras invertidas supérfluas para leitura crua e colagem direta no WhatsApp — com **zero migração de schema SQLite** e **zero novas dependências** (`pyproject.toml` e `uv.lock` inalterados; `av=None`, `torch=None`).

- **Issue de referência da onda:** [#50 (`feat: ata-confiavel`)](https://github.com/afcc2000/cras-atas/issues/50) (`Refs #28, #33, #30, #32`)
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/ata-confiavel/intent.md) ([PR #52](https://github.com/afcc2000/cras-atas/pull/52)) · [`spec.md`](intent/ata-confiavel/spec.md) ([PR #55](https://github.com/afcc2000/cras-atas/pull/55)) · [`plan.md`](intent/ata-confiavel/plan.md) e [`spec-kit.yaml`](intent/ata-confiavel/spec-kit.yaml) ([PR #57](https://github.com/afcc2000/cras-atas/pull/57))
- **Classificação de governança:** `risk:low` no delta isolado da Onda 1 (`WSJF = 7.00`, esforço `2`); promoção acumulada à `main` permanece sob governança `risk:high` do Gate humano **G5** (`@afcc2000`).

### Adicionado (`Added`)

- **Detecção e orientação explícita para áudio sem fala (`#30`, `RF-03`, `CA-30.1`..`CA-30.3`):**
  - Novo código `ErrorCode.NO_SPEECH_DETECTED` (`"no_speech_detected"`) e constante `NO_SPEECH_DETECTED_MESSAGE` no `MeetingWorker`, encerrando imediatamente após o ASR quando não há segmentos com texto útil (`0` chamadas desnecessárias a diarização/ata, zero ata fantasma vazia e preservação integral do áudio bruto e de `duration_sec`) ([PR #61](https://github.com/afcc2000/cras-atas/pull/61)).
  - Exibição de `"Nenhuma fala detectada"` na lista do Histórico (`statusLabel`) e card orientativo dedicado em `renderProcessingCard` (`frontend/js/views.js`, `role="status"`, zero `innerHTML`) com ações **"Processar novamente"**, **"Gravar ou importar outro áudio"** (`#/gravar`) e **"Excluir definitivamente"** ([PR #65](https://github.com/afcc2000/cras-atas/pull/65)).
- **Limpeza opcional explícita de `expected_speakers` no reprocessamento (`#33`, `RF-02`):**
  - Campo opcional `reset_expected_speakers: bool = False` em `ReprocessRequest` e `POST /api/v1/meetings/{id}/reprocess` para permitir retorno explícito à detecção automática de participantes quando desejado ([PR #61](https://github.com/afcc2000/cras-atas/pull/61)).
- **Cobertura automatizada de regressão da Onda 1 (`CA-28.5`, `CA-33.3`, `CA-30.1`..`CA-32.3`):**
  - Nova suíte unitária `tests/unit/test_minutes_extraction.py` para o roteiro sintético PT-BR de 2 vozes e casos de fronteira do extrator local, mais teste integrado HTTP `test_fullstack_wave1_contracts_and_no_speech_recovery` em `tests/integration/test_fullstack_e2e.py` ([PR #62](https://github.com/afcc2000/cras-atas/pull/62), [PR #65](https://github.com/afcc2000/cras-atas/pull/65)).

### Corrigido (`Fixed`)

- **Extração confiável de decisões, ações reais e resumo em 3ª pessoa (`#28`, `RF-01`, `CA-28.1`..`CA-28.4`):**
  - Segmentação por frase preservando `segment.id` em `evidence_segment_ids`, expansão de marcadores explícitos de decisão em PT-BR (`fica decidido`, `ficou decidido`, `decidimos`, `aprovado/aprovada`, `combinado/combinamos`, `acordado`, `definido`, `deliberado`, `fechamos que`, `optamos por`), filtro de saudações/aberturas e falas de condução (`vamos começar/iniciar/encerrar`), remoção de `\bvamos\b` solto em `_ACTION_PATTERN`, suporte a compromissos explícitos (`fico/fica/ficou responsável por`, `me comprometo`, `assumo`, verbos acionáveis de entrega), exclusividade por frase entre decisão e ação, extração limpa de `due_context` sem pontuação final e síntese factual do `summary` em 3ª pessoa compatível com propagação de renomeação de falantes ([PR #62](https://github.com/afcc2000/cras-atas/pull/62)).
- **Preservação de `expected_speakers` ao reprocessar (`#33`, `RF-02`, `CA-33.1`..`CA-33.2`):**
  - `Database.prepare_reprocess` passa a usar `COALESCE(?, expected_speakers)` quando `reset_expected_speakers=False`, evitando que reprocessamentos sem corpo (`{}`) ou com `expected_speakers: null` apaguem a contagem de participantes informada originalmente pelo usuário ([PR #61](https://github.com/afcc2000/cras-atas/pull/61)).
- **Exportação Markdown em `pt-BR` no fuso local e sem escapes supérfluos (`#32`, `RF-04`, `CA-32.1`..`CA-32.3`):**
  - `render_minutes_markdown` converte timestamps ISO-8601 com fuso/UTC para o fuso local da máquina no formato **`dd/mm/aaaa às HH:MM`** (mantendo ISO-8601 em `render_minutes_json`) e restringe `_escape_markdown` a `html.escape(..., quote=False)` + metacaracteres inline que afetam ênfase/código/link/tabela (`\`, `` ` ``, `*`, `_`, `[`, `]`, `~`, `|`) e prefixos de bloco apenas no início de linha, eliminando artefatos como `quarta\-feira` e `materiais\.` sem abrir brecha para `<script>` ou `[link](url)` ([PR #60](https://github.com/afcc2000/cras-atas/pull/60)).

### Riscos conhecidos, pilha de sandboxes e pontos de atenção para o Gate G5

1. **Pilha de sandboxes pendentes de promoção à `main` (ordem de merge no G5):**
   - `main` permanece no commit inicial (`e43f12bd`). Três sandboxes formam hoje uma cadeia linear acumulada aguardando decisão humana de `@afcc2000`:
     1. `sandbox/mvp-cras-atas` (`85cbcdaa` · `v0.1.0-mvp`) → `main` via [PR #16](https://github.com/afcc2000/cras-atas/pull/16);
     2. `sandbox/cohere-transcribe-asr` (`a3c1fb61` · `v0.2.0-cohere-asr`, derivada de `85cbcdaa`), com pacote documental aberto em [PR #49](https://github.com/afcc2000/cras-atas/pull/49);
     3. `sandbox/ata-confiavel` (`9489eb51` · `v0.2.1-ata-confiavel`, derivada de `a3c1fb61` antes do merge do PR #49), cujo pacote de release já incorpora também o histórico documental de `v0.2.0-cohere-asr` para evitar perda de rastreabilidade.
   - **Convergência com `sandbox/acesso-mobile` ([Issue #51](https://github.com/afcc2000/cras-atas/issues/51)):** branch irmã igualmente derivada de `a3c1fb61`; o único arquivo de código em comum com `ata-confiavel` é `frontend/js/views.js` (alteração cirúrgica em `statusLabel` e `renderProcessingCard`), além de `Docs/STATE.md`, `CHANGELOG.md` e `intent/BACKLOG.md`.
2. **Mudança comportamental intencional em áudio mudo (`#30`) e reprocesso sem body (`#33`):**
   - Áudios com `0` segmentos de fala úteis passam a encerrar com `status="failed"` e `error_code="no_speech_detected"` (`minutes=null`, `GET /export` → `404 minutes_not_ready`), em vez de `status="completed"` com ata vazia.
   - `POST /api/v1/meetings/{id}/reprocess` sem `expected_speakers` (ou com `null`) passa a preservar o valor salvo; para zerar de volta ao modo automático é necessário enviar `{"reset_expected_speakers": true}`.
3. **Fronteira honesta do motor extrativo offline (`#28`):** reuniões sem marcadores explícitos de decisão/compromisso continuam exibindo `"Nenhuma registrada na transcrição"` sem inferência generativa implícita (`RNF-07`, zero alucinação).
4. **Escopo de `.github/workflows/ci.yml`:** o workflow de CI permanece monitorando apenas `sandbox/mvp-cras-atas`; incluir `main` nos gatilhos `push` e `pull_request` durante a promoção humana no G5.

### Procedimento de Rollback (`v0.2.1-ata-confiavel`)

- **Sem impacto em dados ou ambiente:** zero migração SQLite e zero alteração em `pyproject.toml`/`uv.lock`.
- **Reversão integral da Onda 1 ao baseline `v0.2.0-cohere-asr` (`a3c1fb61`):**
  ```powershell
  git revert --no-commit a3c1fb6120aefdc8997104e76b19ce79b3877891..HEAD
  git commit -m "revert: rollback ata-confiavel wave 1"
  ```
- **Reversão individual por fatia (`A1`..`A4`):**
  ```powershell
  git revert -m 1 <SHA_DO_MERGE_DA_FATIA> --no-edit
  ```

### Checklist de Promoção Humana — Gate G5 (`@afcc2000`)

- [ ] Confirmar evidência verde da bateria final sobre `9489eb51` (`av=None` e `torch=None`, `ruff`, `366 passed, 1 skipped` em unit + full-stack E2E, `2 passed` em `ml_e2e` real, `58 checks` estáticos de frontend e `verify-hygiene.ps1` limpo).
- [ ] Definir estratégia de promoção da pilha acumulada à `main` (sequencial `#16` → `#49` → `ata-confiavel`, ou promoção consolidada após aprovação das ondas anteriores, reconciliando os 3 arquivos documentais `Docs/STATE.md`, `CHANGELOG.md` e `intent/BACKLOG.md`).
- [ ] Ao integrar com `sandbox/acesso-mobile` (#51), preservar o bloco `no_speech_detected` em `statusLabel` e `renderProcessingCard` (`frontend/js/views.js`).
- [ ] Na promoção à `main` (ou PR `ci/*` subsequente), incluir `main` nos gatilhos `push` e `pull_request` de `.github/workflows/ci.yml`.

---

## [0.2.0-cohere-asr] — 2026-12-21 *(Candidata ao Gate G5 — `sandbox/cohere-transcribe-asr`)*

### Resumo executivo

Evolução incremental sobre o MVP `v0.1.0-mvp` (`85cbcdaa`) adicionando o **Cohere Transcribe 2 Nano (450M, Apache 2.0)** como **motor local alternativo e selecionável de transcrição (ASR) em PT-BR**, executado 100% em CPU via `onnxruntime` + STFT Log-Mel em NumPy puro + `tokenizers` — com **zero novas dependências** em `pyproject.toml`/`uv.lock`, **zero `torch`**, **zero `av`**, **zero GPU NVIDIA/CUDA** e **zero `HF_TOKEN`**, mantendo o **`faster-whisper` como motor padrão seguro (*default*)** e preservando integralmente diarização (`sherpa-onnx`), alinhamento por palavra/segmento (`alignment.py`), geração de atas anti-alucinação, controles de LGPD e compatibilidade com **Windows 11 Smart App Control**.

- **Issue de referência:** [#17 (`feat: cohere-transcribe-asr`)](https://github.com/afcc2000/cras-atas/issues/17) ([PR #49](https://github.com/afcc2000/cras-atas/pull/49))
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/cohere-transcribe-asr/intent.md) ([PR #18](https://github.com/afcc2000/cras-atas/pull/18)) · [`spec.md`](intent/cohere-transcribe-asr/spec.md) e [`ADR-0006`](Docs/adr/0006-asr-alternativo-cohere-transcribe.md) ([PR #19](https://github.com/afcc2000/cras-atas/pull/19)) · [`plan.md`](intent/cohere-transcribe-asr/plan.md) e [`spec-kit.yaml`](intent/cohere-transcribe-asr/spec-kit.yaml) ([PR #20](https://github.com/afcc2000/cras-atas/pull/20)) · [`README.md`](README.md) · [`Docs/PRIVACY.md`](Docs/PRIVACY.md)
- **Classificação de governança:** `risk:high` (tratamento local de voz humana/LGPD, migração aditiva SQLite e download/restauração de pesos ONNX comunitários sob Windows 11 Smart App Control)

### Adicionado (`Added`)

- **Motor local `CohereTranscribeASR` em ONNX Runtime CPU + NumPy puro (`RF-02`, `RF-03`, `RNF-01`, `RNF-02`, `RNF-03`):**
  - Implementação em `backend/cras_atas/services/asr_cohere.py` com extração Log-Mel 128 bins em NumPy puro (sem `torch.stft`), chunking determinístico de até `35,0 s` pelo ponto de menor energia RMS, inferência em 4 grafos ONNX Runtime (`CPUExecutionProvider`, `ort.disable_telemetry_events()`), modos `verbatim` (padrão) e `clean`, e alinhador `CohereWordAligner` (CTC Viterbi + programação dinâmica) emitindo `WordTimestamp` monotônicos 100% compatíveis com `alignment.py` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
  - Factory `create_asr(provider, settings)` e exceções tipadas `ASRError` (`asr_failed`) / `ASRModelUnavailableError` (`asr_model_unavailable`) em `backend/cras_atas/services/asr.py` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
- **Provisionamento sob demanda no cache compartilhado com SHA-256 duplo (`RF-05`, `RNF-03`, `RNF-05`):**
  - Manifesto imutável dos 15 arquivos de `whisperian/cohere-transcribe-2.0-nano-onnx` fixado no commit `0f160e8363f4febc59b4d8524a12239995f25b5f`, com verificação SHA-256 e tamanho antes e após desempacotamento `byte-shuffle-gzip-v1` (`.bsgz`), proteção anti-path-traversal, escrita atômica em `%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano\` (~340 MB transferidos / ~546 MB restaurados) e switches `-IncludeCohere` / `-SkipDiarization` em `scripts/download-models.ps1` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
- **Seleção multi-provider por configuração, API e PWA Cras + fallback de 1 clique (`RF-01`, `RF-04`, `RF-06`, `RNF-04`, `RNF-06`):**
  - Variáveis `CRAS_ASR_PROVIDER` (`faster_whisper` padrão | `cohere_transcribe`), `CRAS_COHERE_TRANSCRIPT_MODE` (`verbatim` | `clean`) e `CRAS_COHERE_AUTO_DOWNLOAD` (`true` | `false`), migração SQLite aditiva e idempotente `meetings.asr_provider`, estado `preparing_model` e campos `asr_provider` / `asr_providers[]` em `GET /api/v1/health` sem expor caminhos locais ([PR #23](https://github.com/afcc2000/cras-atas/pull/23)).
  - `MeetingWorker` multi-provider mantendo no máximo 1 motor ASR residente em RAM (`close()` ao alternar provider e no `shutdown()`), suporte a `asr_provider` em `POST /api/v1/meetings` e `POST /api/v1/meetings/{id}/reprocess`, e preservação integral do áudio bruto em caso de falha de download/inferência ([PR #25](https://github.com/afcc2000/cras-atas/pull/25)).
  - Seletores de motor ASR na PWA (importação, modal de consentimento de gravação e painel `<details>` de reprocessamento com confirmação quando houver edições manuais), dicas dinâmicas de disponibilidade/download (~340 MB), botão primário de 1 clique **"Processar com faster-whisper (padrão)"** em falhas do Cohere, exibição do motor no cabeçalho da reunião e na aba **Privacidade** ([PR #21](https://github.com/afcc2000/cras-atas/pull/21), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).
- **Suíte E2E e higiene estendida (`RNF-05`, `RNF-06`):**
  - Teste real `test_real_ml_pipeline_cohere_on_synthetic_ptbr_meeting` (`-m ml_e2e`) offline pós-cache + testes full-stack HTTP cobrindo caminho feliz Cohere, falha controlada `asr_model_unavailable` → fallback `faster_whisper` → exclusão LGPD sem resíduos ([PR #24](https://github.com/afcc2000/cras-atas/pull/24), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).

### Alterado (`Changed`)

- **Cache do Service Worker e higiene de repositório público:** `CACHE_NAME` atualizado para `cras-atas-shell-v2` em `frontend/sw.js` (mantendo zero cache de `/api/`); `.gitignore` e `scripts/verify-hygiene.ps1` estendidos para bloquear `*.onnx.data`, `*.bsgz`, `*.f32` e `*.safetensors`; `README.md` e `Docs/PRIVACY.md` atualizados com operação, fallback e privacidade do motor Cohere ([PR #22](https://github.com/afcc2000/cras-atas/pull/22), [PR #23](https://github.com/afcc2000/cras-atas/pull/23), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).

### Procedimento de Rollback (`v0.2.0-cohere-asr`)

- **Rollback lógico imediato para o motor padrão:** definir `CRAS_ASR_PROVIDER=faster_whisper` e `CRAS_COHERE_AUTO_DOWNLOAD=false` no `.env` local e reiniciar `scripts/start-local.ps1` (`meetings.asr_provider` é aditiva e retrocompatível).

---

## [0.1.0-mvp] — 2026-12-15 *(Candidata ao Gate G5 — `sandbox/mvp-cras-atas`)*

### Resumo executivo

Primeira versão funcional ponta a ponta (**MVP `v0.1.0-mvp`**, pacote Python `0.1.0`) do **Cras Atas**: aplicação mobile-first (PWA instalável, preparada para empacotamento futuro na Google Play Store) acoplada a backend local no Windows 11 para gravação ou importação de reuniões presenciais em **português brasileiro (PT-BR)**, transcrição com separação automática de falantes (diarização open-source em CPU, sem GPU NVIDIA/CUDA) e geração de atas estruturadas editáveis e auditáveis sob controles explícitos de **LGPD** e compatibilidade com **Windows Smart App Control**.

- **Issue de referência:** [#1 (`feat: mvp-cras-atas`)](https://github.com/afcc2000/cras-atas/issues/1) ([PR #16](https://github.com/afcc2000/cras-atas/pull/16))
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/mvp-cras-atas/intent.md) · [`spec.md`](intent/mvp-cras-atas/spec.md) · [`plan.md`](intent/mvp-cras-atas/plan.md) · [`spec-kit.yaml`](intent/mvp-cras-atas/spec-kit.yaml) · [`Docs/PRIVACY.md`](Docs/PRIVACY.md) · [`Docs/adr/0001`..`0005`](Docs/adr/)
- **Classificação de governança:** `risk:high` (tratamento local de voz humana e conteúdo de reuniões presenciais em repositório público)

### Adicionado (`Added`)

- **Gravação presencial mobile e consentimento obrigatório (`RF-01`, `RF-02`, `CA-01`):**
  - Modal obrigatório de aviso e consentimento presencial antes de acionar `getUserMedia`, registrando `consent_confirmed_at` localmente ([PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - Captura via `MediaRecorder` (`audio/webm;codecs=opus` → `webm` → `mp4` `.m4a` → `ogg`) com pausar/retomar/encerrar, cronômetro `HH:MM:SS`, indicador funcional carmim + `aria-live`, Screen Wake Lock, proteção `beforeunload` e retry local de envio ([PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
- **Decodificação compatível com Smart App Control e pipeline ML local em CPU (`RF-03`, `RF-04`, `RF-05`, `RNF-01`, `CA-02`):**
  - Upload em streaming (`CRAS_MAX_UPLOAD_MB=250`), nomenclatura segura por UUID v4, probe rápido e decodificação dos 5 formatos contratados (`.m4a`, `.mp3`, `.wav`, `.webm`, `.ogg`) para PCM 16 kHz mono `float32` via `imageio-ffmpeg` (`subprocess` com `shell=False`, `[tool.uv] exclude-dependencies = ["av"]` e override opcional via `IMAGEIO_FFMPEG_EXE`) ([PR #9](https://github.com/afcc2000/cras-atas/pull/9), [PR #10](https://github.com/afcc2000/cras-atas/pull/10)).
  - Reconhecimento de fala PT-BR em CPU `int8` com `faster-whisper` (CTranslate2, Silero VAD e `word_timestamps=True` via adaptador `faster_whisper.audio` sem pacote `av`), diarização open-source com `sherpa-onnx` (`pyannote-segmentation-3-0` `int8` + `nemo_en_titanet_small.onnx` verificados por SHA-256 sem `HF_TOKEN`) e alinhamento temporal determinístico ([PR #10](https://github.com/afcc2000/cras-atas/pull/10)).
  - Fila local serializada (`MeetingWorker`, `max_workers=1`), máquina de estados persistida em SQLite, recuperação pós-reinício (`server_restarted`) e reprocessamento sem perda do áudio bruto (`POST /api/v1/meetings/{id}/reprocess`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11)).
- **Renomeação global, ata estruturada anti-alucinação e exportação (`RF-06`, `RF-07`, `RF-08`, `RF-09`, `RNF-07`, `CA-03`, `CA-04`):**
  - Renomeação transacional de falantes (`PATCH /api/v1/meetings/{id}/speakers`) com propagação imediata na transcrição e nos campos estruturados da ata ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - Motor padrão 100% offline `local_extractive` com as 5 seções obrigatórias, ancoragem factual em `evidence_segment_ids` e declaração literal `"Nenhuma registrada na transcrição"` para categorias ausentes, mais adaptador opcional `openai_compatible` com guardrail de opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` e fallback automático ([PR #8](https://github.com/afcc2000/cras-atas/pull/8)).
  - Editor manual de ata (`PATCH /api/v1/meetings/{id}/minutes`), regeneração protegida contra sobrescrita acidental (`409 minutes_edited` sem `force=true`) e exportação via cópia, Web Share API, download `.md` (com ou sem transcrição) e folha `@media print` para PDF ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #8](https://github.com/afcc2000/cras-atas/pull/8), [PR #13](https://github.com/afcc2000/cras-atas/pull/13), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
- **Conectividade segura, privacidade LGPD, Design System Cras e operação Windows 11 (`RF-10`, `RNF-02`..`RNF-06`, `CA-05`, `CA-06`):**
  - Scripts PowerShell 5.1 (`bootstrap.ps1`, `download-models.ps1`, `start-local.ps1`) com bind padrão em loopback (`127.0.0.1:8420`), modo HTTPS via `Tailscale Serve` (`-ExposeTailscale`) e pareamento autenticado por `CRAS_ACCESS_TOKEN` (`POST /api/v1/auth/pair`, cookie `HttpOnly; SameSite=Strict` e header `X-Cras-Token`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #7](https://github.com/afcc2000/cras-atas/pull/7)).
  - Histórico local com busca/paginação e exclusão definitiva LGPD (`DELETE /api/v1/meetings/{id}` cancelando job ativo, removendo diretório físico de áudio e registros SQLite com `ON DELETE CASCADE` + `PRAGMA secure_delete = ON`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - PWA instalável fiel ao padrão visual Cras (*"O Amanhecer do Corvo"*), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), renderização DOM 100% segura (zero `innerHTML`), conformidade WCAG 2.2 AA + `prefers-reduced-motion` ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #13](https://github.com/afcc2000/cras-atas/pull/13), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - CI GitHub Actions (`.github/workflows/ci.yml`), auditorias automatizadas (`verify-frontend-static.ps1`, `verify-hygiene.ps1`), runbook operacional Windows 11 (`README.md`) e política de privacidade / quadro de avaliação Google Play *Data Safety* (`Docs/PRIVACY.md`) ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #7](https://github.com/afcc2000/cras-atas/pull/7), [PR #12](https://github.com/afcc2000/cras-atas/pull/12)).
