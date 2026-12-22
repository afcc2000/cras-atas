# Changelog — Cras Atas

Todas as mudanças relevantes deste projeto são documentadas neste arquivo, seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [0.2.3-acesso-mobile] — 2026-12-22 *(Candidata ao Gate G5 — `sandbox/acesso-mobile`)*

### Resumo executivo

Entrega da feature **`acesso-mobile`** sobre o baseline `v0.2.0-cohere-asr` (`a3c1fb61`, que já contém o MVP `v0.1.0-mvp`), deixando o **Cras Atas** pronto para uso no celular de ponta a ponta: UI mobile responsiva (`360px`–`430px`) centrada no entregável da ata, pareamento rápido por **ticket efêmero HMAC-SHA256 + QR local** (sem expor o `CRAS_ACCESS_TOKEN` na URL), **CORS opt-in** e `API_BASE` configurável, rate limiting defensivo no pareamento, descoberta real de endereços IPv4 na LAN e QR no terminal via `scripts/start-local.ps1`, estado offline acionável com `"Tentar de novo"` sem recarregar a página, e o guia **`"Como rodar e acessar do celular"`**. **Zero novas dependências** (`pyproject.toml` e `uv.lock` inalterados; `av=None`, `torch=None`) e **zero migração SQLite**.

- **Issue de referência:** [#51 (`feat: acesso-mobile`)](https://github.com/afcc2000/cras-atas/issues/51) (`Refs #38, #39, #40, #41, #42, #43, #44, #45, #47`)
- **Artefatos de arquitetura e produto:** [`intent.md`](intent/acesso-mobile/intent.md) ([PR #53](https://github.com/afcc2000/cras-atas/pull/53)) · [`spec.md`](intent/acesso-mobile/spec.md) e [`ADR-0007`](Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md) / [`ADR-0008`](Docs/adr/0008-arquitetura-ui-mobile-entregavel-primeiro.md) ([PR #54](https://github.com/afcc2000/cras-atas/pull/54)) · [`plan.md`](intent/acesso-mobile/plan.md) e [`spec-kit.yaml`](intent/acesso-mobile/spec-kit.yaml) ([PR #56](https://github.com/afcc2000/cras-atas/pull/56), rev. 2 `M1b` no [PR #64](https://github.com/afcc2000/cras-atas/pull/64)) · [`Docs/ACESSO-MOBILE.md`](Docs/ACESSO-MOBILE.md)
- **Versão:** `v0.2.3-acesso-mobile` é o próximo slot livre da trilha de candidatas `v0.2.x` (`v0.2.2-hierarquia-ata-ui` já está reservada pelo PR #82), sem colidir com `v0.1.0-mvp` (#16), `v0.2.0-cohere-asr` (#49) nem `v0.2.1-ata-confiavel` (#66).
- **Classificação de governança:** `risk:high` (exposição controlada da API local a celular via LAN/Tailscale, pareamento e sessão; esforço `4`, `WSJF = 3.25`).

### Adicionado (`Added`)

- **Pareamento rápido por ticket efêmero HMAC-SHA256 + QR local (`RF-M03`, `M1`/`M4`):**
  - Ticket no formato `v1.<exp>.<nonce>.<sig>`, assinado com HMAC-SHA256 sobre `cras-pair-v1:<exp>:<nonce>`, TTL de `300 s`, uso único (`PairingTicketStore` em memória) e teto de `600 s` no futuro; `POST /api/v1/auth/pair` aceita `token` **ou** `ticket` (mutuamente exclusivos, fallback manual preservado) e rejeita reuso/expiração com `401` ([PR #63](https://github.com/afcc2000/cras-atas/pull/63)).
  - Encoder QR 100% Python padrão (`backend/cras_atas/pairing.py`: Byte mode, ECC Level L, versões 1–10, zero DLLs), com render Unicode no terminal, `qr_svg_path` e CLI `python -m cras_atas.pairing --url ...` que imprime `<url>/#pair=<ticket>` sem nunca usar o token bruto na linha de comando ou na URL; redaction de `ticket`/`pair_ticket`/`v1.<exp>.<nonce>.<sig>` nos logs ([PR #63](https://github.com/afcc2000/cras-atas/pull/63)).
  - `POST /api/v1/auth/pair-ticket` restrito a loopback direto (`127.0.0.1`/`::1` sem cabeçalhos `X-Forwarded-*`/`Forwarded`) ou sessão autenticada; na PWA, consumo imediato de `#pair=<ticket>` com `history.replaceState` e QR sob demanda na aba **Privacidade** desenhado via `createElementNS` (zero `innerHTML`) com contagem regressiva ([PR #63](https://github.com/afcc2000/cras-atas/pull/63), [PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **CORS estritamente opt-in e `API_BASE` configurável (`RF-M02`, `M1`/`M2`/`M4`):**
  - Nova variável `CRAS_CORS_ORIGINS` (default vazio/desligado) com allowlist exata e normalizada; rejeita `*`, esquemas fora de `http(s)`, caminho, query, fragmento, userinfo e porta inválida; `CORSMiddleware` é a camada mais externa e só é montado quando há origem configurada (`allow_credentials=True`, métodos `GET/POST/PATCH/DELETE/OPTIONS`, headers `Content-Type/Accept/X-Cras-Token`, `expose_headers=["Content-Disposition"]`, `max_age=600`); cookie `SameSite=None; Secure` apenas em cross-origin HTTPS com `Origin` na allowlist, mantendo `SameSite=Strict` no restante ([PR #63](https://github.com/afcc2000/cras-atas/pull/63)).
  - Cliente `frontend/js/api.js` com `getApiBase`/`setApiBase`/`resetApiBase`/`normalizeApiBase`/`isCrossOrigin`, precedência `localStorage["cras_api_base"]` > `globalThis.CRAS_API_BASE` > `""` (mesma origem), `credentials` condicional (`same-origin` vs `include`), `pairTicket`, `requestPairTicket` e `checkHealthAt`; diálogo **"Conexão com o PC"** testa `/api/v1/health` antes de salvar a base ([PR #58](https://github.com/afcc2000/cras-atas/pull/58), [PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **Rate limiting defensivo no pareamento (`RF-M03`, `M1b`):**
  - `PairingRateLimiter` em memória, 100% stdlib e thread-safe, com janela deslizante de `60 s`: `/api/v1/auth/pair` limita falhas a `10/60 s` por `client.host` e `30/60 s` global; `/api/v1/auth/pair-ticket` limita emissões a `10/60 s` por `client.host`; não confia em `X-Forwarded-For` como chave, satura com `max_keys=4096` falhando fechado no teto global, e responde `429` com `ErrorCode.RATE_LIMITED`, `Retry-After >= 1`, `Cache-Control: no-store` e evento `pair_rate_limited` sem token/ticket ([PR #68](https://github.com/afcc2000/cras-atas/pull/68)).
  - UI traduz o erro de excesso de tentativas em PT-BR ([PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **Descoberta real de endereços e inicialização mobile (`RF-M01`, `RF-M03`, `M5` + ajuste `#81`):**
  - `scripts/start-local.ps1` ganha `-ExposeLan` (equivalente a `-BindHost 0.0.0.0`), descoberta de IPv4 ativos filtrando `127.*`, `169.254.*`, loopback/APIPA/desconectados e nunca exibindo apenas `0.0.0.0`, chamada ao CLI de QR Unicode em `-ExposeTailscale` e `-ExposeLan`, aviso de HTTP sem microfone e checklist de Firewall do Windows 11 (perfil Privado) ([PR #67](https://github.com/afcc2000/cras-atas/pull/67)).
  - Ajuste pós-QA ([PR #81](https://github.com/afcc2000/cras-atas/pull/81)): o desligamento do compartilhamento usa **`tailscale serve --https=443 --set-path=/ off`** (remove somente o caminho do Cras Atas, em vez de resetar todo o `tailscale serve` do PC).
- **UI mobile entregável-primeiro, ergonomia e acessibilidade (`RF-M05`..`RF-M07`, `#38`, `#39`, `#40`, `#41`, `#42`, `#44`, `#45`, `#47`, `M3`/`M4`):**
  - Reunião concluída com o entregável no topo da ordem real do DOM (`#entrega` antes dos painéis de apoio), selo `"Ata pronta"`, metadados compactos, barra sticky com **`"Compartilhar"`** primário no mobile (Web Share com fallback para copiar), `"Copiar texto"` secundário, **`"Baixar arquivo de texto"`** no lugar de `"Baixar .md"`, `"Imprimir ou salvar PDF"` e apoio em `<details>` (Participantes, Transcrição e Opções da reunião) ([PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
  - Medidor de nível de áudio via Web Audio API (`AnalyserNode`, RMS ~120 ms, alerta de silêncio `>= 4 s`, degradação graciosa e `AudioContext.close()`), `"Descartar"` com peso visual discreto, ações destrutivas rebaixadas (`.btn-subtle-danger`/`.btn-tertiary-danger`) no Histórico e no Processamento, com `"Voltar ao histórico"` como ação útil ([PR #58](https://github.com/afcc2000/cras-atas/pull/58), [PR #59](https://github.com/afcc2000/cras-atas/pull/59), [PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
  - Controle de arquivo próprio em PT-BR (**`"Escolher arquivo de áudio"`**, nome/tamanho, `"Trocar arquivo"`/`"Remover"`), foco contrastante por superfície, alvos `>= 44 px` (incluindo `.check-row`), barra sticky de edição (`"Cancelar edição"`/`"Salvar ata"`), CSS responsivo `360px`–`430px` com `100dvh`/safe areas e ajustes de `@media print` ([PR #59](https://github.com/afcc2000/cras-atas/pull/59), [PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **Estado offline acionável e reconexão sem reload (`RF-M04`, `#43`, `M4`):**
  - `#offline-banner` com `"Tentar de novo"` e `"Configurar conexão"`; ações dependentes do servidor ficam desabilitadas com explicação acessível (`aria-describedby`) e o selo do topo acompanha o estado; `"Tentar de novo"` revalida `/api/v1/health`, refaz o pareamento e recarrega apenas a tela atual, sem recarregar a página ([PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **Reprocessamento com padrão seguro (`#42`, `M4`):**
  - O seletor pré-seleciona um motor já pronto no PC (priorizando o atual ou `faster_whisper`); escolher manualmente um motor que exige download exibe aviso de `~340 MB` e altera o botão para `"Baixar ~340 MB e reprocessar"`, sem baixar nada sozinho ([PR #74](https://github.com/afcc2000/cras-atas/pull/74)).
- **Guia `"Como rodar e acessar do celular"` (`RF-M08`, `#41`/`M6`):**
  - Novo [`Docs/ACESSO-MOBILE.md`](Docs/ACESSO-MOBILE.md) com passo a passo para Tailscale Serve HTTPS (microfone), LAN Wi-Fi (importação de áudio e por que HTTP não abre microfone), pareamento por QR/código manual, instalação PWA no Android/iOS, Firewall do Windows 11 (perfil Privado) e diagnóstico; `README.md` e `Docs/PRIVACY.md` atualizados com `-ExposeLan`, `CRAS_CORS_ORIGINS`, ticket efêmero e `localStorage["cras_api_base"]` sem dados pessoais/tokens ([PR #78](https://github.com/afcc2000/cras-atas/pull/78)).
- **Cobertura automatizada:** novos testes unitários de CORS/ticket/redaction/rate limiting (`test_auth_and_config.py`, `test_health_and_auth_routes.py`), do encoder QR/CLI (`test_pairing_qr.py`), de contratos estáticos do frontend (`test_frontend_static_and_contracts.py`) e E2E full-stack com CORS cross-origin, pareamento via ticket, reuso bloqueado, marcadores da UI mobile e `cras-atas-shell-v3` ([PR #58](https://github.com/afcc2000/cras-atas/pull/58), [PR #59](https://github.com/afcc2000/cras-atas/pull/59), [PR #63](https://github.com/afcc2000/cras-atas/pull/63), [PR #68](https://github.com/afcc2000/cras-atas/pull/68), [PR #74](https://github.com/afcc2000/cras-atas/pull/74)).

### Alterado (`Changed`)

- **Service Worker:** `frontend/sw.js` sobe `CACHE_NAME` de `cras-atas-shell-v2` para **`cras-atas-shell-v3`**, mantendo lista fechada do App Shell e bypass absoluto de `/api/` e origens externas ([PR #74](https://github.com/afcc2000/cras-atas/pull/74)); o mesmo nome `v3` é usado por `sandbox/hierarquia-ata-ui` (ver riscos abaixo).
- **Configuração e documentação:** `.env.example` ganha `CRAS_CORS_ORIGINS=` (vazio por padrão); `README.md`, `Docs/PRIVACY.md` e `scripts/start-local.ps1` atualizados para o fluxo mobile. `pyproject.toml` e `uv.lock` permanecem inalterados ([PR #63](https://github.com/afcc2000/cras-atas/pull/63), [PR #67](https://github.com/afcc2000/cras-atas/pull/67), [PR #78](https://github.com/afcc2000/cras-atas/pull/78)).

### Riscos conhecidos e pendências para o Gate G5

1. **Nada foi testado em celular físico (risco alto):** instalação do ícone/PWA na tela inicial, microfone real (`getUserMedia`), cookies de sessão do Safari/iOS, LAN real e Tailscale real **não foram exercitados em aparelho físico**. A auditoria do G4 no `M4` foi feita no `openbot_browser` em viewports `390×844` e `360×800` com ASR roteirizado e dados sintéticos; os comandos `tailscale serve` (inclusive `tailscale serve --https=443 --set-path=/ off`) foram validados apenas por sintaxe/leitura e **não executados**. A validação manual em Android e iPhone/Safari é obrigatória no G5.
2. **Nit aberto em `frontend/js/app.js` (`ensurePaired`, ramo `quiet`, linhas 783–805):** uma resposta `401` no ramo `quiet` não zera `state.paired`, podendo manter a indicação visual de "pareado" até a próxima checagem não silenciosa. O ajuste ficou fora do escopo deste pacote documental.
3. **Comentário desatualizado em `scripts/start-local.ps1:6`:** o texto diz "sem token" no modo loopback padrão, mas o backend lê `.env` e, se `CRAS_ACCESS_TOKEN` já existir ali, o modo padrão usa esse token. O comentário não reflete o comportamento real e não foi alterado neste pacote.
4. **Cache `cras-atas-shell-v3` igual ao de `sandbox/hierarquia-ata-ui`:** as duas frentes usam exatamente o mesmo `CACHE_NAME` em `frontend/sw.js`. Ao integrar as duas, é obrigatório elevar o cache para **`cras-atas-shell-v4`** (e reexecutar a bateria), para que clientes existentes descartem o App Shell antigo.
5. **Conflitos de integração com as ondas irmãs `ata-confiavel` e `hierarquia-ata-ui`:** medidos com `git merge-tree` sobre o topo desta branch, sem mergear nada. Contra `sandbox/ata-confiavel` (`9489eb51`): conflito apenas em `Docs/STATE.md` e `intent/BACKLOG.md` (2 arquivos); contra `release/ata-confiavel` (#66, `906be93e`): os mesmos 2 mais `CHANGELOG.md` (3 arquivos). Contra `sandbox/hierarquia-ata-ui` (`17b253fe`): conflitos em `Docs/STATE.md`, `intent/BACKLOG.md`, `frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js` e `tests/integration/test_fullstack_e2e.py` (6 arquivos); contra `release/hierarquia-ata-ui` (#82, `3581989f`): os mesmos 6 mais `CHANGELOG.md` (7 arquivos). Os conflitos de código existem porque a Onda 2 alterou as mesmas áreas de UI (`#38`, `#42`, `#44`, `#45`, `#47`); a resolução exige reconciliação semântica (preservar o card `no_speech_detected` da Onda 1 em `views.js`, escolher uma única implementação para os blocos sobrepostos) e nova rodada completa de testes.
6. **CI não roda nesta base sandbox:** `.github/workflows/ci.yml` permanece inalterado e monitora apenas `sandbox/mvp-cras-atas`; a evidência desta entrega é a bateria local sobre `f7eac9ce`. Incluir `main` nos gatilhos `push` e `pull_request` durante a promoção humana no G5.

### Procedimento de Rollback (`v0.2.3-acesso-mobile`)

- **Antes do G5:** nenhuma ação; manter `main` intacta (`e43f12bd`) e não mergear o PR de promoção.
- **Após merge deste pacote na sandbox:** o rollback deste PR é só documental; não altera código nem dados.
- **Reversão do código da feature para o baseline `v0.2.0-cohere-asr` (`a3c1fb61`)**, testada em worktree descartável com `exit 0` em todos os passos (o diff de `backend/`, `frontend/`, `scripts/`, `tests/`, `pyproject.toml`, `uv.lock` e `.env.example` contra `a3c1fb61` fica vazio; documentos e `intent/` permanecem no histórico):
  ```powershell
  git revert -m 1 --no-commit f7eac9ceb5a1fc6f5df25878959548b787839eca
  git revert -m 1 --no-commit 9f21978f
  git revert -m 1 --no-commit 4f6d8d78
  git revert -m 1 --no-commit 81e27c6b
  git revert -m 1 --no-commit a1b0aac8
  git revert -m 1 --no-commit ac4f4b17
  git revert -m 1 --no-commit c12a9dfe
  git revert -m 1 --no-commit 5f49b9d8
  git commit -m "revert: rollback acesso-mobile"
  ```
  Se a promoção à `main` usar um único merge commit, `git revert -m 1 <SHA_DO_MERGE_DE_PROMOCAO> --no-edit` também retorna à árvore anterior.
- **Rollback local no Windows 11 e no celular:**
  1. Encerrar o servidor (`Ctrl+C`) e desligar somente o compartilhamento do Cras Atas no Tailscale:
     ```powershell
     tailscale serve --https=443 --set-path=/ off
     ```
     *(Não usar o reset global do Tailscale Serve, que apaga outros compartilhamentos do PC.)*
  2. Se configurou `CRAS_CORS_ORIGINS` no `.env` local, removê-lo ou deixá-lo vazio (`CRAS_CORS_ORIGINS=`); se quiser remover o token local, apagar `CRAS_ACCESS_TOKEN` do `.env`.
  3. No celular, tocar em `"Usar mesma origem (padrão)"` no diálogo `"Conexão com o PC"` (ou limpar os dados do site) para descartar `localStorage["cras_api_base"]`.
  4. **Cache do Service Worker:** não há rollback isolado de cache testado em navegador real. Se o cache já tiver sido elevado para `v4` na integração, não volte o nome apenas para `v3` sem novo bump: clientes com o App Shell anterior podem continuar no cache antigo; publique um bump novo e valide em aparelho.

### Checklist de Promoção Humana — Gate G5 (`@afcc2000`)

- [ ] Aprovar e mergear, nesta ordem, o **MVP** ([PR #16](https://github.com/afcc2000/cras-atas/pull/16), único PR atual com base `main`) e o **Cohere** (merge do pacote [PR #49](https://github.com/afcc2000/cras-atas/pull/49) na sandbox e novo PR `sandbox/cohere-transcribe-asr` → `main`); só depois abrir/mergear o PR `sandbox/acesso-mobile` → `main` desta entrega (o PR atual é apenas `release/acesso-mobile` → `sandbox/acesso-mobile`).
- [ ] Conferir a evidência da bateria local sobre `f7eac9ce`: `uv run --locked ruff check backend tests` limpo; `uv run --locked pytest -q` com `456 passed, 3 skipped`; `verify-frontend-static.ps1 -Stage all` com `58 checks` aprovados; `verify-hygiene.ps1` com `[PASS] Repository hygiene audit passed.`; `git diff --check` sem saída; `av=None` e `torch=None`.
- [ ] Validar em **celular físico** (Android e iPhone/Safari): instalar o ícone/PWA na tela inicial, gravar pelo microfone em HTTPS (Tailscale), conferir cookies de sessão no Safari/iOS, parear lendo o QR do terminal/PC, testar LAN real, Tailscale real e Firewall do Windows 11 no perfil Privado.
- [ ] Validar `tailscale serve --https=443 --set-path=/ off` em ambiente real (compartilhamentos de outros apps preservados) antes de tratar o comando como procedimento operacional.
- [ ] Se integrar com `hierarquia-ata-ui`/`ata-confiavel`, resolver os conflitos listados nos riscos (documentos e 4 arquivos de código), preservar o card `no_speech_detected` em `views.js`, elevar `CACHE_NAME` para `cras-atas-shell-v4` e reexecutar a bateria completa (inclusive `ml_e2e` se tocar o pipeline).
- [ ] Pós-merge em `main`: incluir `main` nos gatilhos `push` e `pull_request` de `.github/workflows/ci.yml` e decidir sobre tags/releases oficiais (`v0.2.3`).
- [ ] Tratar os Nits em PRs próprios, fora deste pacote: resposta `401` no ramo `quiet` de `ensurePaired` (`frontend/js/app.js`) e comentário `"sem token"` em `scripts/start-local.ps1:6`.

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
     tailscale serve --https=443 --set-path=/ off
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
