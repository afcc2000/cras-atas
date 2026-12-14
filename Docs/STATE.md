# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e modo autônomo em `sandbox/*`:** Todo o trabalho de G1 a G4 ocorre exclusivamente sobre a branch-base isolada **`sandbox/mvp-cras-atas`** (SHA inicial `e43f12bd18b177538b1cd08f4a844b9f641700fc`). O Maestro valida e conduz o auto-merge de G1–G4 apenas em `sandbox/mvp-cras-atas`. Existe **trava absoluta** na branch `main` e no Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`).
>
> **Repositório público e privacidade:** `afcc2000/cras-atas` é público. Nenhum segredo, credencial, dado privado ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Design — **G2** (spec em revisão) | `sandbox/mvp-cras-atas` | `spec/mvp-cras-atas` | Arquiteto → Maestro | Validação G2 pelo Maestro na `sandbox/mvp-cras-atas` (risco `alto`, esforço `4`, WSJF `3.25`) e avanço para G3 (`plan.md` + `spec-kit.yaml`) |

## Histórico recente
- **2026-12-14 (`mvp-cras-atas` — Design / G2):** Especificação técnica (`intent/mvp-cras-atas/spec.md`) e 5 ADRs (`Docs/adr/0001`–`0005`) produzidos pelo Arquiteto sobre `sandbox/mvp-cras-atas` (`dbe8044`). Stack definido: Python 3.12 via `uv` portátil + FastAPI + SQLite (`WAL`/`secure_delete=ON`) + `PyAV` + `faster-whisper` (CPU int8) + `sherpa-onnx` (ONNX CPU sem CUDA/sem `HF_TOKEN`) + motor de ata `local_extractive` anti-alucinação (com adaptador LLM opcional) + PWA mobile-first sem Node.js + `Tailscale Serve` HTTPS. Risco classificado como **alto** (`risk:high` — dados pessoais de voz/reunião em repo público); esforço recalibrado para **4** (`WSJF = 3.25`).
- **2026-12-14 (`mvp-cras-atas` — Plan / G1):** Inicializados `intent/mvp-cras-atas/intent.md`, `intent/BACKLOG.md` (`WSJF = 4.33`, esforço `3 (est.)`), `Docs/STATE.md` e issue [#1](https://github.com/afcc2000/cras-atas/issues/1) a partir da demanda alinhada com `@afcc2000`. PR #2 mergeado na `sandbox/mvp-cras-atas` (`dbe8044`).
