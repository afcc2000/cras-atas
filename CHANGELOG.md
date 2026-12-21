# Changelog — Cras Atas

Todas as mudanças relevantes deste projeto são documentadas neste arquivo, seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [0.2.0-cohere-asr] — 2026-12-21 *(Candidata ao Gate G5 — `sandbox/cohere-transcribe-asr`)*

### Resumo executivo

Evolução incremental sobre o MVP `v0.1.0-mvp` (`85cbcdaa`) adicionando o **Cohere Transcribe 2 Nano (450M, Apache 2.0)** como **motor local alternativo e selecionável de transcrição (ASR) em PT-BR**, executado 100% em CPU via `onnxruntime` + STFT Log-Mel em NumPy puro + `tokenizers` — com **zero novas dependências** em `pyproject.toml`/`uv.lock`, **zero `torch`**, **zero `av`**, **zero GPU NVIDIA/CUDA** e **zero `HF_TOKEN`**, mantendo o **`faster-whisper` como motor padrão seguro (*default*)** e preservando integralmente diarização (`sherpa-onnx`), alinhamento por palavra/segmento (`alignment.py`), geração de atas anti-alucinação, controles de LGPD e compatibilidade com **Windows 11 Smart App Control**.

- **Issue de referência:** [#17 (`feat: cohere-transcribe-asr`)](https://github.com/afcc2000/cras-atas/issues/17)
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/cohere-transcribe-asr/intent.md) ([PR #18](https://github.com/afcc2000/cras-atas/pull/18)) · [`spec.md`](intent/cohere-transcribe-asr/spec.md) e [`ADR-0006`](Docs/adr/0006-asr-alternativo-cohere-transcribe.md) ([PR #19](https://github.com/afcc2000/cras-atas/pull/19)) · [`plan.md`](intent/cohere-transcribe-asr/plan.md) e [`spec-kit.yaml`](intent/cohere-transcribe-asr/spec-kit.yaml) ([PR #20](https://github.com/afcc2000/cras-atas/pull/20)) · [`README.md`](README.md) · [`Docs/PRIVACY.md`](Docs/PRIVACY.md)
- **Classificação de governança:** `risk:high` (tratamento local de voz humana/LGPD, migração aditiva SQLite e download/restauração de pesos ONNX comunitários sob Windows 11 Smart App Control)

### Adicionado (`Added`)

- **Motor local `CohereTranscribeASR` em ONNX Runtime CPU + NumPy puro (`RF-02`, `RF-03`, `RNF-01`, `RNF-02`, `RNF-03`):**
  - Implementação em `backend/cras_atas/services/asr_cohere.py` com extração Log-Mel 128 bins em NumPy puro (sem `torch.stft`), chunking determinístico de até `35,0 s` pelo ponto de menor energia RMS, inferência em 4 grafos ONNX Runtime (`CPUExecutionProvider`, `ort.disable_telemetry_events()`), modos `verbatim` (padrão) e `clean`, e alinhador `CohereWordAligner` (CTC Viterbi + programação dinâmica) emitindo `WordTimestamp` monotônicos 100% compatíveis com `alignment.py` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
  - Factory `create_asr(provider, settings)` e exceções tipadas `ASRError` (`asr_failed`) / `ASRModelUnavailableError` (`asr_model_unavailable`) em `backend/cras_atas/services/asr.py` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
- **Provisionamento sob demanda no cache compartilhado com SHA-256 duplo (`RF-05`, `RNF-03`, `RNF-05`):**
  - Manifesto imutável dos 15 arquivos de `whisperian/cohere-transcribe-2.0-nano-onnx` fixado no commit `0f160e8363f4febc59b4d8524a12239995f25b5f`, com verificação SHA-256 e tamanho antes e após desempacotamento `byte-shuffle-gzip-v1` (`.bsgz`), proteção anti-path-traversal, escrita atômica em `%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano\` (~340 MB transferidos / ~546 MB restaurados) e switches `-IncludeCohere` / `-SkipDiarization` em `scripts/download-models.ps1` ([PR #24](https://github.com/afcc2000/cras-atas/pull/24)).
- **Seleção multi-provider por configuração, API e PWA Cras + fallback de 1 clique (`RF-01`, `RF-04`, `RF-06`, `RNF-04`, `RNF-06`):**
  - Variáveis `CRAS_ASR_PROVIDER` (`faster_whisper` padrão | `cohere_transcribe`), `CRAS_COHERE_TRANSCRIPT_MODE` (`verbatim` | `clean`) e `CRAS_COHERE_AUTO_DOWNLOAD` (`true` | `false`), migração SQLite aditiva e idempotente `meetings.asr_provider`, estado `preparing_model` e campos `asr_provider` / `asr_providers[]` em `GET /api/v1/health` sem expor caminhos locais ([PR #23](https://github.com/afcc2000/cras-atas/pull/23)).
  - `MeetingWorker` multi-provider mantendo no máximo 1 motor ASR residente em RAM (`close()` ao alternar provider e no `shutdown()`), suporte a `asr_provider` em `POST /api/v1/meetings` e `POST /api/v1/meetings/{id}/reprocess`, e preservação integral do áudio bruto em caso de falha de download/inferência ([PR #25](https://github.com/afcc2000/cras-atas/pull/25)).
  - Seletores de motor ASR na PWA (importação, modal de consentimento de gravação e painel `<details>` de reprocessamento com confirmação quando houver edições manuais), dicas dinâmicas de disponibilidade/download (~340 MB), botão primário de 1 clique **"Processar com faster-whisper (padrão)"** em falhas do Cohere, exibição do motor no cabeçalho da reunião e na aba **Privacidade** ([PR #21](https://github.com/afcc2000/cras-atas/pull/21), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).
- **Suíte E2E e higiene estendida (`RNF-05`, `RNF-06`):**
  - Teste real `test_real_ml_pipeline_cohere_on_synthetic_ptbr_meeting` (`-m ml_e2e`) offline pós-cache + testes full-stack HTTP cobrindo caminho feliz Cohere, falha controlada `asr_model_unavailable` → fallback `faster_whisper` → exclusão LGPD sem resíduos ([PR #24](https://github.com/afcc2000/cras-atas/pull/24), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).

### Alterado (`Changed`)

- **Cache do Service Worker e higiene de repositório público:** `CACHE_NAME` atualizado para `cras-atas-shell-v2` em `frontend/sw.js` (mantendo zero cache de `/api/`); `.gitignore` e `scripts/verify-hygiene.ps1` estendidos para bloquear `*.onnx.data`, `*.bsgz`, `*.f32` e `*.safetensors`; `README.md` e `Docs/PRIVACY.md` atualizados com operação, fallback e privacidade do motor Cohere ([PR #22](https://github.com/afcc2000/cras-atas/pull/22), [PR #23](https://github.com/afcc2000/cras-atas/pull/23), [PR #26](https://github.com/afcc2000/cras-atas/pull/26)).

### Riscos conhecidos e pontos de atenção (`risk:high`)

1. **Origem comunitária do bundle ONNX (`whisperian/cohere-transcribe-2.0-nano-onnx`):** trata-se de conversão comunitária Apache 2.0 (não publicada diretamente pela organização Cohere). Mitigado por pin em commit SHA imutável (`0f160e8363f4febc59b4d8524a12239995f25b5f`), verificação SHA-256 dupla e de tamanho exato nos 15 arquivos, execução 100% offline pós-cache, telemetria ORT desativada e `faster-whisper` preservado como motor padrão seguro e fallback de 1 clique.
2. **Escopo atual de `.github/workflows/ci.yml`:** o workflow de CI permanece configurado apenas para `sandbox/mvp-cras-atas` (inalterado nesta iniciativa). **Ao promover para `main` no Gate G5, convém incluir `main` nos gatilhos `push` e `pull_request` de `.github/workflows/ci.yml`.**
3. **Primeiro download do bundle Cohere (~340 MB transferidos / ~546 MB em disco):** quando `CRAS_COHERE_AUTO_DOWNLOAD=true` e o cache local ainda não existe, a primeira reunião que selecionar `cohere_transcribe` fará download HTTPS público dos pesos (sem enviar áudio ou texto da reunião). Para operação estritamente offline, provisione antes via `scripts/download-models.ps1 -IncludeCohere` e configure `CRAS_COHERE_AUTO_DOWNLOAD=false`.
4. **Windows 11 Smart App Control e operador `com.microsoft::MatMulNBits`:** validado sobre `onnxruntime==1.32.0` já travado em `uv.lock` (`av=None`, `torch=None`); atualizações futuras de `onnxruntime`, `imageio-ffmpeg` ou `faster-whisper` devem revalidar `ml_e2e` para ambos os motores.
5. **Detalhes cosméticos não bloqueantes mapeados na auditoria C6:** mensagem `ASR_MODEL_UNAVAILABLE_MESSAGE` do backend sem acentuação (`"transcricao indisponivel"`) e truncamento visual do rótulo longo do `<select>` fechado em `390px` (texto completo exibido ao abrir o seletor e na dica `.field-hint`).
6. **Controles permanentes de `risk:high` do MVP:** dados pessoais de voz/reunião permanecem exclusivos em `.\data\` local fora do Git (exclusão `RF-10` não remove cópias/backups externos), microfone mobile exige HTTPS via `Tailscale Serve` e LLM externo segue desligado por padrão.

### Procedimento de Rollback (`v0.2.0-cohere-asr`)

- **Rollback lógico imediato para o motor padrão (sem reverter código nem perder dados):**
  1. No `.env` local (se alterado), definir ou manter:
     ```dotenv
     CRAS_ASR_PROVIDER=faster_whisper
     CRAS_COHERE_AUTO_DOWNLOAD=false
     ```
  2. Reiniciar `scripts/start-local.ps1` (e, para qualquer reunião individual na PWA, reprocessar selecionando `faster-whisper`).
  3. *(Opcional)* Remover apenas o cache local de pesos do Cohere preservando `faster-whisper` e `sherpa-onnx`:
     ```powershell
     Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$env:LOCALAPPDATA\cras-atas\models\cohere-transcribe-2.0-nano"
     ```
- **Compatibilidade do SQLite:** a coluna `meetings.asr_provider` (`DEFAULT 'faster_whisper'`) é estritamente aditiva e retrocompatível com `v0.1.0-mvp`.
- **Reversão Git em `sandbox/cohere-transcribe-asr` ou pós-merge:**
  ```powershell
  git revert -m 1 <SHA_DO_MERGE> --no-edit
  ```

### Checklist de Promoção Humana — Gate G5 (`@afcc2000`)

- [ ] Revisar evidência verde da bateria final de 6 verificações (ausência física de `av`/`torch`, `ruff`, `319 passed` em unit + full-stack E2E, `2 passed` no `ml_e2e` real de `faster-whisper` e `Cohere Transcribe 2 Nano`, `58 checks` estáticos da PWA e `verify-hygiene.ps1` limpo).
- [ ] Coordenar ordem de promoção para `main` em conjunto com o PR #16 (`v0.1.0-mvp`), dado que `sandbox/cohere-transcribe-asr` parte diretamente do commit consolidado `85cbcdaa` do MVP.
- [ ] Na promoção à `main` (ou PR `ci/*` imediato), adicionar `main` aos gatilhos `push` e `pull_request` de `.github/workflows/ci.yml`.
- [ ] Validar smoke opcional no host Windows 11 (`faster-whisper` padrão + seleção `Cohere Transcribe 2 Nano` + fallback 1-clique) sem gravar nem versionar dados reais.

---

## [0.1.0-mvp] — 2026-12-15 *(Candidata ao Gate G5 — `sandbox/mvp-cras-atas`)*

### Resumo executivo

Primeira versão funcional ponta a ponta (**MVP `v0.1.0-mvp`**, pacote Python `0.1.0`) do **Cras Atas**: aplicação mobile-first (PWA instalável, preparada para empacotamento futuro na Google Play Store) acoplada a backend local no Windows 11 para gravação ou importação de reuniões presenciais em **português brasileiro (PT-BR)**, transcrição com separação automática de falantes (diarização open-source em CPU, sem GPU NVIDIA/CUDA) e geração de atas estruturadas editáveis e auditáveis sob controles explícitos de **LGPD** e compatibilidade com **Windows Smart App Control**.

- **Issue de referência:** [#1 (`feat: mvp-cras-atas`)](https://github.com/afcc2000/cras-atas/issues/1)
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/mvp-cras-atas/intent.md) · [`spec.md`](intent/mvp-cras-atas/spec.md) · [`plan.md`](intent/mvp-cras-atas/plan.md) · [`spec-kit.yaml`](intent/mvp-cras-atas/spec-kit.yaml) · [`Docs/PRIVACY.md`](Docs/PRIVACY.md) · [`Docs/adr/0001`..`0005`](Docs/adr/)
- **Classificação de governança:** `risk:high` (tratamento local de voz humana e conteúdo de reuniões presenciais em repositório público)

### Adicionado (`Added`)

- **Gravação presencial mobile e consentimento obrigatório (`RF-01`, `RF-02`, `CA-01`):**
  - Modal obrigatório de aviso e consentimento presencial antes de acionar `getUserMedia`, registrando `consent_confirmed_at` localmente ([PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - Captura via `MediaRecorder` (`audio/webm;codecs=opus` → `webm` → `mp4` `.m4a` → `ogg`) com pausar/retomar/encerrar, cronômetro `HH:MM:SS`, indicador funcional carmim + `aria-live`, Screen Wake Lock, proteção `beforeunload` e retry local de envio ([PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
- **Decodificação compatível com Smart App Control e pipeline ML local em CPU (`RF-03`, `RF-04`, `RF-05`, `RNF-01`, `CA-02`):**
  - Upload em streaming (`CRAS_MAX_UPLOAD_MB=250`), nomenclatura segura por UUID v4, probe rápido e decodificação dos 5 formatos contratados (`.m4a`, `.mp3`, `.wav`, `.webm`, `.ogg`) para PCM 16 kHz mono `float32` via `imageio-ffmpeg` (`subprocess` com `shell=False`, `[tool.uv] exclude-dependencies = ["av"]` e override opcional via `IMAGEIO_FFMPEG_EXE`) ([PR #9](https://github.com/afcc2000/cras-atas/pull/9), [PR #10](https://github.com/afcc2000/cras-atas/pull/10)).
  - Reconhecimento de fala PT-BR em CPU `int8` com `faster-whisper` (CTranslate2, Silero VAD e `word_timestamps=True` via adaptador `faster_whisper.audio` sem pacote `av`), diarização open-source com `sherpa-onnx` (`pyannote-segmentation-3-0` `int8` + `nemo_en_titanet_small.onnx` verificados por SHA-256 sem `HF_TOKEN`) e alinhamento temporal determinístico ([PR #10](https://github.com/afcc2000/cras-atas/pull/10)).
  - Fila local serializada (`MeetingWorker`, `max_workers=1`), máquina de estados persistida em SQLite, recuperação pós-reinício (`server_restarted`) e reprocessamento sem perda do áudio bruto (`POST /api/v1/meetings/{id}/reprocess`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11)).
- **Renomeação global, ata estruturada anti-alucinação e exportação (`RF-06`, `RF-07`, `RF-08`, `RF-09`, `RNF-07`, `CA-03`, `CA-04`):**
  - Renomeação transacional de falantes (`PATCH /api/v1/meetings/{id}/speakers`) com propagação imediata na transcrição e nos campos estruturados da ata ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - Motor padrão 100% offline `local_extractive` com as 5 seções obrigatórias, ancoragem factual em `evidence_segment_ids` e declaração literal `"Nenhuma registrada na transcrição"` para categorias ausentes, mais adaptador opcional `openai_compatible` com guardrail de opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` e fallback automático ([PR #8](https://github.com/afcc2000/cras-atas/pull/8)).
  - Editor manual de ata (`PATCH /api/v1/meetings/{id}/minutes`), regeneração protegida contra sobrescrita acidental (`409 minutes_edited` sem `force=true`) e exportação via cópia, Web Share API, download `.md` (com ou sem transcrição) e folha `@media print` para PDF ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #8](https://github.com/afcc2000/cras-atas/pull/8), [PR #13](https://github.com/afcc2000/cras-atas/pull/13), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
- **Conectividade segura, privacidade LGPD, Design System Cras e operação Windows 11 (`RF-10`, `RNF-02`..`RNF-06`, `CA-05`, `CA-06`):**
  - Scripts PowerShell 5.1 (`bootstrap.ps1`, `download-models.ps1`, `start-local.ps1`) com bind padrão em loopback (`127.0.0.1:8420`), modo HTTPS via `Tailscale Serve` (`-ExposeTailscale`) e pareamento autenticado por `CRAS_ACCESS_TOKEN` (`POST /api/v1/auth/pair`, cookie `HttpOnly; SameSite=Strict` e header `X-Cras-Token`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #7](https://github.com/afcc2000/cras-atas/pull/7)).
  - Histórico local com busca/paginação e exclusão definitiva LGPD (`DELETE /api/v1/meetings/{id}` cancelando job ativo, removendo diretório físico de áudio e registros SQLite com `ON DELETE CASCADE` + `PRAGMA secure_delete = ON`) ([PR #6](https://github.com/afcc2000/cras-atas/pull/6), [PR #11](https://github.com/afcc2000/cras-atas/pull/11), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - PWA instalável fiel ao padrão visual Cras (*"O Amanhecer do Corvo"*), Service Worker restrito ao App Shell estático (zero cache de `/api/v1/*`), renderização DOM 100% segura (zero `innerHTML`), conformidade WCAG 2.2 AA + `prefers-reduced-motion` ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #13](https://github.com/afcc2000/cras-atas/pull/13), [PR #14](https://github.com/afcc2000/cras-atas/pull/14)).
  - CI GitHub Actions (`.github/workflows/ci.yml`), auditorias automatizadas (`verify-frontend-static.ps1`, `verify-hygiene.ps1`), runbook operacional Windows 11 (`README.md`) e política de privacidade / quadro de avaliação Google Play *Data Safety* (`Docs/PRIVACY.md`) ([PR #5](https://github.com/afcc2000/cras-atas/pull/5), [PR #7](https://github.com/afcc2000/cras-atas/pull/7), [PR #12](https://github.com/afcc2000/cras-atas/pull/12)).

### Riscos conhecidos e pontos de atenção (`risk:high`)

1. **Dados pessoais de voz/reunião e higiene em repositório público (`risk:high`):** áudios, transcrições, atas, banco SQLite e `.env` residem exclusivamente em armazenamento local ignorado pelo Git (`.\data\`, `.env`). A exclusão definitiva (`RF-10`) apaga os artefatos controlados pelo aplicativo, mas não remove arquivos exportados pelo usuário, snapshots/backups do sistema operacional ou cópias externas (`Docs/PRIVACY.md`).
2. **Windows 11 Smart App Control e upgrades futuros de `imageio-ffmpeg` / `faster-whisper`:** `imageio-ffmpeg==0.8.2` e `faster-whisper==1.2.1` estão travados em `uv.lock` (com `[tool.uv] exclude-dependencies = ["av"]`) e validados em host Windows 11 com Smart App Control ativo. Qualquer atualização futura dessas dependências deve reexecutar os testes de decodificação nos 5 formatos e o pipeline ML; em políticas corporativas restritivas, o operador pode definir `IMAGEIO_FFMPEG_EXE` apontando para um `ffmpeg.exe` aprovado localmente.
3. **Dependência de contexto seguro HTTPS no celular (`Tailscale Serve`):** navegadores mobile exigem HTTPS para `getUserMedia`, Service Worker e Screen Wake Lock. O modo recomendado (`scripts/start-local.ps1 -ExposeTailscale`) requer Tailscale conectado no PC e no celular com certificados HTTPS habilitados na tailnet. Em HTTP na rede local, a gravação direta pelo microfone não fica disponível e o aplicativo orienta o fluxo de **Importar arquivo (`RF-03`)**.
4. **Acústica de sala presencial e gravações longas em tela mobile:** salas com eco, ruído ou falas simultâneas com microfone único podem exigir informar o número estimado de participantes (`expected_speakers`) e revisar os rótulos via `RF-06`. Em reuniões longas onde a tela do smartphone precise ficar bloqueada, recomenda-se gravar pelo aplicativo nativo do aparelho e importar o áudio (`RF-03`).
5. **Opt-in de provedor LLM externo (`CRAS_ALLOW_EXTERNAL_LLM`):** desabilitado por padrão (`local_extractive` 100% local). Habilitar um endpoint externo envia texto da transcrição para fora do computador e exige avaliação prévia de privacidade, base legal e retenção pelo controlador da instalação.
6. **Escopo de branches do workflow de CI pós-promoção:** durante G1–G4, `.github/workflows/ci.yml` foi configurado para monitorar `sandbox/mvp-cras-atas`. Ao promover para `main` (ou no PR subsequente `ci/*`), recomenda-se incluir `main` nos gatilhos `push` e `pull_request` do workflow.

### Procedimento de Rollback

- **Antes da aprovação/merge do Gate G5 (`main` intacta em `e43f12bd`):** nenhuma ação destrutiva é necessária; basta manter `main` sem merge ou fechar o PR de promoção.
- **Reversão Git em `sandbox/mvp-cras-atas` ou `main` após merge (comando único):**
  ```powershell
  git revert -m 1 <SHA_DO_MERGE> --no-edit
  ```
- **Rollback e limpeza de instância local no Windows 11:**
  1. Encerrar o processo local (`Ctrl+C`) e remover encaminhamento HTTPS se `Tailscale Serve` estiver ativo:
     ```powershell
     tailscale serve reset
     ```
  2. Remover ambiente virtual, configuração e dados locais da pasta do projeto *(irreversível para reuniões salvas em `.\data\`)*:
     ```powershell
     Remove-Item -Recurse -Force -ErrorAction SilentlyContinue .\data, .\.venv, .\.tools, .\.env
     ```
  3. *(Opcional)* Remover cache compartilhado de modelos e `uv` portátil em `%LOCALAPPDATA%\cras-atas`:
     ```powershell
     Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$env:LOCALAPPDATA\cras-atas"
     ```

### Checklist de Promoção Humana — Gate G5 (`@afcc2000`)

- [ ] Confirmar evidência verde dos 5 checks consolidados (`ruff`, `pytest tests/unit`, `test_fullstack_e2e.py`, `verify-frontend-static.ps1 -Stage all` e `verify-hygiene.ps1`) e zero arquivos privados/sensíveis rastreados no repositório público.
- [ ] Revisar [`Docs/PRIVACY.md`](Docs/PRIVACY.md) e [`README.md`](README.md), confirmando a diretriz de operação padrão 100% local (`local_extractive`, com LLM externo apenas sob opt-in explícito fora do Git).
- [ ] Validar smoke operacional no host Windows 11 (`scripts/start-local.ps1` / `-ExposeTailscale`) confirmando pareamento e fluxo mobile sem gravar nem commitar dados reais no repositório.
- [ ] Aprovar e mergear o PR de promoção `sandbox/mvp-cras-atas` → `main` (Gate **G5** exclusivo de `@afcc2000`).
- [ ] Pós-merge em `main`: decidir sobre criação da tag `v0.1.0` e inclusão da branch `main` nos gatilhos de `.github/workflows/ci.yml`.
