# Changelog — Cras Atas

Todas as mudanças relevantes deste projeto são documentadas neste arquivo, seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) e [SemVer](https://semver.org/lang/pt-BR/).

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
