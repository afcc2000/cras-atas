# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e governança de branches:** A branch `main` permanece no commit inicial (`e43f12bd`) sob **trava absoluta** do Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`). As ondas evolutivas encadeiam-se em branches `sandbox/<slug>` isoladas:
> 1. `sandbox/mvp-cras-atas` (`85cbcdaa` · `v0.1.0-mvp`) → [PR #16](https://github.com/afcc2000/cras-atas/pull/16) aguardando G5;
> 2. `sandbox/cohere-transcribe-asr` (`a3c1fb61` · `v0.2.0-cohere-asr`, derivada de `85cbcdaa`) → pacote de release em [PR #49](https://github.com/afcc2000/cras-atas/pull/49);
> 3. `sandbox/ata-confiavel` (`9489eb51` · Onda 1 concluída em G4, derivada de `a3c1fb61`) → pacote de release aberto em [PR #66](https://github.com/afcc2000/cras-atas/pull/66);
> 4. `sandbox/hierarquia-ata-ui` (derivada de `sandbox/ata-confiavel` em `9489eb51`) → **Onda 2** no Gate **G3** (`plan.md` + `spec-kit.yaml` abertos; Issue [#69](https://github.com/afcc2000/cras-atas/issues/69)).
> *(Em frente paralela e fora do escopo desta onda, `sandbox/acesso-mobile`, Issue [#51](https://github.com/afcc2000/cras-atas/issues/51), segue isolada a partir de `a3c1fb61`.)*
>
> **Repositório público e privacidade (LGPD):** `afcc2000/cras-atas` é público (`risk:high`). Nenhum segredo, credencial, endereço privado de rede, modelo binário ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `hierarquia-ata-ui` | Onda 2 — Hierarquia da ata na UI, padrões seguros e linguagem sem jargão técnico (Refs #38, #45, #47, #42, #44, #29 com corte de demo 1-clique) | [#69](https://github.com/afcc2000/cras-atas/issues/69) | Plan — **G3** (`plan.md` + `spec-kit.yaml` travado em `2` levas / `3` fatias `H1`–`H3`; `risk:low`, esforço `2`, `WSJF = 6.50`) | `sandbox/hierarquia-ata-ui` | `plan/hierarquia-ata-ui` | Arquiteto → Maestro | Validação do PR de G3 pelo Maestro na `sandbox/hierarquia-ata-ui` e início do **G4** (Leva 1: `H1` + `H2` em paralelo; Leva 2: `H3`) |
| `ata-confiavel` | Onda 1 — Confiabilidade da ata extrativa e eliminação de falhas silenciosas (Refs #28, #33, #30, #32) | [#50](https://github.com/afcc2000/cras-atas/issues/50) | Release — **Pacote G5 aberto** (`4/4` fatias `A1`–`A4` mergeadas com `qa:pass` em `9489eb51`; [PR #66](https://github.com/afcc2000/cras-atas/pull/66) aberto) | `sandbox/ata-confiavel` | `release/ata-confiavel` | Maestro / `@afcc2000` (**G5**) | Consolidação do pacote de release (#66) e aprovação humana explícita de `@afcc2000` (**G5**) antes de promoção à `main` |
| `cohere-transcribe-asr` | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR (`v0.2.0-cohere-asr`) | [#17](https://github.com/afcc2000/cras-atas/issues/17) | Release — **Pronto para G5** (`6/6` fatias `C1`–`C6` mergeadas em `a3c1fb61`; [PR #49](https://github.com/afcc2000/cras-atas/pull/49) aberto) | `sandbox/cohere-transcribe-asr` | `release/cohere-transcribe-asr` | `@afcc2000` (**G5**) | Consolidação do pacote de release (#49) e aprovação humana explícita de `@afcc2000` (**G5**) antes de promoção à `main` |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas (`v0.1.0-mvp`) | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Release — **Pronto para G5** (`G4` 100% concluído em `85cbcdaa`; [PR #16](https://github.com/afcc2000/cras-atas/pull/16) aguardando aprovação humana) | `sandbox/mvp-cras-atas` | `sandbox/mvp-cras-atas` | `@afcc2000` (**G5**) | Aprovação humana explícita de `@afcc2000` (**G5**) no PR #16 (`sandbox/mvp-cras-atas` → `main`) |

## Rastreabilidade — `hierarquia-ata-ui` (Onda 2 · `sandbox/hierarquia-ata-ui`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/hierarquia-ata-ui` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | Consolidação da Onda 2 (`#38`, `#45`, `#47`, `#42`, `#44` e `#29` com corte explícito excluindo demo 1-clique), WSJF inicial em `intent/BACKLOG.md` e `Docs/STATE.md` (Issue [#69](https://github.com/afcc2000/cras-atas/issues/69)) | [#70](https://github.com/afcc2000/cras-atas/pull/70) | `2cd1b9e1` | Concluído |
| **G2 — Design** | `intent/hierarquia-ata-ui/spec.md` (reordenação real de DOM `#38`, hierarquia mobile/desktop `#45`, barra sticky `#47`, `safeDefaultReprocessProvider` `#42`, `.btn-tertiary-danger` `#44`, opções avançadas sem jargão ASR sem alterar API `#29`; `risk:low`, esforço `2`, `WSJF = 6.50`), `intent/BACKLOG.md` e `Docs/STATE.md` | [#71](https://github.com/afcc2000/cras-atas/pull/71) | `9081f89a` | Concluído |
| **G3 — Plan** | `intent/hierarquia-ata-ui/plan.md` e `intent/hierarquia-ata-ui/spec-kit.yaml` travado (`2` levas / `3` fatias `H1`–`H3`, `H1 ∩ H2 = ∅`, atualização coordenada de `_assert_pwa_ships_engine_ui` em `H2`, validação `@media print` Chromium/WebKit de `#apoio-transcricao` em `H3`, `risk:low`), `intent/BACKLOG.md` e `Docs/STATE.md` | Em revisão (G3) | — | Aberto |

## Rastreabilidade concluída em G4 — `ata-confiavel` (Onda 1 · `sandbox/ata-confiavel` · `9489eb51`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/ata-confiavel` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | Consolidação da Onda 1 (`#28`, `#33`, `#30`, `#32`), `intent/BACKLOG.md` e `Docs/STATE.md` (Issue [#50](https://github.com/afcc2000/cras-atas/issues/50)) | [#52](https://github.com/afcc2000/cras-atas/pull/52) | `00ef6a01` | Concluído |
| **G2 — Design** | `intent/ata-confiavel/spec.md` (`risk:low`, esforço `2`, `WSJF = 7.00`) | [#55](https://github.com/afcc2000/cras-atas/pull/55) | `4e4812e2` | Concluído |
| **G3 — Plan** | `intent/ata-confiavel/plan.md` e `intent/ata-confiavel/spec-kit.yaml` travado (`2` levas / `4` fatias `A1`–`A4`) | [#57](https://github.com/afcc2000/cras-atas/pull/57) | `a7b417a0` | Concluído |
| **G4 · Levas 1–2 (`A1`–`A4`)** | Extração confiável em 3ª pessoa (`#28`), exportação Markdown `pt-BR` limpa (`#32`), preservação de `expected_speakers` (`#33`) e diagnóstico/card de `"Nenhuma fala detectada"` (`#30`) | [#60](https://github.com/afcc2000/cras-atas/pull/60)–[#62](https://github.com/afcc2000/cras-atas/pull/62), [#65](https://github.com/afcc2000/cras-atas/pull/65) | `9489eb51` | `qa:pass` · Mergeado |

## Rastreabilidade concluída em G4 — `cohere-transcribe-asr` (`sandbox/cohere-transcribe-asr` · `a3c1fb61`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/cohere-transcribe-asr` | Status |
| --- | --- | --- | --- | --- |
| **G1–G3 (`Intent` / `Spec` / `Plan`)** | `intent.md`, `spec.md`, `ADR-0006` e `plan.md` + `spec-kit.yaml` (`4` levas / `6` fatias `C1`–`C6`, `WSJF = 3.33`) | [#18](https://github.com/afcc2000/cras-atas/pull/18)–[#20](https://github.com/afcc2000/cras-atas/pull/20) | `a43f0283` | Concluído |
| **G4 · Levas 1–4 (`C1`–`C6`)** | Multi-provider ASR (`faster-whisper` default + `CohereTranscribeASR` opcional), provisionamento SHA-256, `MeetingWorker` e seletor/fallback na PWA | [#21](https://github.com/afcc2000/cras-atas/pull/21)–[#26](https://github.com/afcc2000/cras-atas/pull/26) | `a3c1fb61` | `qa:pass` · `0 Important` · Mergeado |

## Stack consolidado de base (`sandbox/ata-confiavel` · `9489eb51`)

- **Runtime e empacotamento:** Windows 11 x64 + PowerShell 5.1 + Python 3.12 gerenciado por `uv` portátil (`scripts/bootstrap.ps1`, sem exigir Python global, Node.js, Docker ou CUDA, `av=None`, `torch=None`).
- **Decodificação e pipeline ML 100% local (CPU, sem GPU NVIDIA):** `imageio-ffmpeg` (`0.8.2`, validado sob Windows 11 Smart App Control, `[tool.uv] exclude-dependencies = ["av"]`) + `faster-whisper` (padrão seguro CPU `int8`) + `CohereTranscribeASR` opcional (`onnxruntime` CPU + NumPy STFT, Apache 2.0) + `sherpa-onnx` (`pyannote-segmentation-3-0` + `nemo_en_titanet_small.onnx`), cache em `%LOCALAPPDATA%\cras-atas\models`, detecção de áudio sem fala (`NO_SPEECH_DETECTED`) e preservação de `expected_speakers` no reprocessamento.
- **Motor de ata e exportação:** `local_extractive` determinístico e 100% offline por padrão (decisões explícitas, ações reais sem falsos positivos de abertura, resumo em 3ª pessoa, `evidence_segment_ids` anti-alucinação e marcador `"Nenhuma registrada na transcrição"`), adaptador opcional `openai_compatible` (`CRAS_ALLOW_EXTERNAL_LLM=true`) e exportação Markdown em `pt-BR` local (`dd/mm/aaaa às HH:MM`) sem escapes supérfluos, além de JSON/clipboard/Web Share/impressão PDF (`@media print`).
- **Conectividade segura, LGPD e PWA Cras:** loopback `127.0.0.1:8420` por padrão; acesso HTTPS em celular via `Tailscale Serve` (`scripts/start-local.ps1 -ExposeTailscale`) com `CRAS_ACCESS_TOKEN`; SQLite local (`WAL`, `foreign_keys=ON`, `secure_delete=ON`) em `.\data\` (100% ignorada pelo Git); exclusão definitiva de áudio + banco (`RF-10`); Service Worker restrito ao App Shell estático; interface fiel ao Design System Cras (*"O Amanhecer do Corvo"*), zero `innerHTML` e WCAG 2.2 AA (`prefers-reduced-motion`).

## Histórico recente

- **2026-12-22 (`hierarquia-ata-ui` — Plan / G3 — Onda 2 do backlog):** Abertos `intent/hierarquia-ata-ui/plan.md` e `intent/hierarquia-ata-ui/spec-kit.yaml` (`2` levas / `3` fatias `H1`–`H3`, zero sobreposição de arquivos na mesma leva, tratamento explícito de `_assert_pwa_ships_engine_ui` em `H2` e de `#apoio-transcricao` em `@media print` para Chromium/WebKit em `H3`, `risk:low`), atualizando `intent/BACKLOG.md` e `Docs/STATE.md` sobre `sandbox/hierarquia-ata-ui` (`9081f89a`).
- **2026-12-22 (`hierarquia-ata-ui` — Design / G2 — Onda 2 do backlog):** Especificação técnica (`intent/hierarquia-ata-ui/spec.md`, `risk:low`, esforço calibrado `2`, `WSJF = 6.50`) aprovada e mergeada em `sandbox/hierarquia-ata-ui` ([PR #71](https://github.com/afcc2000/cras-atas/pull/71) → `9081f89a`).
- **2026-12-22 (`hierarquia-ata-ui` — Plan / G1 — Onda 2 do backlog):** Intent consolidado da Onda 2 (`intent/hierarquia-ata-ui/intent.md`, Issue [#69](https://github.com/afcc2000/cras-atas/issues/69)) aprovado e mergeado em `sandbox/hierarquia-ata-ui` ([PR #70](https://github.com/afcc2000/cras-atas/pull/70) → `2cd1b9e1`).
- **2026-12-21 (`ata-confiavel` — Build / G4 concluído — Onda 1 do backlog):** Fatias `A1`–`A4` mergeadas com `qa:pass` em `sandbox/ata-confiavel` ([PR #60](https://github.com/afcc2000/cras-atas/pull/60)–[PR #62](https://github.com/afcc2000/cras-atas/pull/62), [PR #65](https://github.com/afcc2000/cras-atas/pull/65) → `9489eb51`), após aprovação de G1 ([PR #52](https://github.com/afcc2000/cras-atas/pull/52)), G2 ([PR #55](https://github.com/afcc2000/cras-atas/pull/55)) e G3 ([PR #57](https://github.com/afcc2000/cras-atas/pull/57)), com pacote de release aberto em [PR #66](https://github.com/afcc2000/cras-atas/pull/66).
- **2026-12-15/21 (`cohere-transcribe-asr` — G1..G4 concluídos):** Iniciativa [#17](https://github.com/afcc2000/cras-atas/issues/17) entregue sobre `sandbox/cohere-transcribe-asr` ([PR #18](https://github.com/afcc2000/cras-atas/pull/18)–[PR #26](https://github.com/afcc2000/cras-atas/pull/26) → `a3c1fb61`), com pacote de release aberto em [PR #49](https://github.com/afcc2000/cras-atas/pull/49).
- **2026-12-14/15 (`mvp-cras-atas` — G1..G4 concluídos e G5 aberto):** MVP `v0.1.0-mvp` ([Issue #1](https://github.com/afcc2000/cras-atas/issues/1)) consolidado em `sandbox/mvp-cras-atas` (`85cbcdaa`, [PR #2](https://github.com/afcc2000/cras-atas/pull/2)–[PR #15](https://github.com/afcc2000/cras-atas/pull/15)) e submetido ao Gate humano **G5** no [PR #16](https://github.com/afcc2000/cras-atas/pull/16).
