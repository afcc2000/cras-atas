# Plan: Cras Atas — MVP de Reuniões Presenciais em PT-BR com Diarização Open-Source e Geração de Atas (`mvp-cras-atas`)

- **Autor:** Arquiteto (squad SDLC)
- **Issue:** [#1](https://github.com/afcc2000/cras-atas/issues/1)
- **Spec aprovada (G2):** [`intent/mvp-cras-atas/spec.md`](./spec.md) · mergeada em `sandbox/mvp-cras-atas` · SHA `1d004cc652d481d7e0cebe1bc342b52e43e4243f` (PR #3)
- **Contrato travado:** [`intent/mvp-cras-atas/spec-kit.yaml`](./spec-kit.yaml) (`locked_at: 2026-12-14T11:41:47-03:00`)
- **ADRs vinculantes:** [`0001`](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md) · [`0002`](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md) · [`0003`](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md) · [`0004`](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md) · [`0005`](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md)
- **Branch-base isolada:** `sandbox/mvp-cras-atas` *(substitui `main` em G1–G4; trava humana absoluta em `main` e G5)*
- **Risco:** `alto` (`risk:high` — voz humana/LGPD em repositório público + acesso remoto local) · **Esforço:** `4` · **Gate:** G3 (Plan)

---

## Arquivos que mudam

Abaixo está o inventário completo e fechado de todos os arquivos previstos para o Build (G4). **Nenhuma fatia compartilha arquivos com outra fatia** (zero sobreposição dentro da mesma leva e zero sobreposição entre levas).

| Caminho | Ação | Fatia | Leva | Finalidade |
| --- | --- | --- | --- | --- |
| `.gitignore` | novo | F1 | 1 | Bloqueio estrito de `data/`, `.env`, áudios, bancos SQLite, pesos `.onnx`, `.venv/`, `.tools/` e logs |
| `.env.example` | novo | F1 | 1 | Modelo público de configuração local (zero segredos) |
| `pyproject.toml` | novo | F1 | 1 | Dependências Python 3.12 (`uv`), build `hatchling`, configuração `pytest` e `ruff` |
| `uv.lock` | novo | F1 | 1 | Lockfile determinístico multiplataforma (Windows x64 + Linux CI) |
| `scripts/bootstrap.ps1` | novo | F1 | 1 | Bootstrap reproduzível: instala/localiza `uv`, Python 3.12, `uv sync` e cache compartilhado de modelos |
| `scripts/download-models.ps1` | novo | F1 | 1 | Download atômico com SHA-256 de modelos `sherpa-onnx` + pré-aquecimento `faster-whisper` em cache compartilhado |
| `scripts/start-local.ps1` | novo | F1 | 1 | Sobe Uvicorn em `127.0.0.1:8420`, gera `CRAS_ACCESS_TOKEN` se `-ExposeTailscale` e aciona `tailscale serve` |
| `backend/cras_atas/__init__.py` | novo | F1 | 1 | Versão do pacote (`__version__ = "0.1.0"`) |
| `backend/cras_atas/config.py` | novo | F1 | 1 | `Settings` Pydantic (`CRAS_*`), resolução de cache compartilhado de modelos e guardrails de LLM externo |
| `backend/cras_atas/logging_utils.py` | novo | F1 | 1 | Logger JSON estruturado com filtro obrigatório de redaction de PII/tokens (`stdout` + `./data/logs/app.log`) |
| `backend/cras_atas/schemas.py` | novo | F1 | 1 | Contratos Pydantic completos (API REST, DTOs internos de ASR/diarização, Ata e erros padronizados) |
| `backend/cras_atas/db.py` | novo | F1 | 1 | Persistência SQLite (`WAL`, `foreign_keys=ON`, `secure_delete=ON`), CRUD, propagação atômica de falantes, recovery e exclusão LGPD |
| `backend/cras_atas/auth.py` | novo | F1 | 1 | Middleware `LocalTokenAuthMiddleware`, `hmac.compare_digest`, cookie `HttpOnly; SameSite=Strict` e `X-Cras-Token` |
| `backend/cras_atas/services/__init__.py` | novo | F1 | 1 | Marcador de pacote para evitar colisão entre F3, F4 e F6 |
| `backend/cras_atas/routes/__init__.py` | novo | F1 | 1 | Marcador de pacote para evitar colisão entre F5 e F6 |
| `tests/conftest.py` | novo | F1 | 1 | Fixtures reutilizáveis (Settings em `tmp_path`, DB isolado, fakes de ASR/diarização/ata) |
| `tests/unit/__init__.py` | novo | F1 | 1 | Pacote de testes unitários |
| `tests/unit/test_db_and_lgpd.py` | novo | F1 | 1 | Testes de schema SQLite, pragmas LGPD, renomeação global, recovery pós-restart e exclusão definitiva |
| `tests/unit/test_auth_and_config.py` | novo | F1 | 1 | Testes de `Settings`, cache de modelos, redaction de logs e middleware de pareamento |
| `frontend/manifest.webmanifest` | novo | F2 | 1 | Manifesto PWA instalável (`standalone`, `portrait`, cores `#07080A`, ícones `192`/`512`/`maskable`) |
| `frontend/sw.js` | novo | F2 | 1 | Service Worker cacheando exclusivamente o App Shell estático (proibido cachear `/api/v1/*`) |
| `frontend/icons/favicon.svg` | novo | F2 | 1 | Ícone vetorial monocromático da marca Cras Atas |
| `frontend/icons/icon-192.png` | novo | F2 | 1 | Ícone PWA PNG `192×192` monocromático Cras |
| `frontend/icons/icon-512.png` | novo | F2 | 1 | Ícone PWA PNG `512×512` monocromático Cras |
| `frontend/icons/icon-maskable-512.png` | novo | F2 | 1 | Ícone PWA PNG `512×512` `maskable` com margem segura (pronto para TWA/Play Store) |
| `frontend/css/tokens.css` | novo | F2 | 1 | Tokens oficiais Cras (*O Amanhecer do Corvo*): paleta fria, acentos funcionais e escala tipográfica |
| `frontend/css/app.css` | novo | F2 | 1 | Layout mobile-first `360px–430px`, Dawn Rule, Flat-By-Default (`.capture-tile`), WCAG 2.2 AA e `prefers-reduced-motion` |
| `frontend/css/print.css` | novo | F2 | 1 | Folha `@media print` para impressão/PDF limpo da ata (com toggle de transcrição) |
| `scripts/verify-frontend-static.ps1` | novo | F2 | 1 | Auditor estático PowerShell 5.1 (manifesto, PNGs, SW zero-API, tokens Cras, zero `innerHTML`/cores proibidas) |
| `backend/cras_atas/services/models.py` | novo | F3 | 2 | Resolução/download/validação SHA-256 de modelos `sherpa-onnx` e `faster-whisper` em cache compartilhado |
| `backend/cras_atas/services/audio.py` | novo | F3 | 2 | Validação de upload por extensão + streaming com limite `CRAS_MAX_UPLOAD_MB` + UUID v4 + decodificação `PyAV` 16 kHz mono float32 |
| `backend/cras_atas/services/asr.py` | novo | F3 | 2 | Adaptador `FasterWhisperASR` (CTranslate2 CPU `int8`, `language="pt"`, `vad_filter=True`, `word_timestamps=True`) + `ASRProtocol` |
| `backend/cras_atas/services/diarization.py` | novo | F3 | 2 | Adaptador `SherpaOnnxDiarizer` (`OfflineSpeakerDiarization`, `model.int8.onnx` + `nemo_en_titanet_small.onnx`) + `DiarizerProtocol` |
| `backend/cras_atas/services/alignment.py` | novo | F3 | 2 | Alinhamento temporal determinístico ASR ↔ diarização, merge de turnos (`gap <= 1.2s`) e normalização `SPEAKER_01` → `Falante 1` |
| `tests/fixtures/__init__.py` | novo | F3 | 2 | Pacote de geradores sintéticos (zero áudios reais versionados) |
| `tests/fixtures/generate_synthetic_meeting.py` | novo | F3 | 2 | Gerador determinístico de WAV sintético PT-BR com 2 falantes distintos (SAPI `Microsoft Maria Desktop` + shift vocal `PyAV`) |
| `tests/unit/test_audio_and_alignment.py` | novo | F3 | 2 | Testes rápidos de `PyAV`, rejeição de arquivos inválidos/grandes, alinhamento temporal e estatísticas de falantes |
| `tests/integration/__init__.py` | novo | F3 | 2 | Pacote de testes de integração |
| `tests/integration/test_ml_pipeline_e2e.py` | novo | F3 | 2 | Teste real `@pytest.mark.ml_e2e` em CPU sem CUDA (WAV sintético PT-BR 2 falantes → transcrição PT-BR + ≥ 2 falantes) |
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
| `README.md` | alterado | F8 | 3 | Guia operacional completo PT-BR (hardware, bootstrap Windows 11 `uv`, cache modelos, Tailscale Serve, fallback LAN, testes, LGPD/TWA) |
| `Docs/PRIVACY.md` | novo | F8 | 3 | Declaração pública de privacidade, armazenamento local, exclusão LGPD e aderência ao *Data Safety* da Google Play Store |
| `frontend/index.html` | novo | F9 | 4 | Shell semântico PWA mobile-first (skip link, landmarks, abas Gravar/Histórico/Privacidade, modais acessíveis, `<noscript>`) |
| `frontend/js/recorder.js` | novo | F9 | 4 | Fluxo `RF-01` (consentimento obrigatório), `MediaRecorder` (`webm/opus` → `mp4`), Wake Lock, `beforeunload`, retry local de upload |
| `frontend/js/views.js` | novo | F9 | 4 | Renderização 100% DOM segura (`createElement` + `textContent`, zero `innerHTML`) de gravação, progresso, falantes, transcrição, ata editável, histórico e privacidade |
| `frontend/js/app.js` | novo | F9 | 4 | Controlador/roteador hash, polling `/status` (2s), diagnóstico `/health`, banner `!window.isSecureContext`, modal de pareamento e registro do `sw.js` |
| `tests/integration/test_fullstack_e2e.py` | novo | F9 | 4 | Teste ponta a ponta HTTP/worker completo (upload WAV sintético → status `completed` → rename `CA-03` → edit/export `CA-04` → delete LGPD `CA-06`) |

---

## Ordem do trabalho

O trabalho executa em **4 levas (ondas) estritamente acíclicas**, com no máximo **3 fatias paralelas por leva** e **zero sobreposição de arquivos**. Cada PR de fatia é validado por **QA** e **Revisor** antes do auto-merge em `sandbox/mvp-cras-atas`.

```mermaid
flowchart LR
    subgraph L1["Leva 1 (Fundação)"]
        F1["F1 · Sênior (Dev-1)\nBootstrap uv + Backend Core\nSQLite/LGPD + Auth + Schemas"]
        F2["F2 · Padrão (Dev-2)\nDesign System Cras +\nPWA Shell + Ícones + Print CSS"]
    end

    subgraph L2["Leva 2 (Serviços + CI)"]
        F3["F3 · Sênior (Dev-1)\nPipeline ML Real (PyAV +\nfaster-whisper + sherpa-onnx + ml_e2e)"]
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

1. **Leva 1 (`F1` ∥ `F2`):** estabelece a fundação Python/`uv`/SQLite/contratos Pydantic/segurança (`F1`) em paralelo com o Design System Cras e o App Shell estático do PWA (`F2`).
2. **Leva 2 (`F3` ∥ `F4` ∥ `F5`):** após o merge de `F1`, os 3 Devs trabalham em paralelo sem conflito: pipeline ML real em CPU (`F3`), motor de ata anti-alucinação + exportador (`F4`), e CI + auditoria de higiene + rotas base `/health` e `/auth` (`F5`).
3. **Leva 3 (`F6` ∥ `F7` ∥ `F8`):** após o merge da Leva 2 (e `F2`), `F6` monta o worker serializado, as rotas `/api/v1/meetings/*` e `main.py`; em paralelo, `F7` implementa `api.js` + `export.js` + testes de contrato frontend e `F8` entrega `README.md` + `Docs/PRIVACY.md`.
4. **Leva 4 (`F9`):** fecha a interface mobile-first completa (`index.html`, `recorder.js`, `views.js`, `app.js`), executa o teste E2E full-stack (`test_fullstack_e2e.py`) e valida a UI real no `openbot_browser` contra `http://127.0.0.1:8420` (desktop + mobile `390×844` + WCAG 2.2 AA + Cras).

---

## Fatias

| Fatia | Leva | Perfil | Risco | Depende de | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **F1** | 1 | `sênior` | `alto` | — | `.gitignore`, `.env.example`, `pyproject.toml`, `uv.lock`, `scripts/bootstrap.ps1`, `scripts/download-models.ps1`, `scripts/start-local.ps1`, `backend/cras_atas/__init__.py`, `backend/cras_atas/config.py`, `backend/cras_atas/logging_utils.py`, `backend/cras_atas/schemas.py`, `backend/cras_atas/db.py`, `backend/cras_atas/auth.py`, `backend/cras_atas/services/__init__.py`, `backend/cras_atas/routes/__init__.py`, `tests/conftest.py`, `tests/unit/__init__.py`, `tests/unit/test_db_and_lgpd.py`, `tests/unit/test_auth_and_config.py` | Criar fundação backend Python 3.12 via `uv`, `.gitignore` estrito, scripts Windows PowerShell 5.1 (bootstrap + download modelos em cache compartilhado + start local/Tailscale), `Settings`, redaction de logs, todos os schemas Pydantic, SQLite (`WAL` + `foreign_keys=ON` + `secure_delete=ON` + propagação de falantes + recovery + delete LGPD) e middleware `LocalTokenAuthMiddleware`. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels`; `uv run ruff check backend tests`; `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_auth_and_config.py -v` |
| **F2** | 1 | `padrão` | `baixo` | — | `frontend/manifest.webmanifest`, `frontend/sw.js`, `frontend/icons/favicon.svg`, `frontend/icons/icon-192.png`, `frontend/icons/icon-512.png`, `frontend/icons/icon-maskable-512.png`, `frontend/css/tokens.css`, `frontend/css/app.css`, `frontend/css/print.css`, `scripts/verify-frontend-static.ps1` | Criar identidade visual oficial Cras (*O Amanhecer do Corvo*), manifesto PWA instalável, ícones PNG (`192`, `512`, `maskable`) gerados em PowerShell/.NET sem binários externos, Service Worker sem cache de `/api/v1/*`, folha `@media print` e validador estático PowerShell 5.1. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage shell` |
| **F3** | 2 | `sênior` | `alto` | `F1` | `backend/cras_atas/services/models.py`, `backend/cras_atas/services/audio.py`, `backend/cras_atas/services/asr.py`, `backend/cras_atas/services/diarization.py`, `backend/cras_atas/services/alignment.py`, `tests/fixtures/__init__.py`, `tests/fixtures/generate_synthetic_meeting.py`, `tests/unit/test_audio_and_alignment.py`, `tests/integration/__init__.py`, `tests/integration/test_ml_pipeline_e2e.py` | Implementar decodificação universal via `PyAV` (`.m4a/.mp3/.wav/.webm/.ogg` → 16 kHz mono float32 com streaming + UUID v4), ASR PT-BR `faster-whisper` CPU `int8`, diarização `sherpa-onnx` (`model.int8.onnx` + `nemo_en_titanet_small.onnx`, sem CUDA/sem `HF_TOKEN`), alinhador temporal determinístico e teste E2E real com gerador WAV sintético PT-BR de 2 falantes. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_audio_and_alignment.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny`; `$env:CRAS_TEST_WHISPER_MODEL="tiny"; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` |
| **F4** | 2 | `padrão` | `médio` | `F1` | `backend/cras_atas/services/minutes.py`, `backend/cras_atas/services/export.py`, `tests/unit/test_minutes_and_export.py` | Implementar motor de ata `local_extractive` determinístico PT-BR (5 seções, `evidence_segment_ids`, `"Nenhuma registrada na transcrição"` quando ausente), adaptador opcional `openai_compatible` (opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` fora de loopback, `temperature=0.0`, validação anti-alucinação e fallback) e exportador Markdown/JSON seguro. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_minutes_and_export.py -v` |
| **F5** | 2 | `padrão` | `baixo` | `F1` | `.github/workflows/ci.yml`, `scripts/verify-hygiene.ps1`, `backend/cras_atas/routes/health.py`, `backend/cras_atas/routes/auth.py`, `tests/unit/test_health_and_auth_routes.py` | Configurar CI GitHub Actions (`uv` + `ruff` + `pytest tests/unit` + higiene), criar auditor PowerShell 5.1 de repositório público/LGPD (`verify-hygiene.ps1`), implementar rotas `GET /api/v1/health`, `POST /api/v1/auth/pair` e `POST /api/v1/auth/logout`. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_health_and_auth_routes.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F6** | 3 | `sênior` | `alto` | `F1`, `F2`, `F3`, `F4`, `F5` | `backend/cras_atas/services/worker.py`, `backend/cras_atas/routes/meetings.py`, `backend/cras_atas/main.py`, `tests/unit/test_meetings_api.py` | Implementar fila serializada (`MeetingWorker`, `max_workers=1`, cancelamento seguro), todas as rotas `/api/v1/meetings/*` (incluindo exclusão definitiva LGPD apagando áudio + cascata SQLite), `create_app()` com lifespan, `/.well-known/assetlinks.json` opcional e `StaticFiles` servindo `frontend/` na mesma origem. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_meetings_api.py -v`; `uv run pytest tests/unit -v` |
| **F7** | 3 | `padrão` | `baixo` | `F1`, `F2` | `frontend/js/api.js`, `frontend/js/export.js`, `tests/unit/test_frontend_static_and_contracts.py` | Implementar cliente HTTP `api.js` (mesma origem configurável, `ApiError`, cobertura de todas as rotas `/api/v1/*`) e utilitários `export.js` (clipboard, Web Share API, download `.md`, print PDF), mais suite Python de contrato/higiene frontend. | `uv run ruff check tests`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F8** | 3 | `padrão` | `baixo` | `F1`, `F2`, `F5` | `README.md`, `Docs/PRIVACY.md` | Escrever runbook operacional completo em `README.md` (Windows 11 sem CUDA, bootstrap `uv`, cache compartilhado, Tailscale Serve HTTPS + pareamento, fallback LAN, comandos de teste) e documento de transparência LGPD / Play Store *Data Safety* em `Docs/PRIVACY.md`. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |
| **F9** | 4 | `sênior` | `alto` | `F2`, `F6`, `F7` | `frontend/index.html`, `frontend/js/recorder.js`, `frontend/js/views.js`, `frontend/js/app.js`, `tests/integration/test_fullstack_e2e.py` | Construir PWA mobile-first completo (aviso prévio `RF-01`, `MediaRecorder` + Wake Lock + `beforeunload`, importação de áudio, polling 2s, renomeação global `RF-06`, editor de ata `RF-08`, exportação `RF-09`, histórico + exclusão definitiva `RF-10`, aba Privacidade, zero `innerHTML`, WCAG 2.2 AA), teste E2E full-stack e auditoria real no `openbot_browser`. | `uv run ruff check backend tests`; `uv run pytest tests/unit -v`; `uv run pytest tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` + auditoria `openbot_browser` em `http://127.0.0.1:8420` |

---

## Contratos e assinaturas entre fatias

Esta seção trava interfaces exatas para que fatias paralelas compilem e integrem na primeira tentativa sem retrabalho.

### 1. Variáveis de ambiente (`.env.example` e `backend/cras_atas/config.py` — F1)

| Variável | Tipo | Padrão | Notas de segurança / comportamento |
| --- | --- | --- | --- |
| `CRAS_BIND_HOST` | `str` | `127.0.0.1` | Nunca `0.0.0.0` por padrão ([ADR-0004](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md)). |
| `CRAS_PORT` | `int` | `8420` | Porta HTTP local (`1024..65535`). |
| `CRAS_DATA_DIR` | `Path` | `./data` | Isolado por instância/worktree (`db/`, `audio/`, `logs/`). 100% no `.gitignore`. |
| `CRAS_MODELS_DIR` | `str` | `""` | Se vazio: usa `./data/models` se já contiver os arquivos ONNX; senão usa cache compartilhado `%LOCALAPPDATA%\cras-atas\models` (Windows) ou `~/.cache/cras-atas/models` (Linux/macOS). |
| `CRAS_ACCESS_TOKEN` | `str` | `""` | Segredo local (nunca logar). Quando não vazio, exigido em todas as rotas `/api/v1/*` exceto `/health`, `/auth/pair` e `/auth/logout`. |
| `CRAS_MAX_UPLOAD_MB` | `int` | `250` | Limite de upload por streaming (`1..500`). |
| `CRAS_WHISPER_MODEL` | `str` | `small` | `tiny \| base \| small \| medium \| large-v3-turbo`. |
| `CRAS_WHISPER_COMPUTE_TYPE` | `str` | `int8` | Otimizado para CPU x64 sem CUDA. |
| `CRAS_CPU_THREADS` | `int` | `0` | `0` resolve para `min(8, os.cpu_count() or 4)`. |
| `CRAS_DIARIZATION_THRESHOLD` | `float` | `0.55` | Limiar do `FastClusteringConfig` (`0.1..1.5`). |
| `CRAS_DIARIZATION_MIN_ON` | `float` | `0.3` | Duração mínima de fala (`min_duration_on`). |
| `CRAS_DIARIZATION_MIN_OFF` | `float` | `0.5` | Silêncio mínimo entre segmentos (`min_duration_off`). |
| `CRAS_MINUTES_PROVIDER` | `str` | `local_extractive` | `local_extractive \| openai_compatible`. |
| `CRAS_LLM_BASE_URL` | `str` | `http://127.0.0.1:11434/v1` | Default aponta para Ollama local (loopback). |
| `CRAS_LLM_MODEL` | `str` | `""` | Nome do modelo quando `openai_compatible`. |
| `CRAS_LLM_API_KEY` | `str` | `""` | Segredo local opcional (nunca logar, nunca retornar em `/health`). |
| `CRAS_ALLOW_EXTERNAL_LLM` | `bool` | `false` | Obrigatório `true` para chamar host fora de `127.0.0.1`/`localhost`/`::1`; caso contrário faz fallback para `local_extractive`. |
| `CRAS_LLM_TIMEOUT_SEC` | `int` | `45` | Timeout HTTP do adaptador LLM opcional. |
| `CRAS_ASSETLINKS_PATH` | `str` | `""` | Caminho local opcional fora do Git para servir `/.well-known/assetlinks.json` (TWA). |
| `CRAS_LOG_LEVEL` | `str` | `INFO` | `DEBUG \| INFO \| WARNING \| ERROR`. |

Métodos obrigatórios em `Settings` (`backend/cras_atas/config.py`):
- `db_path -> Path` (`data_dir / "db" / "cras_atas.sqlite3"`)
- `audio_root_dir -> Path` (`data_dir / "audio"`)
- `logs_dir -> Path` (`data_dir / "logs"`)
- `effective_cpu_threads -> int`
- `resolve_models_dir() -> Path`
- `segmentation_model_path() -> Path` (`resolve_models_dir() / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"`)
- `embedding_model_path() -> Path` (`resolve_models_dir() / "nemo_en_titanet_small.onnx"`)
- `whisper_cache_dir() -> Path` (`resolve_models_dir() / "whisper"`)
- `is_diarization_ready() -> bool` (ambos os `.onnx` existem e têm tamanho `> 0`)
- `is_llm_url_local() -> bool` (`urlparse(llm_base_url).hostname in {"127.0.0.1", "localhost", "::1"}`)
- `is_external_llm_active() -> bool` (`minutes_provider == "openai_compatible" and not is_llm_url_local() and allow_external_llm`)

### 2. Esquema SQLite e assinaturas de `Database` (`backend/cras_atas/db.py` — F1)

Pragmas aplicados em **toda** conexão aberta:
```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA secure_delete = ON;
PRAGMA busy_timeout = 5000;
```

Tabelas obrigatórias:
- `meetings (id TEXT PK, title TEXT NOT NULL, source_type TEXT NOT NULL, audio_path TEXT NOT NULL, audio_mime TEXT NOT NULL, audio_bytes INTEGER NOT NULL, duration_sec REAL, expected_speakers INTEGER, consent_confirmed_at TEXT, status TEXT NOT NULL, progress_pct INTEGER NOT NULL DEFAULT 0, error_code TEXT, error_message TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)`
- `speakers (id TEXT PK, meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE, speaker_key TEXT NOT NULL, default_label TEXT NOT NULL, display_name TEXT NOT NULL, segment_count INTEGER NOT NULL DEFAULT 0, talk_time_sec REAL NOT NULL DEFAULT 0.0, UNIQUE(meeting_id, speaker_key))`
- `segments (id TEXT PK, meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE, seq_index INTEGER NOT NULL, start_sec REAL NOT NULL, end_sec REAL NOT NULL, speaker_key TEXT NOT NULL, text TEXT NOT NULL, confidence REAL, UNIQUE(meeting_id, seq_index))`
- `minutes (meeting_id TEXT PK REFERENCES meetings(id) ON DELETE CASCADE, provider TEXT NOT NULL, summary TEXT NOT NULL, topics_decisions_json TEXT NOT NULL, action_items_json TEXT NOT NULL, is_edited INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL)`
- `processing_jobs (id TEXT PK, meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE, status TEXT NOT NULL, asr_model TEXT NOT NULL, diarization_model TEXT NOT NULL, duration_ms INTEGER, started_at TEXT NOT NULL, finished_at TEXT)`

Assinaturas obrigatórias em `Database`:
- `init_db() -> None`
- `create_meeting(meeting_id: str, title: str, source_type: MeetingSourceType, audio_path: str, audio_mime: str, audio_bytes: int, consent_confirmed_at: str | None, expected_speakers: int | None) -> MeetingSummaryOut`
- `get_meeting_record(meeting_id: str) -> dict[str, Any] | None` *(inclui `audio_path` para uso interno do worker/delete; nunca expor caminho físico na API)*
- `list_meetings(q: str | None = None, limit: int = 50, offset: int = 0) -> MeetingListResponse`
- `get_meeting_detail(meeting_id: str) -> MeetingDetailResponse | None` *(faz join de `segments.speaker_key` com `speakers.display_name` para retornar `speaker_name` sempre sincronizado)*
- `get_meeting_status(meeting_id: str) -> MeetingStatusOut | None`
- `update_meeting_status(meeting_id: str, status: MeetingStatus, progress_pct: int, error_code: str | None = None, error_message: str | None = None, duration_sec: float | None = None) -> bool` *(retorna `False` se a reunião foi excluída durante o processamento)*
- `prepare_reprocess(meeting_id: str, expected_speakers: int | None = None) -> MeetingSummaryOut | None` *(reseta status para `received`, `progress_pct=0`, limpa `error_code`/`error_message`)*
- `save_pipeline_result(meeting_id: str, speakers: list[AlignedSpeakerData], segments: list[AlignedSegmentData], minutes: MinutesOut) -> bool` *(transação única; substitui resultados anteriores em reprocessamento; retorna `False` se reunião já excluída)*
- `update_speakers_and_propagate(meeting_id: str, updates: list[SpeakerUpdateItem]) -> SpeakersPatchResponse | None` *(transação única: atualiza `speakers.display_name` e propaga para `minutes.action_items_json[i].owner_label` quando `owner_speaker_key == speaker_key`, além de atualizar referências do nome antigo de falante no resumo/tópicos quando coincidir com `old_name` em fronteira de palavra)*
- `update_minutes(meeting_id: str, patch: MinutesPatchRequest) -> MinutesPatchResponse | None` *(define `is_edited = 1` e atualiza `meetings.title` se informado)*
- `replace_minutes(meeting_id: str, minutes: MinutesOut) -> MinutesOut | None` *(usado em `/minutes/regenerate`, define `is_edited = 0`)*
- `create_job(meeting_id: str, asr_model: str, diarization_model: str) -> str` e `finish_job(job_id: str, status: str, duration_ms: int) -> None`
- `recover_interrupted_jobs() -> int` *(marca reuniões em `received|decoding|transcribing|diarizing|generating_minutes` como `failed` com `error_code="server_restarted"`)*
- `delete_meeting_hard(meeting_id: str) -> tuple[bool, str | None]` *(apaga linha da tabela `meetings` com cascata + `secure_delete=ON` e retorna `(deleted, audio_path)`)*

### 3. Interfaces de Serviços Python (F3, F4, F6)

- **`schemas.py` (F1):** define `EMPTY_SECTION_PLACEHOLDER = "Nenhuma registrada na transcrição"`, `STAGE_LABELS`, todos os modelos `*Out`/`*Request`/`*Response` e os DTOs internos `WordTimestamp`, `RawASRSegment`, `RawDiarizationTurn`, `AlignedSegmentData`, `AlignedSpeakerData`.
- **`services/models.py` (F3):**
  - URLs públicas oficiais (sem `HF_TOKEN`):
    - Segmentação: `https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2` → extrai `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx`
    - Embedding: `https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx` *(atenção à grafia histórica da release tag `speaker-recongition-models`)* → salva `nemo_en_titanet_small.onnx`
  - `ensure_diarization_models(models_dir: Path) -> tuple[Path, Path]`
  - CLI `uv run python -m cras_atas.services.models download --models-dir <dir> --whisper-model <name>`
- **`services/audio.py` (F3):**
  - `ALLOWED_EXTENSIONS = {".m4a", ".mp3", ".wav", ".webm", ".ogg"}`
  - `class AudioValidationError(ValueError)` com atributo `code: str` (`unsupported_format | file_too_large | empty_file | invalid_audio`)
  - `async def save_uploaded_audio(upload_file: UploadFile, meeting_id: str, audio_root: Path, max_bytes: int) -> tuple[Path, str, int]`
  - `def decode_to_pcm16k_mono(audio_path: Path) -> tuple[np.ndarray, float]` *(usa `av.open` + `AudioResampler(format="fltp", layout="mono", rate=16000)`, retorna array 1D `float32` em `[-1, 1]` e duração em segundos)*
- **`services/asr.py` (F3):**
  - `class ASRProtocol(Protocol): def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]: ...`
  - `class FasterWhisperASR`: lazy init de `WhisperModel(model_size, device="cpu", compute_type=compute_type, cpu_threads=cpu_threads, download_root=str(whisper_cache_dir))`; `transcribe(..., language="pt", vad_filter=True, word_timestamps=True)`.
- **`services/diarization.py` (F3):**
  - `class DiarizerProtocol(Protocol): def diarize(self, samples: np.ndarray, sample_rate: int = 16000, expected_speakers: int | None = None) -> list[RawDiarizationTurn]: ...`
  - `class SherpaOnnxDiarizer`: `OfflineSpeakerDiarizationConfig` com `model.int8.onnx`, `nemo_en_titanet_small.onnx`, `FastClusteringConfig(num_clusters=expected_speakers or -1, threshold=threshold)`, `min_duration_on`, `min_duration_off`, `provider="cpu"`; chama `result = sd.process(samples); result.sort_by_start_time()`.
- **`services/alignment.py` (F3):**
  - `def align_transcript_and_diarization(asr_segments: list[RawASRSegment], diarization_turns: list[RawDiarizationTurn], merge_gap_sec: float = 1.2) -> tuple[list[AlignedSpeakerData], list[AlignedSegmentData]]`
- **`services/minutes.py` (F4):**
  - `class MinutesGeneratorProtocol(Protocol): def generate(self, meeting: MeetingSummaryOut, speakers: list[SpeakerOut], segments: list[SegmentOut]) -> MinutesOut: ...`
  - `class LocalExtractiveMinutesGenerator`: 100% determinístico e offline; todo item em `topics_and_decisions` e `action_items` carrega `evidence_segment_ids` reais (não vazios); listas vazias são representadas como `[]` no JSON e renderizadas como `"Nenhuma registrada na transcrição"` na UI e no exportador Markdown.
  - `class OpenAICompatibleMinutesGenerator`: verifica `settings.is_llm_url_local() or settings.allow_external_llm` (caso contrário loga aviso e usa `LocalExtractiveMinutesGenerator`); `temperature=0.0`; valida que 100% dos `evidence_segment_ids` existem em `{s.id for s in segments}` (rejeitando qualquer alucinação) e faz fallback automático para `LocalExtractiveMinutesGenerator` em caso de falha/timeout/violação.
  - `def create_minutes_generator(settings: Settings) -> MinutesGeneratorProtocol`
- **`services/export.py` (F4):**
  - `def render_minutes_markdown(meeting: MeetingSummaryOut, speakers: list[SpeakerOut], segments: list[SegmentOut], minutes: MinutesOut, include_transcript: bool = False) -> str`
  - `def safe_export_filename(title: str, ext: str = "md") -> str`
- **`services/worker.py` (F6):**
  - `class MeetingWorker`: `ThreadPoolExecutor(max_workers=1)`, `enqueue(meeting_id: str) -> None`, `cancel(meeting_id: str) -> None`, `is_active(meeting_id: str) -> bool`, `queue_depth: int`, `shutdown(wait: bool = False) -> None`.
  - Transições e percentuais: `received (5%)` → `decoding (15%)` → `transcribing (45%)` → `diarizing (75%)` → `generating_minutes (90%)` → `completed (100%)` (ou `failed`). Verifica cancelamento entre cada estágio.
- **`main.py` (F6):**
  - `def create_app(settings: Settings | None = None, asr: ASRProtocol | None = None, diarizer: DiarizerProtocol | None = None, minutes_generator: MinutesGeneratorProtocol | None = None) -> FastAPI`
  - Expõe `app.state.settings`, `app.state.db`, `app.state.worker`, `app.state.minutes_generator`, `app.state.logger` (permitindo que `routes/health.py` da F5 leia `queue_depth` e `diarization_ready` sem acoplamento cíclico).
  - Padroniza erros HTTP no formato `{ "error": { "code": "...", "message": "..." } }`.

### 4. Rotas FastAPI (`/api/v1` + PWA mesma origem — F5 e F6)

| Método e Rota | Auth | Status sucesso | Resposta / Regra-chave |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Pública | `200` | `HealthResponse` (nunca expõe `CRAS_ACCESS_TOKEN`, `CRAS_LLM_API_KEY` nem caminhos pessoais) |
| `POST /api/v1/auth/pair` | Pública | `200` / `401` | Valida `{ "token" }`, define cookie `cras_session` (`HttpOnly`, `SameSite=Strict`, `Secure` quando HTTPS/`X-Forwarded-Proto=https`) |
| `POST /api/v1/auth/logout` | Pública | `204` | Expira cookie `cras_session` |
| `POST /api/v1/meetings` | Token* | `201` / `400` / `413` | `multipart/form-data`: `audio`, `title` (opt), `source_type` (`recording\|upload`), `consent_confirmed` (`true` obrigatório se `recording`), `expected_speakers` (opt). Salva com UUID v4 e enfileira no worker. |
| `GET /api/v1/meetings` | Token* | `200` | Query `q`, `limit` (1..100, default 50), `offset` (default 0) → `MeetingListResponse` |
| `GET /api/v1/meetings/{id}` | Token* | `200` / `404` | `MeetingDetailResponse` (`meeting`, `speakers`, `segments`, `minutes`) |
| `GET /api/v1/meetings/{id}/status` | Token* | `200` / `404` | `MeetingStatusOut` (`id`, `status`, `progress_pct`, `stage_label`, `error_code`, `error_message`, `updated_at`) |
| `POST /api/v1/meetings/{id}/reprocess` | Token* | `202` / `404` / `409` | Re-enfileira preservando áudio bruto; `409` se já ativo na fila |
| `PATCH /api/v1/meetings/{id}/speakers` | Token* | `200` / `400` / `404` | Renomeação global transacional em `speakers` + `minutes` (`SpeakersPatchResponse`) |
| `PATCH /api/v1/meetings/{id}/minutes` | Token* | `200` / `404` | Salva edição manual de título/ata marcando `is_edited = true` |
| `POST /api/v1/meetings/{id}/minutes/regenerate` | Token* | `200` / `404` / `409` | Regenera a ata a partir da transcrição; `409` se `is_edited == true` e `force == false` |
| `GET /api/v1/meetings/{id}/export` | Token* | `200` / `404` | Query `format=markdown\|json`, `include_transcript=true\|false`; `text/markdown; charset=utf-8` com `Content-Disposition` seguro |
| `DELETE /api/v1/meetings/{id}` | Token* | `204` / `404` | Cancela job, apaga `./data/audio/<id>/` com `shutil.rmtree`, executa `delete_meeting_hard` (`secure_delete=ON`) e loga evento sem PII |
| `GET /.well-known/assetlinks.json` | Pública | `200` / `404` | Serve arquivo apontado por `CRAS_ASSETLINKS_PATH` se configurado fora do Git |
| `GET /*` | Pública | `200` | `StaticFiles(directory="frontend", html=True)` (mesma origem para PWA/SW) |

*\*Token exigido apenas quando `CRAS_ACCESS_TOKEN` estiver definido no ambiente/configuração.*

### 5. Contratos Frontend (Caminhos Estáticos, CSS Cras e Módulos ESM — F2, F7, F9)

- **App Shell cacheado em `frontend/sw.js` (F2):** lista fechada `["/", "/index.html", "/manifest.webmanifest", "/css/tokens.css", "/css/app.css", "/css/print.css", "/js/app.js", "/js/api.js", "/js/recorder.js", "/js/views.js", "/js/export.js", "/icons/favicon.svg", "/icons/icon-192.png", "/icons/icon-512.png"]`. Regra inegociável: qualquer requisição com `url.pathname.startsWith("/api/")` ou `method !== "GET"` ignora o Cache Storage (network-only).
- **Tokens CSS em `frontend/css/tokens.css` (F2):**
  - Cores frias: `--bg-void: #07080A`, `--bg-ice: #E4E8EB`, `--bg-snow: #F2F5F7`, `--ink-dark: #0F1113`, `--ink-body: #2A2F34`, `--ink-muted-light: #43494F`, `--ink-on-dark: #F2F5F7`, `--ink-muted-dark: #BFC6CC`, `--border-light: rgba(15, 17, 19, 0.16)`, `--border-dark: rgba(242, 245, 247, 0.18)`.
  - Acento funcional (exclusivo gravação/erro): `--state-recording-light: #9E2F1B`, `--state-recording-dark: #E86A54`.
  - Tipografia (Google Fonts carregadas via `<link>` em `index.html`, sem copiar ativos privados de `KrasAI`): `--f-logo: 'Cinzel Decorative', Georgia, serif` (só `.brand-logo`, peso 400), `--f-display: 'Cormorant Garamond', Georgia, serif` (só `h1`/`h2` ≥ 20px, peso 500, itálico real), `--f-body: 'Roboto Flex', system-ui, sans-serif` (300–500 em corpo, transcrição, ata, botões, formulários e `h3`).
  - Regras travadas em `frontend/css/app.css`: Dawn Rule (topo `#07080A` → área principal `#E4E8EB` → entrega/rodapé `#F2F5F7`), Flat-By-Default (sombra em repouso permitida **apenas** em `.capture-tile`), No-Eyebrow, alvos de toque `>= 44px` (`56px` nas ações de gravação), `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`, `@media (prefers-reduced-motion: reduce)` zerando animações/transições e mantendo ponto estático + texto `"Gravando"`.
- **Exports ESM travados em `frontend/js/api.js` (F7):**
  `API_BASE`, `ApiError`, `getHealth`, `pairToken`, `logout`, `createMeeting`, `listMeetings`, `getMeeting`, `getMeetingStatus`, `reprocessMeeting`, `updateSpeakers`, `updateMinutes`, `regenerateMinutes`, `exportMeetingMarkdown`, `deleteMeeting`.
- **Exports ESM travados em `frontend/js/export.js` (F7):**
  `formatMinutesPlainText`, `copyMinutesToClipboard`, `shareMinutes`, `triggerMarkdownDownload`, `triggerPrintPdf`.
- **Segurança DOM (F7 e F9):** 100% `document.createElement` + `textContent`; **zero `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` ou `eval`**.

---

## Estratégia de Bootstrap `uv`, Python 3.12 e Cache Compartilhado de Modelos

Como o host Windows 11 dos agentes e do usuário **não possui Python, Node.js, Docker, WSL nem `ffmpeg` pré-instalados**, e múltiplos agentes (Dev-1, Dev-2, Dev-3, QA) operam em `git worktree`s distintos na mesma máquina, a estratégia de ambiente segue 3 camadas:

1. **Binário `uv` portátil sem privilégio de Administrador (`scripts/bootstrap.ps1`):**
   - Busca `uv.exe` em ordem: `$env:PATH` → `$env:LOCALAPPDATA\Microsoft\WinGet\Links\uv.exe` → `$env:USERPROFILE\.local\bin\uv.exe` → `$env:LOCALAPPDATA\cras-atas\tools\uv\uv.exe` → `.\.tools\uv\uv.exe`.
   - Se não existir, tenta `winget install --id astral-sh.uv --exact --accept-package-agreements --accept-source-agreements`; se indisponível ou se o executável ainda não aparecer no PATH da sessão atual, baixa o ZIP portátil oficial `https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip` e extrai para `$env:LOCALAPPDATA\cras-atas\tools\uv\`.
   - Adiciona o diretório encontrado ao `$env:PATH` da sessão corrente antes de prosseguir (evita erro de PATH não recarregado no PowerShell 5.1).
2. **Python 3.12 e cache de wheels compartilhados automaticamente entre worktrees:**
   - Executa `uv python install 3.12` (instala runtime oficial em `$env:LOCALAPPDATA\uv\python`, ignorando o alias falso `WindowsApps\python.exe`).
   - Executa `uv sync --locked` (ou `uv sync` na criação inicial do `uv.lock` na F1). O `uv` compartilha `$env:LOCALAPPDATA\uv\cache` entre todos os worktrees usando hardlinks NTFS, criando `.venv` por worktree em poucos segundos sem duplicar centenas de MB em disco.
3. **Separação estrita entre Cache Compartilhado de Modelos Públicos vs. Dados de Usuário (LGPD):**
   - **Modelos open-source (sem PII, compartilhados entre worktrees):** `scripts/download-models.ps1` e `Settings.resolve_models_dir()` utilizam por padrão **`$env:LOCALAPPDATA\cras-atas\models`** (sobrescrevível via `CRAS_MODELS_DIR` ou `-ModelsDir`; fallback `./data/models` se já populado localmente). Os arquivos são gravados em `.part` e renomeados atomicamente após verificação de integridade (evita corrupção se dois worktrees consultarem o cache), baixando `sherpa-onnx` (~42 MB) e `faster-whisper` (`tiny` ~75 MB / `small` ~244 MB) **uma única vez por máquina**.
   - **Dados de reuniões (PII, estritamente isolados):** `CRAS_DATA_DIR` aponta por padrão para `./data` dentro do diretório de execução (e nos testes automatizados sempre para `tmp_path`), garantindo zero colisão entre worktrees e 100% de bloqueio no `.gitignore`.

---

## Testes que provam

Todos os comandos abaixo executam nativamente em **Windows 11 PowerShell 5.1** usando `uv` portátil (sem depender de Node.js, Docker, WSL ou `ffmpeg.exe` no PATH) e/ou `openbot_browser`.

| ID | Cobertura (RF/RNF/CA) | O que o teste prova | Comando executável (PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- | --- |
| **AC-01** | `RNF-01` (Bootstrap) | Instalação/resolução de `uv`, Python 3.12, `.venv` via `uv.lock` e lint limpo sem Python/Node prévio | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels; uv run python --version; uv run ruff check backend tests` | Exit code `0`; Python `3.12.x` gerenciado por `uv`; `0` erros de lint |
| **AC-02** | `RF-01`, `CA-01`, `CA-06` | Consentimento obrigatório antes de gravar: backend rejeita `source_type="recording"` com `consent_confirmed=false` (`400`) e registra `consent_confirmed_at` quando aceito; modal bloqueia `getUserMedia` na UI | `uv run pytest tests/unit/test_meetings_api.py -k "consent" -v` *(+ verificação modal no `openbot_browser`)* | Exit code `0`; `400` sem aceite, `201` com `consent_confirmed_at` ISO-8601; botão "Iniciar gravação" desabilitado até marcar checkbox |
| **AC-03** | `RF-02`, `CA-01`, `CA-05` | Fluxo de gravação presencial mobile (`MediaRecorder` com detecção `webm/opus` → `mp4`, pausar/retomar/encerrar, cronômetro, Wake Lock, proteção `beforeunload` e retry de upload) | `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v` + inspeção em `openbot_browser` (`390×844`) | Exit code `0`; controles ≥ `56px`, indicador carmim funcional + `aria-live`, sem erros de console |
| **AC-04** | `RF-03`, `CA-01`, `CA-02` | Importação de áudio (`.wav`, `.webm`, `.m4a`, `.mp3`, `.ogg`) via `PyAV` sem `ffmpeg.exe`, validação de formato/tamanho limite (`413`/`400`) e nome seguro UUID v4 (anti path traversal) | `uv run pytest tests/unit/test_audio_and_alignment.py tests/unit/test_meetings_api.py -k "upload or audio" -v` | Exit code `0`; decodificação para `float32` 16 kHz mono; formatos inválidos/corrompidos/acima do limite rejeitados; arquivo salvo como `<uuid>.<ext>` |
| **AC-05** | `RF-04`, `CA-01` | Máquina de estados (`received` → `decoding` → `transcribing` → `diarizing` → `generating_minutes` → `completed`/`failed`), recovery pós-restart (`server_restarted`) e reprocessamento preservando áudio bruto | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "status or reprocess or restart" -v` | Exit code `0`; job interrompido vira `failed (server_restarted)` e `POST /reprocess` retorna `202` sem perder o áudio |
| **AC-06** | `RF-05`, `RNF-01`, `CA-02` | **Teste ML E2E real sem CUDA:** gera WAV sintético PT-BR com 2 vozes distintas (`Microsoft Maria Desktop` + shift vocal `PyAV`), executa `faster-whisper` CPU `int8` + `sherpa-onnx` ONNX real e alinha turnos | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny; $env:CRAS_TEST_WHISPER_MODEL="tiny"; uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v` | Exit code `0`; transcrição contém palavras-chave PT-BR do roteiro sintético, `>= 2` falantes distintos (`SPEAKER_01`, `SPEAKER_02`), timestamps estritamente crescentes (`start < end`), zero CUDA e zero `HF_TOKEN` |
| **AC-07** | `RF-06`, `CA-03` | Renomeação global transacional (`Falante 1` → `André`) propagando imediatamente para `100%` dos segmentos e responsáveis/menções da ata, persistida após recarregar | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "speaker or rename" -v` | Exit code `0`; `GET /meetings/{id}` após `PATCH /speakers` retorna novo nome em `speakers`, `segments[].speaker_name` e `minutes.action_items[].owner_label` |
| **AC-08** | `RF-07`, `RNF-07`, `CA-04` | Geração de ata estruturada PT-BR (5 seções), ancoragem obrigatória em `evidence_segment_ids`, `"Nenhuma registrada na transcrição"` quando vazio, rejeição de alucinação do adaptador LLM e bloqueio de LLM externo sem `CRAS_ALLOW_EXTERNAL_LLM=true` | `uv run pytest tests/unit/test_minutes_and_export.py -v` | Exit code `0`; `0` decisões/ações inventadas; item de LLM mockado com `evidence_segment_id` inexistente é descartado/cai em fallback `local_extractive`; host externo sem opt-in nunca recebe chamada HTTP |
| **AC-09** | `RF-08`, `CA-04` | Edição manual de título e seções da ata (`PATCH /minutes` marca `is_edited=true`) e regeneração (`POST /minutes/regenerate` exige `force=true` quando editada) | `uv run pytest tests/unit/test_meetings_api.py -k "minutes" -v` | Exit code `0`; alterações persistem em SQLite; regenerar sem `force` retorna `409` quando `is_edited=true` e `200` com `force=true` |
| **AC-10** | `RF-09`, `CA-04` | Exportação Markdown limpo (`.md`) com e sem transcrição, `Content-Disposition` sanitizado, suporte a clipboard/Web Share/`@media print` PDF | `uv run pytest tests/unit/test_minutes_and_export.py tests/unit/test_meetings_api.py tests/unit/test_frontend_static_and_contracts.py -k "export or print" -v` | Exit code `0`; Markdown contém todas as 5 seções e alterna corretamente a inclusão da transcrição; `print.css` presente e válido |
| **AC-11** | `RF-10`, `RNF-06`, `CA-06` | Busca no histórico e **exclusão definitiva LGPD**: cancela job ativo, apaga pasta `./data/audio/<id>/`, remove 100% das linhas nas 5 tabelas com `PRAGMA secure_delete = ON` e retorna `404` após exclusão | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k "delete or history" -v` | Exit code `0`; `PRAGMA secure_delete` retorna `1`; diretório de áudio inexiste após `DELETE`; `0` registros órfãos em `meetings/speakers/segments/minutes/processing_jobs` |
| **AC-12** | `RNF-02`, `RNF-06` | Conectividade, `/api/v1/health` sem vazamento de segredos, autenticação por token de pareamento (`POST /api/v1/auth/pair` com cookie `HttpOnly; SameSite=Strict` + `401` sem token) e redaction de logs | `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py -v` | Exit code `0`; `401` em `/api/v1/meetings` quando `CRAS_ACCESS_TOKEN` ativo; `200` após pair; logs JSON nunca contêm texto de transcrição nem token |
| **AC-13** | `RNF-03`, `RNF-04`, `RNF-05`, `CA-05` | Auditoria estática PWA + Design System Cras + anti-XSS (manifesto, ícones PNG `192`/`512`/`maskable`, SW sem cache de `/api/v1/*`, paleta fria, zero cores quentes/gradientes/glassmorphism, zero `innerHTML`) | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` | Exit code `0`; `0` violações de tokens Cras, manifesto, dimensões de ícones, SW ou XSS |
| **AC-14** | `RNF-06`, `CA-06` | Higiene estrita de repositório público (`git ls-files` sem `.env`, `data/`, `.sqlite*`, áudios, `.onnx`, IPs privados, hosts `.ts.net` ou segredos) | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` | Exit code `0`; `0` arquivos proibidos ou padrões de segredo/IP privado versionados |
| **AC-15** | `CA-01`, `CA-03`, `CA-04`, `CA-06` | **Teste E2E Full-Stack HTTP:** sobe a aplicação FastAPI, envia WAV sintético PT-BR, acompanha `/status` até `completed`, renomeia falantes, edita ata, exporta `.md` e exclui definitivamente | `uv run pytest tests/integration/test_fullstack_e2e.py -v` | Exit code `0`; ciclo completo `POST → status → GET → PATCH speakers → PATCH minutes → GET export → DELETE` passa sem erro e deixa 0 artefatos em disco |
| **AC-16** | `CA-01`, `CA-05`, `RNF-03`, `RNF-04`, `RNF-05` | **Validação real no `openbot_browser` contra `http://127.0.0.1:8420`:** abrir em `390×844` (mobile) e `1280×800` (desktop); verificar manifest/SW, zero overflow horizontal (`scrollWidth <= innerWidth`), Dawn Rule (`#07080A` → `#E4E8EB` → `#F2F5F7`), fontes Cras, contraste WCAG 2.2 AA, fluxo completo de modal `RF-01` + upload + renomeação + edição + exclusão + aba Privacidade, navegação por teclado (`Tab`/`Escape`) e `prefers-reduced-motion: reduce` | Iniciar servidor local (`uv run uvicorn cras_atas.main:app --host 127.0.0.1 --port 8420`) e validar com `openbot_browser` (`navigate`, `snapshot`, `evaluate`, `screenshot`) em `390×844` e `1280×800` | `0` erros de console/rede; `scrollWidth <= innerWidth`; manifesto + SW ativos sem cache de API; conformidade visual Cras e WCAG 2.2 AA comprovadas |

---

## Riscos

Classificação geral mantida em **`alto`** (`risk:high`) conforme `spec.md`.

### Matriz de riscos e mitigação por fatia

| Risco | Severidade | Fatias afetadas | O que pode quebrar | Mitigação planejada |
| --- | --- | --- | --- | --- |
| **R1 — Vazamento de dados pessoais (voz/reunião) ou segredos em repo público** | Crítica | F1, F5, F6, F8 | Commit acidental de `data/`, `.env`, áudios, `.sqlite3`, token ou hostname Tailscale no `afcc2000/cras-atas` | `.gitignore` travado já na F1 + `scripts/verify-hygiene.ps1` + gate obrigatório no `.github/workflows/ci.yml` (F5) + redaction automática em `logging_utils.py` + `tmp_path` obrigatório nos testes |
| **R2 — Falha de separação de 2 falantes ou lentidão excessiva no `ml_e2e` em CPU sem CUDA** *(passo mais arriscado)* | Alta | F3, F6 | Áudio sintético com apenas 1 timbre não separa 2 clusters no `sherpa-onnx`; ou wheels `av`/`faster-whisper`/`sherpa-onnx` conflitarem no Windows x64 Python 3.12 | F1 gera e trava `uv.lock` já na Leva 1 provando resolução limpa de wheels Windows x64; F3 sintetiza 2º falante com deslocamento real de formantes/pitch via `PyAV` (`asetrate`/`atempo`), valida com `CRAS_TEST_WHISPER_MODEL=tiny` em CPU (~5–10s) e permite `expected_speakers` configurável |
| **R3 — PATH do `uv` ou downloads duplicados entre worktrees no Windows 11** | Alta | F1, F3, QA | `winget install astral-sh.uv` não atualiza `$env:PATH` da sessão PowerShell atual; ou cada worktree baixar ~300 MB de modelos repetidamente | `scripts/bootstrap.ps1` consulta caminhos fixos (`WinGet\Links`, `.local\bin`, `%LOCALAPPDATA%\cras-atas\tools\uv`) com fallback ZIP portátil e atualiza `$env:PATH`; modelos ficam em `%LOCALAPPDATA%\cras-atas\models` com gravação atômica `.part` |
| **R4 — Resíduos forenses ou estado órfão após exclusão LGPD (`RF-10`)** | Alta | F1, F2, F6, F9 | Job em andamento gravar segmentos de uma reunião já deletada; ou Service Worker/SQLite manter cópia da ata após `DELETE` | `PRAGMA secure_delete = ON` + `ON DELETE CASCADE` (F1); `sw.js` proíbe cache de `/api/v1/*` (F2); `MeetingWorker.cancel()` + checagem de existência antes de gravar no banco (F6); UI limpa estado em memória ao excluir (F9) |
| **R5 — Alucinação na geração da ata ou envio indevido de transcrição para nuvem externa** | Alta | F4 | Provedor LLM inventar decisões/responsáveis ou enviar transcrição fora da máquina sem ciência do usuário | Padrão de fábrica `local_extractive` 100% offline; `evidence_segment_ids` validados contra segmentos reais; chamada fora de loopback exige `CRAS_ALLOW_EXTERNAL_LLM=true` + badge visível na UI; fallback automático para `local_extractive` |
| **R6 — Conflito de contratos entre fatias paralelas (API/DOM/CSS)** | Média | F2, F4, F5, F6, F7, F9 | Nomes divergentes de rotas, campos JSON, classes CSS ou exports ESM quebrando integração na Leva 3/4 | Contratos 100% travados neste `plan.md` e em `spec-kit.yaml`; `schemas.py` entregue na F1 antes das Levas 2–4; zero arquivo compartilhado entre fatias |
| **R7 — Acesso mobile fora de contexto seguro (HTTP LAN) ou suspensão de gravação no celular** | Média | F1, F8, F9 | `getUserMedia` e `wakeLock` bloqueados sem HTTPS ou iOS/Android suspender aba em background | `start-local.ps1 -ExposeTailscale` automatiza HTTPS `*.ts.net` + pareamento; UI detecta `!window.isSecureContext` e orienta para Tailscale ou importação de arquivo (`RF-03`), além de ativar Wake Lock e aviso explícito |

### Passo mais arriscado
- **Fatia F3 (Pipeline ML Real em CPU sem CUDA + `test_ml_pipeline_e2e.py`):** integra pela primeira vez 3 bibliotecas nativas compiladas em Windows x64 (`PyAV`, `faster-whisper`/CTranslate2 e `sherpa-onnx`/ONNX Runtime) sobre hardware sem GPU NVIDIA e exige download público verificado dos pesos ONNX + reconhecimento PT-BR + clusterização de 2 falantes sintéticos. Por isso está alocada ao **Dev-1 (`sênior`)** logo no início da Leva 2 (após `uv.lock` validado na F1), isolando o risco técnico antes da integração HTTP (F6) e UI (F9).

### Alternativas de plano não escolhidas e por quê
1. **Unificar todo o backend em uma única fatia monolítica:** descartado porque impediria paralelismo real entre Dev-1, Dev-2 e Dev-3 e geraria PRs gigantescos difíceis de revisar em `risk:high`.
2. **Separar `index.html` e `views.js` em fatias paralelas de Devs diferentes:** descartado porque acoplamento fino entre IDs DOM, landmarks ARIA, modais com focus trap e handlers de `recorder.js` causaria retrabalho de integração; concentrar `index.html` + `recorder.js` + `views.js` + `app.js` na F9 (`sênior`) enquanto F2 (CSS/PWA) e F7 (`api.js`/`export.js`) rodam antes em paralelo elimina atrito sem perder velocidade.
3. **Commitar um arquivo `.wav` de teste no repositório:** descartado para manter `0` binários de áudio no repositório público e cumprir rigorosamente `.gitignore` (`*.wav`) e `RNF-06`; o gerador determinístico `tests/fixtures/generate_synthetic_meeting.py` produz o WAV em `tmp_path` sob demanda.

---

## Rollback

### 1. Rollback no Git (`sandbox/mvp-cras-atas`)
Como cada fatia entra por PR isolado e `main` permanece intocada até o G5:
- **Reverter a última fatia mergeada em `sandbox/mvp-cras-atas` (um comando):**
  ```powershell
  git revert -m 1 HEAD --no-edit; git push origin sandbox/mvp-cras-atas
  ```
- **Reverter o plano G3 completo ou voltar ao baseline de G2 (`1d004cc652d481d7e0cebe1bc342b52e43e4243f`) em caso de falha estrutural na sandbox:**
  ```powershell
  git revert --no-commit 1d004cc652d481d7e0cebe1bc342b52e43e4243f..HEAD; git commit -m "revert(sandbox): rollback build mvp-cras-atas to G2 baseline"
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
