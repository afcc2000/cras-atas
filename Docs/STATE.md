# Estado da Esteira SDLC — Cras Atas (`afcc2000/cras-atas`)

> **Isolamento crítico e modo autônomo em `sandbox/*`:** A branch `main` permanece no commit inicial (`e43f12bd`) sob **trava absoluta** do Gate **G5** (promoção à `main` somente com aprovação humana explícita de `@afcc2000`). A frente `acesso-mobile` evolui sobre `sandbox/acesso-mobile`, derivada do baseline consolidado `v0.2.0` (`a3c1fb6120aefdc8997104e76b19ce79b3877891`).
>
> **Repositório público e privacidade (LGPD):** `afcc2000/cras-atas` é público (`risk:high`). Nenhum segredo, credencial, endereço privado de rede, modelo binário ou áudio/transcrição/ata real pode ser versionado.

## Iniciativas ativas

| Slug | Título | Issue | Estágio / Gate atual | Branch base | Branch ativa | Responsável atual | Próximo passo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `acesso-mobile` | Prontidão para uso mobile — UI responsiva ponta a ponta, conexões celular ↔ PC e guia de uso no celular (Refs #38, #39, #40, #41, #42, #43, #44, #45, #47) | [#51](https://github.com/afcc2000/cras-atas/issues/51) | Plan — **G3** (`plan.md` + `spec-kit.yaml` travado abertos; `risk:high`) | `sandbox/acesso-mobile` | `plan/acesso-mobile` | Arquiteto → Maestro | Validação G3 pelo Maestro na `sandbox/acesso-mobile` e disparo da Leva 1 (`M1` Dev-1 \|\| `M2` Dev-2 \|\| `M3` Dev-3) no G4 |
| `cohere-transcribe-asr` | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR (`v0.2.0-cohere-asr`) | [#17](https://github.com/afcc2000/cras-atas/issues/17) | Release — **Pronto para G5** (`6/6` fatias `C1`–`C6` mergeadas em `a3c1fb61`; PR #49 aberto) | `sandbox/cohere-transcribe-asr` | `release/cohere-transcribe-asr` | `@afcc2000` (**G5**) | Consolidação do pacote de release (#49) e aprovação humana explícita de `@afcc2000` (**G5**) antes de promoção à `main` |
| `mvp-cras-atas` | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas (`v0.1.0-mvp`) | [#1](https://github.com/afcc2000/cras-atas/issues/1) | Release — **Pronto para G5** (`G4` 100% concluído em `85cbcdaa`; PR #16 aguardando aprovação humana) | `sandbox/mvp-cras-atas` | `sandbox/mvp-cras-atas` | `@afcc2000` (**G5**) | Aprovação humana explícita de `@afcc2000` (**G5**) no PR #16 (`sandbox/mvp-cras-atas` → `main`) |

## Rastreabilidade — `acesso-mobile` (`sandbox/acesso-mobile`)

| Gate / Fatia | Escopo resumido | PR | SHA na `sandbox/acesso-mobile` | Status |
| --- | --- | --- | --- | --- |
| **G1 — Intent** | `intent/acesso-mobile/intent.md` (UI mobile responsiva #38/#39/#40/#41/#44/#45/#47 + conexões API/CORS/LAN/túnel/#43 + guia `"Como rodar e acessar do celular"`), `intent/BACKLOG.md` e `Docs/STATE.md` (Issue [#51](https://github.com/afcc2000/cras-atas/issues/51)) | [#53](https://github.com/afcc2000/cras-atas/pull/53) | `01e82b00` | Concluído |
| **G2 — Design** | `intent/acesso-mobile/spec.md`, `Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md`, `Docs/adr/0008-arquitetura-ui-mobile-entregavel-primeiro.md` (`risk:high`, esforço `4`, `WSJF = 3.25`, incorporação de `#42`, ticket efêmero HMAC + QR local), `intent/BACKLOG.md` e `Docs/STATE.md` | [#54](https://github.com/afcc2000/cras-atas/pull/54) | `1d1f0a91` | Concluído |
| **G3 — Plan** | `intent/acesso-mobile/plan.md` e `intent/acesso-mobile/spec-kit.yaml` travado (`3` levas / `6` fatias `M1`–`M6`, zero sobreposição de arquivos, `M1`/`M4` sênior para Dev-1), atualização de `intent/BACKLOG.md` e `Docs/STATE.md` | Em revisão (G3) | — | Aberto |

## Stack consolidado de base (`v0.2.0` · `a3c1fb61`)

- **Runtime e empacotamento:** Windows 11 x64 + PowerShell 5.1 + Python 3.12 gerenciado por `uv` portátil (`scripts/bootstrap.ps1`, sem exigir Python global, Node.js, Docker ou CUDA).
- **Decodificação e pipeline ML 100% local (CPU, sem GPU NVIDIA):** `imageio-ffmpeg` (`0.8.2`, validado sob Windows 11 Smart App Control, `[tool.uv] exclude-dependencies = ["av"]`) + `faster-whisper` (padrão seguro CPU `int8`) + `CohereTranscribeASR` opcional (`onnxruntime` CPU + NumPy STFT, Apache 2.0) + `sherpa-onnx` (`pyannote-segmentation-3-0` + `nemo_en_titanet_small.onnx`), com cache compartilhado em `%LOCALAPPDATA%\cras-atas\models`.
- **Motor de ata e exportação:** `local_extractive` determinístico e 100% offline por padrão, adaptador opcional `openai_compatible` (`CRAS_ALLOW_EXTERNAL_LLM=true`) e exportação Markdown/JSON/clipboard/Web Share/impressão PDF (`@media print`).
- **Conectividade segura e pareamento:** loopback `127.0.0.1:8420` por padrão; acesso HTTPS em celular via `Tailscale Serve` na tailnet privada (`scripts/start-local.ps1 -ExposeTailscale`) com token de pareamento local (`CRAS_ACCESS_TOKEN`, cookie `HttpOnly; SameSite=Strict` ou `X-Cras-Token`) e modo alternativo em rede local com diagnóstico de contexto seguro.
- **Persistência, LGPD e PWA Cras:** SQLite local (`WAL`, `foreign_keys=ON`, `secure_delete=ON`) em `.\data\` (100% ignorada pelo Git), exclusão definitiva de áudio + banco (`RF-10`), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), interface mobile-first fiel ao Design System Cras (*"O Amanhecer do Corvo"*), zero `innerHTML`, WCAG 2.2 AA (`prefers-reduced-motion`) e documentação (`README.md`, `Docs/PRIVACY.md`).

## Histórico recente

- **2026-12-21 (`acesso-mobile` — Plan / G3):** Plano técnico em fatias paralelas (`intent/acesso-mobile/plan.md`) e contrato travado (`intent/acesso-mobile/spec-kit.yaml`, `3` levas / `6` fatias `M1`–`M6`, zero sobreposição de arquivos, `risk:high`) abertos sobre `sandbox/acesso-mobile` (`1d1f0a91`).
- **2026-12-21 (`acesso-mobile` — Design / G2):** Especificação técnica (`intent/acesso-mobile/spec.md`) e ADRs (`0007` e `0008`) aprovados e mergeados em `sandbox/acesso-mobile` ([PR #54](https://github.com/afcc2000/cras-atas/pull/54) → `1d1f0a91`).
- **2026-12-21 (`acesso-mobile` — Plan / G1):** Aberta e aprovada a iniciativa `acesso-mobile` ([Issue #51](https://github.com/afcc2000/cras-atas/issues/51), [PR #53](https://github.com/afcc2000/cras-atas/pull/53) → `01e82b00`) sobre `sandbox/acesso-mobile`.
- **2026-12-15/21 (`cohere-transcribe-asr` — G1..G4 concluídos):** Iniciativa [#17](https://github.com/afcc2000/cras-atas/issues/17) entregue sobre `sandbox/cohere-transcribe-asr` ([PR #18](https://github.com/afcc2000/cras-atas/pull/18)–[PR #26](https://github.com/afcc2000/cras-atas/pull/26) → `a3c1fb61`), com pacote de release aberto em [PR #49](https://github.com/afcc2000/cras-atas/pull/49).
- **2026-12-14/15 (`mvp-cras-atas` — G1..G4 concluídos e G5 aberto):** MVP `v0.1.0-mvp` ([Issue #1](https://github.com/afcc2000/cras-atas/issues/1)) consolidado em `sandbox/mvp-cras-atas` (`85cbcdaa`, [PR #2](https://github.com/afcc2000/cras-atas/pull/2)–[PR #15](https://github.com/afcc2000/cras-atas/pull/15)) e submetido ao Gate humano **G5** no [PR #16](https://github.com/afcc2000/cras-atas/pull/16).
