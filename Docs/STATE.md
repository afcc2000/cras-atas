# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e governança de branches:** A branch `main` permanece no commit inicial (`e43f12bd`) sob **trava absoluta** do Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`). As ondas pós-avaliação partem do baseline consolidado `v0.2.0` (`a3c1fb6120aefdc8997104e76b19ce79b3877891`, `sandbox/cohere-transcribe-asr`) em branches `sandbox/<slug>` dedicadas.
>
> **Repositório público e privacidade (LGPD):** `afcc2000/cras-atas` é público (`risk:high`). Nenhum segredo, credencial, endereço privado de rede, modelo binário ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ata-confiavel` | Onda 1 — Confiabilidade da ata extrativa e eliminação de falhas silenciosas (Refs #28, #33, #30, #32) | [#50](https://github.com/afcc2000/cras-atas/issues/50) | Plan — **G3** (`plan.md` + `spec-kit.yaml` travado abertos; `risk:low`) | `sandbox/ata-confiavel` | `plan/ata-confiavel` | Arquiteto → Maestro | Validação G3 pelo Maestro na `sandbox/ata-confiavel` e disparo da Leva 1 (`A1` Dev-1 \|\| `A2` Dev-2 \|\| `A3` Dev-3) no G4 |
| `cohere-transcribe-asr` | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR (`v0.2.0-cohere-asr`) | [#17](https://github.com/afcc2000/cras-atas/issues/17) | Release — **Pronto para G5** (`6/6` fatias `C1`–`C6` mergeadas em `a3c1fb61`; PR #49 aberto) | `sandbox/cohere-transcribe-asr` | `release/cohere-transcribe-asr` | `@afcc2000` (**G5**) | Consolidação do pacote de release (#49) e aprovação humana explícita de `@afcc2000` (**G5**) antes de promoção à `main` |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas (`v0.1.0-mvp`) | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Release — **Pronto para G5** (`G4` 100% concluído em `85cbcdaa`; PR #16 aguardando aprovação humana) | `sandbox/mvp-cras-atas` | `sandbox/mvp-cras-atas` | `@afcc2000` (**G5**) | Aprovação humana explícita de `@afcc2000` (**G5**) no PR #16 (`sandbox/mvp-cras-atas` → `main`) |

## Rastreabilidade — `ata-confiavel` (Onda 1 · `sandbox/ata-confiavel`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/ata-confiavel` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | Consolidação da Onda 1 (`#28` ata extrativa, `#33` preservação de `expected_speakers`, `#30` aviso em áudio sem fala, `#32` exportação Markdown `pt-BR` local sem escapes excessivos), atualização de `intent/BACKLOG.md` e `Docs/STATE.md` (Issue [#50](https://github.com/afcc2000/cras-atas/issues/50)) | [#52](https://github.com/afcc2000/cras-atas/pull/52) | `00ef6a01` | Concluído |
| **G2 — Design** | `intent/ata-confiavel/spec.md` cobrindo `#28`, `#33`, `#30` (`no_speech_detected` sem migração SQLite) e `#32` (`dd/mm/aaaa às HH:MM` + escape mínimo seguro), `risk:low`, esforço `2` (`WSJF = 7.00`), atualização de `intent/BACKLOG.md` e `Docs/STATE.md` | [#55](https://github.com/afcc2000/cras-atas/pull/55) | `4e4812e2` | Concluído |
| **G3 — Plan** | `intent/ata-confiavel/plan.md` e `intent/ata-confiavel/spec-kit.yaml` travado (`2` levas / `4` fatias `A1`–`A4`, zero sobreposição de arquivos, `A1` sênior para Dev-1), atualização de `intent/BACKLOG.md` e `Docs/STATE.md` | Em revisão (G3) | — | Aberto |

## Rastreabilidade concluída — `cohere-transcribe-asr` (`sandbox/cohere-transcribe-asr` · `a3c1fb61`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/cohere-transcribe-asr` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | `intent/cohere-transcribe-asr/intent.md`, atualização de `intent/BACKLOG.md` (`WSJF = 3.33`) e `Docs/STATE.md`, abertura da issue [#17](https://github.com/afcc2000/cras-atas/issues/17) | [#18](https://github.com/afcc2000/cras-atas/pull/18) | `c1f0efbd` | Concluído |
| **G2 — Design** | `intent/cohere-transcribe-asr/spec.md` e `Docs/adr/0006-asr-alternativo-cohere-transcribe.md` (`whisperian/cohere-transcribe-2.0-nano-onnx` em ORT CPU + NumPy puro sob Smart App Control, esforço `3`, `WSJF = 3.33`) | [#19](https://github.com/afcc2000/cras-atas/pull/19) | `646d2e67` | Concluído |
| **G3 — Plan** | `intent/cohere-transcribe-asr/plan.md` e `intent/cohere-transcribe-asr/spec-kit.yaml` travado (`4` levas / `6` fatias `C1`–`C6`) | [#20](https://github.com/afcc2000/cras-atas/pull/20) | `a43f0283` | Concluído |
| **G4 · Levas 1–4 (`C1`–`C6`)** | Multi-provider ASR (`faster-whisper` default + `CohereTranscribeASR` opcional), provisionamento SHA-256, `MeetingWorker` e seletor/fallback na PWA | [#21](https://github.com/afcc2000/cras-atas/pull/21)–[#26](https://github.com/afcc2000/cras-atas/pull/26) | `a3c1fb61` | `qa:pass` · `0 Important` · Mergeado |

## Stack consolidado de base (`v0.2.0` · `a3c1fb61`)

- **Runtime e empacotamento:** Windows 11 x64 + PowerShell 5.1 + Python 3.12 gerenciado por `uv` portátil (`scripts/bootstrap.ps1`, sem exigir Python global, Node.js, Docker ou CUDA).
- **Decodificação e pipeline ML 100% local (CPU, sem GPU NVIDIA):** `imageio-ffmpeg` (`0.8.2`, validado sob Windows 11 Smart App Control, `[tool.uv] exclude-dependencies = ["av"]`) + `faster-whisper` (padrão seguro CPU `int8`) + `CohereTranscribeASR` opcional (`onnxruntime` CPU + NumPy STFT, Apache 2.0) + `sherpa-onnx` (`pyannote-segmentation-3-0` + `nemo_en_titanet_small.onnx`), com cache compartilhado em `%LOCALAPPDATA%\cras-atas\models`.
- **Motor de ata e exportação:** `local_extractive` determinístico e 100% offline por padrão (5 seções obrigatórias, `evidence_segment_ids` anti-alucinação e marcador `"Nenhuma registrada na transcrição"`), adaptador opcional `openai_compatible` (`CRAS_ALLOW_EXTERNAL_LLM=true`) e exportação Markdown/JSON/clipboard/Web Share/impressão PDF (`@media print`).
- **Conectividade segura e pareamento:** loopback `127.0.0.1:8420` por padrão; acesso HTTPS em celular via `Tailscale Serve` na tailnet privada (`scripts/start-local.ps1 -ExposeTailscale`) com token de pareamento local (`CRAS_ACCESS_TOKEN`, cookie `HttpOnly; SameSite=Strict` ou `X-Cras-Token`) e modo alternativo em rede local com diagnóstico de contexto seguro.
- **Persistência, LGPD e PWA Cras:** SQLite local (`WAL`, `foreign_keys=ON`, `secure_delete=ON`) em `.\data\` (100% ignorada pelo Git), exclusão definitiva de áudio + banco (`RF-10`), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), interface mobile-first fiel ao Design System Cras (*"O Amanhecer do Corvo"*), zero `innerHTML`, WCAG 2.2 AA (`prefers-reduced-motion`) e documentação (`README.md`, `Docs/PRIVACY.md`).

## Histórico recente

- **2026-12-21 (`ata-confiavel` — Plan / G3 — Onda 1 do backlog):** Plano técnico em fatias paralelas (`intent/ata-confiavel/plan.md`) e contrato travado (`intent/ata-confiavel/spec-kit.yaml`, `2` levas / `4` fatias `A1`–`A4`, zero sobreposição de arquivos, `risk:low`) abertos sobre `sandbox/ata-confiavel` (`4e4812e2`).
- **2026-12-21 (`ata-confiavel` — Design / G2 — Onda 1 do backlog):** Especificação técnica (`intent/ata-confiavel/spec.md`) aprovada e mergeada em `sandbox/ata-confiavel` ([PR #55](https://github.com/afcc2000/cras-atas/pull/55) → `4e4812e2`).
- **2026-12-21 (`ata-confiavel` — Plan / G1 — Onda 1 do backlog):** Consolidado e aprovado o intent da Onda 1 ([Issue #50](https://github.com/afcc2000/cras-atas/issues/50), [PR #52](https://github.com/afcc2000/cras-atas/pull/52) → `00ef6a01`) sobre `sandbox/ata-confiavel`.
- **2026-12-15/21 (`cohere-transcribe-asr` — G1..G4 concluídos):** Iniciativa [#17](https://github.com/afcc2000/cras-atas/issues/17) entregue sobre `sandbox/cohere-transcribe-asr` ([PR #18](https://github.com/afcc2000/cras-atas/pull/18)–[PR #26](https://github.com/afcc2000/cras-atas/pull/26) → `a3c1fb61`), com pacote de release aberto em [PR #49](https://github.com/afcc2000/cras-atas/pull/49).
- **2026-12-14/15 (`mvp-cras-atas` — G1..G4 concluídos e G5 aberto):** MVP `v0.1.0-mvp` ([Issue #1](https://github.com/afcc2000/cras-atas/issues/1)) consolidado em `sandbox/mvp-cras-atas` (`85cbcdaa`, [PR #2](https://github.com/afcc2000/cras-atas/pull/2)–[PR #15](https://github.com/afcc2000/cras-atas/pull/15)) e submetido ao Gate humano **G5** no [PR #16](https://github.com/afcc2000/cras-atas/pull/16).
