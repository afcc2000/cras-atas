# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e modo autônomo em `sandbox/*`:** Cada iniciativa evolui exclusivamente em sua branch-base `sandbox/*` isolada (`sandbox/cohere-transcribe-asr` para o motor ASR alternativo Cohere, derivada do SHA `85cbcdaa1829a4d3c9daad32f7c39f7406eea70f` do `v0.1.0-mvp`; `sandbox/mvp-cras-atas` e PR #16 preservados intactos). Existe **trava absoluta** na branch `main` e no Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`).
>
> **Repositório público e privacidade (LGPD):** `afcc2000/cras-atas` é público (`risk:high`). Nenhum segredo, credencial, endereço privado de rede, modelo binário ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `cohere-transcribe-asr` | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | [#17](https://github.com/afcc2000/cras-atas/issues/17) | Design — **G2** (`spec.md` + `ADR-0006` abertos, `risk:high`) | `sandbox/cohere-transcribe-asr` | `spec/cohere-transcribe-asr` | Arquiteto → Maestro | Validação G2 pelo Maestro na `sandbox/cohere-transcribe-asr` e avanço ao G3 (`plan.md` + `spec-kit.yaml`) |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas (`v0.1.0-mvp`) | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Release — **Pronto para G5** (`G4` 100% concluído em `85cbcdaa`; PR #16 aguardando aprovação humana) | `sandbox/mvp-cras-atas` | `sandbox/mvp-cras-atas` | `@afcc2000` (**G5**) | Aprovação humana explícita de `@afcc2000` (**G5**) no PR #16 (`sandbox/mvp-cras-atas` → `main`) |

## Rastreabilidade — `cohere-transcribe-asr` (`sandbox/cohere-transcribe-asr`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/cohere-transcribe-asr` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | `intent/cohere-transcribe-asr/intent.md`, atualização de `intent/BACKLOG.md` (`WSJF = 3.33`) e `Docs/STATE.md`, abertura da issue [#17](https://github.com/afcc2000/cras-atas/issues/17) | [#18](https://github.com/afcc2000/cras-atas/pull/18) | `c1f0efbd` | Concluído |
| **G2 — Design** | `intent/cohere-transcribe-asr/spec.md`, `Docs/adr/0006-asr-alternativo-cohere-transcribe.md` (probe real `whisperian/cohere-transcribe-2.0-nano-onnx` em ORT CPU + NumPy puro sob Smart App Control, zero novas deps, `risk:high`, esforço `3`, `WSJF = 3.33`), `Docs/STATE.md` e `intent/BACKLOG.md` | Em revisão (G2) | — | Aberto |

## Stack consolidado de base (`v0.1.0-mvp` · `85cbcdaa`)

- **Runtime e empacotamento:** Windows 11 x64 + PowerShell 5.1 + Python 3.12 gerenciado por `uv` portátil (`scripts/bootstrap.ps1`, sem exigir Python global, Node.js, Docker ou CUDA).
- **Decodificação e pipeline ML 100% local (CPU, sem GPU NVIDIA):** `imageio-ffmpeg` (`0.8.2`, binário FFmpeg estático validado sob Windows 11 Smart App Control, `[tool.uv] exclude-dependencies = ["av"]` e suporte opcional a `IMAGEIO_FFMPEG_EXE`) + `faster-whisper` (CTranslate2 CPU `int8`, PT-BR, adaptador `faster_whisper.audio` sem pacote `av`) + `sherpa-onnx` (`pyannote-segmentation-3-0` `int8` + `nemo_en_titanet_small.onnx` via releases públicos com verificação SHA-256, sem `HF_TOKEN`), com cache compartilhado em `%LOCALAPPDATA%\cras-atas\models`.
- **Motor de ata e exportação:** `local_extractive` determinístico e 100% offline por padrão (5 seções obrigatórias, `evidence_segment_ids` anti-alucinação e marcador `"Nenhuma registrada na transcrição"`), adaptador opcional `openai_compatible` (protegido por opt-in explícito `CRAS_ALLOW_EXTERNAL_LLM=true` e fallback local) e exportação Markdown/JSON/clipboard/Web Share/impressão PDF (`@media print`).
- **Conectividade segura e pareamento:** loopback `127.0.0.1:8420` por padrão; acesso HTTPS em celular via `Tailscale Serve` na tailnet privada (`scripts/start-local.ps1 -ExposeTailscale`) com token de pareamento local (`CRAS_ACCESS_TOKEN`, cookie `HttpOnly; SameSite=Strict` ou `X-Cras-Token`) e modo alternativo em rede local com diagnóstico de contexto seguro.
- **Persistência, LGPD e PWA Cras:** SQLite local (`WAL`, `foreign_keys=ON`, `secure_delete=ON`) em `.\data\` (100% ignorada pelo Git), exclusão definitiva de áudio + banco (`RF-10`), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), interface mobile-first fiel ao Design System Cras (*"O Amanhecer do Corvo"*), zero `innerHTML`, WCAG 2.2 AA (`prefers-reduced-motion`) e documentação de operação/privacidade/Google Play *Data Safety* (`README.md`, `Docs/PRIVACY.md`).

## Rastreabilidade concluída do MVP (`mvp-cras-atas` · `G1`–`G4`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/mvp-cras-atas` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | `intent.md`, `BACKLOG.md`, `Docs/STATE.md` e abertura da issue #1 | [#2](https://github.com/afcc2000/cras-atas/pull/2) | `dbe80443` | Concluído |
| **G2 — Design** | `spec.md` e `ADR-0001`..`ADR-0005` (`risk:high`, esforço `4`, `WSJF = 3.25`) | [#3](https://github.com/afcc2000/cras-atas/pull/3) | `1d004cc6` | Concluído |
| **G3 — Plan (rev. 1)** | `plan.md` e `spec-kit.yaml` (4 levas / 9 fatias) | [#4](https://github.com/afcc2000/cras-atas/pull/4) | `8bf9fb1f` | Concluído |
| **G3 — Plan (rev. 2)** | Adoção de `imageio-ffmpeg` (`exclude-dependencies = ["av"]`) sob Windows Smart App Control (`spec_version: 2`) | [#9](https://github.com/afcc2000/cras-atas/pull/9) | `71f5b47e` | Concluído |
| **G4 · Leva 1 — F2** | Design System Cras, manifesto PWA, ícones, `sw.js`, `print.css` e auditor estático PS 5.1 | [#5](https://github.com/afcc2000/cras-atas/pull/5) | `cf256e95` | `qa:pass` · Mergeado |
| **G4 · Leva 1 — F1** | Bootstrap `uv`/Python 3.12, `Settings`, logs com redaction, schemas, SQLite LGPD e middleware de pareamento | [#6](https://github.com/afcc2000/cras-atas/pull/6) | `8f6b8fc1` | `qa:pass` · Mergeado |
| **G4 · Leva 2 — F5** | Workflow CI GitHub Actions, auditoria `verify-hygiene.ps1` e rotas `/api/v1/health` e `/api/v1/auth/*` | [#7](https://github.com/afcc2000/cras-atas/pull/7) | `7e9f3687` | `qa:pass` · Mergeado |
| **G4 · Leva 2 — F4** | Motor de ata `local_extractive` anti-alucinação, adaptador opcional `openai_compatible` e exportação segura | [#8](https://github.com/afcc2000/cras-atas/pull/8) | `60140bda` | `qa:pass` · Mergeado |
| **G4 · Leva 2 — F3** | Decodificação nos 5 formatos com `imageio-ffmpeg` (sem `av`) e pipeline ML local (`faster-whisper` + `sherpa-onnx`) | [#10](https://github.com/afcc2000/cras-atas/pull/10) | `12b58b09` | `qa:pass` · Mergeado |
| **G4 · Leva 3 — F6** | `MeetingWorker` serializado, rotas `/api/v1/meetings/*`, exclusão definitiva LGPD e `create_app()` | [#11](https://github.com/afcc2000/cras-atas/pull/11) | `6c437af3` | `qa:pass` · Mergeado |
| **G4 · Leva 3 — F8** | Runbook operacional Windows 11 (`README.md`) e política de privacidade / base *Data Safety* (`Docs/PRIVACY.md`) | [#12](https://github.com/afcc2000/cras-atas/pull/12) | `085925f1` | `qa:pass` · Mergeado |
| **G4 · Leva 3 — F7** | Cliente HTTP `frontend/js/api.js`, utilitários `export.js` e testes automatizados de contrato frontend | [#13](https://github.com/afcc2000/cras-atas/pull/13) | `6c054fbb` | `qa:pass` · Mergeado |
| **G4 · Leva 4 — F9** | PWA mobile-first completa (`index.html`, `recorder.js`, `views.js`, `app.js`), E2E full-stack (`AC-15`) e auditoria browser (`AC-16`) | [#14](https://github.com/afcc2000/cras-atas/pull/14) | `2563efd3` | `qa:pass` · `0 Important` · Mergeado |
| **G5 — Release** | Consolidação `v0.1.0-mvp` (`Docs/STATE.md` + `CHANGELOG.md`, [#15](https://github.com/afcc2000/cras-atas/pull/15) → `85cbcdaa`) e PR #16 (`sandbox/mvp-cras-atas` → `main`) | [#16](https://github.com/afcc2000/cras-atas/pull/16) | `85cbcdaa` | **Pendente aprovação `@afcc2000`** |

## Histórico recente

- **2026-12-15 (`cohere-transcribe-asr` — Design / G2):** Concluída investigação empírica sob Windows 11 Smart App Control (`VerifiedAndReputablePolicyState = 1`) validando `whisperian/cohere-transcribe-2.0-nano-onnx` (`0f160e83...`, Apache 2.0, `gated=False`, SHA-256) sobre `onnxruntime==1.32.0` + `tokenizers==0.23.3` + `numpy==2.5.5` (STFT em NumPy puro, zero `torch`, zero `av`, zero novas dependências, `6,69×`–`10,02×` tempo real em CPU e `4/4` turnos diarizados corretamente); especificação (`spec.md`) e `ADR-0006` abertos para o Gate G2 (`risk:high`, esforço `3`, `WSJF = 3.33`).
- **2026-12-15 (`cohere-transcribe-asr` — Plan / G1):** Aberta a iniciativa `cohere-transcribe-asr` ([Issue #17](https://github.com/afcc2000/cras-atas/issues/17)) sobre a branch isolada `sandbox/cohere-transcribe-asr` (`85cbcdaa`) para adicionar o **Cohere Transcribe 2 Nano (450M)** (Apache 2.0) como motor ASR alternativo selecionável em PT-BR, mantendo `faster-whisper` como padrão seguro e preservando diarização (`sherpa-onnx`), alinhamento (`alignment.py`), motor de atas, cache `%LOCALAPPDATA%\cras-atas\models` e compatibilidade com Windows 11 Smart App Control.
- **2026-12-15 (`mvp-cras-atas` — Release / Preparação G5 — `v0.1.0-mvp`):** Fechamento consolidado sobre `sandbox/mvp-cras-atas` (`85cbcdaa`, [PR #15](https://github.com/afcc2000/cras-atas/pull/15)) e submissão ao Gate humano **G5** (`@afcc2000`, [PR #16](https://github.com/afcc2000/cras-atas/pull/16)), mantendo `main` intacta em `e43f12bd`.
- **2026-12-15 (`mvp-cras-atas` — Build / G4 Leva 4 — 100% do G4 concluído):** Fatia `F9` ([PR #14](https://github.com/afcc2000/cras-atas/pull/14), `2563efd3`) aprovada por QA e Revisor (`qa:pass`, `0 Important`) e mergeada na `sandbox/mvp-cras-atas`, completando as 9/9 fatias do MVP.
- **2026-12-15 (`mvp-cras-atas` — Build / G4 Leva 3):** Fatias `F6` ([PR #11](https://github.com/afcc2000/cras-atas/pull/11), `6c437af3`), `F8` ([PR #12](https://github.com/afcc2000/cras-atas/pull/12), `085925f1`) e `F7` ([PR #13](https://github.com/afcc2000/cras-atas/pull/13), `6c054fbb`) aprovadas com `qa:pass` e mergeadas na `sandbox/mvp-cras-atas`.
- **2026-12-14/15 (`mvp-cras-atas` — Plan G3 rev. 2 + Build / G4 Leva 2):** Revisão arquitetural G3 rev. 2 ([PR #9](https://github.com/afcc2000/cras-atas/pull/9), `71f5b47e`) aprovada para adotar `imageio-ffmpeg` com `[tool.uv] exclude-dependencies = ["av"]` sob Windows 11 Smart App Control (`VerifiedAndReputablePolicyState=1`), seguida do merge com `qa:pass` das fatias `F5` ([PR #7](https://github.com/afcc2000/cras-atas/pull/7), `7e9f3687`), `F4` ([PR #8](https://github.com/afcc2000/cras-atas/pull/8), `60140bda`) e `F3` ([PR #10](https://github.com/afcc2000/cras-atas/pull/10), `12b58b09`).
- **2026-12-14 (`mvp-cras-atas` — Build / G4 Leva 1):** Fatias `F2` ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), `cf256e95`) e `F1` ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), `8f6b8fc1`) aprovadas por QA/Revisor e mergeadas na `sandbox/mvp-cras-atas`.
- **2026-12-14 (`mvp-cras-atas` — Plan / G3 rev. 1, Design / G2 e Intent / G1):** Artefatos fundacionais mergeados em `sandbox/mvp-cras-atas`: G1 ([PR #2](https://github.com/afcc2000/cras-atas/pull/2), `dbe80443`), G2 ([PR #3](https://github.com/afcc2000/cras-atas/pull/3), `1d004cc6`) e G3 rev. 1 ([PR #4](https://github.com/afcc2000/cras-atas/pull/4), `8bf9fb1f`).
