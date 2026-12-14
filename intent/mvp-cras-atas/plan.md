# Plan: Cras Atas — MVP de Reuniões Presenciais em PT-BR com Diarização Open-Source e Geração de Atas (`mvp-cras-atas`)

- **Autor:** Arquiteto (squad SDLC)
- **Issue:** [#1](https://github.com/afcc2000/cras-atas/issues/1)
- **Revisão G3:** **rev. 2** *(reaberta após aprovação explícita de `@afcc2000` para substituir `PyAV` bloqueado pelo Smart App Control no [PR #6](https://github.com/afcc2000/cras-atas/pull/6))*
- **Spec vinculante (revisada neste PR):** [`intent/mvp-cras-atas/spec.md`](./spec.md)
- **Contrato travado:** [`intent/mvp-cras-atas/spec-kit.yaml`](./spec-kit.yaml) (`spec_version: 2` · `locked_at: 2026-12-14T13:34:37-03:00`)
- **ADRs vinculantes:** [`0001`](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md) · [`0002` (rev. 2)](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md) · [`0003`](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md) · [`0004`](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md) · [`0005`](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md)
- **Branch-base isolada:** `sandbox/mvp-cras-atas` · SHA base desta revisão `8f6b8fc13b27896c8a215f8e8f5b2bc087398ed0` (`F1` [PR #6](https://github.com/afcc2000/cras-atas/pull/6) e `F2` [PR #5](https://github.com/afcc2000/cras-atas/pull/5) já mergeadas; trava humana absoluta em `main` e G5)
- **Risco:** `alto` (`risk:high` — voz humana/LGPD em repositório público + acesso remoto local) · **Esforço:** `4` · **Gate:** G3 (Plan — rev. 2)

---

## Contexto da revisão G3 (rev. 2) — Substituição de `PyAV`

No host Windows 11 com **Smart App Control ativo (`VerifiedAndReputablePolicyState=1`)**, o wheel `av==19.1.0` (`PyAV`) é bloqueado em runtime (`ImportError: DLL load failed while importing _bundle`). Probes reais executados fora do Git neste mesmo host comprovaram que:

1. **`imageio-ffmpeg==0.8.2`** (wheel PyPI multiplataforma contendo `ffmpeg-win-x86_64-v9.0.2.exe` estático) executa com **`RC=0`** sob Smart App Control e decodifica **todos os 5 formatos contratados** (`.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg` Opus e Vorbis) para PCM 16 kHz mono `float32`, além de rejeitar arquivos corrompidos e aplicar o shift vocal (`asetrate`/`aresample`/`atempo`) do fixture sintético PT-BR de 2 falantes.
2. **`soundfile` (`0.14.0`)** e **`miniaudio` (`1.73`)** carregam sob Smart App Control, mas **falham em `.m4a` e `.webm`** (formatos primários de iOS Safari e Android Chrome) — portanto foram descartados como decoder principal.
3. **`[tool.uv] exclude-dependencies = ["av"]`** no `pyproject.toml` remove completamente `av` de `uv.lock` e `.venv` (`importlib.util.find_spec("av") is None`), enquanto `backend/cras_atas/services/asr.py` registra um adaptador mínimo em `sys.modules["faster_whisper.audio"]` (NumPy `pad_or_trim` + `decode_audio` via `imageio-ffmpeg`) antes de importar `faster_whisper.WhisperModel`. O pipeline completo (`imageio-ffmpeg` → `faster-whisper` CPU `int8` → `sherpa-onnx` ONNX automático) foi comprovado ponta a ponta sem `PyAV`, sem CUDA e sem `HF_TOKEN`.
4. **Zero conflito com `F4`/`F5` em andamento:** `pyproject.toml` e `uv.lock` (já mergeados na `F1`) são **explicitamente reatribuídos à fatia `F3` como `alterado`**. `scripts/download-models.ps1` já evita importar `faster_whisper/__init__.py` (carrega apenas `faster_whisper/utils.py`) e não precisa ser alterado. Nenhum arquivo das fatias `F4` ou `F5` é tocado.

---

## Arquivos que mudam

Inventário completo de todos os arquivos do Build (G4). **Zero sobreposição entre fatias dentro da mesma leva**; os únicos arquivos já mergeados na `F1` que mudam na `F3` (`pyproject.toml` e `uv.lock`) estão explicitamente reatribuídos abaixo e não sobrepõem `F4` nem `F5`.

| Caminho | Ação | Fatia | Leva | Estado / Finalidade |
| --- | --- | --- | --- | --- |
| `.gitignore` | novo | F1 | 1 | **Mergeado (PR #6)** — Bloqueio estrito de `data/`, `.env`, áudios, SQLite, `.onnx`, `.venv/`, `.tools/`, logs |
| `.env.example` | novo | F1 | 1 | **Mergeado (PR #6)** — Modelo público de configuração local (zero segredos) |
| `pyproject.toml` | **alterado** *(criado na F1, reatribuído à F3)* | F3 | 2 | Remover `"av>=12.0"`, adicionar `"imageio-ffmpeg>=0.5"` e `[tool.uv] exclude-dependencies = ["av"]` |
| `uv.lock` | **alterado** *(criado na F1, reatribuído à F3)* | F3 | 2 | Lockfile determinístico regenerado via `uv lock` sem `av` e com `imageio-ffmpeg` (wheels `win_amd64` + `manylinux`) |
| `scripts/bootstrap.ps1` | novo | F1 | 1 | **Mergeado (PR #6)** — Bootstrap reproduzível: `uv`, Python 3.12, `uv sync --locked` e modelos |
| `scripts/download-models.ps1` | novo | F1 | 1 | **Mergeado (PR #6)** — Download atômico SHA-256 de `sherpa-onnx` + pré-aquecimento `faster-whisper/utils.py` (inalterado; já não importa `av`) |
| `scripts/start-local.ps1` | novo | F1 | 1 | **Mergeado (PR #6)** — Sobe Uvicorn `127.0.0.1:8420`, gera `CRAS_ACCESS_TOKEN` se `-ExposeTailscale` e aciona `tailscale serve` |
| `backend/cras_atas/__init__.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Versão do pacote (`__version__ = "0.1.0"`) |
| `backend/cras_atas/config.py` | novo | F1 | 1 | **Mergeado (PR #6)** — `Settings` Pydantic (`CRAS_*`), cache compartilhado de modelos e guardrails de LLM externo |
| `backend/cras_atas/logging_utils.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Logger JSON estruturado com redaction obrigatória de PII/tokens |
| `backend/cras_atas/schemas.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Contratos Pydantic completos (API REST, DTOs internos, Ata e erros padronizados) |
| `backend/cras_atas/db.py` | novo | F1 | 1 | **Mergeado (PR #6)** — SQLite (`WAL`, `foreign_keys=ON`, `secure_delete=ON`), CRUD, propagação de falantes, recovery e delete LGPD |
| `backend/cras_atas/auth.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Middleware `LocalTokenAuthMiddleware`, `hmac.compare_digest`, cookie `HttpOnly; SameSite=Strict` e `X-Cras-Token` |
| `backend/cras_atas/services/__init__.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Marcador de pacote para evitar colisão entre F3, F4 e F6 |
| `backend/cras_atas/routes/__init__.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Marcador de pacote para evitar colisão entre F5 e F6 |
| `tests/conftest.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Fixtures reutilizáveis (Settings em `tmp_path`, DB isolado, fakes) |
| `tests/unit/__init__.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Pacote de testes unitários |
| `tests/unit/test_db_and_lgpd.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Testes de SQLite, pragmas LGPD, renomeação global, recovery e exclusão definitiva |
| `tests/unit/test_auth_and_config.py` | novo | F1 | 1 | **Mergeado (PR #6)** — Testes de `Settings`, cache de modelos, redaction de logs e middleware de pareamento |
| `frontend/manifest.webmanifest` | novo | F2 | 1 | **Mergeado (PR #5)** — Manifesto PWA instalável (`standalone`, `portrait`, `#07080A`, ícones `192`/`512`/`maskable`) |
| `frontend/sw.js` | novo | F2 | 1 | **Mergeado (PR #5)** — Service Worker cacheando exclusivamente o App Shell estático (proibido cachear `/api/v1/*`) |
| `frontend/icons/favicon.svg` | novo | F2 | 1 | **Mergeado (PR #5)** — Ícone vetorial monocromático Cras Atas |
| `frontend/icons/icon-192.png` | novo | F2 | 1 | **Mergeado (PR #5)** — Ícone PWA PNG `192×192` |
| `frontend/icons/icon-512.png` | novo | F2 | 1 | **Mergeado (PR #5)** — Ícone PWA PNG `512×512` |
| `frontend/icons/icon-maskable-512.png` | novo | F2 | 1 | **Mergeado (PR #5)** — Ícone PWA PNG `512×512` `maskable` |
| `frontend/css/tokens.css` | novo | F2 | 1 | **Mergeado (PR #5)** — Tokens oficiais Cras (*O Amanhecer do Corvo*) |
| `frontend/css/app.css` | novo | F2 | 1 | **Mergeado (PR #5)** — Layout mobile-first `360px–430px`, Dawn Rule, Flat-By-Default (`.capture-tile`), WCAG 2.2 AA |
| `frontend/css/print.css` | novo | F2 | 1 | **Mergeado (PR #5)** — Folha `@media print` para impressão/PDF limpo da ata |
| `scripts/verify-frontend-static.ps1` | novo | F2 | 1 | **Mergeado (PR #5)** — Auditor estático PowerShell 5.1 (manifesto, PNGs, SW zero-API, tokens Cras, XSS) |
| `backend/cras_atas/services/models.py` | novo | F3 | 2 | Resolução/download/validação SHA-256 de modelos `sherpa-onnx` e `faster-whisper` em cache compartilhado |
| `backend/cras_atas/services/audio.py` | novo | F3 | 2 | Validação de upload (extensão + streaming `CRAS_MAX_UPLOAD_MB` + UUID v4 + probe rápido FFmpeg) e decodificação via `imageio-ffmpeg` (`shell=False`) para 16 kHz mono `float32` |
| `backend/cras_atas/services/asr.py` | novo | F3 | 2 | Adaptador explícito `faster_whisper.audio` sem `PyAV` + `FasterWhisperASR` (CTranslate2 CPU `int8`, `language="pt"`, `vad_filter=True`, `word_timestamps=True`) + `ASRProtocol` |
| `backend/cras_atas/services/diarization.py` | novo | F3 | 2 | Adaptador `SherpaOnnxDiarizer` (`OfflineSpeakerDiarization`, `model.int8.onnx` + `nemo_en_titanet_small.onnx`) + `DiarizerProtocol` |
| `backend/cras_atas/services/alignment.py` | novo | F3 | 2 | Alinhamento temporal determinístico ASR ↔ diarização, merge de turnos (`gap <= 1.2s`) e normalização `SPEAKER_01` → `Falante 1` |
| `tests/fixtures/__init__.py` | novo | F3 | 2 | Pacote de geradores sintéticos (zero áudios reais versionados) |
| `tests/fixtures/generate_synthetic_meeting.py` | novo | F3 | 2 | Gerador determinístico de WAV/WebM sintético PT-BR com 2 falantes (SAPI `Microsoft Maria Desktop` + shift vocal via `imageio-ffmpeg` `asetrate`/`aresample`/`atempo`, fallback `espeak-ng` Linux) |
| `tests/unit/test_audio_and_alignment.py` | novo | F3 | 2 | Testes rápidos de `imageio-ffmpeg` nos 5 formatos (`.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`), ausência física de `av`, rejeição de inválidos/grandes e alinhamento temporal |
| `tests/integration/__init__.py` | novo | F3 | 2 | Pacote de testes de integração |
| `tests/integration/test_ml_pipeline_e2e.py` | novo | F3 | 2 | Teste real `@pytest.mark.ml_e2e` em CPU sem `PyAV`/CUDA/`HF_TOKEN` (áudio sintético PT-BR 2 falantes → transcrição PT-BR + ≥ 2 falantes) |
| `backend/cras_atas/services/minutes.py` | novo | F4 | 2 | Motor `LocalExtractiveMinutesGenerator` anti-alucinação + adaptador opcional `OpenAICompatibleMinutesGenerator` com fallback |
| `backend/cras_atas/services/export.py` | novo | F4 | 2 | Renderizador Markdown PT-BR (5 seções obrigatórias + transcrição opcional) e sanitizador de nome de arquivo |
| `tests/unit/test_minutes_and_export.py` | novo | F4 | 2 | Testes das 5 seções, `"Nenhuma registrada na transcrição"`, rejeição de alucinação de LLM, opt-in externo e exportação `.md` |
| `.github/workflows/ci.yml` | novo | F5 | 2 | Pipeline GitHub Actions (`astral-sh/setup-uv`, `ruff check`, `pytest tests/unit`, checagem de higiene do repo público) |
| `scripts/verify-hygiene.ps1` | novo | F5 | 2 | Auditor PowerShell 5.1 de segurança/LGPD/repositório público em `git ls-files` e código-fonte |
| `backend/cras_atas/routes/health.py` | novo | F5 | 2 | Rota `GET /api/v1/health` (prontidão dos modelos, fila, disco, provedor de ata; zero segredos/PII) |
| `backend/cras_atas/routes/auth.py` | novo | F5 | 2 | Rotas `POST /api/v1/auth/pair` e `POST /api/v1/auth/logout` |
| `tests/unit/test_health_and_auth_routes.py` | novo | F5 | 2 | Testes de contrato HTTP de `/health`, `/auth/pair` (cookie seguro + 401) e `/auth/logout` |
| `backend/cras_atas/services/worker.py` | novo | F6 | 3 | `MeetingWorker` (`ThreadPoolExecutor(max_workers=1)`), máquina de estados, cancelamento cooperativo e logs de latência |
| `backend/cras_atas/routes/meetings.py` | novo | F6 | 3 | Todas as rotas `/api/v1/meetings/*` (upload, listagem, detalhe, status, reprocess, speakers, minutes, regenerate, export, delete LGPD) |
| `backend/cras_atas/main.py` | novo | F6 | 3 | `create_app()`, lifespan (`init_db`, `recover_interrupted_jobs`, worker), handler de erro padrão, `assetlinks.json` opcional e `StaticFiles` |
| `tests/unit/test_meetings_api.py` | novo | F6 | 3 | Testes completos das rotas `/api/v1/meetings/*` com fakes injetados (RF-01..RF-10, CA-03, CA-04, CA-06 e 401 autenticado) |
| `frontend/js/api.js` | novo | F7 | 3 | Cliente HTTP `fetch` (mesma origem configurável em `API_BASE`, tratamento `ApiError`, retry de upload) |
| `frontend/js/export.js` | novo | F7 | 3 | Cópia para clipboard com fallback, Web Share API (`navigator.share`), download `.md` e `window.print()` PDF |
| `tests/unit/test_frontend_static_and_contracts.py` | novo | F7 | 3 | Testes automatizados em Python cobrindo manifesto PWA, SW zero-API-cache, tokens Cras, rotas em `api.js` e zero `innerHTML` |
| `README.md` | alterado | F8 | 3 | Guia operacional completo PT-BR (hardware, bootstrap Windows 11 `uv`, cache modelos, Smart App Control / `IMAGEIO_FFMPEG_EXE`, Tailscale Serve, fallback LAN, testes, LGPD/TWA) |
| `Docs/PRIVACY.md` | novo | F8 | 3 | Declaração pública de privacidade, armazenamento local, exclusão LGPD e aderência ao *Data Safety* da Google Play Store |
| `frontend/index.html` | novo | F9 | 4 | Shell semântico PWA mobile-first (skip link, landmarks, abas Gravar/Histórico/Privacidade, modais acessíveis, `<noscript>`) |
| `frontend/js/recorder.js` | novo | F9 | 4 | Fluxo `RF-01` (consentimento obrigatório), `MediaRecorder` (`webm/opus` → `mp4`), Wake Lock, `beforeunload`, retry local de upload |
| `frontend/js/views.js` | novo | F9 | 4 | Renderização 100% DOM segura (`createElement` + `textContent`, zero `innerHTML`) de gravação, progresso, falantes, transcrição, ata editável, histórico e privacidade |
| `frontend/js/app.js` | novo | F9 | 4 | Controlador/roteador hash, polling `/status` (2s), diagnóstico `/health`, banner `!window.isSecureContext`, modal de pareamento e registro do `sw.js` |
| `tests/integration/test_fullstack_e2e.py` | novo | F9 | 4 | Teste ponta a ponta HTTP/worker completo (upload áudio sintético → status `completed` → rename `CA-03` → edit/export `CA-04` → delete LGPD `CA-06`) |

---

## Ordem do trabalho

O trabalho executa em **4 levas (ondas) estritamente acíclicas**, com no máximo **3 fatias paralelas por leva** e **zero sobreposição de arquivos dentro de cada leva**. Cada PR de fatia é validado por **QA** e **Revisor** antes do auto-merge em `sandbox/mvp-cras-atas`.

```mermaid
flowchart LR
    subgraph L1["Leva 1 (Fundação — MERGEADA)"]
        F1["F1 · Sênior (Dev-1) ✓ PR #6\nBootstrap uv + Backend Core\nSQLite/LGPD + Auth + Schemas"]
        F2["F2 · Padrão (Dev-2) ✓ PR #5\nDesign System Cras +\nPWA Shell + Ícones + Print CSS"]
    end

    subgraph L2["Leva 2 (Serviços + CI)"]
        F3["F3 · Sênior (Dev-1)\nTroca PyAV->imageio-ffmpeg\n(pyproject/uv.lock) + Pipeline ML Real"]
        F4["F4 · Padrão (Dev-2)\nMotor de Ata Anti-Alucinação\n+ Exportador Markdown/JSON"]
        F5["F5 · Padrão (Dev-3)\nCI GitHub Actions + Higiene Repo\n+ Rotas /health e /auth"]
    end

    subgraph L3["Leva 3 (API + Clientes + Docs)"]
        F6["F6 · Sênior (Dev-1)\nWorker Fila + Rotas /meetings\n+ FastAPI main.py"]
        F7["F7 · Padrão (Dev-2)\nJS api.js + export.js +\nTestes Contrato Frontend"]
        F8["F8 · Padrão (Dev-3)\nREADME.md Operacional +\nDocs/PRIVACY.md (Play Store)"]
    end

    subgraph L4["Leva 4 (Integração UI + E2E)"]
        F9["F9 · Sênior (Dev-1)\nPWA Interativo (index.html, recorder,\nviews, app) + E2E + Browser Audit"]
    end

    F1 --> F3
    F1 --> F4
    F1 --> F5
    F1 --> F6
    F2 --> F6
    F3 --> F6
    F4 --> F6
    F5 --> F6
    F1 --> F7
    F2 --> F7
    F1 --> F8
    F2 --> F8
    F5 --> F8
    F2 --> F9
    F6 --> F9
    F7 --> F9
```

1. **Leva 1 (`F1` ✓ PR #6 ∥ `F2` ✓ PR #5 — concluída):** fundação backend/SQLite/Auth/schemas e Design System Cras/PWA já mergeados em `sandbox/mvp-cras-atas` (`8f6b8fc`).
2. **Leva 2 (`F3` ∥ `F4` ∥ `F5`):** os 3 Devs trabalham em paralelo sem conflito de arquivos: `F3` atualiza `pyproject.toml`/`uv.lock` (removendo `av` e adotando `imageio-ffmpeg`) e implementa o pipeline ML real em CPU; `F4` entrega o motor de ata anti-alucinação + exportador; `F5` entrega CI + auditoria de higiene + rotas `/health` e `/auth`.
3. **Leva 3 (`F6` ∥ `F7` ∥ `F8`):** após o merge da Leva 2, `F6` monta o worker serializado (já beneficiado pelo ambiente sem `PyAV`), rotas `/api/v1/meetings/*` e `main.py`; em paralelo, `F7` implementa `api.js` + `export.js` + testes de contrato frontend e `F8` entrega `README.md` + `Docs/PRIVACY.md`.
4. **Leva 4 (`F9`):** fecha a interface mobile-first completa (`index.html`, `recorder.js`, `views.js`, `app.js`), executa o teste E2E full-stack (`test_fullstack_e2e.py`) e valida a UI real no `openbot_browser` contra `http://127.0.0.1:8420`.

---

## Fatias

| Fatia | Leva | Perfil | Risco | Depende de | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **F1** *(mergeada · PR #6)* | 1 | `sênior` | `alto` | — | `.gitignore`, `.env.example`, `pyproject.toml` *(criação inicial)*, `uv.lock` *(criação inicial)*, `scripts/bootstrap.ps1`, `scripts/download-models.ps1`, `scripts/start-local.ps1`, `backend/cras_atas/__init__.py`, `backend/cras_atas/config.py`, `backend/cras_atas/logging_utils.py`, `backend/cras_atas/schemas.py`, `backend/cras_atas/db.py`, `backend/cras_atas/auth.py`, `backend/cras_atas/services/__init__.py`, `backend/cras_atas/routes/__init__.py`, `tests/conftest.py`, `tests/unit/__init__.py`, `tests/unit/test_db_and_lgpd.py`, `tests/unit/test_auth_and_config.py` | Fundação backend Python 3.12 via `uv`, `.gitignore` estrito, scripts PS 5.1, `Settings`, redaction de logs, schemas Pydantic, SQLite (`WAL`/`foreign_keys=ON`/`secure_delete=ON`/propagação/recovery/delete LGPD) e `LocalTokenAuthMiddleware`. **Entregue e aprovada em `8f6b8fc` (74 passed).** | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels`; `uv run ruff check backend tests`; `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_auth_and_config.py -v` |
| **F2** *(mergeada · PR #5)* | 1 | `padrão` | `baixo` | — | `frontend/manifest.webmanifest`, `frontend/sw.js`, `frontend/icons/favicon.svg`, `frontend/icons/icon-192.png`, `frontend/icons/icon-512.png`, `frontend/icons/icon-maskable-512.png`, `frontend/css/tokens.css`, `frontend/css/app.css`, `frontend/css/print.css`, `scripts/verify-frontend-static.ps1` | Identidade visual Cras, manifesto PWA, ícones PNG (`192`/`512`/`maskable`), SW sem cache de `/api/v1/*`, `@media print` e validador estático PS 5.1. **Entregue e aprovada em `cf256e9`.** | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage shell` |
| **F3** *(rev. 2 — sem PyAV)* | 2 | `sênior` | `alto` | `F1` | `pyproject.toml` *(alterado)*, `uv.lock` *(alterado)*, `backend/cras_atas/services/models.py`, `backend/cras_atas/services/audio.py`, `backend/cras_atas/services/asr.py`, `backend/cras_atas/services/diarization.py`, `backend/cras_atas/services/alignment.py`, `tests/fixtures/__init__.py`, `tests/fixtures/generate_synthetic_meeting.py`, `tests/unit/test_audio_and_alignment.py`, `tests/integration/__init__.py`, `tests/integration/test_ml_pipeline_e2e.py` | **Atualizar `pyproject.toml` e `uv.lock`** removendo `av>=12.0`, adicionando `imageio-ffmpeg>=0.5` e `[tool.uv] exclude-dependencies = ["av"]`; implementar `audio.py` via `imageio-ffmpeg` (`subprocess` `shell=False`, 5 formatos `.wav/.mp3/.m4a/.webm/.ogg`, probe rápido no upload + PCM 16 kHz mono `float32`), `asr.py` com adaptador `faster_whisper.audio` sem `PyAV` + `faster-whisper` CPU `int8`, `diarization.py` (`sherpa-onnx`), `alignment.py`, gerador sintético PT-BR 2 falantes (SAPI + `imageio-ffmpeg` `asetrate`/`aresample`/`atempo`) e teste real `ml_e2e`. | `uv sync --locked --python 3.12`; `uv run python -c "import importlib.util; assert importlib.util.find_spec('av') is None"`; `uv run ruff check backend tests`; `uv run pytest tests/unit/test_audio_and_alignment.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny`; `$env:CRAS_TEST_WHISPER_MODEL='tiny'; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` |
| **F4** | 2 | `padrão` | `médio` | `F1` | `backend/cras_atas/services/minutes.py`, `backend/cras_atas/services/export.py`, `tests/unit/test_minutes_and_export.py` | Motor de ata `local_extractive` determinístico PT-BR (5 seções, `evidence_segment_ids`, `"Nenhuma registrada na transcrição"` quando ausente), adaptador opcional `openai_compatible` (opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` fora de loopback, `temperature=0.0`, validação anti-alucinação e fallback) e exportador Markdown/JSON seguro. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_minutes_and_export.py -v` |
| **F5** | 2 | `padrão` | `baixo` | `F1` | `.github/workflows/ci.yml`, `scripts/verify-hygiene.ps1`, `backend/cras_atas/routes/health.py`, `backend/cras_atas/routes/auth.py`, `tests/unit/test_health_and_auth_routes.py` | CI GitHub Actions (`uv` + `ruff` + `pytest tests/unit` + higiene), auditor PowerShell 5.1 de repositório público/LGPD (`verify-hygiene.ps1`), rotas `GET /api/v1/health`, `POST /api/v1/auth/pair` e `POST /api/v1/auth/logout`. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_health_and_auth_routes.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F6** | 3 | `sênior` | `alto` | `F1`, `F2`, `F3`, `F4`, `F5` | `backend/cras_atas/services/worker.py`, `backend/cras_atas/routes/meetings.py`, `backend/cras_atas/main.py`, `tests/unit/test_meetings_api.py` | Fila serializada (`MeetingWorker`, `max_workers=1`, cancelamento seguro, consumindo `audio.py`/`asr.py` sem `PyAV`), todas as rotas `/api/v1/meetings/*` (incluindo exclusão definitiva LGPD), `create_app()` com lifespan, `/.well-known/assetlinks.json` opcional e `StaticFiles` servindo `frontend/` na mesma origem. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_meetings_api.py -v`; `uv run pytest tests/unit -v` |
| **F7** | 3 | `padrão` | `baixo` | `F1`, `F2` | `frontend/js/api.js`, `frontend/js/export.js`, `tests/unit/test_frontend_static_and_contracts.py` | Cliente HTTP `api.js` (mesma origem configurável, `ApiError`, todas as rotas `/api/v1/*`) e utilitários `export.js` (clipboard, Web Share API, download `.md`, print PDF), mais suite Python de contrato/higiene frontend. | `uv run ruff check tests`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F8** | 3 | `padrão` | `baixo` | `F1`, `F2`, `F5` | `README.md`, `Docs/PRIVACY.md` | Runbook operacional completo em `README.md` (Windows 11 sem CUDA, bootstrap `uv`, cache modelos, Smart App Control / `IMAGEIO_FFMPEG_EXE`, Tailscale Serve HTTPS + pareamento, fallback LAN, testes) e declaração LGPD / Play Store *Data Safety* em `Docs/PRIVACY.md`. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F9** | 4 | `sênior` | `alto` | `F2`, `F6`, `F7` | `frontend/index.html`, `frontend/js/recorder.js`, `frontend/js/views.js`, `frontend/js/app.js`, `tests/integration/test_fullstack_e2e.py` | PWA mobile-first completo (`RF-01`, `MediaRecorder` + Wake Lock + `beforeunload`, importação, polling 2s, renomeação global `RF-06`, editor de ata `RF-08`, exportação `RF-09`, histórico + exclusão definitiva `RF-10`, aba Privacidade, zero `innerHTML`, WCAG 2.2 AA), teste E2E full-stack e auditoria real no `openbot_browser`. | `uv run ruff check backend tests`; `uv run pytest tests/unit -v`; `uv run pytest tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` + auditoria `openbot_browser` em `http://127.0.0.1:8420` |

---

## Contratos e assinaturas entre fatias

### 1. Variáveis de ambiente (`.env.example` e `backend/cras_atas/config.py` — F1 mergeada)

Mantidas exatamente como implementadas e validadas na F1 (`CRAS_BIND_HOST`, `CRAS_PORT`, `CRAS_DATA_DIR`, `CRAS_MODELS_DIR`, `CRAS_ACCESS_TOKEN`, `CRAS_MAX_UPLOAD_MB`, `CRAS_WHISPER_MODEL`, `CRAS_WHISPER_COMPUTE_TYPE`, `CRAS_CPU_THREADS`, `CRAS_DIARIZATION_THRESHOLD`, `CRAS_DIARIZATION_MIN_ON`, `CRAS_DIARIZATION_MIN_OFF`, `CRAS_MINUTES_PROVIDER`, `CRAS_LLM_BASE_URL`, `CRAS_LLM_MODEL`, `CRAS_LLM_API_KEY`, `CRAS_ALLOW_EXTERNAL_LLM`, `CRAS_LLM_TIMEOUT_SEC`, `CRAS_ASSETLINKS_PATH`, `CRAS_LOG_LEVEL`).

- **Override opcional de executável FFmpeg (sem alterar `config.py`):** `imageio_ffmpeg.get_ffmpeg_exe()` lê nativamente a variável de ambiente padrão **`IMAGEIO_FFMPEG_EXE`** caso o operador deseje apontar para um `ffmpeg.exe` local/assinado específico no host Windows 11.

### 2. Dependências `pyproject.toml` e `uv.lock` (reatribuídas à F3)

Na fatia **F3**, atualizar `pyproject.toml`:
```toml
dependencies = [
    "fastapi>=0.115",
    "uvicorn>=0.32",
    "python-multipart>=0.0.18",
    "pydantic>=2.9",
    "pydantic-settings>=2.6",
    "httpx>=0.27",
    "numpy>=1.26",
    "imageio-ffmpeg>=0.5",
    "faster-whisper>=1.1",
    "sherpa-onnx>=1.10.30",
]

[tool.uv]
default-groups = ["dev"]
exclude-dependencies = ["av"]
```
Em seguida executar `uv lock` e `uv sync --locked --python 3.12`, verificando obrigatoriamente que:
1. `uv.lock` não contém `name = "av"` e contém os wheels multiplataforma de `imageio-ffmpeg` (`win_amd64` e `manylinux_2_28_x86_64`);
2. `uv run python -c "import importlib.util; assert importlib.util.find_spec('av') is None"` termina com código `0`.

### 3. Esquema SQLite e assinaturas de `Database` (`backend/cras_atas/db.py` — F1 mergeada)

Mantido integralmente conforme F1 (PR #6): pragmas `foreign_keys = ON`, `journal_mode = WAL`, `secure_delete = ON`, `busy_timeout = 5000`; tabelas `meetings`, `speakers`, `segments`, `minutes`, `processing_jobs` com `ON DELETE CASCADE`; métodos `init_db`, `create_meeting`, `get_meeting_record`, `list_meetings`, `get_meeting_detail`, `get_meeting_status`, `update_meeting_status`, `prepare_reprocess`, `save_pipeline_result`, `update_speakers_and_propagate`, `update_minutes`, `replace_minutes`, `create_job`, `finish_job`, `recover_interrupted_jobs`, `delete_meeting_hard`.

### 4. Interfaces de Serviços Python (F3, F4, F6)

- **`schemas.py` (F1 mergeada):** mantém `EMPTY_SECTION_PLACEHOLDER`, `STAGE_LABELS`, todos os modelos `*Out`/`*Request`/`*Response` e os DTOs internos `WordTimestamp`, `RawASRSegment`, `RawDiarizationTurn`, `AlignedSegmentData`, `AlignedSpeakerData`.
- **`services/models.py` (F3):**
  - URLs públicas oficiais (sem `HF_TOKEN`) e SHA-256 alinhados aos fixados em `scripts/download-models.ps1`:
    - Segmentação: `https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2` → `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx`
    - Embedding: `https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx` *(grafia histórica da tag)* → `nemo_en_titanet_small.onnx`
  - `ensure_diarization_models(models_dir: Path) -> tuple[Path, Path]`
  - CLI `uv run python -m cras_atas.services.models download --models-dir <dir> --whisper-model <name>` (usa o mesmo helper de `faster_whisper/utils.py` ou `install_faster_whisper_audio_adapter()` sem depender de `av`).
- **`services/audio.py` (F3 — revisado sem PyAV):**
  - `ALLOWED_EXTENSIONS = frozenset({".m4a", ".mp3", ".wav", ".webm", ".ogg"})`
  - `class AudioValidationError(ValueError)` com atributo `code: str` (`unsupported_format | file_too_large | empty_file | invalid_audio`)
  - `class AudioDecodeError(RuntimeError)` com atributo `code: str = "audio_decode_failed"`
  - `def resolve_ffmpeg_exe() -> str`: retorna `imageio_ffmpeg.get_ffmpeg_exe()` (que honra `IMAGEIO_FFMPEG_EXE`), levantando `AudioDecodeError` legível se indisponível.
  - `def probe_audio_file(audio_path: Path, timeout_sec: int = 30) -> None`: executa `[ffmpeg_exe, "-nostdin", "-v", "error", "-i", str(audio_path), "-t", "1", "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]` com `subprocess.run(..., shell=False, capture_output=True, timeout=timeout_sec)` (`# noqa: S603` — executável resolvido via `imageio_ffmpeg`, argumentos fixos sem shell e caminho UUID). Exige `returncode == 0` e `len(stdout) >= 4` (ao menos 1 amostra válida); caso contrário levanta `AudioValidationError("invalid_audio", ...)`.
  - `async def save_uploaded_audio(upload_file: UploadFile, meeting_id: str, audio_root: Path, max_bytes: int) -> tuple[Path, str, int]`: valida extensão em `ALLOWED_EXTENSIONS`, grava por streaming em chunks de 1 MB impondo `max_bytes` em `<audio_root>/<meeting_id>/<uuid4><ext>`, remove o arquivo em caso de falha e valida decodificação via `probe_audio_file(...)`.
  - `def decode_to_pcm16k_mono(audio_path: Path, sample_rate: int = 16000, timeout_sec: int = 600) -> tuple[np.ndarray, float]`: executa `[ffmpeg_exe, "-nostdin", "-v", "error", "-i", str(audio_path), "-vn", "-ac", "1", "-ar", str(sample_rate), "-f", "f32le", "pipe:1"]` (`shell=False`, `# noqa: S603`); converte `stdout` via `np.frombuffer(res.stdout, dtype=np.float32).copy()`, valida `samples.size > 0` e retorna `(samples, float(samples.size) / float(sample_rate))`. Em caso de erro ou `returncode != 0`, levanta `AudioDecodeError` (nunca expõe caminhos completos nem PII).
  - *Nota de lint (`ruff` `S603`):* `pyproject.toml` habilita regras `S` (`flake8-bandit`); cada chamada `subprocess.run` em `audio.py` e `generate_synthetic_meeting.py` deve usar `shell=False`, lista de strings sem interpolação e anotação `# noqa: S603` justificada.
- **`services/asr.py` (F3 — revisado sem PyAV):**
  - `def pad_or_trim(array: np.ndarray, length: int = 3000, *, axis: int = -1) -> np.ndarray` (NumPy puro, idêntico ao contrato de `faster_whisper.audio.pad_or_trim`).
  - `def install_faster_whisper_audio_adapter() -> None`: se `"faster_whisper.audio"` ainda não estiver em `sys.modules`, registra `types.ModuleType("faster_whisper.audio")` com `pad_or_trim` e `decode_audio` delegando para `decode_to_pcm16k_mono` (suportando `Path | str` ou `BinaryIO` gravado em arquivo temporário seguro se necessário). Garante que `import av` nunca seja executado.
  - `class ASRProtocol(Protocol): def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]: ...`
  - `class FasterWhisperASR`: no lazy init, chama `install_faster_whisper_audio_adapter()`, importa `WhisperModel` de `faster_whisper`, instancia `WhisperModel(model_size, device="cpu", compute_type=compute_type, cpu_threads=cpu_threads, download_root=str(whisper_cache_dir))` e chama `transcribe(samples, language="pt", vad_filter=True, word_timestamps=True)` passando sempre `np.ndarray` (`float32`, 16 kHz mono).
- **`services/diarization.py` (F3):**
  - `class DiarizerProtocol(Protocol): def diarize(self, samples: np.ndarray, sample_rate: int = 16000, expected_speakers: int | None = None) -> list[RawDiarizationTurn]: ...`
  - `class SherpaOnnxDiarizer`: `OfflineSpeakerDiarizationConfig` com `model.int8.onnx`, `nemo_en_titanet_small.onnx`, `FastClusteringConfig(num_clusters=expected_speakers or -1, threshold=threshold)`, `min_duration_on`, `min_duration_off`, `provider="cpu"`; chama `result = sd.process(samples)` e itera `result.sort_by_start_time()`.
- **`services/alignment.py` (F3):**
  - `def align_transcript_and_diarization(asr_segments: list[RawASRSegment], diarization_turns: list[RawDiarizationTurn], merge_gap_sec: float = 1.2) -> tuple[list[AlignedSpeakerData], list[AlignedSegmentData]]`
- **`tests/fixtures/generate_synthetic_meeting.py` (F3 — revisado sem PyAV):**
  - `def generate_synthetic_meeting_wav(output_path: Path) -> Path` (e opcionalmente `generate_encoded_audio(src_wav: Path, output_path: Path, codec_args: list[str]) -> Path` para gerar `.mp3`, `.m4a`, `.webm`, `.ogg` em `tmp_path` nos testes unitários sem commitar binários).
  - No Windows 11, sintetiza 4 turnos PT-BR com acentuação correta via PowerShell `System.Speech` (`Microsoft Maria Desktop`, zero voz humana real); nos turnos do Falante 2, aplica deslocamento de formantes/pitch com `imageio-ffmpeg` usando filtros core (`-af asetrate=16000*0.76,aresample=16000,atempo=1.315 -ac 1 -ar 16000 -c:a pcm_s16le`), intercala `0.8s` de silêncio entre turnos e salva WAV PCM 16 kHz mono 16-bit em `tmp_path`. No Linux, tenta `espeak-ng -v pt-br` (ou faz `pytest.skip` limpo se TTS indisponível).
- **`services/minutes.py` e `services/export.py` (F4):** inalterados em relação à G3 rev. 1 (`MinutesGeneratorProtocol`, `LocalExtractiveMinutesGenerator`, `OpenAICompatibleMinutesGenerator`, `create_minutes_generator`, `render_minutes_markdown`, `safe_export_filename`).
- **`services/worker.py` e `main.py` (F6):** inalterados nas assinaturas públicas (`MeetingWorker`, `create_app`); o estágio `decoding` chama `decode_to_pcm16k_mono(audio_path)` (agora via `imageio-ffmpeg`) e trata `AudioDecodeError` marcando `status="failed"`, `error_code="audio_decode_failed"`.

### 5. Rotas FastAPI (`/api/v1` + PWA mesma origem — F5 e F6)

Mantidas integralmente conforme `spec.md` e `spec-kit.yaml`: `GET /api/v1/health`, `POST /api/v1/auth/pair`, `POST /api/v1/auth/logout`, `POST/GET /api/v1/meetings`, `GET/DELETE /api/v1/meetings/{id}`, `GET /api/v1/meetings/{id}/status`, `POST /api/v1/meetings/{id}/reprocess`, `PATCH /api/v1/meetings/{id}/speakers`, `PATCH /api/v1/meetings/{id}/minutes`, `POST /api/v1/meetings/{id}/minutes/regenerate`, `GET /api/v1/meetings/{id}/export`, `GET /.well-known/assetlinks.json` e `StaticFiles(directory="frontend", html=True)` em `/`.

### 6. Contratos Frontend (Caminhos Estáticos, CSS Cras e Módulos ESM — F2 mergeada, F7, F9)

Mantidos integralmente conforme F2 (PR #5) e G3 rev. 1 (`sw.js` App Shell sem cache de `/api/v1/*`, tokens Cras em `tokens.css`/`app.css`/`print.css`, exports ESM em `api.js` e `export.js`, zero `innerHTML`).

---

## Estratégia de Bootstrap `uv`, Python 3.12 e Cache Compartilhado de Modelos

Já implementada e validada na F1 (PR #6):
1. `scripts/bootstrap.ps1` localiza/instala `uv` portátil em `%LOCALAPPDATA%\cras-atas\tools\uv\uv.exe` (via `winget` ou ZIP oficial verificado por SHA-256), provisiona Python 3.12 gerenciado (`uv python install 3.12`) e sincroniza `.venv` via `uv sync --locked --python 3.12` compartilhando `%LOCALAPPDATA%\uv\cache` entre worktrees.
2. Após a **F3** atualizar `pyproject.toml` + `uv.lock`, o mesmo `uv sync --locked --python 3.12` passa a instalar `imageio-ffmpeg` (wheel ~37 MB em cache compartilhado de `uv`) e **nunca mais baixa nem instala `av` (`PyAV`)**.
3. Modelos open-source públicos (`sherpa-onnx` + `faster-whisper`) continuam em cache compartilhado `%LOCALAPPDATA%\cras-atas\models` via `scripts/download-models.ps1` (já imune a `PyAV`), enquanto dados de usuário (`./data`) permanecem isolados por instância/worktree e bloqueados pelo `.gitignore`.

---

## Testes que provam

Todos os comandos abaixo executam nativamente em **Windows 11 PowerShell 5.1 com Smart App Control ativo**, usando `uv` portátil e/ou `openbot_browser`.

| ID | Cobertura (RF/RNF/CA) | O que o teste prova | Comando executável (PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- | --- |
| **AC-01** | `RNF-01` (Bootstrap) | Instalação/resolução de `uv`, Python 3.12, `.venv` via `uv.lock` sem `av`, e lint limpo | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels; uv run python -c "import importlib.util; assert importlib.util.find_spec('av') is None"; uv run ruff check backend tests` | Exit code `0`; Python `3.12.x` ativo; `av` fisicamente ausente; `0` erros de lint |
| **AC-02** | `RF-01`, `CA-01`, `CA-06` | Consentimento obrigatório antes de gravar (`400` sem aceite, `201` com `consent_confirmed_at` ISO-8601; modal bloqueia `getUserMedia` na UI) | `uv run pytest tests/unit/test_meetings_api.py -k "consent" -v` *(+ verificação modal no `openbot_browser`)* | Exit code `0`; `400` sem aceite, `201` com `consent_confirmed_at`; botão "Iniciar gravação" só habilita após checkbox |
| **AC-03** | `RF-02`, `CA-01`, `CA-05` | Fluxo de gravação presencial mobile (`MediaRecorder` `webm/opus` → `mp4`, pausar/retomar/encerrar, cronômetro, Wake Lock, `beforeunload`, retry) | `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v` + inspeção em `openbot_browser` (`390×844`) | Exit code `0`; controles ≥ `56px`, indicador carmim funcional + `aria-live`, 0 erros de console |
| **AC-04** | `RF-03`, `CA-01`, `CA-02` | Importação e decodificação dos **5 formatos contratados (`.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`)** via `imageio-ffmpeg` sob Smart App Control (sem `PyAV`, sem `ffmpeg.exe` no PATH), limite `CRAS_MAX_UPLOAD_MB` (`413`), rejeição de corrompidos (`400`) e nome seguro UUID v4 | `uv run pytest tests/unit/test_audio_and_alignment.py tests/unit/test_meetings_api.py -k "upload or audio" -v` | Exit code `0`; os 5 formatos decodificam para `float32` 16 kHz mono; corrompidos/inválidos/grandes rejeitados; `find_spec('av') is None`; arquivo salvo como `<uuid>.<ext>` |
| **AC-05** | `RF-04`, `CA-01` | Máquina de estados (`received` → `decoding` → `transcribing` → `diarizing` → `generating_minutes` → `completed`/`failed`), recovery pós-restart (`server_restarted`) e reprocessamento preservando áudio bruto | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "status or reprocess or restart" -v` | Exit code `0`; job interrompido vira `failed (server_restarted)` e `POST /reprocess` retorna `202` sem perder o áudio |
| **AC-06** | `RF-05`, `RNF-01`, `CA-02` | **Teste ML E2E real sem PyAV, sem CUDA e sem `HF_TOKEN`:** gera reunião sintética PT-BR de 2 falantes (SAPI `Microsoft Maria Desktop` + shift vocal `imageio-ffmpeg`, inclusive via container `.webm`), executa `imageio-ffmpeg` → `faster-whisper` CPU `int8` (adaptador `faster_whisper.audio`) → `sherpa-onnx` ONNX real → alinhamento | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny; $env:CRAS_TEST_WHISPER_MODEL='tiny'; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` | Exit code `0`; `"av" not in sys.modules`; transcrição contém palavras-chave PT-BR do roteiro sintético; `>= 2` falantes distintos (`SPEAKER_01`, `SPEAKER_02`); timestamps estritamente crescentes (`start < end`) |
| **AC-07** | `RF-06`, `CA-03` | Renomeação global transacional (`Falante 1` → `André`) propagando para `100%` dos segmentos e da ata, persistida após recarregar | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "speaker or rename" -v` | Exit code `0`; novo `display_name` refletido em `speakers`, `segments[].speaker_name` e `minutes` |
| **AC-08** | `RF-07`, `RNF-07`, `CA-04` | Ata estruturada PT-BR (5 seções), `evidence_segment_ids`, `"Nenhuma registrada na transcrição"` quando vazio, rejeição de alucinação de LLM e opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` | `uv run pytest tests/unit/test_minutes_and_export.py -v` | Exit code `0`; `0` fatos inventados; evidência inválida cai em fallback `local_extractive`; host externo bloqueado sem opt-in |
| **AC-09** | `RF-08`, `CA-04` | Edição manual da ata (`is_edited=true`) e regeneração protegida (`409` sem `force=true`) | `uv run pytest tests/unit/test_meetings_api.py -k "minutes" -v` | Exit code `0`; edições persistem em SQLite; regeneração segura |
| **AC-10** | `RF-09`, `CA-04` | Exportação Markdown limpo (`.md`) com e sem transcrição, `Content-Disposition` sanitizado, clipboard/Web Share/`@media print` PDF | `uv run pytest tests/unit/test_minutes_and_export.py tests/unit/test_meetings_api.py tests/unit/test_frontend_static_and_contracts.py -k "export or print" -v` | Exit code `0`; 5 seções presentes, toggle de transcrição funcional e `print.css` válido |
| **AC-11** | `RF-10`, `RNF-06`, `CA-06` | Busca no histórico e exclusão definitiva LGPD (cancela job, apaga `./data/audio/<id>/`, cascata SQLite + `PRAGMA secure_delete = ON`, `0` resíduos) | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "delete or history" -v` | Exit code `0`; `secure_delete=1`, diretório de áudio inexistente e `0` linhas nas 5 tabelas |
| **AC-12** | `RNF-02`, `RNF-06` | `/api/v1/health` sem segredos, pareamento `/auth/pair` (`HttpOnly; SameSite=Strict` + `401` sem token) e redaction de logs | `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py -v` | Exit code `0`; `401` quando `CRAS_ACCESS_TOKEN` ativo; logs JSON sem PII/tokens |
| **AC-13** | `RNF-03`, `RNF-04`, `RNF-05`, `CA-05` | Auditoria estática PWA + Design System Cras + anti-XSS (manifesto, ícones PNG, SW zero cache `/api/v1/*`, paleta fria, zero `innerHTML`) | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` | Exit code `0`; `0` violações |
| **AC-14** | `RNF-06`, `CA-06` | Higiene de repositório público em `git ls-files` (zero `.env`, `data/`, bancos, áudios, `.onnx`, IPs privados ou segredos) | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` | Exit code `0`; `0` itens proibidos versionados |
| **AC-15** | `CA-01`, `CA-03`, `CA-04`, `CA-06` | Teste E2E Full-Stack HTTP: upload de áudio sintético PT-BR → polling `/status` até `completed` → `PATCH /speakers` → `PATCH /minutes` → `GET /export` → `DELETE` LGPD | `uv run pytest tests/integration/test_fullstack_e2e.py -v` | Exit code `0`; ciclo completo sem erros e 0 artefatos residuais |
| **AC-16** | `CA-01`, `CA-05`, `RNF-03`, `RNF-04`, `RNF-05` | Validação real no `openbot_browser` contra `http://127.0.0.1:8420` em `390×844` e `1280×800` (PWA/SW, 0 overflow horizontal, Dawn Rule, fontes Cras, WCAG 2.2 AA, teclado, `prefers-reduced-motion: reduce`) | `uv run uvicorn cras_atas.main:app --host 127.0.0.1 --port 8420` + auditoria `openbot_browser` | `0` erros console/rede; `scrollWidth <= innerWidth`; conformidade Cras, PWA e WCAG 2.2 AA comprovadas |

---

## Riscos

Classificação geral mantida em **`alto`** (`risk:high`).

### Matriz de riscos e mitigação por fatia

| Risco | Severidade | Fatias afetadas | O que pode quebrar | Mitigação planejada |
| --- | --- | --- | --- | --- |
| **R1 — Vazamento de dados pessoais (voz/reunião) ou segredos em repo público** | Crítica | F1, F5, F6, F8 | Commit acidental de `data/`, `.env`, áudios, `.sqlite3`, token ou hostname Tailscale no `afcc2000/cras-atas` | `.gitignore` já ativo na F1 + `scripts/verify-hygiene.ps1` + gate no `.github/workflows/ci.yml` (F5) + redaction em `logging_utils.py` + `tmp_path` obrigatório nos testes |
| **R2 — Smart App Control em futuros bumps do `imageio-ffmpeg` ou mudança interna do `faster-whisper`** *(passo mais arriscado)* | Alta | F3, F6 | Uma versão futura do `imageio-ffmpeg` trazer um executável `NotSigned` sem reputação em nuvem ainda, ou uma versão futura do `faster-whisper` importar `av` fora de `faster_whisper/audio.py` | Versões e SHA-256 travados no `uv.lock` (`imageio-ffmpeg==0.8.2` + `faster-whisper==1.2.1`, ambos validados empiricamente sob Smart App Control neste host); `[tool.uv] exclude-dependencies = ["av"]` elimina `PyAV`; `IMAGEIO_FFMPEG_EXE` permite apontar para um `ffmpeg.exe` local/assinado sem mudar código; teste unitário valida `find_spec("av") is None` e `ml_e2e` valida o pipeline completo |
| **R3 — Injeção de argumento ou zumbi/timeout no subprocesso FFmpeg** | Média | F3, F6 | Nome de arquivo enviado pelo cliente manipulando flags do FFmpeg ou arquivo malformado travando o worker indefinidamente | Upload salvo sempre como `<uuid4><ext_allowlist>` (nunca nome do cliente), `subprocess.run` com lista de argumentos + `shell=False` + `-nostdin` + `timeout` explícito (30 s no probe, 600 s no decode) e tratamento limpo de `TimeoutExpired` → `AudioDecodeError` |
| **R4 — Resíduos forenses ou estado órfão após exclusão LGPD (`RF-10`)** | Alta | F1, F2, F6, F9 | Job em andamento gravar segmentos de reunião já deletada; ou SW/SQLite manter cópia após `DELETE` | `PRAGMA secure_delete = ON` + `wal_checkpoint(TRUNCATE)` + `ON DELETE CASCADE` (F1); `sw.js` proíbe cache de `/api/v1/*` (F2); `MeetingWorker.cancel()` + checagem antes de gravar (F6); UI limpa estado em memória (F9) |
| **R5 — Alucinação na geração da ata ou envio indevido de transcrição para nuvem externa** | Alta | F4 | LLM inventar decisões/responsáveis ou enviar transcrição fora da máquina sem consentimento | Padrão `local_extractive` 100% offline; `evidence_segment_ids` validados; host externo exige `CRAS_ALLOW_EXTERNAL_LLM=true` + badge na UI; fallback automático para `local_extractive` |
| **R6 — Conflito de contratos entre fatias paralelas (API/DOM/CSS)** | Média | F3, F4, F5, F6, F7, F9 | Nomes divergentes de rotas, campos JSON, classes CSS ou exports ESM | Contratos travados em `plan.md` + `spec-kit.yaml` (`spec_version: 2`); zero sobreposição de arquivos na mesma leva (`F3` toca `pyproject.toml`/`uv.lock`, fora do escopo de `F4`/`F5`) |
| **R7 — Acesso mobile fora de contexto seguro (HTTP LAN) ou suspensão de gravação** | Média | F1, F8, F9 | `getUserMedia`/`wakeLock` bloqueados sem HTTPS ou SO suspender aba | `start-local.ps1 -ExposeTailscale` automatiza HTTPS `*.ts.net` + pareamento; UI detecta `!window.isSecureContext` e destaca importação de arquivo (`RF-03`) + Wake Lock |

### Passo mais arriscado
- **Fatia F3 (Troca `PyAV` → `imageio-ffmpeg` + Pipeline ML Real + `ml_e2e`):** regenera `uv.lock` excluindo `av`, integra `imageio-ffmpeg` via subprocesso seguro + adaptador `faster_whisper.audio` + `sherpa-onnx` ONNX e comprova o teste real `ml_e2e` neste host com Smart App Control ativo. Alocada ao **Dev-1 (`sênior`)** imediatamente após aprovação desta revisão G3, sem bloquear `F4`/`F5`.

### Alternativas de plano não escolhidas e por quê
1. **Trocar `PyAV` por `soundfile` ou `miniaudio`:** descartado porque ambos falharam nos probes reais em `.m4a` e `.webm`, quebrando gravação mobile Android/iOS (`RF-02`/`RF-03`).
2. **Trocar `faster-whisper` por `sherpa-onnx` Whisper para evitar a dependência transitiva de `av`:** descartado porque `faster-whisper` (CTranslate2) carrega normalmente sob Smart App Control e oferece `word_timestamps=True`, Silero VAD e `small`/`large-v3-turbo` `int8` em PT-BR; remover `av` via `[tool.uv] exclude-dependencies = ["av"]` + adaptador de 20 linhas em `asr.py` é drasticamente mais simples e já validado ponta a ponta.
3. **Criar uma fatia F1b separada apenas para mexer em `pyproject.toml`/`uv.lock`:** descartado porque adicionaria uma leva/PR extra desnecessário; reatribuir `pyproject.toml` e `uv.lock` diretamente à `F3` mantém o DAG de 4 levas intacto e não colide com `F4`/`F5`.

---

## Rollback

### 1. Rollback no Git (`sandbox/mvp-cras-atas`)
Como cada fatia entra por PR isolado e `main` permanece intocada até o G5:
- **Reverter o último PR mergeado em `sandbox/mvp-cras-atas` (um comando):**
  ```powershell
  git revert -m 1 HEAD --no-edit; git push origin sandbox/mvp-cras-atas
  ```
- **Voltar ao baseline estável de F1+F2 mergeadas (`8f6b8fc13b27896c8a215f8e8f5b2bc087398ed0`):**
  ```powershell
  git revert --no-commit 8f6b8fc13b27896c8a215f8e8f5b2bc087398ed0..HEAD; git commit -m "revert(sandbox): rollback post-F1/F2 changes to 8f6b8fc"
  ```

### 2. Rollback no ambiente local Windows 11
- **Parar servidor + remover exposição Tailscale Serve + limpar dados/ambiente local (sem tocar no repositório Git):**
  ```powershell
  tailscale serve reset; Remove-Item -Recurse -Force -ErrorAction SilentlyContinue .\data, .\.venv, .\.tools, .\.env
  ```
- **Remover também o cache compartilhado de modelos e binário portátil `uv` (opcional):**
  ```powershell
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$env:LOCALAPPDATA\cras-atas"
  ```
