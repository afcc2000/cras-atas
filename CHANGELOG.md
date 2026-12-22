# Changelog — Cras Atas

Todas as mudanças relevantes deste projeto são documentadas neste arquivo, seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) e [SemVer](https://semver.org/lang/pt-BR/).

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
