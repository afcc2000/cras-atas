# Plan: Motor ASR Alternativo Cohere Transcribe 2 Nano (450M) no Cras Atas (`cohere-transcribe-asr`)

- **Autor:** Arquiteto (squad SDLC)
- **Issue viva:** [#17](https://github.com/afcc2000/cras-atas/issues/17)
- **Spec vinculante (G2 mergeada):** [`intent/cohere-transcribe-asr/spec.md`](./spec.md)
- **ADR vinculante (G2 mergeada):** [`Docs/adr/0006-asr-alternativo-cohere-transcribe.md`](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md) *(complementa [ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md) e [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md))*
- **Contrato travado:** [`intent/cohere-transcribe-asr/spec-kit.yaml`](./spec-kit.yaml) (`spec_version: 1` · `locked_at: 2026-12-15T18:33:14-03:00`)
- **Branch-base isolada:** `sandbox/cohere-transcribe-asr` · SHA base `646d2e67ea5bd33bdff2bf3bd54339bd1d89b848` *(trava humana absoluta em `main`, `sandbox/mvp-cras-atas`, PR #16 e G5)*
- **Risco:** `alto` (`risk:high` — voz humana/LGPD, migração SQLite sobre `v0.1.0-mvp`, download/desempacotamento ONNX comunitário sob Windows 11 Smart App Control) · **Esforço:** `3` · **WSJF:** `3.33` · **Gate:** G3 (Plan)

---

## Premissas e restrições técnicas invioláveis

1. **Zero alterações em `pyproject.toml` e `uv.lock`:** 100% da implementação reutiliza as dependências já travadas e homologadas sob Windows 11 Smart App Control (`VerifiedAndReputablePolicyState = 1`): `onnxruntime==1.32.0`, `tokenizers==0.23.3`, `numpy==2.5.5`, `imageio-ffmpeg==0.8.2`, `faster-whisper==1.2.1` e `sherpa-onnx==2.0.4`. `av` (`PyAV`) e `torch` continuam fisicamente ausentes (`find_spec('av') is None`, `find_spec('torch') is None`).
2. **Fonte pública imutável com dupla verificação SHA-256:** todos os 15 arquivos do bundle Apache 2.0 vêm exclusivamente de `https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/0f160e8363f4febc59b4d8524a12239995f25b5f/<asset>` (`gated=False`, zero `HF_TOKEN`), gravados somente no cache compartilhado `<models_dir>/cohere-transcribe-2.0-nano/` (`%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano\` no Windows).
3. **Integridade do pipeline existente (zero regressão):** `backend/cras_atas/services/alignment.py`, `diarization.py`, `audio.py`, `minutes.py`, `export.py`, `auth.py`, `frontend/css/{tokens,app,print}.css`, `pyproject.toml` e `uv.lock` permanecem **100% intactos**. `faster-whisper` permanece como motor ASR padrão (*default*).
4. **Atualização explícita e atômica dos 3 testes unitários estritos de contrato:** `tests/unit/test_auth_and_config.py`, `tests/unit/test_health_and_auth_routes.py` e `tests/unit/test_db_and_lgpd.py` pertencem todos à fatia `C1` junto aos módulos de contrato que verificam, mantendo 100% das asserções originais e estendendo os contratos aditivos sem sobreposição com nenhuma outra fatia.
5. **Isolamento absoluto de branch e ambiente Windows PowerShell 5.1:** todos os PRs de fatia miram exclusivamente `sandbox/cohere-transcribe-asr` (nunca `main`, `dev` ou `sandbox/mvp-cras-atas`), e todos os comandos de prova executam em Windows PowerShell 5.1 usando `uv` portátil (sem Node.js, Python global, Docker ou CUDA).

---

## Arquivos que mudam

Inventário fechado dos **33 arquivos** do Build (G4): **31 alterados** e **2 novos** (`backend/cras_atas/services/asr_cohere.py` e `tests/unit/test_cohere_asr.py`). **Zero sobreposição de arquivos entre fatias na mesma leva — e zero arquivo compartilhado entre fatias em toda a iniciativa.**

| Caminho | Ação | Fatia | Leva | Finalidade |
| --- | --- | --- | --- | --- |
| `.gitignore` | alterado | C1 | 1 | Adicionar bloqueio estrito para `*.onnx.data`, `*.bsgz` e `*.f32` (pesos e tabelas do Cohere) |
| `.env.example` | alterado | C1 | 1 | Adicionar `CRAS_ASR_PROVIDER=faster_whisper`, `CRAS_COHERE_TRANSCRIPT_MODE=verbatim` e `CRAS_COHERE_AUTO_DOWNLOAD=true` |
| `.github/workflows/ci.yml` | alterado | C1 | 1 | Adicionar branch `sandbox/cohere-transcribe-asr` em `pull_request.branches` e `push.branches` |
| `scripts/verify-hygiene.ps1` | alterado | C1 | 1 | Estender regex de binários proibidos para `onnx\.data\|bsgz\|f32\|safetensors` e exigir `*.onnx.data`/`*.bsgz`/`*.f32` no `.gitignore` |
| `backend/cras_atas/config.py` | alterado | C1 | 1 | Constantes Cohere (`COHERE_MODEL_DIRNAME`, `COHERE_MODEL_NAME`, `COHERE_DOWNLOAD_SIZE_MB`, `COHERE_REQUIRED_FILES`), `has_cohere_model()`, campos `Settings` (`asr_provider`, `cohere_transcript_mode`, `cohere_auto_download`) e métodos `cohere_model_dir()`, `is_cohere_ready()`, `effective_asr_model()` |
| `backend/cras_atas/logging_utils.py` | alterado | C1 | 1 | Adicionar `"asr_provider"` e `"asr_model"` a `SAFE_FIELDS` (evita redaction dos metadados técnicos de ASR nos logs do worker) |
| `backend/cras_atas/schemas.py` | alterado | C1 | 1 | Adicionar `ASRProvider`, `MeetingStatus.PREPARING_MODEL` (em `ACTIVE_STATUSES`/`STAGE_LABELS`/`STAGE_PROGRESS`), `ErrorCode.ASR_MODEL_UNAVAILABLE` e `ASR_FAILED`, `ASRProviderStatusOut`, campos aditivos em `HealthResponse`, `MeetingSummaryOut` e `ReprocessRequest` |
| `backend/cras_atas/db.py` | alterado | C1 | 1 | Coluna `asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'` no fim de `meetings`, migração idempotente em `init_db()` (`PRAGMA table_info` + `ALTER TABLE`), atualização retrocompatível de `_meeting_out`, `create_meeting` e `prepare_reprocess` |
| `backend/cras_atas/routes/health.py` | alterado | C1 | 1 | Expor `asr_provider`, `asr_model=settings.effective_asr_model()` e `asr_providers[]` sem caminhos locais; preservar `status="ok"` no padrão `faster_whisper` mesmo sem Cohere baixado |
| `tests/conftest.py` | alterado | C1 | 1 | Aceitar argumento opcional `asr_provider: ASRProvider \| str = ASRProvider.FASTER_WHISPER` na fixture `make_meeting` |
| `tests/unit/test_auth_and_config.py` | alterado | C1 | 1 | Atualizar `PLAN_DEFAULTS`, `HealthResponse.model_fields` e `.gitignore` check; testar defaults/validação Cohere, `is_cohere_ready()`, `effective_asr_model()`, `SAFE_FIELDS` e ausência de `av`/`torch` |
| `tests/unit/test_health_and_auth_routes.py` | alterado | C1 | 1 | Atualizar asserção estrita de `/api/v1/health` com `asr_provider` e `asr_providers`; cobrir Cohere pronto vs ausente, `auto_download=False` e zero caminhos locais |
| `tests/unit/test_db_and_lgpd.py` | alterado | C1 | 1 | Atualizar `EXPECTED_COLUMNS["meetings"]` com `"asr_provider"`; testar migração idempotente sobre banco legado `v0.1.0-mvp`, persistência/troca de `asr_provider` em `create_meeting`/`prepare_reprocess` e recovery de `preparing_model` |
| `frontend/js/api.js` | alterado | C2 | 1 | Atualizar `reprocessMeeting(meetingId, { expectedSpeakers = null, asrProvider = null, signal } = {})` incluindo `asr_provider` no corpo JSON somente quando `asrProvider !== null` |
| `frontend/js/recorder.js` | alterado | C2 | 1 | Atualizar `buildMeetingFormData({ ..., asrProvider = null })` anexando `asr_provider` ao `FormData` somente quando informado |
| `tests/unit/test_frontend_static_and_contracts.py` | alterado | C2 | 1 | Preservar 100% dos checks existentes e validar contratos de `asr_provider` em `api.js` e `recorder.js` |
| `README.md` | alterado | C3 | 1 | Documentar motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0, CPU), `CRAS_ASR_PROVIDER`, `CRAS_COHERE_*`, `download-models.ps1 -IncludeCohere`, `ml_e2e` Cohere e fallback `faster-whisper` |
| `Docs/PRIVACY.md` | alterado | C3 | 1 | Documentar download opcional sob demanda dos pesos Apache 2.0 (~340 MB) no cache compartilhado com SHA-256, operação 100% offline pós-cache e telemetria ONNX Runtime desativada |
| `backend/cras_atas/services/models.py` | alterado | C4 | 2 | Manifesto imutável dos 15 arquivos (`0f160e83...`) com SHA-256 duplo, desempacotamento `byte-shuffle-gzip-v1`, anti-path-traversal, `ensure_cohere_model()`, CLI `--include-cohere` e `--skip-diarization` |
| `scripts/download-models.ps1` | alterado | C4 | 2 | Adicionar switches `-IncludeCohere` e `-SkipDiarization` delegando o download/restauração Cohere para `uv run --locked python -m cras_atas.services.models` (sem duplicar hashes no `.ps1`) |
| `backend/cras_atas/services/asr_cohere.py` | **novo** | C4 | 2 | `extract_log_mel_features()` (NumPy puro), `chunk_audio()`, `CohereWordAligner` (CTC Viterbi + DP com atribuição Apache-2.0), `CohereTranscribeASR` (4 sessões ORT CPU, `disable_telemetry_events()`, `prepare()`, `close()`, `transcribe()`) |
| `backend/cras_atas/services/asr.py` | alterado | C4 | 2 | `ASRError`, `ASRModelUnavailableError`, `FasterWhisperASR.close()` e factory `create_asr(provider, settings)` |
| `tests/unit/test_cohere_asr.py` | **novo** | C4 | 2 | Suíte offline completa: manifesto SHA-256 dos 15 arquivos, `.bsgz` unpack/corrompido/traversal, zero `av`/`torch`, STFT NumPy, chunking >35s, 4 sessões ORT mockadas (`verbatim`/`clean`), `CohereWordAligner` + `alignment.py`, `create_asr()` e `ASRModelUnavailableError` |
| `tests/integration/test_ml_pipeline_e2e.py` | alterado | C4 | 2 | Preservar 100% do teste `faster-whisper` e adicionar `test_real_ml_pipeline_cohere_on_synthetic_ptbr_meeting` (`@pytest.mark.ml_e2e`) com `CohereTranscribeASR` offline pós-cache + `SherpaOnnxDiarizer` + `alignment.py` + `LocalExtractiveMinutesGenerator` |
| `backend/cras_atas/services/worker.py` | alterado | C5 | 3 | `MeetingWorker(..., asr_factory=None)`, cache de 1 motor ASR ativo com `close()` ao alternar provider e no `shutdown()`, estágio `preparing_model`, captura de `ASRModelUnavailableError`/`ASRError` preservando áudio, `asr_model=effective_asr_model(provider)` em `create_job` e `asr_provider`/`asr_model` nos logs |
| `backend/cras_atas/routes/meetings.py` | alterado | C5 | 3 | Aceitar `asr_provider` opcional em `POST /api/v1/meetings` (default `settings.asr_provider`) e repassar `payload.asr_provider` em `POST /api/v1/meetings/{id}/reprocess` |
| `backend/cras_atas/main.py` | alterado | C5 | 3 | Aceitar `asr_factory` opcional em `create_app()` e repassar para `MeetingWorker` (100% retrocompatível) |
| `tests/unit/test_meetings_api.py` | alterado | C5 | 3 | Testes de seleção `cohere_transcribe` no upload/reprocess, 400 para provider inválido, troca de motor com `close()`, estágio `preparing_model`, falha `asr_model_unavailable` preservando áudio + recuperação com `faster_whisper` e logs sem PII |
| `frontend/index.html` | alterado | C6 | 4 | Seletores `#import-asr-provider` e `#consent-asr-provider` + `.field-hint` + estilo acessível para `details.card summary` sobre os tokens Cras |
| `frontend/js/views.js` | alterado | C6 | 4 | Incluir `"preparing_model"` em `ACTIVE_STATUSES`, helpers `asrProviderLabel`/`asrProviderHint`, motor em `meetingHeader`, fallback 1-clique em `renderProcessingCard`, `<details>` de reprocessamento em `renderMeetingMain` e disponibilidade em `renderPrivacyRuntime` |
| `frontend/js/app.js` | alterado | C6 | 4 | Sincronizar seletores/dicas com `/health`, propagar `asrProvider` em gravação/pendingUpload/importação, atualizar `handleReprocess` com `asrProvider` e confirmação em ata editada |
| `frontend/sw.js` | alterado | C6 | 4 | Incrementar `CACHE_NAME` para `"cras-atas-shell-v2"` para invalidar App Shell antigo preservando 100% das travas anti-cache de `/api/` |
| `tests/integration/test_fullstack_e2e.py` | alterado | C6 | 4 | Preservar testes existentes e adicionar ciclo HTTP completo com `cohere_transcribe` + falha controlada `asr_model_unavailable` seguida de recuperação com `faster_whisper` preservando áudio e exclusão LGPD |

*(Distribuição sem sobreposição: `C1` = 13, `C2` = 3, `C3` = 2, `C4` = 6, `C5` = 4, `C6` = 5 → **33 arquivos** no total, sendo **31 alterados** e **2 novos**; **0** alterações em `pyproject.toml`, `uv.lock`, `alignment.py`, `diarization.py`, `audio.py`, `minutes.py`, `export.py`, `auth.py` ou `frontend/css/*`.)*

---

## Ordem do trabalho

O trabalho executa em **4 levas (ondas) estritamente acíclicas**, com máximo de **3 fatias paralelas por leva** e **zero sobreposição de arquivos**. Cada PR de fatia passa por **QA** e **Revisor** antes do auto-merge em `sandbox/cohere-transcribe-asr`.

```mermaid
flowchart LR
    subgraph L1["Leva 1 (Fundação + Contratos JS + Docs — 3 em paralelo)"]
        C1["C1 · Sênior (Dev-1)\nSettings + Schemas + SQLite Migration\n+ /health + Logs + Higiene/CI\n+ 3 Testes Estritos"]
        C2["C2 · Padrão (Dev-2)\napi.js + recorder.js\n+ Contrato Frontend"]
        C3["C3 · Padrão (Dev-3)\nREADME.md +\nDocs/PRIVACY.md"]
    end

    subgraph L2["Leva 2 (Pipeline ML Cohere)"]
        C4["C4 · Sênior (Dev-1)\nmodels.py (15 SHA-256 + .bsgz) +\ndownload-models.ps1 + asr_cohere.py\n+ asr.py + test_cohere_asr + ml_e2e"]
    end

    subgraph L3["Leva 3 (Worker + API /meetings)"]
        C5["C5 · Sênior (Dev-1)\nMeetingWorker multi-provider +\nroutes/meetings.py + main.py +\ntest_meetings_api.py"]
    end

    subgraph L4["Leva 4 (PWA Cras + Full-Stack E2E + Browser Audit)"]
        C6["C6 · Sênior (Dev-1)\nindex.html + views.js + app.js + sw.js\n+ test_fullstack_e2e.py\n+ Auditoria openbot_browser"]
    end

    C1 --> C4
    C1 --> C5
    C4 --> C5
    C1 --> C6
    C2 --> C6
    C5 --> C6
```

1. **Leva 1 (`C1` ∥ `C2` ∥ `C3`):** mobiliza os 3 Devs simultaneamente sem nenhum arquivo em comum. `C1` entrega a fundação backend, migração SQLite, `/health`, higiene/CI e atualiza atomicamente os 3 testes estritos; `C2` prepara `api.js`/`recorder.js` e seus testes de contrato; `C3` atualiza `README.md` e `Docs/PRIVACY.md`.
2. **Leva 2 (`C4`):** após o merge de `C1`, Dev-1 implementa o provisionamento SHA-256 duplo + `.bsgz` em `models.py`/`download-models.ps1`, o motor completo `CohereTranscribeASR` em `asr_cohere.py` + factory em `asr.py`, a suíte unitária offline `test_cohere_asr.py` e o teste real `ml_e2e` em CPU sem `av`/`torch`/CUDA/`HF_TOKEN`.
3. **Leva 3 (`C5`):** após o merge de `C1` e `C4`, Dev-1 conecta o `MeetingWorker` multi-provider (com liberação de memória `close()`, `preparing_model` e tratamento de falhas preservando áudio), as rotas `/api/v1/meetings` e `/reprocess` e `create_app(..., asr_factory=None)`.
4. **Leva 4 (`C6`):** após o merge de `C1`, `C2` e `C5`, Dev-1 entrega a interface PWA Cras completa (`index.html`, `views.js`, `app.js`, bump `sw.js` para `v2`), os testes E2E full-stack HTTP (`test_fullstack_e2e.py`) e a auditoria real no `openbot_browser` em `390×844` e `1280×800`.

---

## Fatias

| Fatia | Leva | Perfil | Risco | Depende de | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **C1** | 1 | `sênior` | `alto` | — | `.gitignore`, `.env.example`, `.github/workflows/ci.yml`, `scripts/verify-hygiene.ps1`, `backend/cras_atas/config.py`, `backend/cras_atas/logging_utils.py`, `backend/cras_atas/schemas.py`, `backend/cras_atas/db.py`, `backend/cras_atas/routes/health.py`, `tests/conftest.py`, `tests/unit/test_auth_and_config.py`, `tests/unit/test_health_and_auth_routes.py`, `tests/unit/test_db_and_lgpd.py` | Configurações `CRAS_ASR_PROVIDER`/`CRAS_COHERE_*`, `SAFE_FIELDS` com `asr_provider`/`asr_model`, `ASRProvider`/`PREPARING_MODEL`/`ErrorCode`/`ASRProviderStatusOut`/`HealthResponse`, migração SQLite idempotente `meetings.asr_provider`, `/api/v1/health` multi-provider, regras de higiene `.onnx.data`/`.bsgz`/`.f32`, CI na `sandbox/cohere-transcribe-asr` e atualização atômica dos 3 testes estritos. | `uv run ruff check backend tests`; `uv run pytest tests/unit -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **C2** | 1 | `padrão` | `baixo` | — | `frontend/js/api.js`, `frontend/js/recorder.js`, `tests/unit/test_frontend_static_and_contracts.py` | Suporte retrocompatível a `asrProvider` em `reprocessMeeting` (`api.js`) e `buildMeetingFormData` (`recorder.js`) + atualização da suíte de contrato frontend (preservando 100% das asserções existentes). | `uv run ruff check tests`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` |
| **C3** | 1 | `padrão` | `baixo` | — | `README.md`, `Docs/PRIVACY.md` | Documentar Cohere Transcribe 2 Nano opcional (CPU, Apache 2.0, `CRAS_ASR_PROVIDER`, `download-models.ps1 -IncludeCohere`, `ml_e2e`, fallback `faster-whisper`) no `README.md` e transparência de download/SHA-256/offline/telemetria ORT desativada em `Docs/PRIVACY.md`. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1`; `git diff --check` |
| **C4** | 2 | `sênior` | `alto` | `C1` | `backend/cras_atas/services/models.py`, `scripts/download-models.ps1`, `backend/cras_atas/services/asr_cohere.py` *(novo)*, `backend/cras_atas/services/asr.py`, `tests/unit/test_cohere_asr.py` *(novo)*, `tests/integration/test_ml_pipeline_e2e.py` | Manifesto completo dos 15 arquivos (`0f160e83...`) com SHA-256 duplo + restauração `byte-shuffle-gzip-v1` + `ensure_cohere_model()` + `-IncludeCohere`; motor `CohereTranscribeASR` em `onnxruntime` CPU + NumPy STFT + `CohereWordAligner` (CTC/DP) sem `torch`/`av`; `ASRError`/`ASRModelUnavailableError`/`create_asr()`; testes unitários offline e teste real `ml_e2e` PT-BR 2 falantes. | `uv run python -c "import importlib.util; assert importlib.util.find_spec('av') is None; assert importlib.util.find_spec('torch') is None"`; `uv run ruff check backend tests`; `uv run pytest tests/unit -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny -IncludeCohere`; `$env:CRAS_TEST_WHISPER_MODEL='tiny'; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` |
| **C5** | 3 | `sênior` | `alto` | `C1`, `C4` | `backend/cras_atas/services/worker.py`, `backend/cras_atas/routes/meetings.py`, `backend/cras_atas/main.py`, `tests/unit/test_meetings_api.py` | `MeetingWorker` multi-provider com 1 motor residente em memória (`close()` na troca e `shutdown()`), estágio `preparing_model` apenas quando Cohere baixa sob demanda, mapeamento `asr_model_unavailable`/`asr_failed` preservando áudio, `asr_provider` em `POST /meetings` e `POST /reprocess`, `asr_factory` em `create_app()` e testes completos de API/worker. | `uv run ruff check backend tests`; `uv run pytest tests/unit -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **C6** | 4 | `sênior` | `alto` | `C1`, `C2`, `C5` | `frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js`, `frontend/sw.js`, `tests/integration/test_fullstack_e2e.py` | Seletores de motor ASR na importação e consentimento com dicas dinâmicas de `/health`, `"preparing_model"` em `ACTIVE_STATUSES`, cabeçalho da reunião, botão 1-clique **"Processar com faster-whisper (padrão)"** em falhas Cohere, `<details>` de reprocessamento com confirmação em ata editada, aba Privacidade, `sw.js` `v2`, E2E full-stack HTTP e auditoria real no `openbot_browser`. | `uv run ruff check backend tests`; `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` + auditoria `openbot_browser` em `http://127.0.0.1:8420` |

---

## Contratos e assinaturas exatas entre fatias

Um engenheiro que nunca viu conversas anteriores deve conseguir implementar cada fatia integralmente a partir das especificações abaixo.

### 1. Configuração, logging, schemas, SQLite e `/health` (`C1`)

#### 1.1 `.env.example`, `.gitignore`, `scripts/verify-hygiene.ps1` e `.github/workflows/ci.yml`
- **`.gitignore`:** adicionar na seção `# --- Pesos de modelos e downloads parciais ---`:
  ```gitignore
  *.onnx.data
  *.bsgz
  *.f32
  ```
- **`.env.example`:** adicionar na seção de transcrição (logo antes de `CRAS_WHISPER_MODEL`, sem valores sensíveis):
  ```dotenv
  # Motor ASR padrao: faster_whisper (padrao seguro) | cohere_transcribe
  CRAS_ASR_PROVIDER=faster_whisper
  # Modo de saida do Cohere Transcribe 2 Nano: verbatim (fidelidade literal) | clean
  CRAS_COHERE_TRANSCRIPT_MODE=verbatim
  # true = baixa ~340 MB no cache compartilhado no primeiro uso do Cohere; false = exige download previo
  CRAS_COHERE_AUTO_DOWNLOAD=true
  ```
- **`scripts/verify-hygiene.ps1`:**
  - Atualizar a regra `"recording or model binary"` para:
    `(?i)\.(?:wav|mp3|m4a|webm|ogg|oga|opus|flac|aac|3gp|mp4|onnx|onnx\.data|bsgz|f32|safetensors|tar\.bz2|part)$`
  - Incluir `"*.onnx.data"`, `"*.bsgz"`, `"*.f32"` em `$requiredIgnoreRules`.
- **`.github/workflows/ci.yml`:** adicionar `- sandbox/cohere-transcribe-asr` sob `on.pull_request.branches` e `on.push.branches` (mantendo `- sandbox/mvp-cras-atas` e nunca adicionando `main`).

#### 1.2 `backend/cras_atas/config.py`
```python
ASRProviderName = Literal["faster_whisper", "cohere_transcribe"]
CohereTranscriptMode = Literal["verbatim", "clean"]

COHERE_MODEL_DIRNAME = "cohere-transcribe-2.0-nano"
COHERE_MODEL_NAME = "cohere-transcribe-2.0-nano"
COHERE_DOWNLOAD_SIZE_MB = 340
COHERE_REQUIRED_FILES: tuple[str, ...] = (
    "config.json",
    "processor_config.json",
    "frontend.f32",
    "tokenizer.json",
    "encoder/model_with_timestamps.onnx",
    "encoder/model.onnx.data",
    "cache_init/model.onnx",
    "cache_init/model.onnx.data",
    "decoder/model.onnx",
    "decoder/model.onnx.data",
    "alignment/model.onnx",
    "alignment_tokenizer/tokenizer.json",
    "alignment_tokenizer/tokenizer_config.json",
)

def has_cohere_model(models_dir: Path) -> bool:
    root = Path(models_dir) / COHERE_MODEL_DIRNAME
    return all(_non_empty_file(root / rel_path) for rel_path in COHERE_REQUIRED_FILES)
```
Novos campos e métodos em `Settings`:
- `asr_provider: ASRProviderName = "faster_whisper"`
- `cohere_transcript_mode: CohereTranscriptMode = "verbatim"`
- `cohere_auto_download: bool = True`
- `def cohere_model_dir(self) -> Path: return self.resolve_models_dir() / COHERE_MODEL_DIRNAME`
- `def is_cohere_ready(self) -> bool: return has_cohere_model(self.resolve_models_dir())`
- `def effective_asr_model(self, provider: str | None = None) -> str:` retorna `COHERE_MODEL_NAME` se `(provider or self.asr_provider) == "cohere_transcribe"` senão `self.whisper_model`.

#### 1.3 `backend/cras_atas/logging_utils.py`
Adicionar `"asr_provider"` e `"asr_model"` ao conjunto `SAFE_FIELDS` (mantendo todos os campos existentes e a política de redaction para qualquer outro campo).

#### 1.4 `backend/cras_atas/schemas.py`
- `class ASRProvider(StrEnum):`
  - `FASTER_WHISPER = "faster_whisper"`
  - `COHERE_TRANSCRIBE = "cohere_transcribe"`
- `MeetingStatus`: adicionar `PREPARING_MODEL = "preparing_model"` (entre `DECODING` e `TRANSCRIBING`):
  - Incluir `MeetingStatus.PREPARING_MODEL` em `ACTIVE_STATUSES`;
  - `STAGE_LABELS[MeetingStatus.PREPARING_MODEL] = "Preparando modelo de transcrição"`;
  - `STAGE_PROGRESS[MeetingStatus.PREPARING_MODEL] = 25`.
- `ErrorCode`: adicionar `ASR_MODEL_UNAVAILABLE = "asr_model_unavailable"` e `ASR_FAILED = "asr_failed"`.
- `class ASRProviderStatusOut(_Model):`
  ```python
  class ASRProviderStatusOut(_Model):
      id: ASRProvider
      label: str
      model: str
      ready: bool
      is_default: bool
      download_size_mb: int | None = None
  ```
- `HealthResponse`: manter os 9 campos existentes e adicionar:
  - `asr_provider: ASRProvider`
  - `asr_providers: list[ASRProviderStatusOut]`
- `MeetingSummaryOut`: adicionar `asr_provider: ASRProvider = ASRProvider.FASTER_WHISPER` (valor default preserva compatibilidade com fixtures/testes existentes como `test_minutes_and_export.py`).
- `ReprocessRequest`: adicionar `asr_provider: ASRProvider | None = None`.

#### 1.5 `backend/cras_atas/db.py`
- `SCHEMA_SQL`: adicionar `asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'` como **última coluna** de `CREATE TABLE IF NOT EXISTS meetings (...)` (após `updated_at`), garantindo ordem idêntica de colunas entre bancos novos e bancos legados `v0.1.0-mvp` migrados via `ALTER TABLE`.
- `Database.init_db()`: após `conn.executescript(SCHEMA_SQL)`, executar migração idempotente:
  ```python
  columns = {row["name"] for row in conn.execute("PRAGMA table_info(meetings)").fetchall()}
  if "asr_provider" not in columns:
      conn.execute(
          "ALTER TABLE meetings ADD COLUMN asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'"
      )
  ```
- `_meeting_out(row)`: incluir `asr_provider=ASRProvider(row["asr_provider"])`.
- `create_meeting(..., expected_speakers: int | None, asr_provider: ASRProvider | str = ASRProvider.FASTER_WHISPER) -> MeetingSummaryOut`: grava `str(ASRProvider(asr_provider))` em `meetings.asr_provider`.
- `prepare_reprocess(self, meeting_id: str, expected_speakers: int | None = None, asr_provider: ASRProvider | str | None = None) -> MeetingSummaryOut | None`: quando `asr_provider is not None`, atualiza `asr_provider = str(ASRProvider(asr_provider))`; quando `None`, preserva `meetings.asr_provider` atual (`asr_provider = COALESCE(?, asr_provider)`).

#### 1.6 `backend/cras_atas/routes/health.py`
- `cohere_ready = settings.is_cohere_ready()` (em `try/except OSError: cohere_ready = False`).
- `default_provider = ASRProvider(settings.asr_provider)`.
- `asr_ready = True if default_provider == ASRProvider.FASTER_WHISPER else (cohere_ready or settings.cohere_auto_download)`.
- `status = "ok" if (diarization_ready and asr_ready and disk_free_mb > 0) else "degraded"`.
- `asr_model = settings.effective_asr_model()`.
- `asr_providers` na ordem fixa `[faster_whisper, cohere_transcribe]`:
  1. `ASRProviderStatusOut(id=ASRProvider.FASTER_WHISPER, label=f"faster-whisper ({settings.whisper_model})", model=settings.whisper_model, ready=True, is_default=(default_provider == ASRProvider.FASTER_WHISPER), download_size_mb=None)`
  2. `ASRProviderStatusOut(id=ASRProvider.COHERE_TRANSCRIBE, label="Cohere Transcribe 2 Nano (450M)", model=COHERE_MODEL_NAME, ready=cohere_ready, is_default=(default_provider == ASRProvider.COHERE_TRANSCRIBE), download_size_mb=COHERE_DOWNLOAD_SIZE_MB)`

#### 1.7 Atualização explícita dos 3 testes estritos em `C1`
1. **`tests/unit/test_auth_and_config.py`:**
   - Acrescentar `"CRAS_ASR_PROVIDER": "faster_whisper"`, `"CRAS_COHERE_TRANSCRIPT_MODE": "verbatim"`, `"CRAS_COHERE_AUTO_DOWNLOAD": "true"` a `PLAN_DEFAULTS`;
   - Acrescentar `"asr_provider"` e `"asr_providers"` ao conjunto exato em `test_schema_contract_constants_and_validation()`;
   - Acrescentar `"*.onnx.data"`, `"*.bsgz"`, `"*.f32"` em `test_gitignore_blocks_private_and_generated_paths()`;
   - Adicionar testes para rejeição de `asr_provider="invalido"` e `cohere_transcript_mode="outro"`, `cohere_model_dir()`, `is_cohere_ready()` (falso quando falta 1 arquivo ou arquivo tem 0 bytes; verdadeiro quando todos os 13 existem > 0 B), `effective_asr_model()`, `SAFE_FIELDS` contendo `"asr_provider"`/`"asr_model"` (sem vazar PII), e contrato de runtime sem `av` nem `torch` (`onnxruntime >= 1.28`).
2. **`tests/unit/test_health_and_auth_routes.py`:**
   - Atualizar o dicionário esperado em `test_health_reports_public_status_without_secrets_or_paths` incluindo `"asr_provider": "faster_whisper"` e `"asr_providers": [...]`;
   - Adicionar testes verificando: (a) padrão `faster_whisper` retorna `status="ok"` mesmo com `cohere_transcribe.ready == False`; (b) `asr_provider="cohere_transcribe"` + `cohere_auto_download=False` sem pesos retorna `status="degraded"`, e vira `status="ok"` quando os 13 arquivos existem; (c) nenhum caminho de disco aparece na resposta.
3. **`tests/unit/test_db_and_lgpd.py`:**
   - Adicionar `"asr_provider"` ao final de `EXPECTED_COLUMNS["meetings"]`;
   - Adicionar teste de migração idempotente criando um SQLite com o schema exato do `v0.1.0-mvp` (15 colunas em `meetings`, sem `asr_provider`), inserindo uma reunião legada, chamando `db.init_db()` duas vezes e comprovando que a reunião legada passa a ler `asr_provider == ASRProvider.FASTER_WHISPER`;
   - Testar `create_meeting(..., asr_provider=ASRProvider.COHERE_TRANSCRIBE)`, `prepare_reprocess(..., asr_provider=None)` (preserva) vs `prepare_reprocess(..., asr_provider=ASRProvider.FASTER_WHISPER)` (altera), e `recover_interrupted_jobs()` recuperando reuniões em `MeetingStatus.PREPARING_MODEL`.

---

### 2. Transporte HTTP e FormData Frontend (`C2`)

- **`frontend/js/api.js`:**
  ```js
  export function reprocessMeeting(
    meetingId,
    { expectedSpeakers = null, asrProvider = null, signal } = {},
  ) {
    const body = { expected_speakers: expectedSpeakers };
    if (asrProvider !== null && asrProvider !== undefined && asrProvider !== "") {
      body.asr_provider = asrProvider;
    }
    return request(meetingPath(meetingId, "/reprocess"), {
      method: "POST",
      body,
      signal,
    });
  }
  ```
- **`frontend/js/recorder.js`:**
  ```js
  export function buildMeetingFormData({
    blob,
    filename,
    sourceType,
    consentConfirmed = false,
    title = "",
    expectedSpeakers = null,
    asrProvider = null,
  }) {
    ...
    const cleanProvider = String(asrProvider || "").trim();
    if (cleanProvider) {
      form.append("asr_provider", cleanProvider);
    }
    return form;
  }
  ```
- **`tests/unit/test_frontend_static_and_contracts.py`:** manter 100% dos testes existentes e adicionar verificação de que `api.js` contém `asr_provider` em `reprocessMeeting` e `recorder.js` aceita `asrProvider` / `form.append("asr_provider", ...)`.

---

### 3. Documentação Operacional e Privacidade (`C3`)

- **`README.md`:** adicionar subseção **"Motor ASR alternativo: Cohere Transcribe 2 Nano (450M)"** explicando: `faster-whisper` continua como padrão seguro; seleção por reunião na PWA ou via `CRAS_ASR_PROVIDER=cohere_transcribe` no `.env`; `CRAS_COHERE_TRANSCRIPT_MODE=verbatim|clean` e `CRAS_COHERE_AUTO_DOWNLOAD=true|false`; pré-download opcional via `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -IncludeCohere` (~340 MB em `%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano`, 100% local e offline pós-cache, Apache 2.0, CPU sem CUDA, zero `PyAV`/Smart App Control); comando `ml_e2e` atualizado; recuperação sem perda de áudio voltando para `faster-whisper`.
- **`Docs/PRIVACY.md`:** atualizar § "Configuração padrão: processamento local" registrando o modelo opcional público Apache 2.0 (`Cohere Transcribe 2 Nano`, ~340 MB, verificação SHA-256) baixado sob demanda sem envio de áudio, operação 100% offline pós-cache e desativação explícita da telemetria do ONNX Runtime (`ort.disable_telemetry_events()`). Zero segredos, IPs privados ou e-mails pessoais.

---

### 4. Manifesto SHA-256, Download `.bsgz` e Motor `CohereTranscribeASR` (`C4`)

#### 4.1 Manifesto imutável dos 15 arquivos em `backend/cras_atas/services/models.py`

- **Commit travado:** `COHERE_REPO_COMMIT = "0f160e8363f4febc59b4d8524a12239995f25b5f"`
- **URL base fixa (HTTPS, sem `HF_TOKEN`):**
  `COHERE_BASE_URL = f"https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/{COHERE_REPO_COMMIT}"`
- **Bloco `.bsgz`:** `COHERE_BSGZ_BLOCK_BYTES = 1024 * 1024` (`1 048 576` bytes).
- **Estrutura imutável `@dataclass(frozen=True) class CohereAssetSpec`:** `(target_rel, asset_rel, encoding, expected_bytes, expected_sha256, asset_bytes, asset_sha256)`.
- **Tabela completa e exata de todos os 15 ativos (SHA-256 de 64 caracteres verificados contra o commit `0f160e83...`):**

| `target_rel` | `asset_rel` | `encoding` | `asset_bytes` | `asset_sha256` | `expected_bytes` | `expected_sha256` |
| --- | --- | --- | ---: | --- | ---: | --- |
| `config.json` | `config.json` | `raw` | `11722` | `116dbc63cec3d0e1b0400ae0cc97e834b6e8367229179e69c83798c566786a4f` | `11722` | `116dbc63cec3d0e1b0400ae0cc97e834b6e8367229179e69c83798c566786a4f` |
| `processor_config.json` | `processor_config.json` | `raw` | `1187` | `c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773` | `1187` | `c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773` |
| `LICENSE` | `LICENSE` | `raw` | `11358` | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` | `11358` | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| `NOTICE.md` | `NOTICE.md` | `raw` | `1047` | `04a97d8d67c65624225f57f43a505157ec20eb997070364bc628c118c76ce374` | `1047` | `04a97d8d67c65624225f57f43a505157ec20eb997070364bc628c118c76ce374` |
| `frontend.f32` | `frontend.f32` | `raw` | `133184` | `9146ac7cbdcc9daa9d28e4ef7ee9959b44a6990a30e8af2698ead4ab49176f9f` | `133184` | `9146ac7cbdcc9daa9d28e4ef7ee9959b44a6990a30e8af2698ead4ab49176f9f` |
| `tokenizer.json` | `tokenizer.json` | `raw` | `1816684` | `e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5` | `1816684` | `e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5` |
| `encoder/model_with_timestamps.onnx` | `encoder/model_with_timestamps.onnx` | `raw` | `525031` | `0978b13c8fc9389338e8df61bd10f8ad18176c97977ab37df6d9a14f233e28fb` | `525031` | `0978b13c8fc9389338e8df61bd10f8ad18176c97977ab37df6d9a14f233e28fb` |
| `encoder/model.onnx.data` | `encoder/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `205877976` | `c1bbe19608d61f0296c2c3e54b7423e68ead2a347bef7350dd688d5f434d4ea9` | `339908608` | `1d7d711fcf022efc109bc9bc76b683fb4dba174cc4af4b61cfe3155ff1b0b8f1` |
| `cache_init/model.onnx` | `cache_init/model.onnx` | `raw` | `11955` | `a890b3b7f34edc7a721852155380418f3cc95c8f88204c07a4005aa8756b7888` | `11955` | `a890b3b7f34edc7a721852155380418f3cc95c8f88204c07a4005aa8756b7888` |
| `cache_init/model.onnx.data` | `cache_init/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `4206269` | `95a43b7152f665fe9616e9fa5886bed9f3ed9b69bb99b214d4b811c4d2213cc6` | `4874240` | `dd3593f02f13bdce47c0c2be0ec510dc55cc22c811b76e6c7292ec7f773187ab` |
| `decoder/model.onnx` | `decoder/model.onnx` | `raw` | `235381` | `29a52b7c228dce41c68e9ca404449d29de05280aa237fe48c3ce655a6de3a8fa` | `235381` | `29a52b7c228dce41c68e9ca404449d29de05280aa237fe48c3ce655a6de3a8fa` |
| `decoder/model.onnx.data` | `decoder/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `70880047` | `eedfd7c657c4ac80c3d81348776754c6d99d62d7480e07b7f0394064800c6225` | `142659584` | `71b41f9a8fc277cb8a7b84960341ade869e37b64f9707d37a914aab3163d3ae6` |
| `alignment/model.onnx` | `alignment/model.onnx` | `raw` | `53866384` | `e8d96f56a20f784674850d326ff3db525b3e8671661a8d279c4c01b3529797a7` | `53866384` | `e8d96f56a20f784674850d326ff3db525b3e8671661a8d279c4c01b3529797a7` |
| `alignment_tokenizer/tokenizer.json` | `alignment_tokenizer/tokenizer.json` | `raw` | `1639617` | `f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587` | `1639617` | `f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587` |
| `alignment_tokenizer/tokenizer_config.json` | `alignment_tokenizer/tokenizer_config.json` | `raw` | `269` | `0c661b8af99274bf302673793b8e85ae90050d330a8be42cf121f61c64c75f68` | `269` | `0c661b8af99274bf302673793b8e85ae90050d330a8be42cf121f61c64c75f68` |

- **Função `restore_byte_shuffle_gzip(source: Path, destination: Path, expected_bytes: int, expected_sha256: str, block_bytes: int = COHERE_BSGZ_BLOCK_BYTES) -> None`:**
  - Lê `gzip.open(source, "rb")` em blocos de `count = min(remaining, block_bytes)`;
  - Se `len(block) != count` → `ModelError("Arquivo compactado truncado.")`;
  - Desfaz transposição de 4 bytes: `aligned = (count // 4) * 4; restored = np.frombuffer(block[:aligned], dtype=np.uint8).reshape(4, -1).T.tobytes() + block[aligned:]`;
  - Grava em `destination` (`.part`) atualizando `hashlib.sha256()`;
  - Após `remaining == 0`, exige `stream.read(1) == b""` (senão `ModelError("Arquivo compactado excede o tamanho esperado.")`);
  - Exige `destination.stat().st_size == expected_bytes` e `digest.hexdigest() == expected_sha256.lower()`.
- **Função `ensure_cohere_model(models_dir: Path, downloader: Downloader | None = None, manifest: Sequence[CohereAssetSpec] = COHERE_MODEL_MANIFEST) -> Path`:**
  - Destino raiz: `cohere_dir = Path(models_dir) / COHERE_MODEL_DIRNAME`.
  - Anti-path-traversal em `target_rel` e `asset_rel`: rejeita `Path(rel).is_absolute()`, `".."` em `Path(rel).parts` e exige `target.resolve().is_relative_to(cohere_dir.resolve())` (lançando `ModelError`).
  - Idempotente: se `target.is_file()` com `stat().st_size == spec.expected_bytes` e `_matches(target, spec.expected_sha256)`, pula o ativo sem rede.
  - Para `raw`: baixa para `.part`, valida tamanho + `asset_sha256`, faz `_atomic_place(part, target, spec.expected_sha256)`.
  - Para `byte-shuffle-gzip-v1`: baixa `.bsgz` para diretório temporário em `target.parent`, valida tamanho + `asset_sha256`, restaura para `.part` via `restore_byte_shuffle_gzip(...)`, faz `_atomic_place(part, target, spec.expected_sha256)` e limpa temporários em `finally`.
- **CLI `python -m cras_atas.services.models download`:** adicionar `--include-cohere` (`action="store_true"`) e `--skip-diarization` (`action="store_true"`).
- **`scripts/download-models.ps1`:** adicionar `[switch]$IncludeCohere` e `[switch]$SkipDiarization`. Quando `-IncludeCohere` for passado, invoca `& $uv run --locked python -m cras_atas.services.models download --models-dir $root --skip-diarization --skip-whisper --include-cohere`. **Regra crítica:** NÃO duplicar hashes SHA-256 de 64 caracteres do Cohere dentro de `download-models.ps1` para preservar integralmente `tests/unit/test_audio_and_alignment.py::test_model_pins_match_download_script`.

#### 4.2 Motor `backend/cras_atas/services/asr_cohere.py` (novo módulo, zero `torch`, zero `av`)
Incluir cabeçalho de atribuição Apache 2.0 referenciando Cohere Labs (`CohereLabs/cohere-transcribe-2.0-nano`), Masterx e Hugging Face Transformers (`CohereAsrV2`).

1. **Extração Log-Mel 100% NumPy (`extract_log_mel_features(audio: np.ndarray, tables: np.ndarray, *, n_fft: int = 512, win_length: int = 400, hop_length: int = 160, feature_bins: int = 128, preemphasis: float = 0.97, dither: float = 1e-5) -> dict[str, np.ndarray]`):**
   - `count = audio.shape[0]`, `valid_frames = count // hop_length` (se `valid_frames < 2`: levanta `ValueError`).
   - Dither determinístico com semente `count`: `rng = np.random.default_rng(count); wave = audio.astype(np.float32, copy=True) + np.float32(dither) * rng.standard_normal(count).astype(np.float32)`.
   - Pré-ênfase: `pre = np.empty_like(wave); pre[0] = wave[0]; pre[1:] = wave[1:] - np.float32(preemphasis) * wave[:-1]`.
   - `frontend.f32` (`dtype="<f4"`, `133 184` bytes = `33 296` floats): `window = tables[:win_length]` centralizada em `n_fft` (`pad_l = (n_fft - win_length) // 2 = 56`, `padded_window[56:456] = window`); `mel = tables[win_length:].reshape(feature_bins, n_fft // 2 + 1)` (`128 × 257`).
   - *Center-padding* constante de `n_fft // 2 = 256` zeros em ambos os lados (`np.pad(pre, (256, 256), mode="constant")`), janelamento via `np.lib.stride_tricks.sliding_window_view(padded, n_fft)[::hop_length]`, `spec = np.fft.rfft(frames * padded_window, n=n_fft, axis=-1)`, `power = spec.real.astype(np.float32) ** 2 + spec.imag.astype(np.float32) ** 2`, `mel_spec = np.log(power @ mel.T + np.float32(2.0 ** -24))`.
   - Máscara e normalização por canal (`valid_frames - 1`): `mask = np.arange(num_frames)[None, :] < valid_frames` (`bool`), média/desvio amostral sobre `mask`, `(values - mean) / (np.sqrt(var) + np.float32(1e-5)) * mask[:, :, None]`.
   - Retorna `{"input_features": values.astype(np.float32), "attention_mask": mask}` (shapes `(1, T, 128)` e `(1, T)`).
2. **Chunking determinístico (`chunk_audio(audio: np.ndarray, *, max_chunk_samples: int = 560_000, boundary_search_samples: int = 80_000, energy_window_samples: int = 1600) -> Iterator[tuple[int, np.ndarray]]`):**
   - Retorna `(offset_samples, chunk)`. Quando `end < len(audio)`, busca o índice de menor energia RMS (`float(np.mean(audio[o : o + energy_window_samples] ** 2))`) em `range(max(start, end - boundary_search_samples), end - energy_window_samples, energy_window_samples)`.
   - Chunks residuais com `< 2 * hop_length` (`320` amostras = `20 ms`) são descartados com segurança.
3. **Sessões ONNX Runtime e decodificação (`_run_session`, `_decode_merged`):**
   - Chamar `ort.disable_telemetry_events()` antes de criar sessões.
   - 4 sessões em `providers=["CPUExecutionProvider"]`, `ORT_ENABLE_ALL`, `intra_op_num_threads=self.cpu_threads`, `inter_op_num_threads=1`, `enable_cpu_mem_arena=(graph == "decoder/model.onnx")`:
     1. `encoder/model_with_timestamps.onnx` → inputs `input_features`, `attention_mask`; outputs `last_hidden_state`, `attention_mask`, `timestamp_hidden`, `boundary_hidden`.
     2. `cache_init/model.onnx` → inputs `encoder_outputs.last_hidden_state`, `encoder_outputs.attention_mask`; outputs cross-attention KV-cache.
     3. `decoder/model.onnx` → inputs `cross_bias = np.where(mask[:, None, None, :], np.float32(0), np.float32(-1e4))`, `past_key_values.*` inicializados como `np.empty((1, int(item.shape[1]), 0, int(item.shape[3])), dtype=np.float32)`, `input_ids` (`int64`), `position_ids` (`int64`); loop guloso com prompt PT `verbatim` `[13764, 7, 4, 5, 221, 149]` ou `clean` `[13764, 7, 4, 5, 222, 149]` (lido de `config.json["onnx_bundle"]["prompts"]["pt"][mode]`), `eos_token_id=3`, `max_length=512`, atualizando `past_key_values.<k> = outputs["present.<k>"]`.
     4. `alignment/model.onnx` → inputs `input_features`, `attention_mask`, `timestamp_hidden`, `boundary_hidden`; outputs `word_timestamp_logits`, `word_boundary_logits`.
   - Normalização de nomes via `canonical(name) = name.removeprefix("input.").removeprefix("output.")`.
4. **Alinhador de palavras (`CohereWordAligner`):**
   - Implementa `label_spans(scores, labels, blank, subsampling)` (CTC Viterbi) e `_place_word_boundaries(start_scores, end_scores, anchors, window, penalty, min_duration)` (DP) em NumPy puro + `tokenizers.Tokenizer` + `tokenizers.pre_tokenizers.Metaspace(replacement="▁", prepend_scheme="never", split=True)`.
   - Usa parâmetros de `processor_config.json`: `subsampling_factor=8`, `word_boundary_window_frames=48`, `word_boundary_penalty=0.05`, `word_boundary_min_duration_frames=6`, `hop_length=160`, `sampling_rate=16000`.
   - Converte cada palavra alinhada em `WordTimestamp(start=w_start, end=w_end, word=(" " + token if idx > 0 else token), probability=None)` garantindo monotonicidade (`w_start >= prev_start`, `w_end >= w_start`) e compatibilidade direta com `alignment.py` linha 139 (`current.texts[-1] + word.word`).
   - Se `text` for não vazio mas o alinhador retornar lista vazia ou `start is None`, emite `RawASRSegment(start=chunk_start, end=max(chunk_end, chunk_start + 0.01), text=text, words=[], confidence=None)` preservando o texto integral.
5. **Classe `CohereTranscribeASR` (implementa `ASRProtocol`):**
   - `__init__(self, models_dir: Path, *, transcript_mode: str = "verbatim", auto_download: bool = True, cpu_threads: int = 0, language: str = "pt", downloader: Downloader | None = None)`
   - `@classmethod def from_settings(cls, settings: Settings) -> CohereTranscribeASR`
   - `def prepare(self) -> Path`: garante prontidão sob `self._lock`; se `not has_cohere_model(self.models_dir)`: se `not self.auto_download` lança `ASRModelUnavailableError(...)`; se `self.auto_download` chama `ensure_cohere_model(self.models_dir, downloader=self._downloader)` convertendo `ModelError`/`OSError` em `ASRModelUnavailableError` (sem expor caminhos locais).
   - `def transcribe(self, samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE) -> list[RawASRSegment]`: valida `sample_rate == 16000`, `float32` 1D contíguo não vazio (`AudioDecodeError` se vazio), rejeita não-finitos (`ASRError`), chama `_load_runtime()`, executa chunk a chunk e devolve `list[RawASRSegment]` monotônicos. Falhas inesperadas de sessão ORT são encapsuladas em `ASRError` sem expor caminhos locais.
   - `def close(self) -> None`: sob `self._lock`, zera referências às 4 sessões ORT, `tokenizer`, `aligner` e `tables` para liberação imediata de memória.

#### 4.3 Exceções e Factory em `backend/cras_atas/services/asr.py`
```python
class ASRError(RuntimeError):
    code: str = ErrorCode.ASR_FAILED

class ASRModelUnavailableError(ASRError):
    code: str = ErrorCode.ASR_MODEL_UNAVAILABLE

# Em FasterWhisperASR:
def close(self) -> None:
    with self._lock:
        self._model = None

def create_asr(provider: ASRProvider | str, settings: Settings) -> ASRProtocol:
    resolved = ASRProvider(provider)
    if resolved == ASRProvider.FASTER_WHISPER:
        return FasterWhisperASR.from_settings(settings)
    if resolved == ASRProvider.COHERE_TRANSCRIBE:
        from cras_atas.services.asr_cohere import CohereTranscribeASR

        return CohereTranscribeASR.from_settings(settings)
    raise ValueError(f"Provedor ASR nao suportado: {provider}")
```

---

### 5. `MeetingWorker`, Rotas `/api/v1/meetings/*` e `create_app()` (`C5`)

- **`backend/cras_atas/services/worker.py`:**
  - `ASRFactory = Callable[[ASRProvider, Settings], ASRProtocol]`
  - `MeetingWorker.__init__(self, settings, db, *, asr=None, diarizer=None, minutes_generator=None, decoder=None, asr_factory=None)`
  - Mantém `self._injected_asr = asr` (se não `None`, usado diretamente em todos os jobs — 100% retrocompatível com testes unitários existentes!), `self._asr_factory = asr_factory`, `self._active_asr_provider: ASRProvider | None = None`, `self._active_asr: ASRProtocol | None = None`.
  - `_get_asr(self, provider: ASRProvider) -> ASRProtocol`: sob `self._ml_lock`, se `self._injected_asr is not None` retorna `self._injected_asr`; se `self._active_asr is not None and self._active_asr_provider == provider` retorna `self._active_asr`; caso contrário chama `close()` (com `contextlib.suppress(Exception)`) no motor anterior, instancia `(self._asr_factory or create_asr)(provider, self.settings)` e armazena `(provider, engine)`.
  - `shutdown()`: além de encerrar o `ThreadPoolExecutor`, fecha e limpa `self._active_asr` sob `self._ml_lock`.
  - `_process(meeting_id)`:
    - Resolve `provider = ASRProvider(record.get("asr_provider") or self.settings.asr_provider)` e `asr_model = self.settings.effective_asr_model(provider)`.
    - `job_id = self.db.create_job(meeting_id, asr_model=asr_model, diarization_model=DIARIZATION_MODEL_NAME)`.
    - Em `_run_pipeline`: após `DECODING`, se `self._injected_asr is None` e `provider == ASRProvider.COHERE_TRANSCRIBE` e `not self.settings.is_cohere_ready()` e `self.settings.cohere_auto_download`:
      1. `self._advance(meeting_id, MeetingStatus.PREPARING_MODEL, duration_sec=round(duration_sec, 3))`
      2. Obtém `engine = self._get_asr(provider)` e, se `hasattr(engine, "prepare")`, executa `engine.prepare()` antes de avançar para `MeetingStatus.TRANSCRIBING`.
    - Captura `ASRModelUnavailableError` → `_fail(..., ErrorCode.ASR_MODEL_UNAVAILABLE, ASR_MODEL_UNAVAILABLE_MESSAGE, exc_info=False, asr_provider=str(provider), asr_model=asr_model)`.
    - Captura `ASRError` → `_fail(..., ErrorCode.ASR_FAILED, ASR_FAILED_MESSAGE, exc_info=True, asr_provider=str(provider), asr_model=asr_model)`.
    - Mantém `RuntimeError` genérico em `ErrorCode.PROCESSING_FAILED` (preservando `test_status_processing_failure_marks_failed_without_leaking_details`).
    - Logs `meeting_processed` e `meeting_failed` incluem `asr_provider=str(provider)` e `asr_model=asr_model`.
- **`backend/cras_atas/routes/meetings.py`:**
  - `POST /api/v1/meetings`: aceita `asr_provider: Annotated[ASRProvider | None, Form()] = None`; resolve `resolved_provider = asr_provider or ASRProvider(settings.asr_provider)`; passa `asr_provider=resolved_provider` a `db.create_meeting(...)`; inclui `asr_provider=str(resolved_provider)` em `log_event(logger, "meeting_created", ...)`.
  - `POST /api/v1/meetings/{meeting_id}/reprocess`: repassa `asr_provider=payload.asr_provider if payload is not None else None` a `db.prepare_reprocess(...)`; inclui `asr_provider=str(meeting.asr_provider)` em `log_event(logger, "meeting_reprocess_requested", ...)`.
- **`backend/cras_atas/main.py`:** `create_app(..., asr_factory: ASRFactory | None = None)` repassa `asr_factory=asr_factory` para `MeetingWorker(...)`.

---

### 6. Interface PWA Cras e Full-Stack E2E (`C6`)

- **`frontend/index.html`:**
  - `#import-form` (logo após `#import-speakers-hint`): `<label for="import-asr-provider">Motor de transcrição</label>`, `<select id="import-asr-provider" name="asr_provider" aria-describedby="import-asr-hint">` com `faster_whisper` (*"faster-whisper (padrão local)"*) e `cohere_transcribe` (*"Cohere Transcribe 2 Nano (450M · PT-BR)"*), e `<p id="import-asr-hint" class="field-hint">…</p>`.
  - `#consent-form` (logo após `#consent-speakers`): mesmo par `#consent-asr-provider` + `#consent-asr-hint`.
  - `<style>`: regra acessível para `details.card summary` (`min-height: var(--target-min)`, `display: flex`, `align-items: center`, `cursor: pointer`, `font-weight: 500`, `color: var(--ink-dark)`), zero gradiente/cor quente/sombra fora de `.capture-tile`.
- **`frontend/js/views.js`:**
  - Adicionar `"preparing_model"` em `ACTIVE_STATUSES`.
  - Exportar `asrProviderLabel(provider)` e `asrProviderHint(provider, health)`.
  - `meetingHeader(meeting)`: incluir `<dt>Motor de transcrição</dt><dd>{asrProviderLabel(meeting.asr_provider)}</dd>`.
  - `renderProcessingCard(meeting, { onReprocess, onDelete })`: quando `failed && meeting.asr_provider === "cohere_transcribe"`, renderizar botão primário **"Processar com faster-whisper (padrão)"** (`{ asrProvider: "faster_whisper" }`) e botão secundário **"Tentar novamente com Cohere"** (`{ asrProvider: "cohere_transcribe" }`).
  - `renderMeetingMain(container, detail, handlers, { includeTranscript = false, health = null } = {})`: quando `completed`, anexar `<details class="card screen-only">` (*"Reprocessar com outro motor de transcrição"*) com `<select>` pré-selecionando o motor alternativo, `.field-hint` dinâmico e botão **"Reprocessar com este motor"** chamando `onReprocess(meeting, btn, { asrProvider: select.value, confirmIfEdited: true })`.
  - `renderPrivacyRuntime(dl, health, { paired = false } = {})`: exibir motor padrão (`health.asr_provider` + `health.asr_model`) e disponibilidade de cada item em `health.asr_providers` sem expor caminhos locais.
  - **Obrigatório:** 100% `createElement` + `textContent`/`append` (zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`).
- **`frontend/js/app.js`:**
  - Sincronizar `#import-asr-provider`/`#consent-asr-provider` e suas `.field-hint` com `state.health` na carga inicial, no `refreshHealth()`, ao abrir `askConsent()`, após `importForm.reset()` e nos eventos `change`.
  - Propagar `asrProvider` em `askConsent()` → `state.recordingMeta` → `state.pendingUpload` → `submitPendingUpload()` e em `bindImport()`.
  - Atualizar `handleReprocess(meeting, button, { asrProvider = null, confirmIfEdited = false } = {})` para pedir confirmação via `views.confirmWithDialog` quando `confirmIfEdited` e a reunião tiver ata editada (`is_edited`) ou falantes renomeados, antes de chamar `api.reprocessMeeting(..., { expectedSpeakers, asrProvider })`.
- **`frontend/sw.js`:** atualizar `CACHE_NAME = "cras-atas-shell-v2"` (mantendo intactos `APP_SHELL` e o bypass estrito de `/api/`).
- **`tests/integration/test_fullstack_e2e.py`:** adicionar teste `test_fullstack_cohere_selection_failure_fallback_and_lgpd_delete` (usando `asr_factory` injetada em `create_app` sobre servidor `uvicorn` real): envia áudio selecionando `asr_provider="cohere_transcribe"` com simulação de `ASRModelUnavailableError` → verifica `status="failed"`, `error_code="asr_model_unavailable"`, preservação de 100% dos bytes do áudio em disco → aciona `POST /reprocess` com `{"asr_provider": "faster_whisper"}` → verifica conclusão, renomeação global, exportação e exclusão definitiva LGPD sem resíduos; além de testar o caminho feliz `asr_provider="cohere_transcribe"` concluído ponta a ponta.

---

## Estratégia de bootstrap `uv` e cache compartilhado de modelos

1. **Ambiente Python imutável:** o bootstrap existente (`scripts/bootstrap.ps1` + `uv sync --locked --python 3.12`) continua usando `%LOCALAPPDATA%\uv\cache` e o mesmo `uv.lock` (0 downloads extras de wheels).
2. **Cache compartilhado de modelos entre worktrees:** todos os worktrees de Devs e QA resolvem `%LOCALAPPDATA%\cras-atas\models` (ou `$env:CRAS_MODELS_DIR`), onde coexistem:
   - `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx` e `nemo_en_titanet_small.onnx`;
   - `whisper/` (`faster-whisper`);
   - `cohere-transcribe-2.0-nano/` (~`545,6 MB` restaurados de ~`339,2 MB` baixados, baixado **uma única vez por máquina** via `scripts/download-models.ps1 -IncludeCohere` ou sob demanda no primeiro uso).
3. **Isolamento de dados de usuário:** `./data` permanece 100% isolado por instância/worktree e ignorado pelo `.gitignore`.

---

## Testes que provam

Todos os comandos abaixo executam nativamente em **Windows PowerShell 5.1** na raiz do repositório (sem Node.js, Python global, Docker ou CUDA).

| Critério | RFs / CAs | Fatia | Comando executável (PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- | --- |
| **AC-01** | `RF-01`, `RNF-02`, `RNF-05`, `RNF-06`, `CA-01`, `CA-04` | `C1` | `uv sync --locked --python 3.12; uv run python -c "import importlib.util, numpy, onnxruntime, tokenizers; assert importlib.util.find_spec('av') is None; assert importlib.util.find_spec('torch') is None; assert tuple(int(x) for x in onnxruntime.__version__.split('.')[:2]) >= (1, 28)"; uv run ruff check backend tests; uv run pytest tests/unit/test_auth_and_config.py -v` | Exit 0; `av` e `torch` ausentes; `onnxruntime >= 1.28`; defaults `CRAS_ASR_PROVIDER=faster_whisper`, `CRAS_COHERE_*`, `HealthResponse`, `SAFE_FIELDS` e `.gitignore` aprovados; `0` erros Ruff. |
| **AC-02** | `RF-01`, `RF-04`, `RF-06`, `RNF-06`, `CA-01` | `C1` | `uv run pytest tests/unit/test_db_and_lgpd.py -v` | Exit 0; `EXPECTED_COLUMNS["meetings"]` inclui `asr_provider`; migração idempotente sobre banco legado `v0.1.0-mvp` preserva dados com `faster_whisper`; `prepare_reprocess` mantém ou troca provider; `preparing_model` recuperado no restart. |
| **AC-03** | `RF-04`, `RNF-05`, `RNF-06`, `CA-01`, `CA-05` | `C1` | `uv run pytest tests/unit/test_health_and_auth_routes.py -v` | Exit 0; `/api/v1/health` retorna `asr_provider` e `asr_providers[]` sem caminhos locais/segredos; `faster_whisper` segue `status="ok"` sem Cohere baixado; `cohere_transcribe` com `auto_download=False` sem pesos retorna `degraded`. |
| **AC-04** | `RF-05`, `RNF-03`, `RNF-05`, `CA-04` | `C4` | `uv run pytest tests/unit/test_cohere_asr.py -k "model or manifest or bsgz or sha256 or traversal" -v` | Exit 0; todos os 15 ativos validados por tamanho e SHA-256 duplo; `.bsgz` restaurado e corrupção/truncamento/path-traversal rejeitados sem deixar `.part`; cache idempotente (0 redownloads). |
| **AC-05** | `RF-02`, `RF-03`, `RF-06`, `RNF-02`, `RNF-03`, `CA-02`, `CA-03`, `CA-05` | `C4` | `uv run pytest tests/unit/test_cohere_asr.py tests/unit/test_audio_and_alignment.py -v` | Exit 0; STFT NumPy sem `torch`, chunking >35s, 4 sessões ORT mockadas (`verbatim`/`clean`), `CohereWordAligner` integrado com `alignment.py`, `create_asr()`, `ASRModelUnavailableError` com `auto_download=False`, e 0 regressões em `test_audio_and_alignment.py` (inclusive `test_model_pins_match_download_script`). |
| **AC-06** | `RF-01`, `RF-03`, `RF-04`, `RF-06`, `RNF-01`, `RNF-05`, `RNF-06`, `CA-01`, `CA-05` | `C5` | `uv run pytest tests/unit/test_meetings_api.py -v` | Exit 0; `POST /meetings` e `POST /reprocess` aceitam `asr_provider` (default `faster_whisper`, 400 para inválido); troca de motor chama `close()` no anterior; `preparing_model` emitido só no download Cohere; falha `asr_model_unavailable` preserva áudio e permite reprocessar com `faster_whisper`; logs sem PII com `asr_provider`/`asr_model`. |
| **AC-07** | `RF-02`, `RF-03`, `RF-05`, `RNF-01`, `RNF-02`, `RNF-03`, `CA-01`, `CA-02`, `CA-03`, `CA-04` | `C4` | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny -IncludeCohere; $env:CRAS_TEST_WHISPER_MODEL='tiny'; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` | Exit 0; ambos os testes (`faster-whisper` e `CohereTranscribeASR` offline pós-cache com `auto_download=False`) concluem em CPU sem `av`/`torch`/CUDA/`HF_TOKEN` com `>= 2` falantes alternados `(1,2,1,2)`, timestamps monotônicos, keywords PT-BR e ata `local_extractive` com evidências válidas. |
| **AC-08** | `RF-01`..`RF-06`, `CA-01`, `CA-03`, `CA-05` | `C6` | `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v` | Exit 0; toda a suíte unitária (209+ existentes + novos) + E2E HTTP real passando, incluindo fluxo `cohere_transcribe` → falha `asr_model_unavailable` → áudio preservado → `POST /reprocess` com `faster_whisper` → renomeação global → exportação → delete LGPD sem resíduos. |
| **AC-09** | `RF-01`, `RF-04`, `RF-06`, `RNF-04`, `CA-06` | `C2`, `C6` | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all; uv run pytest tests/unit/test_frontend_static_and_contracts.py -v` + auditoria `openbot_browser` em `http://127.0.0.1:8420` (`390×844` e `1280×800`) | Exit 0 na auditoria estática (zero `innerHTML`, tokens Cras, WCAG 2.2 AA, `sw.js` `v2` sem cache `/api/`) + 0 erros console/rede no browser, seletor padrão `faster_whisper`, dicas de preparo, cabeçalho da reunião, botão fallback 1-clique, `<details>` de reprocessamento, aba Privacidade, 0 overflow horizontal em `390×844` e suporte a `prefers-reduced-motion`. |
| **AC-10** | `RNF-02`, `RNF-05`, `RNF-06`, `CA-04`, `CA-06` | Todas | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1; git diff --check; git diff 646d2e67ea5bd33bdff2bf3bd54339bd1d89b848 -- pyproject.toml uv.lock` | Exit 0 em `verify-hygiene.ps1`; `git diff --check` vazio; diff vazio em `pyproject.toml` e `uv.lock`; zero binários `.onnx`/`.onnx.data`/`.bsgz`/`.f32` em `git ls-files`. |

---

## Riscos e mitigações

| ID | Risco | Severidade | Fatia | Mitigação obrigatória no plano |
| --- | --- | --- | --- | --- |
| **R1** | **Origem comunitária do bundle ONNX (`whisperian/cohere-transcribe-2.0-nano-onnx`)** sofrer alteração remota ou corrupção de download | Alta | `C4` | URL fixada em commit SHA imutável (`0f160e8363f4febc59b4d8524a12239995f25b5f`), verificação criptográfica SHA-256 dupla (ativo baixado + arquivo restaurado) e checagem de tamanho exato em todos os 15 arquivos; escrita atômica `.part` → `os.replace()`; `faster-whisper` mantido como padrão seguro e fallback de 1 clique. |
| **R2** | **Regressão nos 3 testes unitários estritos ou em `test_model_pins_match_download_script`** quebrar a esteira CI | Alta | `C1`, `C4` | Os 3 testes estritos (`test_auth_and_config.py`, `test_health_and_auth_routes.py`, `test_db_and_lgpd.py`) são atualizados na própria fatia `C1`; `download-models.ps1` delega `-IncludeCohere` ao CLI Python sem adicionar hashes literais de 64 chars ao script PowerShell. |
| **R3** | **Divergência numérica entre STFT NumPy puro e `torch.stft`** degradar transcrição PT-BR ou *word timestamps* | Alta | `C4` | Fórmula exata validada no probe empírico de G2 (`pad_l=56` na janela Hann de 400 em 512, *center-pad* de 256 zeros, `preemphasis=0.97`, `log(power @ mel.T + 2**-24)`, normalização amostral `valid_frames - 1`) coberta por teste unitário determinístico e validada em áudio PT-BR real no `ml_e2e` (`AC-07`). |
| **R4** | **Pico de RAM ao alternar entre `faster-whisper` e `CohereTranscribeASR`** em sessões seguidas | Média | `C4`, `C5` | `MeetingWorker` mantém `max_workers=1` e no máximo **um** motor ASR residente em memória; ao trocar de provider ou no `shutdown()`, invoca `close()` no motor anterior liberando as sessões ORT / modelo CTranslate2 imediatamente. |
| **R5** | **Cache antigo do Service Worker (`cras-atas-shell-v1`)** servir a PWA sem o seletor de motor ASR | Média | `C6` | `frontend/sw.js` incrementa `CACHE_NAME` para `"cras-atas-shell-v2"`, acionando a limpeza automática da versão `v1` no evento `activate`, mantendo 100% intacto o bloqueio de cache para `/api/`. |
| **R6** | **Vazamento de PII ou caminho local em erros/logs** durante falha de download ou inferência ONNX | Alta | `C1`, `C4`, `C5` | `logging_utils.py` libera apenas `"asr_provider"` e `"asr_model"` em `SAFE_FIELDS` (nunca transcrição/nomes); `CohereTranscribeASR` e `MeetingWorker` encapsulam exceções (`ModelError`/`OSError`/ORT) em `ASRModelUnavailableError`/`ASRError` com mensagens estáticas em português sem caminhos de disco nem stack trace na API. |
| **R7** | **Passo mais arriscado:** integração `CohereTranscribeASR` (`C4`) — extração de features, loop KV-cache ONNX e alinhamento CTC/DP | Alta | `C4` | Fatia atribuída ao Dev-1 (`sênior`), com contratos de tensores e hashes 100% explícitos neste plano, validação unitária offline completa e prova obrigatória `ml_e2e` real no host Windows 11 com Smart App Control ativo antes de avançar à Leva 3. |

**Alternativas não escolhidas (conforme [ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md)):**
- `sherpa-onnx` para Cohere 2 Nano: wheel PyPI atual (`2.0.4`) precede o PR `#4481` e não exporta *word timestamps*.
- `transformers` + `torch` CPU: acrescentaria >2 GB de dependências e alto risco sob Windows Smart App Control.
- `onnx-community/cohere-transcribe-2.0-nano-ONNX`: download ~180 MB maior em `q4` e sem manifesto SHA-256/`frontend.f32` unificado para Python CPU.
- `onnx-asr` (`0.13.0`), binários GGUF C++ externos ou API comercial Cohere: incompatíveis com `cohere_asr_v2`, Smart App Control ou requisito 100% local/offline.

---

## Rollback

1. **Rollback lógico imediato (sem reverter código, 1 comando no `.env` local):**
   Definir `CRAS_ASR_PROVIDER=faster_whisper` (já é o padrão) ou remover o cache do modelo Cohere localmente:
   ```powershell
   Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$env:LOCALAPPDATA\cras-atas\models\cohere-transcribe-2.0-nano"
   ```
2. **Rollback completo de qualquer fatia ou de toda a iniciativa na branch isolada `sandbox/cohere-transcribe-asr` (1 comando por commit/faixa, sem tocar `main` nem `sandbox/mvp-cras-atas`):**
   ```powershell
   git revert --no-edit <sha_do_pr_da_fatia>
   ```
   Ou, para reverter integralmente a feature de volta ao SHA de base `v0.1.0-mvp` (`85cbcdaa1829a4d3c9daad32f7c39f7406eea70f`) mantendo histórico limpo:
   ```powershell
   git revert --no-edit 85cbcdaa1829a4d3c9daad32f7c39f7406eea70f..HEAD
   ```
3. **Banco SQLite local:** a coluna `meetings.asr_provider` tem default `'faster_whisper'` e é puramente aditiva — uma versão anterior `v0.1.0-mvp` lê o mesmo banco sem erro (`SELECT *` por nome de coluna ignora colunas extras).
