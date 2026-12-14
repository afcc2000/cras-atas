# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e modo autônomo em `sandbox/*`:** Todo o trabalho de G1 a G4 ocorre exclusivamente sobre a branch-base isolada **`sandbox/mvp-cras-atas`** (SHA inicial `e43f12bd18b177538b1cd08f4a844b9f641700fc`). O Maestro valida e conduz o auto-merge de G1–G4 apenas em `sandbox/mvp-cras-atas`. Existe **trava absoluta** na branch `main` e no Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`).
>
> **Repositório público e privacidade:** `afcc2000/cras-atas` é público. Nenhum segredo, credencial, dado privado ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Plan — **G3** (`plan.md` + `spec-kit.yaml` em revisão) | `sandbox/mvp-cras-atas` | `plan/mvp-cras-atas` | Arquiteto → Maestro | Validação G3 pelo Maestro na `sandbox/mvp-cras-atas` (`risk:high`, 4 levas / 9 fatias sem sobreposição) e disparo do Build (G4) |

## Histórico recente
- **2026-12-14 (`mvp-cras-atas` — Plan / G3):** Plano técnico (`intent/mvp-cras-atas/plan.md`) e contrato travado (`intent/mvp-cras-atas/spec-kit.yaml`, `locked_at: 2026-12-14T11:41:47-03:00`) produzidos pelo Arquiteto sobre `sandbox/mvp-cras-atas` (`1d004cc`). Plano estruturado em **4 levas / 9 fatias (`F1`–`F9`)** com zero sobreposição de arquivos, contratos travados de API/SQLite/ESM/CSS Cras, cache compartilhado de modelos via `%LOCALAPPDATA%\cras-atas\models` para worktrees Windows 11 e 16 critérios verificáveis (`AC-01`–`AC-16`, incluindo `ml_e2e` real em CPU e validação `openbot_browser`).
- **2026-12-14 (`mvp-cras-atas` — Design / G2):** Especificação técnica (`intent/mvp-cras-atas/spec.md`) e 5 ADRs (`Docs/adr/0001`–`0005`) produzidos pelo Arquiteto e mergeados na `sandbox/mvp-cras-atas` via PR #3 (`1d004cc`). Stack definido: Python 3.12 via `uv` portátil + FastAPI + SQLite (`WAL`/`secure_delete=ON`) + `PyAV` + `faster-whisper` (CPU int8) + `sherpa-onnx` (ONNX CPU sem CUDA/sem `HF_TOKEN`) + motor de ata `local_extractive` anti-alucinação (com adaptador LLM opcional) + PWA mobile-first sem Node.js + `Tailscale Serve` HTTPS. Risco classificado como **alto** (`risk:high` — dados pessoais de voz/reunião em repo público); esforço recalibrado para **4** (`WSJF = 3.25`).
- **2026-12-14 (`mvp-cras-atas` — Plan / G1):** Inicializados `intent/mvp-cras-atas/intent.md`, `intent/BACKLOG.md` (`WSJF = 4.33`, esforço `3 (est.)`), `Docs/STATE.md` e issue [#1](https://github.com/afcc2000/cras-atas/issues/1) a partir da demanda alinhada com `@afcc2000`. PR #2 mergeado na `sandbox/mvp-cras-atas` (`dbe8044`).
