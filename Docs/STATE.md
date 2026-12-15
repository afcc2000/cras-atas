# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e modo autônomo em `sandbox/*`:** Todo o trabalho de G1 a G4 ocorreu exclusivamente sobre a branch-base isolada **`sandbox/mvp-cras-atas`** (SHA inicial em `main`: `e43f12bd18b177538b1cd08f4a844b9f641700fc`; SHA consolidado pós-G4: `2563efd34ca1603fc1c8dcd3b5c977965028b30b`). Existe **trava absoluta** na branch `main` e no Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`).
>
> **Repositório público e privacidade (LGPD):** `afcc2000/cras-atas` é público (`risk:high`). Nenhum segredo, credencial, endereço privado de rede ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas (`v0.1.0-mvp`) | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Release — **Pronto para G5** (`G4` 100% concluído: `9/9` fatias `F1`–`F9` mergeadas com `qa:pass` e `0 Important` em `2563efd3`) | `sandbox/mvp-cras-atas` | `release/mvp-cras-atas` | Release → Maestro → `@afcc2000` (**G5**) | Merge deste pacote de release (`Docs/STATE.md` + `CHANGELOG.md`) na `sandbox/mvp-cras-atas` e aprovação humana explícita de `@afcc2000` (**G5**) no PR final `sandbox/mvp-cras-atas` → `main` |

## Stack consolidado em `sandbox/mvp-cras-atas` (`2563efd3`)

- **Runtime e empacotamento:** Windows 11 x64 + PowerShell 5.1 + Python 3.12 gerenciado por `uv` portátil (`scripts/bootstrap.ps1`, sem exigir Python global, Node.js, Docker ou CUDA).
- **Decodificação e pipeline ML 100% local (CPU, sem GPU NVIDIA):** `imageio-ffmpeg` (`0.8.2`, binário FFmpeg estático validado sob Windows 11 Smart App Control, `[tool.uv] exclude-dependencies = ["av"]` e suporte opcional a `IMAGEIO_FFMPEG_EXE`) + `faster-whisper` (CTranslate2 CPU `int8`, PT-BR, adaptador `faster_whisper.audio` sem pacote `av`) + `sherpa-onnx` (`pyannote-segmentation-3-0` `int8` + `nemo_en_titanet_small.onnx` via releases públicos com verificação SHA-256, sem `HF_TOKEN`).
- **Motor de ata e exportação:** `local_extractive` determinístico e 100% offline por padrão (5 seções obrigatórias, `evidence_segment_ids` anti-alucinação e marcador `"Nenhuma registrada na transcrição"`), adaptador opcional `openai_compatible` (protegido por opt-in explícito `CRAS_ALLOW_EXTERNAL_LLM=true` e fallback local) e exportação Markdown/JSON/clipboard/Web Share/impressão PDF (`@media print`).
- **Conectividade segura e pareamento:** loopback `127.0.0.1:8420` por padrão; acesso HTTPS em celular via `Tailscale Serve` na tailnet privada (`scripts/start-local.ps1 -ExposeTailscale`) com token de pareamento local (`CRAS_ACCESS_TOKEN`, cookie `HttpOnly; SameSite=Strict` ou `X-Cras-Token`) e modo alternativo em rede local com diagnóstico de contexto seguro.
- **Persistência, LGPD e PWA Cras:** SQLite local (`WAL`, `foreign_keys=ON`, `secure_delete=ON`) em `.\data\` (100% ignorada pelo Git), exclusão definitiva de áudio + banco (`RF-10`), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), interface mobile-first fiel ao Design System Cras (*"O Amanhecer do Corvo"*), zero `innerHTML`, WCAG 2.2 AA (`prefers-reduced-motion`) e documentação de operação/privacidade/Google Play *Data Safety* (`README.md`, `Docs/PRIVACY.md`).

## Rastreabilidade de Gates e Fatias (`G1`–`G4`)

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
| **G5 — Release** | Consolidação `v0.1.0-mvp` (`Docs/STATE.md` + `CHANGELOG.md`) e promoção `sandbox/mvp-cras-atas` → `main` | Aguardando G5 | — | **Pendente aprovação `@afcc2000`** |

## Histórico recente

- **2026-12-15 (`mvp-cras-atas` — Release / Preparação G5 — `v0.1.0-mvp`):** Fechamento consolidado sobre `sandbox/mvp-cras-atas` (`2563efd3`) com todos os 5 checks obrigatórios verdes (`ruff check`, `209 passed` em `tests/unit`, `2 passed, 1 skipped` em `test_fullstack_e2e.py`, `58 checks` em `verify-frontend-static.ps1 -Stage all` e `verify-hygiene.ps1` 100% limpo), além de smoke real `test_ml_pipeline_e2e.py -m ml_e2e` aprovado em CPU. Atualizados `Docs/STATE.md` e `CHANGELOG.md` para submissão ao Gate humano **G5** (`@afcc2000`), mantendo `main` intacta em `e43f12bd`.
- **2026-12-15 (`mvp-cras-atas` — Build / G4 Leva 4 — 100% do G4 concluído):** Fatia `F9` ([PR #14](https://github.com/afcc2000/cras-atas/pull/14), `2563efd3`) aprovada por QA e Revisor (`qa:pass`, `0 Important`) e mergeada na `sandbox/mvp-cras-atas`, completando as 9/9 fatias do MVP.
- **2026-12-15 (`mvp-cras-atas` — Build / G4 Leva 3):** Fatias `F6` ([PR #11](https://github.com/afcc2000/cras-atas/pull/11), `6c437af3`), `F8` ([PR #12](https://github.com/afcc2000/cras-atas/pull/12), `085925f1`) e `F7` ([PR #13](https://github.com/afcc2000/cras-atas/pull/13), `6c054fbb`) aprovadas com `qa:pass` e mergeadas na `sandbox/mvp-cras-atas`.
- **2026-12-14/15 (`mvp-cras-atas` — Plan G3 rev. 2 + Build / G4 Leva 2):** Revisão arquitetural G3 rev. 2 ([PR #9](https://github.com/afcc2000/cras-atas/pull/9), `71f5b47e`) aprovada para adotar `imageio-ffmpeg` com `[tool.uv] exclude-dependencies = ["av"]` sob Windows 11 Smart App Control (`VerifiedAndReputablePolicyState=1`), seguida do merge com `qa:pass` das fatias `F5` ([PR #7](https://github.com/afcc2000/cras-atas/pull/7), `7e9f3687`), `F4` ([PR #8](https://github.com/afcc2000/cras-atas/pull/8), `60140bda`) e `F3` ([PR #10](https://github.com/afcc2000/cras-atas/pull/10), `12b58b09`).
- **2026-12-14 (`mvp-cras-atas` — Build / G4 Leva 1):** Fatias `F2` ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), `cf256e95`) e `F1` ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), `8f6b8fc1`) aprovadas por QA/Revisor e mergeadas na `sandbox/mvp-cras-atas`.
- **2026-12-14 (`mvp-cras-atas` — Plan / G3 rev. 1, Design / G2 e Intent / G1):** Artefatos fundacionais mergeados em `sandbox/mvp-cras-atas`: G1 ([PR #2](https://github.com/afcc2000/cras-atas/pull/2), `dbe80443`), G2 ([PR #3](https://github.com/afcc2000/cras-atas/pull/3), `1d004cc6`) e G3 rev. 1 ([PR #4](https://github.com/afcc2000/cras-atas/pull/4), `8bf9fb1f`).
