# Spec: Cras Atas — MVP de Reuniões Presenciais em PT-BR com Diarização Open-Source e Geração de Atas (`mvp-cras-atas`)

- **Autor:** Arquiteto (squad SDLC)
- **Issue:** [#1](https://github.com/afcc2000/cras-atas/issues/1)
- **Intent aprovado (G1):** [`intent/mvp-cras-atas/intent.md`](./intent.md) (mergeado em `sandbox/mvp-cras-atas` · SHA `dbe8044338d4b39aadaf7bea97372daff261d87f`)
- **Branch-base isolada:** `sandbox/mvp-cras-atas` *(substitui `main` em G1–G4; trava humana absoluta em `main` e G5)*
- **Repositório público:** `afcc2000/cras-atas` *(zero segredos, credenciais, IPs/hosts privados ou dados reais versionados)*
- **Gate:** G2 (Design / Spec) · **Status:** em revisão

---

## Requisitos funcionais

Todos os requisitos `RF-01`..`RF-10` do [`intent.md`](./intent.md) estão rastreados abaixo, mapeados aos critérios de sucesso `CA-01`..`CA-06` e aos respectivos componentes técnicos.

| ID | Requisito especificado | Rastreabilidade (`intent.md`) | Critérios de sucesso |
| --- | --- | --- | --- |
| **RF-01** | **Aviso prévio de gravação (consentimento presencial):** Antes de solicitar `navigator.mediaDevices.getUserMedia({ audio: true })`, a UI exibe um modal/cartão explícito de confirmação com checkbox obrigatório declarando que todos os presentes foram avisados sobre a gravação da reunião. O botão "Iniciar gravação" só é habilitado após o aceite; o carimbo de consentimento (`consent_confirmed_at`) é registrado nos metadados locais da reunião. | *RF-01 — Aviso prévio de gravação*; *Usuários — Participantes presentes*. | CA-01, CA-06 |
| **RF-02** | **Gravação presencial pelo celular:** Captura de áudio via `MediaRecorder` (`audio/webm;codecs=opus` no Android/Chrome e fallback automático `audio/mp4` no iOS Safari) com controles de **Iniciar**, **Pausar/Retomar** e **Encerrar**, cronômetro em tempo real (`HH:MM:SS`), indicador inequívoco de gravação ativa (ponto carmim funcional + `aria-live`), **Screen Wake Lock API** (`navigator.wakeLock`) quando suportado, e proteção contra descarte acidental (`beforeunload` + diálogo de confirmação antes de descartar gravação ativa). Ao encerrar, envia o blob ao backend via `POST /api/v1/meetings` com botão de retry local caso falhe a rede. | *RF-02 — Gravação presencial pelo celular*; *RNF-03*. | CA-01, CA-05 |
| **RF-03** | **Importação/envio de arquivo de áudio:** Permite enviar arquivos gravados externamente no smartphone nos formatos `.m4a`, `.mp3`, `.wav`, `.webm` e `.ogg` (limite configurável padrão `250 MB` / ~3h em áudio comprimido), validados por extensão, probe rápido e decodificação via **`imageio-ffmpeg`** (binário FFmpeg estático em wheel PyPI, sem `ffmpeg.exe` externo nem `PyAV`), entrando exatamente no mesmo pipeline de transcrição diarizada e geração de ata. | *RF-03 — Importação/envio de arquivo de áudio*. | CA-01, CA-02 |
| **RF-04** | **Acompanhamento de etapas e resiliência:** Cada reunião percorre uma máquina de estados persistida em SQLite: `received` → `decoding` → `transcribing` → `diarizing` → `generating_minutes` → `completed` (ou `failed` com `error_code` e `error_message` legíveis). O frontend acompanha em tempo real via polling leve (`GET /api/v1/meetings/{id}/status` a cada 2s enquanto ativo) ou SSE. O áudio bruto permanece preservado em disco até exclusão explícita, permitindo acionar `POST /api/v1/meetings/{id}/reprocess` sem perder o áudio em caso de falha transitória ou reinício do PC. Jobs interrompidos em estado ativo ao reiniciar o backend são marcados como `failed` (`error_code: "server_restarted"`) prontos para reprocessamento com um toque. | *RF-04 — Acompanhamento de etapas e resiliência*. | CA-01 |
| **RF-05** | **Transcrição em PT-BR com diarização open-source:** Pipeline 100% local e open-source sem `PyAV`, sem CUDA e sem token HuggingFace fechado ([ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md)): (1) decodificação para PCM 16 kHz mono float32 via `imageio-ffmpeg` (`subprocess` com `shell=False`); (2) ASR PT-BR com `faster-whisper` (CTranslate2, `device="cpu"`, `compute_type="int8"`, `language="pt"`, `vad_filter=True`, `word_timestamps=True`, desacoplado de `PyAV` via adaptador `faster_whisper.audio`); (3) diarização com `sherpa-onnx` (`OfflineSpeakerDiarization` usando `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx` + `nemo_en_titanet_small.onnx` obtidos de GitHub Releases públicos); (4) alinhamento temporal determinístico gerando segmentos ordenados com `start_sec`, `end_sec`, `speaker_key` (`SPEAKER_01`, ...) e rótulo inicial legível (`Falante 1`, `Falante 2`, ...). | *RF-05 — Transcrição em PT-BR com diarização open-source*; *RNF-01*. | CA-02 |
| **RF-06** | **Renomeação e mapeamento global de participantes:** Permite renomear qualquer falante (`PATCH /api/v1/meetings/{id}/speakers`) atualizando `display_name` (ex.: `Falante 1` → `André`) em uma transação SQLite. A mudança propaga imediatamente para 100% dos segmentos exibidos na transcrição e para todas as menções estruturadas na ata (participantes, decisões e responsáveis de ações), mantendo persistência após recarregar o app. | *RF-06 — Renomeação e mapeamento de participantes*. | CA-03 |
| **RF-07** | **Geração de ata estruturada em PT-BR:** Produz automaticamente a ata contendo as 5 seções obrigatórias ([ADR-0003](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md)): (1) Cabeçalho (título, data/hora, duração); (2) Participantes (com nomes atuais); (3) Resumo executivo; (4) Principais tópicos discutidos e decisões tomadas; (5) Ações / próximos passos (descrição, responsável citado ou `"A definir"`, prazo/contexto quando mencionado). Quando uma categoria não aparecer na transcrição, declara literalmente **`"Nenhuma registrada na transcrição"`**, com ancoragem em `evidence_segment_ids` (zero fatos inventados). | *RF-07 — Geração de ata de reunião estruturada*; *RNF-07*. | CA-04 |
| **RF-08** | **Revisão e edição da ata:** Permite editar título da reunião, lista de participantes, resumo, tópicos/decisões e itens de ação (`PATCH /api/v1/meetings/{id}/minutes`), preservando `is_edited = true` e `updated_at` localmente. Permite também regenerar a ata a partir da transcrição (`POST /api/v1/meetings/{id}/minutes/regenerate`) com confirmação prévia se houver edições manuais. | *RF-08 — Revisão e edição da ata*. | CA-04 |
| **RF-09** | **Exportação e compartilhamento:** Permite (a) **Copiar** texto formatado para a área de transferência (`navigator.clipboard.writeText` com fallback); (b) **Compartilhar** via Web Share API (`navigator.share`) no celular quando disponível; (c) **Baixar Markdown** (`.md`) limpo (`GET /api/v1/meetings/{id}/export?format=markdown&include_transcript=true|false`); e (d) **Imprimir / Salvar PDF** via folha `@media print` dedicada de alta legibilidade (`include_transcript` selecionável pelo usuário). | *RF-09 — Exportação e compartilhamento*. | CA-04 |
| **RF-10** | **Histórico local e exclusão definitiva (LGPD):** Lista reuniões armazenadas localmente (`GET /api/v1/meetings?q=...`) com busca por título e data, abertura de reuniões anteriores e **exclusão definitiva** (`DELETE /api/v1/meetings/{id}` com confirmação explícita). A exclusão cancela job ativo (se houver), remove a pasta física `./data/audio/<id>/`, remove todos os registros relacionados em SQLite (`ON DELETE CASCADE` + `PRAGMA secure_delete = ON`) e limpa qualquer estado da reunião no cliente. | *RF-10 — Histórico local e exclusão definitiva*; *RNF-06*. | CA-06 |

---

## Requisitos não funcionais

### Desempenho e Hardware Local (`RNF-01`)
- **Hardware alvo:** Windows 11 x64, Intel Core Ultra 9 288V (Lunar Lake), 32 GB RAM, Intel Arc 140V integrada, **sem GPU NVIDIA / sem CUDA**.
- **Orçamento de recursos e metas de latência em CPU (`int8`):**
  - `faster-whisper-small` (`compute_type="int8"`, `cpu_threads` configurável, padrão `min(8, os.cpu_count())`): ~244 MB em disco, ~500 MB RAM em inferência; velocidade esperada **~4×–6× tempo real** (reunião de 30 min em ~5–8 min; áudio de teste de 1 min em ~10–15 s).
  - Opções configuráveis via `.env` local: `tiny` (~75 MB, para testes/CI ultrarrápidos), `medium` (~769 MB) e `large-v3-turbo` (~809 MB, ~2 GB RAM, ~1,5×–3× tempo real em CPU int8) — todas confortáveis nos 32 GB de RAM.
  - `sherpa-onnx` (`pyannote-segmentation-3.0` int8 ~1,5 MB + `nemo_en_titanet_small.onnx` ~40 MB): < 500 MB RAM; velocidade esperada **~20×–40× tempo real** (30 min em < 1 min).
  - **Concorrência controlada:** fila local serializada (`1` job de ML por vez por padrão via `ThreadPoolExecutor(max_workers=1)`) para evitar contenção de CPU/RAM enquanto o backend HTTP continua responsivo (`< 100 ms` em `/health`, listagem e edição de reuniões).
- **Decodificação sem `ffmpeg.exe` externo e compatível com Smart App Control:** `imageio-ffmpeg` fornece um binário FFmpeg estático no wheel PyPI (testado empiricamente sob Smart App Control `VerifiedAndReputablePolicyState=1` no Windows 11, com suporte opcional a override via `IMAGEIO_FFMPEG_EXE`), eliminando `PyAV` (bloqueado por política de Controle de Aplicativo) e instalação manual de `ffmpeg`.

### Conectividade Celular ↔ PC Local (`RNF-02`)
- **Modo primário (HTTPS seguro):** backend ouve em `127.0.0.1:8420`; `tailscale serve --bg 8420` (aproveitando `C:\Program Files\Tailscale\tailscale.exe` v1.104.7 já instalado na máquina) provê certificado TLS válido `https://<host>.<tailnet>.ts.net` — satisfazendo **Contexto Seguro** para `getUserMedia`, PWA Service Worker e Screen Wake Lock tanto na mesma rede quanto em 4G/5G fora do escritório ([ADR-0004](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md)).
- **Modo fallback (LAN sem Tailscale):** se iniciado explicitamente com `CRAS_BIND_HOST=0.0.0.0`, o app detecta `!window.isSecureContext`, informa claramente que o microfone direto exige HTTPS (via Tailscale Serve) e destaca o fluxo de **Importar arquivo de áudio (`RF-03`)**, que continua operacional.
- **Diagnóstico de saúde:** o frontend consulta `GET /api/v1/health` na abertura e ao retomar visibilidade (`visibilitychange`), exibindo status claro (*Conectado ao PC local* / *Backend local indisponível* + orientação acionável).
- **Upload de arquivos grandes:** envio por streaming em chunks no FastAPI (`UploadFile` gravado incrementalmente em disco com limite configurável `CRAS_MAX_UPLOAD_MB=250`), evitando carregar arquivos inteiros em RAM.

### PWA Mobile e Prontidão Google Play Store (`RNF-03`)
- **Mobile-first (`360px`–`430px`):** zero rolagem horizontal (`scrollWidth <= innerWidth`), alvos de toque ≥ `44×44px` (`56px` nas ações primárias de gravação), navegação inferior/topo enxuta para operação com uma mão sobre a mesa.
- **PWA instalável:** `manifest.webmanifest` válido (`display: "standalone"`, `orientation: "portrait"`, `start_url: "/"`, `theme_color: "#07080A"`, `background_color: "#07080A"`, ícones `192×192`, `512×512` e `maskable`), Service Worker (`sw.js`) cacheando **somente** o App Shell estático.
- **Prontidão TWA / Google Play Store:**
  - Fluxo transparente de permissão de microfone precedido de aviso explícito (`RF-01`);
  - Tela/seção **Privacidade e Dados Locais** acessível dentro do app (alinhada ao formulário *Data Safety* do Play Console);
  - Controle completo de exclusão definitiva pelo usuário (`RF-10`);
  - Endpoint/arquivo estático opcional `/.well-known/assetlinks.json` suportado a partir de configuração local fora do Git quando o empacotamento TWA (Bubblewrap) ocorrer pós-MVP.

### Segurança, Privacidade e LGPD (`RNF-06`)
- **Classificação de dados:** voz humana e conteúdo de reuniões presenciais são **dados pessoais** (e potencialmente biométricos/confidenciais sob a LGPD).
- **Zero vazamento em repositório público:**
  - `.gitignore` estrito desde o primeiro commit de código bloqueando `data/`, `.env`, `.env.*` (exceto `.env.example`), `*.sqlite*`, `*.db`, `*.wav`, `*.mp3`, `*.m4a`, `*.webm`, `*.ogg`, `*.onnx`, `.venv/`, `.tools/`, `logs/`.
  - Zero chaves, tokens, IPs privados, nomes de tailnet ou áudios reais versionados; testes usam exclusivamente áudio sintético rotulado.
- **Isolamento de acesso ao backend local:**
  - Loopback puro (`127.0.0.1:8420`) por padrão.
  - Ao expor além de loopback (Tailscale Serve ou LAN), `scripts/start-local.ps1` gera automaticamente um token criptográfico `CRAS_ACCESS_TOKEN` (32 bytes hex, salvo só no `.env` ignorado) e exibe a URL/código de pareamento único no terminal. O cliente troca o código via `POST /api/v1/auth/pair` recebendo cookie `HttpOnly; SameSite=Strict` (`Secure` em HTTPS) ou envia `X-Cras-Token`. Todas as rotas `/api/v1/*` (exceto `/api/v1/health` e `/api/v1/auth/pair`) exigem o token quando `CRAS_ACCESS_TOKEN` estiver definido.
- **Anti-XSS e segurança de arquivos:**
  - Frontend renderiza 100% da transcrição, nomes de falantes e atas via DOM API segura (`createElement` + `textContent`; **proibido `innerHTML` com conteúdo de usuário/modelo**).
  - Uploads recebem UUID v4 gerado no servidor (`<uuid>.<ext_allowlist>`), nunca usando o nome original do arquivo no sistema de arquivos (anti path traversal); validação de extensão + probe real de decodificação por `imageio-ffmpeg` (`shell=False`, sem interpolação de shell) antes de aceitar o job.
  - Service Worker **nunca** armazena respostas de `/api/v1/*` ou arquivos de áudio/ata no Cache Storage (garante que exclusão LGPD não deixe cópia órfã no celular).
  - SQLite configurado com `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = WAL` e `PRAGMA secure_delete = ON` (sobrescreve páginas apagadas com zeros).
  - Logs estruturados (`JSON`) **nunca** imprimem conteúdo de transcrições, atas, nomes de participantes nem `CRAS_ACCESS_TOKEN`.

### Padrão Visual Cras (`RNF-04`) e Acessibilidade WCAG 2.2 AA (`RNF-05`)
- **Tokens oficiais Cras (*"O Amanhecer do Corvo"*):**
  - Paleta fria quase monocromática: Preto Corvo `#07080A`, Gelo suave `#E4E8EB`, Branco Gelo `#F2F5F7`, tinta corpo `#2A2F34`, tinta secundária sobre claro `#43494F` (≥ 7,3:1), tinta secundária sobre escuro `#BFC6CC` (≥ 11,5:1), bordas `rgba(15,17,19,0.16)` e `rgba(242,245,247,0.18)`.
  - Acento cromático estritamente funcional (gravação ativa / erro): `#9E2F1B` sobre claro (6,2:1–7,0:1) e `#E86A54` sobre `#07080A` (6,8:1). Proibidos neutros quentes (`#EDE8DD`, `#F3EEE4`, creme/bege/areia), gradientes de IA, glassmorphism decorativo e ícones de robô.
  - Tipografia: `Cinzel Decorative 400` exclusiva na marca (`cras.atas` / `cras`), `Cormorant Garamond 500` (com itálico real) exclusiva em `H1`/`H2` ≥ 20px (máx. 3 linhas), `Roboto Flex 300–500` em todo corpo, transcrição, ata, botões, formulários e `H3`.
  - Progressão *Dawn Rule*: topo/barra e área de captação silenciosa em `#07080A` → área principal (gravação/lista/transcrição) em `#E4E8EB` → entrega/ata pronta e rodapé em `#F2F5F7`.
  - *Flat-By-Default Rule* e *No-Eyebrow Rule*: superfícies planas com fios `1px`, sem kickers minúsculos em caixa alta com tracking largo; relevo em repouso reservado exclusivamente à superfície primária de captura (`.capture-tile`).
- **Acessibilidade WCAG 2.2 AA:**
  - Contraste ≥ 4,5:1 em todo texto e controle (meta prática ≥ 7:1 nos textos secundários via `#43494F` / `#BFC6CC`);
  - Navegação completa por teclado (`Tab`, `Shift+Tab`, `Enter`, `Escape` em modais), skip link `#conteudo`, `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`;
  - Estados `aria-live="polite"`, `aria-pressed`, `aria-busy`, `role="dialog"` + `aria-modal="true"` (com trap de foco) no aviso de gravação e confirmação de exclusão;
  - Respeito integral a `@media (prefers-reduced-motion: reduce)` (zera transições, pulso de gravação vira indicador estático inequívoco com rótulo textual `"Gravando"`).

### Fidelidade Factual (`RNF-07`) e Observabilidade
- **Anti-alucinação por arquitetura:** toda decisão e ação gerada na ata carrega `evidence_segment_ids` apontando para segmentos reais da transcrição; categorias ausentes recebem literalmente `"Nenhuma registrada na transcrição"` ([ADR-0003](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md)).
- **Observabilidade local:** logs estruturados JSON em `stdout` e `./data/logs/app.log` (rotacionado, ignorado pelo Git) registrando `event`, `meeting_id`, `stage`, `duration_ms`, `model`, `status` e `error_code` — **sem jamais logar texto falado, nomes reais ou segredos**. Endpoint `GET /api/v1/health` reporta prontidão dos modelos, provedor de ata ativo, espaço livre em disco e status da fila.

---

## Design

### Arquitetura geral (componentes e fluxo)

```mermaid
flowchart LR
    subgraph Mobile["Celular (Android / iOS — Browser / PWA / futuro TWA)"]
        UI["PWA Mobile-First (HTML5 + CSS Cras + Vanilla JS)"]
        REC["MediaRecorder + Wake Lock"]
        SW["Service Worker (somente App Shell)"]
    end

    subgraph Tunnel["Transporte Seguro"]
        TS["Tailscale Serve (HTTPS *.ts.net · TLS + WireGuard)"]
    end

    subgraph PC["PC Local Windows 11 (Intel Core Ultra 9 · 32 GB RAM · sem CUDA)"]
        API["FastAPI + Uvicorn (127.0.0.1:8420 · mesma origem)"]
        AUTH["Middleware Token Pareamento (opcional fora de loopback)"]
        Q["Worker Fila Serializada (1 job ML/vez)"]
        DEC["imageio-ffmpeg (FFmpeg estático -> 16kHz mono float32)"]
        ASR["faster-whisper (CTranslate2 CPU int8 · PT-BR)"]
        DIA["sherpa-onnx (pyannote-seg int8 + TitaNet-Small ONNX)"]
        ALN["Alinhador Temporal ASR <-> Diarização"]
        MIN["Motor de Ata (local_extractive padrão | LLM opcional)"]
        DB[("SQLite WAL + secure_delete=ON (./data/db)")]
        FS[("Áudio + Modelos (./data/audio, ./data/models)")]
    end

    UI --> REC
    UI --> SW
    UI -- "HTTPS + X-Cras-Token/Cookie" --> TS --> API
    API --> AUTH --> DB
    API --> FS
    API --> Q --> DEC
    DEC --> ASR --> ALN
    DEC --> DIA --> ALN
    ALN --> MIN --> DB
```

### Layout de diretórios do repositório (planejado para G3/G4)

```text
cras-atas/
├── .github/workflows/ci.yml        # CI automatizado (uv + pytest + ruff + higiene repo)
├── .env.example                    # Modelo público de variáveis (ZERO segredos)
├── .gitignore                      # Bloqueio estrito de data/, .env, áudios, modelos, .venv
├── pyproject.toml                  # Dependências Python gerenciadas por uv
├── uv.lock                         # Lockfile determinístico
├── backend/
│   └── cras_atas/
│       ├── main.py                 # App FastAPI, montagem de StaticFiles e middlewares
│       ├── config.py               # Settings Pydantic (env vars + defaults seguros)
│       ├── auth.py                 # Pareamento local e validação de token
│       ├── db.py                   # SQLite WAL, secure_delete=ON e migrações leves
│       ├── schemas.py              # Contratos Pydantic (API + Ata + Validação)
│       ├── services/
│       │   ├── audio.py            # Validação de upload + decodificação imageio-ffmpeg 16kHz mono
│       │   ├── asr.py              # Adaptador faster-whisper CPU int8 (PT-BR)
│       │   ├── diarization.py      # Adaptador sherpa-onnx (segmentação + embedding)
│       │   ├── alignment.py        # Alinhamento temporal determinístico + merge de turnos
│       │   ├── minutes.py          # Motor local_extractive + adaptador openai_compatible
│       │   ├── export.py           # Renderizador Markdown limpo e JSON estruturado
│       │   └── worker.py           # Orquestrador de fila e estados do job
│       └── routes/
│           ├── health.py           # GET /api/v1/health
│           ├── auth.py             # POST /api/v1/auth/pair, /logout
│           └── meetings.py         # CRUD reuniões, upload, status, speakers, minutes, export
├── frontend/
│   ├── index.html                  # Shell SPA/PWA mobile-first (Cras Design System)
│   ├── manifest.webmanifest        # Manifesto PWA instalável (pronto para TWA)
│   ├── sw.js                       # Service Worker (cache somente App Shell)
│   ├── icons/                      # Ícones SVG/PNG 192, 512 e maskable da marca
│   ├── css/
│   │   ├── tokens.css              # Tokens oficiais Cras + @font-face CrasALogo
│   │   ├── app.css                 # Layout mobile-first, Dawn Rule, WCAG 2.2 AA
│   │   └── print.css               # Folha @media print para exportar PDF limpo
│   └── js/
│       ├── app.js                  # Roteador hash/estado, diagnóstico de saúde e pareamento
│       ├── api.js                  # Cliente HTTP fetch com retry e tratamento de erros
│       ├── recorder.js             # Consentimento RF-01, MediaRecorder, Wake Lock, proteção
│       ├── views.js                # Renderização DOM segura (zero innerHTML)
│       └── export.js               # Cópia, Web Share API, download .md e print/PDF
├── scripts/
│   ├── bootstrap.ps1               # Instala uv + Python 3.12 + uv sync + download modelos
│   ├── download-models.ps1         # Baixa modelos sherpa-onnx/whisper para ./data/models
│   └── start-local.ps1             # Sobe backend 127.0.0.1:8420 (+ opção -ExposeTailscale)
├── tests/
│   ├── unit/                       # Testes rápidos (API, alinhamento, ata, LGPD, segurança)
│   ├── integration/                # Teste E2E real com áudio sintético PT-BR (>= 2 falantes)
│   └── fixtures/                   # Scripts geradores de áudio sintético (0 áudios reais)
└── data/                           # 100% IGNORADO PELO GIT (.gitignore)
    ├── db/cras_atas.sqlite3
    ├── audio/<meeting_id>/
    ├── models/
    └── logs/
```

### Contratos de API REST (`/api/v1`)

Todas as respostas usam `application/json; charset=utf-8` (exceto download de exportação em `text/markdown`). Erros seguem formato padronizado `{ "error": { "code": "...", "message": "..." } }`.

| Método e Rota | Finalidade | Entrada principal | Saída / Status |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Diagnóstico de conexão, prontidão de modelos e configuração pública (sem segredos) | — | `200` `{ status, version, auth_required, asr_model, diarization_ready, minutes_provider, external_llm_active, queue_depth, disk_free_mb }` |
| `POST /api/v1/auth/pair` | Pareamento do celular com token local (quando `CRAS_ACCESS_TOKEN` ativo) | `{ "token": "..." }` | `200` define cookie `HttpOnly; SameSite=Strict` (`401` se inválido) |
| `POST /api/v1/meetings` | Cria reunião e recebe áudio (gravação ou upload `RF-02`/`RF-03`) | `multipart/form-data`: `audio` (file), `title` (opt), `consent_confirmed` (`true` obrigatório em gravação), `source_type` (`"recording" \| "upload"`), `expected_speakers` (int opt) | `201` `{ id, status: "received", ... }` (enfileira job automaticamente) |
| `GET /api/v1/meetings` | Lista histórico local (`RF-10`) | Query: `q` (busca por título/data), `limit`, `offset` | `200` `{ items: [...], total }` |
| `GET /api/v1/meetings/{id}` | Retorna detalhes completos: metadados, status, falantes, transcrição diarizada e ata | — | `200` `{ meeting, speakers, segments, minutes }` (`404` se inexistente) |
| `GET /api/v1/meetings/{id}/status` | Polling leve de progresso (`RF-04`) | — | `200` `{ id, status, progress_pct, stage_label, error_code, error_message, updated_at }` |
| `POST /api/v1/meetings/{id}/reprocess` | Reprocessa reunião mantendo o áudio bruto salvo (`RF-04`) | `{ "expected_speakers": null }` (opt) | `202` `{ id, status: "received" }` (`409` se já em processamento) |
| `PATCH /api/v1/meetings/{id}/speakers` | Renomeia um ou mais falantes com propagação global (`RF-06`) | `{ "speakers": [{ "speaker_key": "SPEAKER_01", "display_name": "André" }] }` | `200` `{ speakers, minutes }` (transcrição resolve via `speaker_key` e ata é atualizada atomicamente) |
| `PATCH /api/v1/meetings/{id}/minutes` | Salva edição manual de título e conteúdo da ata (`RF-08`) | `{ "title", "summary", "topics_and_decisions": [...], "action_items": [...] }` | `200` `{ meeting, minutes }` (`is_edited: true`) |
| `POST /api/v1/meetings/{id}/minutes/regenerate` | Regenera a ata a partir da transcrição diarizada existente | `{ "force": true }` | `200` `{ minutes }` |
| `GET /api/v1/meetings/{id}/export` | Exporta ata formatada (`RF-09`) | Query: `format=markdown\|json`, `include_transcript=true\|false` | `200` `text/markdown` (ou JSON) com `Content-Disposition` |
| `DELETE /api/v1/meetings/{id}` | Exclusão definitiva LGPD (`RF-10` / `CA-06`) | — | `204 No Content` (apaga áudio físico + cascata SQLite + `secure_delete`) |

### Modelo de dados local (SQLite — `./data/db/cras_atas.sqlite3`)

```mermaid
erDiagram
    MEETINGS ||--o{ SPEAKERS : "possui"
    MEETINGS ||--o{ SEGMENTS : "contém"
    MEETINGS ||--o| MINUTES : "gera"
    MEETINGS ||--o{ PROCESSING_JOBS : "executa"

    MEETINGS {
        TEXT id PK "UUID v4"
        TEXT title "Título editável"
        TEXT source_type "recording | upload"
        TEXT audio_path "Caminho relativo em data/audio/<id>/"
        TEXT audio_mime
        INTEGER audio_bytes
        REAL duration_sec
        TEXT consent_confirmed_at "ISO-8601 (obrigatório em recording)"
        TEXT status "received|decoding|transcribing|diarizing|generating_minutes|completed|failed"
        INTEGER progress_pct "0..100"
        TEXT error_code
        TEXT error_message
        TEXT created_at "ISO-8601"
        TEXT updated_at "ISO-8601"
    }

    SPEAKERS {
        TEXT id PK "UUID v4"
        TEXT meeting_id FK "ON DELETE CASCADE"
        TEXT speaker_key "SPEAKER_01, SPEAKER_02..."
        TEXT default_label "Falante 1, Falante 2..."
        TEXT display_name "Nome renomeado (inicialmente igual default_label)"
        INTEGER segment_count
        REAL talk_time_sec
    }

    SEGMENTS {
        TEXT id PK "UUID v4"
        TEXT meeting_id FK "ON DELETE CASCADE"
        INTEGER seq_index "Ordem cronológica 0..N"
        REAL start_sec
        REAL end_sec
        TEXT speaker_key "FK lógica para SPEAKERS.speaker_key"
        TEXT text "Texto transcrito PT-BR"
        REAL confidence "Opcional"
    }

    MINUTES {
        TEXT meeting_id PK,FK "ON DELETE CASCADE"
        TEXT provider "local_extractive | openai_compatible"
        TEXT summary "Resumo executivo"
        TEXT topics_decisions_json "Array JSON com {text, evidence_segment_ids} ou vazio"
        TEXT action_items_json "Array JSON com {action, owner_speaker_key, owner_label, due_context, evidence_segment_ids}"
        INTEGER is_edited "0 | 1"
        TEXT updated_at "ISO-8601"
    }

    PROCESSING_JOBS {
        TEXT id PK "UUID v4"
        TEXT meeting_id FK "ON DELETE CASCADE"
        TEXT status "queued|running|completed|failed|cancelled"
        TEXT asr_model
        TEXT diarization_model
        INTEGER duration_ms
        TEXT started_at
        TEXT finished_at
    }
```

**Propagação automática na renomeação (`RF-06` / `CA-03`):**
- Os `SEGMENTS` referenciam `speaker_key` (não duplicam o nome em texto livre), portanto a transcrição reflete instantaneamente o novo `display_name` via join/mapa de `SPEAKERS`.
- Na tabela `MINUTES`, cada item de `action_items_json` guarda `owner_speaker_key` (quando o responsável corresponde a um falante identificado) e `owner_label`; ao chamar `PATCH /api/v1/meetings/{id}/speakers`, o backend atualiza `SPEAKERS.display_name` e ressincroniza na mesma transação `owner_label` e referências de falante em `MINUTES` (preservando edições manuais de texto livre).

### Fluxo de Bootstrap Windows 11 e Testes Automatizados

1. **Bootstrap zero-atrito (`scripts/bootstrap.ps1`):**
   - Verifica se `uv` está no PATH ou em `.tools/uv/uv.exe`; se ausente, instala via `winget install --id astral-sh.uv --accept-package-agreements --accept-source-agreements` (com fallback automático para download do binário oficial portátil Windows x64 em `.tools/uv/` sem exigir elevação de Administrador).
   - Executa `uv python install 3.12` (baixa runtime Python 3.12 isolado, contornando o alias falso `WindowsApps\python.exe`).
   - Executa `uv sync` criando `.venv` com wheels Windows x64 (`fastapi`, `uvicorn`, `faster-whisper`, `imageio-ffmpeg`, `sherpa-onnx`, `numpy`, `pydantic`, `pytest`, `httpx`, `ruff`, com `[tool.uv] exclude-dependencies = ["av"]`).
   - Executa `scripts/download-models.ps1` para baixar modelos públicos de `sherpa-onnx` (GitHub Releases) e pré-aquecer `faster-whisper` em `./data/models/` (com verificação SHA-256).
2. **Estratégia de testes reproduzíveis (local + CI GitHub Actions):**
   - **Testes unitários e de contrato (`uv run pytest tests/unit`):** rodam em `< 15s` sem precisar baixar modelos grandes — cobrem API REST, upload/validação, máquina de estados, renomeação global, motor `local_extractive` + guardrails anti-alucinação (`RNF-07`), exportação Markdown e exclusão física + SQLite (`CA-06`).
   - **Teste de integração real de ASR + Diarização (`uv run pytest tests/integration -m ml_e2e`):** gera um áudio WAV sintético PT-BR com 2 vozes distintas (usando gerador determinístico local — ex.: Windows `System.Speech` SAPI com 2 perfis/pitches distintos em PT-BR ou síntese formante/WAV controlada, **zero áudio real**), executa `faster-whisper` (`tiny`/`small` int8 CPU) + `sherpa-onnx` real em CPU e valida transcrição PT-BR + `>= 2` falantes distintos + timestamps ordenados + ata completa (`CA-02`).
   - **Auditoria de UI/PWA/Design/Higiene:** verificação estática automatizada (manifesto PWA, tokens Cras, zero `innerHTML`, zero cores proibidas, zero segredos/dados em `git ls-files`) + validação no `openbot_browser` em `390×844` e `1280×800`.

---

## Decisões e alternativas descartadas

Todas as decisões arquiteturais estruturantes foram formalizadas em ADRs em `Docs/adr/`:

1. **[ADR-0001 — Stack Backend Python 3.12 gerenciado por `uv` + PWA sem Node.js](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md):**
   - *Escolhido:* FastAPI + SQLite + `uv` portátil no Windows 11; frontend PWA em HTML5/CSS/Vanilla JS servido na mesma origem.
   - *Descartado:* .NET (máquina possui apenas Runtime sem SDK e ecossistema de ASR/diarização open-source é nativamente Python/ONNX); React/Vite/Node.js (exigiria instalar Node + bundler para um app enxuto de 1 tela principal + detalhe).
2. **[ADR-0002 — Pipeline ASR (`faster-whisper` CPU int8), Decodificação (`imageio-ffmpeg`) e Diarização (`sherpa-onnx` ONNX)](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md):**
   - *Escolhido:* `imageio-ffmpeg` (FFmpeg estático em wheel PyPI, validado sob Smart App Control, com `[tool.uv] exclude-dependencies = ["av"]`) + `faster-whisper` (CTranslate2 CPU `int8`, adaptador `faster_whisper.audio` sem `PyAV`) + `sherpa-onnx` (`pyannote-segmentation-3.0` int8 + `nemo_en_titanet_small.onnx` via GitHub Releases públicos).
   - *Descartado:* `PyAV` (`av==19.1.0` bloqueado por Smart App Control no Windows 11); `soundfile`/`miniaudio` (não decodificam `.m4a` nem `.webm`); `pyannote.audio` via HuggingFace Hub (exige conta/aceite manual/`HF_TOKEN` gated e instala PyTorch ~2,5 GB); `whisper.cpp` puro; APIs pagas por minuto (vedadas pelo `intent.md`).
3. **[ADR-0003 — Motor de Ata Extrativo Local (`local_extractive`) + Adaptador LLM Opcional](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md):**
   - *Escolhido:* extrator determinístico em PT-BR ancorado por `evidence_segment_ids` como padrão 100% offline e zero-alucinação, com adaptador opcional `openai_compatible` (Ollama local ou provedor externo via `.env` não versionado) protegido por validação Pydantic de evidências e fallback automático.
   - *Descartado:* exigir Ollama obrigatório na v1 (não está instalado e baixaria +4–5 GB adicionais só para gerar a ata); exigir API paga de nuvem (viola privacidade offline padrão).
4. **[ADR-0004 — Conectividade Segura Celular ↔ PC via `Tailscale Serve` + Pareamento Local](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md):**
   - *Escolhido:* `127.0.0.1:8420` + `tailscale serve --bg 8420` (HTTPS `*.ts.net` válido para `getUserMedia`, PWA e Wake Lock, funcionando inclusive em reuniões presenciais fora do Wi-Fi local) + token de pareamento gerado localmente no `.env`, com fallback LAN via upload de arquivo.
   - *Descartado:* HTTP puro em IP de LAN (bloqueia `getUserMedia` e Service Worker em Chrome Android/iOS Safari); certificado autoassinado `mkcert` (exige instalar CA raiz manualmente no smartphone); ngrok/Cloudflare Tunnel público (expõe endpoint privado na internet aberta).
5. **[ADR-0005 — Persistência Local SQLite (`WAL` + `secure_delete=ON`), Exclusão LGPD e Prontidão Play Store (TWA)](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md):**
   - *Escolhido:* SQLite em `./data/db/` + áudios em `./data/audio/` (100% no `.gitignore`), exclusão definitiva com remoção física + cascata + `secure_delete=ON`, Service Worker sem cache de dados de API e PWA pronto para TWA/Bubblewrap.
   - *Descartado:* armazenamento só em arquivos JSON planos (propenso a corrupção concorrente e sem integridade transacional na renomeação/exclusão); cachear reuniões no IndexedDB/Cache Storage do celular (conflitaria com garantia de exclusão definitiva no backend).

---

## Pontos de atenção

1. **Dependência operacional do `Tailscale Serve` (habilitação única na conta Tailscale):**
   - `tailscale.exe` v1.104.7 já está instalado na máquina, porém o uso de `tailscale serve` requer que **HTTPS Certificates** esteja habilitado no painel da tailnet do usuário e que o celular também esteja conectado à mesma tailnet.
   - *Mitigação:* `scripts/start-local.ps1` detecta se o Tailscale está logado/com Serve ativo e exibe instrução objetiva passo a passo caso precise ativar; além disso, o modo fallback de upload de arquivo (`RF-03`) e o uso local via `http://127.0.0.1:8420` (contexto seguro nativo para testes no próprio PC) funcionam imediatamente sem depender do Tailscale.
2. **Qualidade de diarização em sala presencial com um único microfone de smartphone:**
   - Salas com eco, falas simultâneas (*crosstalk*) ou participantes muito distantes do celular podem reduzir a precisão da clusterização automática de falantes (`num_clusters = -1`).
   - *Mitigação:* expor campo opcional *"Número aproximado de participantes"* na tela de gravação/upload e no reprocessamento (`expected_speakers`), calibrar `threshold` padrão (`0.55`) configurável via `.env`, e tornar a correção/renomeação de falantes (`RF-06`) imediata.
3. **Diferença de formato de gravação entre Android (WebM/Opus) e iOS Safari (MP4/AAC):**
   - `MediaRecorder` no iOS Safari não grava `audio/webm;codecs=opus` e utiliza `audio/mp4`.
   - *Mitigação:* `recorder.js` seleciona dinamicamente via `MediaRecorder.isTypeSupported(...)` a ordem `audio/webm;codecs=opus` → `audio/webm` → `audio/mp4` → default do navegador; no backend, `imageio-ffmpeg` decodifica ambos os containers transparentemente (`.webm` Opus e `.m4a`/`.mp4` AAC).
4. **Smart App Control do Windows 11 (`VerifiedAndReputablePolicyState=1`) em atualizações futuras de binários:**
   - O executável estático do `imageio-ffmpeg==0.8.2` (`ffmpeg-win-x86_64-v9.0.2.exe`) foi validado empiricamente neste host sob Smart App Control, mas não possui assinatura Authenticode própria (passa por reputação em nuvem da Microsoft).
   - *Mitigação:* manter `imageio-ffmpeg` e `faster-whisper` travados por SHA-256 em `uv.lock`, excluir `av` via `[tool.uv] exclude-dependencies = ["av"]` e manter suporte à variável de ambiente opcional `IMAGEIO_FFMPEG_EXE` para apontar a um `ffmpeg.exe` local caso necessário.
4. **Risco de bloqueio de tela em reuniões longas no iOS Safari / Android em background:**
   - Se o usuário bloquear manualmente a tela ou trocar de app durante gravação no navegador mobile, o sistema operacional pode suspender o `MediaRecorder`.
   - *Mitigação:* ativar Screen Wake Lock API durante gravação, exibir aviso claro na UI ("Mantenha esta tela aberta sobre a mesa durante a gravação; para reuniões longas com tela bloqueada, use o gravador nativo e importe o arquivo") e manter `RF-03` (importação de arquivo) em primeiro plano como fluxo equivalente.
5. **Requisito LGPD vs. provedor LLM externo opcional:**
   - Se no futuro `@afcc2000` configurar `CRAS_MINUTES_PROVIDER=openai_compatible` apontando para um host externo (fora de `127.0.0.1`), a transcrição textual sairá da máquina local.
   - *Mitigação (sem afrouxar LGPD):* o padrão de fábrica é **100% offline (`local_extractive`)**; provedores externos exigem configuração explícita no `.env` local + flag de opt-in `CRAS_ALLOW_EXTERNAL_LLM=true` e disparam um indicador transparente na UI informando que a síntese da ata está usando provedor externo.

---

## Perguntas abertas do intent

1. **Motor de geração da ata a partir da transcrição (offline vs híbrido opcional):**
   - **Status:** *Respondida na arquitetura; confirmação final de preferência de produto carregada adiante para `@afcc2000` até G5.*
   - **Decisão adotada na v1:** modo padrão **100% local e offline (`local_extractive`)** com fidelidade factual garantida por construção (`RNF-07`) e zero dependência de Ollama ou API paga; suporte opcional pronto para **Ollama local** ou provedor `openai_compatible` via `.env` não versionado (com opt-in explícito `CRAS_ALLOW_EXTERNAL_LLM=true` caso seja nuvem externa).
2. **Acesso celular ↔ PC local (contexto seguro para microfone):**
   - **Status:** *Respondida tecnicamente.*
   - **Decisão adotada na v1:** **`Tailscale Serve` (`https://<host>.<tailnet>.ts.net`)** aproveitando o Tailscale já instalado no PC local + token de pareamento leve no `.env` local (sem cadastro complexo de usuários), com fallback de rede local/upload de arquivo (`RF-03`).
3. **Evolução pós-MVP para Google Play Store (servidor próprio vs hospedado pela Cras):**
   - **Status:** *Carregada adiante (não bloqueante para v1; decisão de produto pós-MVP).*
   - **Preparação já contemplada no design:** o frontend isola a configuração de base URL em `frontend/js/api.js` (padrão mesma origem `""`, facilmente configurável na v2 para apontar a um servidor próprio do usuário ou futuro backend Cras), e todos os requisitos de UX/compliance Play Store (PWA instalável, tela de privacidade, aviso de microfone, exclusão definitiva e suporte a `assetlinks.json`) ficam atendidos na v1.

---

## Risco

**Classificação:** **`alto`** (`risk:high`)

**Justificativa (critérios de governança do processo):**
- **Dado pessoal (gatilho direto de risco alto):** o sistema capta, armazena e processa **áudios de voz humana e conteúdo confidencial de reuniões presenciais** (dados pessoais e potencialmente biométricos/sensíveis sob a LGPD).
- **Superfície de exposição em repositório público + acesso remoto:** o código vive em repositório público (`afcc2000/cras-atas`) e o backend local é acessado remotamente pelo celular via Tailscale/rede local, exigindo controles rigorosos contra vazamento acidental no Git (`.gitignore` estrito), autenticação leve de pareamento (`CRAS_ACCESS_TOKEN`), `PRAGMA secure_delete = ON`, zero cache de dados sensíveis no Service Worker e exclusão definitiva auditável (`RF-10` / `CA-06`).
- **Isolamento mitigador:** o risco de produção de cliente está controlado porque todo o ciclo G1–G4 ocorre na branch isolada `sandbox/mvp-cras-atas`, sem alterar `main` nem publicar na Play Store sem aprovação humana explícita no G5.

---

## Esforço

**Estimativa:** **`4`** *(escala 1–5 para cálculo do WSJF)*

**Justificativa:** MVP full-stack com pipeline real de ML em CPU sem CUDA (`imageio-ffmpeg` + `faster-whisper` + `sherpa-onnx` via bootstrap `uv` no Windows 11, sem `PyAV`), persistência transacional SQLite com exclusão definitiva LGPD, motor de ata anti-alucinação, conectividade segura Tailscale Serve + pareamento local, PWA mobile-first fiel ao Design System Cras + WCAG 2.2 AA e testes automatizados (unitários + integração com áudio sintético + CI).
*(Recálculo em `intent/BACKLOG.md`: `valor=5`, `urgência=4`, `redução de risco=4`, `esforço=4` → `WSJF = (5 + 4 + 4) / 4 = 3.25`.)*
