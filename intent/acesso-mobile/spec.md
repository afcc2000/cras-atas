# Especificação Técnica (G2): Prontidão para Uso Mobile — UI Responsiva, Conexões Celular ↔ PC e Guia de Acesso (`acesso-mobile`)

- **Slug:** `acesso-mobile`
- **Issue:** [#51](https://github.com/afcc2000/cras-atas/issues/51) (`Refs #38, #39, #40, #41, #42, #43, #44, #45, #47`)
- **Intent aprovado (G1):** [`intent/acesso-mobile/intent.md`](intent.md) (PR #53 mergeado em `sandbox/acesso-mobile` · SHA `01e82b00234cc0713ee0885de5426e6ee6083712`)
- **Branch base isolada:** `sandbox/acesso-mobile` (derivada de `v0.2.0` · `a3c1fb6120aefdc8997104e76b19ce79b3877891`; `main` preservada sob trava G5)
- **ADRs relacionados:** [ADR-0001](../../Docs/adr/0001-stack-backend-python-uv-e-pwa-sem-node.md), [ADR-0004](../../Docs/adr/0004-conectividade-tailscale-serve-e-pareamento-local.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md), **[ADR-0007](../../Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md)**, **[ADR-0008](../../Docs/adr/0008-arquitetura-ui-mobile-entregavel-primeiro.md)**
- **Data:** 2026-12-21 · **Autor:** Arquiteto (Gate G2)

---

## Requisitos funcionais

Cada requisito é rastreável ao [`intent.md`](intent.md), às issues de UI/UX e operação mobile e aos critérios de sucesso `CA-M01`..`CA-M05`.

| ID | Requisito | Origem / Rastreabilidade | Critério de verificação |
| --- | --- | --- | --- |
| **RF-M01** | **Acesso confiável via túnel HTTPS (`Tailscale Serve`) e via rede local (LAN):** O script `scripts/start-local.ps1` deve suportar os modos loopback (padrão), `-ExposeTailscale` (recomendado, HTTPS via MagicDNS, mantendo Uvicorn em `127.0.0.1`) e `-ExposeLan` (atalho claro equivalente a `-BindHost 0.0.0.0`, preservando retrocompatibilidade). Em contexto HTTP fora de loopback, a UI detecta `!window.isSecureContext`, exibe aviso preventivo explicando a exigência de HTTPS para microfone e destaca a importação de áudio em 1 toque. | `intent.md` RF-M01 · CA-M01, CA-M03 · ADR-0004, ADR-0007 | Subir nos 3 modos; em contexto HTTP não seguro, alerta aparece antes da tentativa de gravação e link leva ao botão `"Escolher arquivo de áudio"`. |
| **RF-M02** | **Base URL da API e CORS configuráveis com segurança:** O cliente web (`frontend/js/api.js`) deve resolver `API_BASE` com precedência `localStorage["cras_api_base"]` > `globalThis.CRAS_API_BASE` > `""` (mesma origem como padrão), oferecendo painel discreto `"Conexão com o PC"` (acessível pelo indicador de conexão e pela aba Privacidade) para configurar, testar (`/api/v1/health`) e restaurar a URL padrão. O backend (`config.py` + `main.py`) deve aceitar `CRAS_CORS_ORIGINS` (allowlist explícita separada por vírgula, default vazio), rejeitar curinga `*` e origens inválidas, e responder preflight `OPTIONS` e cabeçalhos CORS apenas para origens autorizadas. | `intent.md` RF-M02 · CA-M01 · ADR-0007 | Testes unitários validam parser/rejeição de `*`, preflight `OPTIONS` sem `401`, headers `Access-Control-Allow-Origin` + `Access-Control-Allow-Credentials: true` apenas para origem autorizada, e troca/reset de `API_BASE` na UI. |
| **RF-M03** | **Descoberta real de endereço e pareamento rápido no celular:** Ao iniciar com `-ExposeTailscale` ou `-ExposeLan`/`-BindHost 0.0.0.0`, `start-local.ps1` deve listar URL(s) reais alcançáveis pelo smartphone (MagicDNS HTTPS no modo Tailscale; IPs IPv4 ativos de Wi-Fi/Ethernet no modo LAN, filtrando loopback/APIPA/desconectadas — nunca apenas `0.0.0.0`), emitir um **ticket efêmero de pareamento de uso único** (HMAC-SHA256, TTL `300 s`) e renderizar um **QR code Unicode local no terminal** apontando para `<url>/#pair=<ticket>` (sem enviar nada à internet). No celular, `app.js` lê `#pair=`, limpa imediatamente o fragmento da barra de endereço (`history.replaceState`) e troca o ticket em `POST /api/v1/auth/pair` pelo cookie de sessão `HttpOnly`. Adicionalmente, `POST /api/v1/auth/pair-ticket` (loopback-only ou já autenticado) permite gerar novo QR/ticket sob demanda na tela do PC sem reiniciar o servidor. | `intent.md` RF-M03, Pergunta aberta 1 · CA-M01, CA-M03 · ADR-0007 | Ticket válido pareia 1 vez e gera cookie `HttpOnly`; reuso do mesmo ticket ou ticket expirado retorna `401`; URL final não contém `#pair=`; terminal exibe URL real + QR Unicode sem expor `CRAS_ACCESS_TOKEN` na URL. |
| **RF-M04** | **Estado offline/inacessível acionável sem reload (`#43`):** O cliente mantém estado explícito de conectividade (`checking` / `online` / `offline`). Quando `offline`, exibe banner claro junto às ações com botão **`"Tentar de novo"`** (e atalho `"Configurar conexão"`), desabilita (`disabled` + `aria-describedby`) todas as ações dependentes do servidor (`Nova gravação`, `Enviar arquivo`, `Reprocessar`, `Gerar ata novamente`, `Salvar nomes`, `Salvar ata`, `Excluir definitivamente`), preservando habilitada a ação local `"Salvar áudio no aparelho"` caso exista gravação pendente. Ao clicar `"Tentar de novo"` com o backend restabelecido, a UI revalida `/api/v1/health`, reabilita todas as ações e sincroniza a tela atual sem `location.reload()`. | `intent.md` RF-M04 · Issue #43 · CA-M02 | Com backend parado, 100% das ações servidor-dependentes ficam desabilitadas com explicação junto ao controle; religando e clicando `"Tentar de novo"`, tudo reativa sem recarregar a página. |
| **RF-M05** | **Entregável da ata no topo e compartilhamento mobile prioritário (`#38`, `#45`):** Na tela de reunião concluída, exibir primeiro (na ordem real do DOM e visual): (1) selo discreto `"Ata pronta"`, título e metadados compactos em linha única/grade enxuta (eliminando a duplicação do bloco `"Cabeçalho"` na leitura em tela, mantendo as 5 seções intactas na exportação e impressão); (2) barra de ações rápidas sticky/acessível sem rolagem com **`"Compartilhar"`** como ação primária (`.btn-primary`) no mobile (quando `navigator.share` existir ou em viewport mobile `<= 640px`), `"Copiar texto"` como secundária, `"Editar ata"` e **`"Baixar arquivo de texto"`** (substituindo o jargão `"Baixar .md"` em botões e mensagens de status) + `"Imprimir ou salvar PDF"`; (3) **Resumo executivo**, **Tópicos e decisões** e **Ações e próximos passos** imediatamente visíveis na primeira dobra (`390×844` e `360×800`); (4) conteúdo de apoio (**Participantes**, **Transcrição** e **Opções avançadas**) abaixo em abas/painéis colapsáveis acessíveis. | `intent.md` RF-M05 · Issues #38, #45 · CA-M04 · ADR-0008 | Em `390×844` e `360×800`, confirmação `"Ata pronta"`, resumo/decisões/ações e botão primário `"Compartilhar"` aparecem sem rolagem; zero rótulos com `.md`. |
| **RF-M06** | **Medidor de nível de áudio ao vivo e rebaixamento de ações destrutivas (`#39`, `#44`):** Durante gravação ativa, `MeetingRecorder` analisa o nível RMS do microfone via Web Audio API (`AnalyserNode`, degradação graciosa se indisponível) e exibe medidor visual em tempo real em `#captacao` com alerta textual acessível após `4 s` contínuos de silêncio/captação nula (`"Sem captação de áudio — verifique o microfone"`). Botões destrutivos perdem competição visual com ações primárias: (a) na gravação, `"Descartar"` fica rebaixado a estilo terciário/discreto separado abaixo de `"Encerrar e enviar"` (primário) e `"Pausar"` (secundário); (b) no Histórico, `"Excluir"` deixa de ser botão grande ao lado do título e vira ação terciária compacta/discreta afastada do link principal (mantendo alvo `44×44 px` e modal de confirmação); (c) na tela de Processamento, oferecer ação de retorno útil (`"Voltar ao histórico"`) enquanto `"Excluir definitivamente"` fica rebaixado e separado na base do card. | `intent.md` RF-M06 · Issues #39, #44 · CA-M04 · ADR-0008 | Sinal de áudio altera o medidor; silêncio por >=4s dispara aviso textual; nas 3 telas (gravação, histórico, processamento), ação destrutiva tem peso visual claramente inferior e está afastada da ação principal. |
| **RF-M07** | **Controles nativos traduzidos, foco visível em ambos os temas, alvos `>= 44 px` e edição sticky (`#40`, `#41`, `#47`):** (a) Substituir visualmente o `<input type="file">` nativo por botão estilizado Cras **`"Escolher arquivo de áudio"`** (`min-height: 56px`), área de estado em PT-BR (`"Nenhum arquivo escolhido"` ou `"<nome> · <tamanho>"`) e botões `"Trocar arquivo"` / `"Remover"` (`>= 44 px`), mantendo acessibilidade total por teclado; (b) Corrigir `:focus-visible` para usar contorno branco gelo (`#F2F5F7`) em toda região escura (`#07080A`, inclusive `.btn-primary` invertido!) e preto (`#0F1113`) em toda superfície clara (`#E4E8EB` / `#F2F5F7` / `dialog`); (c) Garantir área tocável contínua `>= 44×44 px` em todos os controles interativos, incluindo `.check-row` (checkbox + rótulo); (d) Na edição da ata (`minutesEditor`), fixar barra sticky inferior com `env(safe-area-inset-bottom)` contendo **`"Cancelar"`** e **`"Salvar ata"`** acessíveis sem rolar até o fim do formulário. | `intent.md` RF-M07 · Issues #40, #41, #47 · CA-M04 · ADR-0008 | Zero `"Choose File"` / `"No file chosen"` visíveis; foco computado com contraste `>= 15:1` nos dois fundos; todos os alvos interativos `>= 44 px`; durante edição de ata longa, `"Salvar ata"` e `"Cancelar"` permanecem visíveis no viewport. |
| **RF-M08** | **Guia passo a passo `"Como rodar e acessar do celular"`:** Criar guia dedicado `Docs/ACESSO-MOBILE.md` em PT-BR claro para não-técnicos, linkado diretamente no `README.md` e referenciado no painel de conexão/offline do app, cobrindo: (1) pré-requisitos e início no PC Windows 11; (2) modo recomendado com microfone habilitado (**HTTPS via Tailscale Serve** + QR code); (3) modo alternativo na mesma rede Wi-Fi (**LAN** via `-ExposeLan` + por que navegadores móveis bloqueiam microfone em HTTP e como importar gravação); (4) pareamento no celular (QR code e fallback manual) e instalação na tela inicial (PWA Android Chrome / iOS Safari); (5) diagnóstico rápido (mesmo Wi-Fi, perfil de rede Privada e liberação da porta TCP no Firewall do Windows 11, status do Tailscale, botão `"Tentar de novo"`). | `intent.md` RF-M08 · CA-M05 | Guia publicado, comandos conferidos contra `scripts/start-local.ps1`, e `scripts/verify-hygiene.ps1` retorna `exit 0` (zero IPs privados reais ou hostnames `.ts.net` hardcoded). |
| **RF-M09** | **Padrão seguro no diálogo de reprocessar (`#42` — incorporado pela resposta à Pergunta aberta 2):** No bloco `"Reprocessar com outro motor de transcrição"` em `frontend/js/views.js`, pré-selecionar sempre um motor já pronto no PC (`meeting.asr_provider` se `ready === true`, ou `faster_whisper` como fallback pronto — nunca pré-selecionar um motor com `ready === false` que dispara download de `~340 MB`). Quando o usuário escolher explicitamente um motor não baixado (`cohere_transcribe` com `ready === false`), exibir aviso claro de tamanho (`~340 MB`) e atualizar o rótulo do botão de confirmação para `"Baixar ~340 MB e reprocessar"`. | `intent.md` Pergunta aberta 2 · Issue #42 · ADR-0008 | Abrir `"Reprocessar"` e confirmar sem alterar o seletor nunca dispara download de modelo; selecionar motor não baixado exibe custo explícito no botão antes do clique. |

---

## Requisitos não funcionais

| Categoria | Requisito | Medida / Verificação |
| --- | --- | --- |
| **Desempenho mobile** | Zero bundler/framework pesado (preserva ADR-0001: HTML5 + CSS3 + Vanilla JS ESM). Medidor de áudio com amostragem throttled (`100–150 ms`), sem `requestAnimationFrame` contínuo quando não estiver gravando, e liberação garantida de `AudioContext` em `stop()`/`discard()`. | App Shell total `< 150 KB` sem dependências externas; 0 vazamento de `AudioContext` ou timers após encerrar gravação. |
| **Segurança (Auth, CORS, XSS)** | 1) `CRAS_ACCESS_TOKEN` nunca entra em URL, query string, QR code, `localStorage` ou logs. 2) Ticket efêmero `#pair=` tem assinatura HMAC-SHA256, TTL `300 s`, uso único (`nonce` revogado em memória após consumo), e é apagado imediatamente da barra de endereço (`history.replaceState`). 3) `CRAS_CORS_ORIGINS` rejeita `*` e origens malformadas (`fail-closed`); preflight `OPTIONS` nunca vaza dados. 4) Zero `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` ou `eval`. 5) `POST /api/v1/auth/pair-ticket` aceita somente loopback real (`127.0.0.1` / `::1` **sem** cabeçalhos `X-Forwarded-For` / `X-Forwarded-Host` / `Forwarded`) ou sessão já autenticada. | Testes unitários em `test_auth_and_config.py`, `test_health_and_auth_routes.py`, `test_frontend_static_and_contracts.py` + `scripts/verify-frontend-static.ps1 -Stage all`. |
| **LGPD e privacidade** | `Cache-Control: no-store` preservado em toda `/api/*`; Service Worker continua ignorando `/api/` e qualquer origem externa (zero cache de atas/áudios); `localStorage` guarda **apenas** a URL de conexão opcional (`cras_api_base`, nunca tokens, nunca atas, nunca nomes de participantes); `Docs/PRIVACY.md` atualizado para refletir ticket efêmero e CORS opt-in. Repositório público auditado por `scripts/verify-hygiene.ps1` (`exit 0`). | `scripts/verify-hygiene.ps1` exit 0; revisão de `sw.js` e `Docs/PRIVACY.md`; testes de logs confirmam redaction de `ticket` e `CRAS_ACCESS_TOKEN`. |
| **Observabilidade** | Logs estruturados JSON (`logging_utils.py`) registram apenas eventos e metadados não sensíveis (`pair_ticket_issued`, `pair_succeeded`, `pair_failed`, `cors_origin_configured_count`), com `ticket` e `token` cobertos pela redaction (nunca gravados em claro). Uvicorn continua com `--no-access-log`. | Teste de redaction valida ausência do ticket e do token em `app.log` e stdout. |
| **Responsividade, Marca Cras e WCAG 2.2 AA (`RNF-M01`)** | Zero rolagem horizontal (`scrollWidth <= innerWidth`) em `360×800`, `390×844`, `430×932` e `1280×800`, respeitando `env(safe-area-inset-*)` e abertura de teclado virtual (`100dvh`). Fidelidade integral a *"O Amanhecer do Corvo"*: `#07080A` / `#E4E8EB` / `#F2F5F7`, carmim `#9E2F1B` / `#E86A54` restrito a gravação ativa e falhas reais, sem gradientes/glassmorphism/cores quentes; `Cinzel Decorative` só na logo, `Cormorant Garamond` só em H1/H2, `Roboto Flex` em corpo/UI; contraste `>= 4.5:1` em texto e `>= 3:1` em foco/controles; ordem de foco igual à ordem visual (WCAG 2.4.3); alvos `>= 44×44 px` (primários `56 px`); `prefers-reduced-motion: reduce`. | `scripts/verify-frontend-static.ps1 -Stage all` + auditoria visual/DOM no `openbot_browser` em `360×800` e `390×844` + navegação por teclado. |
| **Compatibilidade Windows 11 + Smart App Control** | Zero novas dependências nativas/DLLs no `pyproject.toml`/`uv.lock`. QR code gerado em Python puro (módulo próprio enxuto ou biblioteca 100% pure-Python sem extensão C — preferencialmente implementação pure-Python sem adicionar pacote novo ou `segno` pure-Python validado no host; decisão recomendada: **zero nova dependência** usando encoder QR pure-Python mínimo em `backend/cras_atas/qr.py` ou `segno` se necessário — ver ADR-0007). | `uv run pytest tests/unit -v` sem novas DLLs; `importlib.util.find_spec("av") is None`. |

---

## Design

### 1. Arquitetura de conectividade celular ↔ PC local

```mermaid
flowchart LR
    subgraph PC["PC Windows 11 (local)"]
        START["scripts/start-local.ps1<br/>(-ExposeTailscale | -ExposeLan)"]
        TS["Tailscale Serve<br/>HTTPS *.ts.net (tailnet)"]
        UV["FastAPI / Uvicorn<br/>127.0.0.1:8420 (ou LAN)"]
        MW["Pilha ASGI:<br/>1. CORSMiddleware (opt-in)<br/>2. LocalTokenAuthMiddleware<br/>3. ApiNoStoreMiddleware"]
        STATIC["App Shell PWA<br/>(mesma origem)"]
        START -->|"QR Unicode<br/>#pair=ticket (5 min, 1x)"| PHONE
        START --> TS
        START --> UV
        TS -->|"TLS -> HTTP 127.0.0.1<br/>X-Forwarded-Proto: https"| UV
        UV --> MW
        MW --> STATIC
    end

    subgraph PHONE["Celular (Android Chrome / iOS Safari)"]
        PWA["PWA cras.atas<br/>API_BASE configuravel"]
    end

    PHONE -->|"Recomendado: HTTPS Mesma Origem<br/>Cookie HttpOnly SameSite=Strict + Mic OK"| TS
    PHONE -.->|"Fallback LAN: HTTP<br/>Cookie HttpOnly + Importar audio"| UV
    PHONE -.->|"Avancado: Cross-Origin<br/>CRAS_CORS_ORIGINS + API_BASE"| UV
```

#### Topologias suportadas

1. **Modo recomendado — Túnel HTTPS privado (`scripts/start-local.ps1 -ExposeTailscale`):**
   - Uvicorn escuta apenas em `127.0.0.1:<porta>`.
   - `tailscale serve --bg <porta>` expõe `https://<seu-pc>.<sua-tailnet>.ts.net/` exclusivamente aos dispositivos autenticados na tailnet do usuário.
   - **Mesma origem** para PWA + `/api/v1/*`: sem CORS, `window.isSecureContext === true`, gravação direta pelo microfone (`getUserMedia`), `WakeLock`, Service Worker e instalação PWA funcionam nativamente em Android e iOS.
   - Cookie `cras_session`: `HttpOnly; Secure; SameSite=Strict; Path=/`.

2. **Modo fallback — Rede Wi-Fi local (`scripts/start-local.ps1 -ExposeLan` ou `-BindHost 0.0.0.0`):**
   - Uvicorn escuta em `0.0.0.0:<porta>`, exigindo obrigatoriamente `CRAS_ACCESS_TOKEN`.
   - O script enumera os endereços IPv4 ativos do PC via `Get-NetIPAddress -AddressFamily IPv4` (ignorando `127.*`, `169.254.*`, interfaces `Disconnected`/`Down` e adaptadores virtuais loopback) e exibe URLs reais utilizáveis (`http://<ip-do-pc>:8420/`) + QR code para o endereço principal + aviso de Firewall do Windows 11 (perfil de rede Privada + liberação da porta TCP) + aviso de que HTTP não cifra o tráfego e bloqueia microfone ao vivo.
   - Na UI do celular, `!window.isSecureContext` destaca preventivamente o alerta de HTTPS e oferece atalho de 1 toque para `"Escolher arquivo de áudio"`.
   - Cookie `cras_session`: `HttpOnly; SameSite=Strict; Path=/` (sem `Secure` porque o transporte é HTTP na LAN).

3. **Modo avançado — Cliente e API em origens distintas (`CRAS_API_BASE` + `CRAS_CORS_ORIGINS`):**
   - Destinado a cenários em que o PWA é servido em origem distinta da API (ex.: preview local em outra porta, WebView/TWA apontando para backend local em outro host/porta).
   - **Backend (`config.py` + `main.py`):**
     - Nova configuração opcional: `CRAS_CORS_ORIGINS: str = ""` (lista separada por vírgula de origens exatas `scheme://host[:port]`, sem path/query/trailing slash).
     - Validador em `Settings`:
       - String vazia → CORS desligado (comportamento atual idêntico em loopback/mesma origem).
       - Qualquer entrada igual a `*`, contendo `*`, sem esquema `http://`/`https://`, ou com path/query/fragment → levanta `ValidationError` na inicialização (`fail-closed`).
     - Ordem da pilha de middlewares em `create_app()` (lembrando que em Starlette o último `add_middleware` executa primeiro):
       1. `ApiNoStoreMiddleware` (interno — adiciona `Cache-Control: no-store` em `/api/*`);
       2. `LocalTokenAuthMiddleware` (intermediário — valida token/cookie; **permite `OPTIONS`** quando CORS está ativo ou delega ao middleware externo antes de chegar aqui);
       3. `CORSMiddleware` (mais externo, adicionado **somente** quando `settings.cors_origins_list` não está vazio):
          - `allow_origins=settings.cors_origins_list`
          - `allow_credentials=True`
          - `allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"]`
          - `allow_headers=["Content-Type", "Accept", "X-Cras-Token"]`
          - `expose_headers=["Content-Disposition"]`
          - `max_age=600`
       - Como `CORSMiddleware` é o mais externo: preflights `OPTIONS` de origens autorizadas são respondidos diretamente com `200` (sem bater no `401` do auth), e respostas `401`/`400`/`500` de origens autorizadas recebem `Access-Control-Allow-Origin` + `Vary: Origin`, permitindo ao cliente abrir o diálogo de pareamento em vez de falhar com erro opaco de rede!
   - **Política de cookie e credenciais em cross-origin (`auth.py` + `routes/auth.py` + `frontend/js/api.js`):**
     - Mesma origem (padrão): `credentials: "same-origin"`, cookie `SameSite=Strict` (`Secure` em HTTPS).
     - Cross-origin autorizado em HTTPS (`Origin` presente na allowlist, diferente do `Host` atual, e `is_https_request(scope)` verdadeiro): backend emite cookie `HttpOnly; Secure; SameSite=None` e cliente envia `credentials: "include"`.
     - Cross-origin em HTTP ou navegador com bloqueio estrito de cookies third-party (ex.: Safari iOS ITP): após `POST /api/v1/auth/pair`, caso o cookie cross-origin não seja aceito/enviado, o cliente pode manter a credencial em **memória volátil da aba** (variável JS em `api.js`, **nunca** gravada em `localStorage`, `sessionStorage` ou URL) e enviá-la via header `X-Cras-Token` (quando pareado por token) — **ou** preferencialmente orientar o usuário no painel `"Conexão com o PC"` a abrir o app diretamente na mesma origem HTTPS do Tailscale Serve para sessão `HttpOnly` persistente sem ITP.

### 2. Fluxo de pareamento rápido no celular (Resposta à Pergunta aberta 1)

```mermaid
sequenceDiagram
    participant PC as PC Windows 11 (start-local.ps1 / tela local)
    participant Mob as Celular (Camera -> Browser)
    participant API as FastAPI (/api/v1/auth/pair)

    PC->>PC: Gera ticket HMAC-SHA256<br/>v1.<exp>.<nonce>.<sig> (TTL 300s)
    PC-->>Mob: Exibe QR Unicode local:<br/>https://<pc>.<tailnet>.ts.net/#pair=<ticket>
    Mob->>Mob: Le #pair=<ticket> do hash
    Mob->>Mob: Limpa URL imediatamente:<br/>history.replaceState(null, "", "#/gravar")
    Mob->>API: POST /api/v1/auth/pair { "ticket": "<ticket>" }
    API->>API: Valida HMAC em tempo constante,<br/>verifica exp > now e nonce nao usado;<br/>marca nonce como consumido (uso unico)
    API-->>Mob: 200 {"paired": true}<br/>Set-Cookie: cras_session=<hmac>; HttpOnly; SameSite=Strict; Secure
    Mob->>API: GET /api/v1/meetings (cookie automatico)
    API-->>Mob: 200 OK
```

#### Contrato criptográfico do ticket efêmero de pareamento (`backend/cras_atas/auth.py`)

- **Formato:** `v1.<exp_unix>.<nonce_16hex>.<sig_32hex>`
  - `exp_unix`: inteiro Unix UTC (`int(time.time()) + 300`, TTL padrão 5 minutos).
  - `nonce_16hex`: 8 bytes aleatórios (`secrets.token_hex(8)`).
  - `sig_32hex`: primeiros 32 caracteres hex (128 bits) de `HMAC-SHA256(key=CRAS_ACCESS_TOKEN, msg=f"cras-pair-v1:{exp_unix}:{nonce_16hex}")`.
- **Segurança:**
  - Não expõe `CRAS_ACCESS_TOKEN` em nenhum bit do QR code ou da URL.
  - Validação em tempo constante (`hmac.compare_digest`).
  - **Uso único:** `PairingTicketStore` em memória (protegido por `threading.Lock`, com limpeza automática de entradas expiradas e limite de capacidade contra abuso) registra cada `nonce` consumido; uma segunda tentativa com o mesmo ticket retorna `401 unauthorized`.
  - **Expiração curta:** `now > exp_unix` (ou `exp_unix > now + 600` para impedir tickets forjados com validade longa) retorna `401 unauthorized`.
  - **Zero persistência na URL/histórico:** o uso de fragmento `#pair=...` impede o envio do ticket em requisições HTTP ao servidor (RFC 3986), e `app.js` remove o fragmento antes de completar a navegação usando `history.replaceState(null, "", "#/gravar")`.
  - **Rate limiting defensivo leve:** falhas consecutivas em `/api/v1/auth/pair` sofrem retardo mínimo ou janela simples por IP/global para dificultar força bruta em rede local, sem bloquear o uso legítimo.
- **Geração do QR code 100% local (sem internet, sem DLL nativa):**
  - Módulo pure-Python em `backend/cras_atas/pairing.py` (chamável por `uv run python -m cras_atas.pairing --url <url>` a partir do `scripts/start-local.ps1`), gerando:
    1. O ticket `v1.<exp>.<nonce>.<sig>` a partir de `CRAS_ACCESS_TOKEN`;
    2. A matriz QR (Byte mode, ECC Level L/M, versões 1–10 — suficiente para URLs de até ~270 chars) renderizada em blocos compactos Unicode (`▀`, `▄`, `█`, ` `) para caber confortavelmente no terminal Windows PowerShell e poder ser escaneada diretamente pela câmera do celular.
    3. Sem chamadas externas, sem dependências com extensão C/DLL (100% compatível com Windows 11 Smart App Control).

### 3. Contratos de API REST/HTTP (alterações incrementais)

Todos os endpoints existentes permanecem retrocompatíveis. Alterações propostas:

1. **`POST /api/v1/auth/pair`** (público — já existe em `PUBLIC_API_PATHS`):
   - **Request (`PairRequest`):** aceita `token` **ou** `ticket` (exatamente um preenchido, `min_length=1`, `max_length=512`):
     ```json
     { "token": "<CRAS_ACCESS_TOKEN>" }
     ```
     ou
     ```json
     { "ticket": "v1.<exp>.<nonce>.<sig>" }
     ```
   - **Response `200`:** `{"paired": true}` + `Set-Cookie: cras_session=...; HttpOnly; Path=/; Max-Age=15552000; SameSite=Strict` (ou `SameSite=None; Secure` exclusivamente em cross-origin HTTPS autorizado) + `Cache-Control: no-store`.
   - **Response `401`:** envelope padrão `{"error": {"code": "unauthorized", "message": "..."}}` para token incorreto, ticket expirado, ticket já usado ou pareamento desabilitado. Nunca ecoa `token` nem `ticket`.

2. **`POST /api/v1/auth/pair-ticket`** (novo endpoint — **não** entra em `PUBLIC_API_PATHS` se já autenticado; ver controle estrito abaixo):
   - **Finalidade:** permitir que o usuário no PC local (`http://127.0.0.1:8420/`) gere um novo QR code / link efêmero na interface (aba Privacidade / `"Conectar celular"`) caso o QR inicial do terminal já tenha expirado (5 min) ou queira parear um segundo aparelho, sem reiniciar o servidor.
   - **Autorização estrita (`fail-closed`):**
     - Se `CRAS_ACCESS_TOKEN` não está configurado: retorna `400 validation_error` (`"Pareamento não está ativo neste servidor."`).
     - Permitido **somente** quando a requisição vem diretamente de cliente loopback (`request.client.host in {"127.0.0.1", "::1"}` **E** ausência de `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto` e `Forwarded` — garantindo que nunca seja acessível pelo proxy do Tailscale Serve sem autenticação!) **OU** quando o cliente já está autenticado com cookie/token válido.
     - Em qualquer outro caso: `401 unauthorized`.
   - **Response `200` (`PairTicketResponse`, `Cache-Control: no-store`):**
     ```json
     {
       "ticket": "v1.<exp>.<nonce>.<sig>",
       "expires_in_sec": 300
     }
     ```
   - A UI local (no PC) monta o `<svg>` do QR code localmente no navegador (ou via `svg_matrix` retornado opcionalmente — melhor: devolver `qr_modules: list[list[bool]]` ou `qr_svg_path` simples de 1 caminho `<path d="...">` montado em DOM seguro via `createElementNS`, sem `innerHTML`!).

3. **`GET /api/v1/health`** (contrato preservado):
   - **Sem quebra de campos:** mantém exatamente os 11 campos já travados em `HealthResponse` (`test_auth_and_config.py` e `test_health_and_auth_routes.py`), garantindo zero regressão nos contratos existentes!

4. **Modelo de dados (SQLite):**
   - **Zero alteração de schema SQLite.** As 5 tabelas e colunas existentes em `backend/cras_atas/db.py` permanecem intactas. O controle de `nonce` dos tickets de pareamento (TTL 5 min) é efêmero em memória (`PairingTicketStore`), coerente com o fato de que reiniciar o servidor gera/revalida o processo e invalida tickets antigos expirados.

### 4. Resolução de `API_BASE` e estado offline no cliente (`frontend/js/api.js` + `app.js`)

- **Resolução dinâmica de `API_BASE`:**
  - Exportar `getApiBase()`, `setApiBase(url)` e `resetApiBase()` (mantendo `export const API_BASE` / valor inicial retrocompatível para o contrato estático e usando `getApiBase()` dentro de `buildUrl()`).
  - Precedência:
    1. `localStorage.getItem("cras_api_base")` (se válido: `http://` ou `https://`, sem espaços, normalizado removendo `/` final e sufixo `/api/v1` se o usuário colar por engano);
    2. `globalThis.CRAS_API_BASE` (se string válida);
    3. `""` (mesma origem — padrão).
  - **Modo `credentials` no `fetch()`:**
    - Se `isCrossOrigin(resolvedBase)` for `false` (mesma origem): `credentials: "same-origin"`.
    - Se `isCrossOrigin(resolvedBase)` for `true`: `credentials: "include"`.
  - **Painel `"Conexão com o PC"` (modal `<dialog id="connection-dialog">`):**
    - Acessível clicando no indicador de saúde no cabeçalho (ou botão `"Configurar conexão"` no banner offline e na aba Privacidade).
    - Mostra: origem atual do app, endereço configurado da API (`Mesma origem (padrão)` ou URL customizada), campo `type="url"` para informar endereço do PC (com placeholder `https://<seu-pc>.<sua-tailnet>.ts.net`), botão **`"Testar e salvar"`** (chama `GET <url>/api/v1/health` antes de salvar!), botão `"Usar mesma origem (padrão)"`, e resumo do passo a passo mobile (`Docs/ACESSO-MOBILE.md`).
- **Estado offline (`#43`):**
  - `state.backendStatus`: `"checking" | "online" | "offline"`.
  - Ao receber `network_error` em `refreshHealth()` (ou falha de conexão): `state.backendStatus = "offline"`, exibe banner `#offline-banner` logo abaixo do cabeçalho (e aviso inline junto aos botões de Gravar e Importar) com:
    - Mensagem clara: `"Sem conexão com o PC local. Confira se o servidor está rodando no computador e se você está no Tailscale ou no mesmo Wi-Fi."`
    - Botão primário **`"Tentar de novo"`** → chama `retryConnection()` (`refreshHealth()` → se `online`, chama `ensurePaired()` e recarrega a view atual sem recarregar a página).
    - Botão secundário **`"Configurar conexão"`** → abre `#connection-dialog`.
  - Função central `applyConnectivityLock()` desabilita/reabilita de forma consistente: `#btn-record`, `#btn-import`, `#btn-choose-file` (ou permite escolher, desabilitando apenas o envio com explicação clara — melhor desabilitar `#btn-record` e `#btn-import` com texto `"Conecte ao PC local para gravar ou enviar"` via `aria-describedby`), e na tela de reunião/histórico desabilita botões que disparam chamadas de escrita/reprocesso/exclusão enquanto offline. **`#btn-save-recording` nunca é desabilitado** quando houver áudio gravado pendente no aparelho!

### 5. Recorte exato de UI responsiva mobile (`360px`–`430px` · `#38`, `#39`, `#40`, `#41`, `#42`, `#44`, `#45`, `#47`)

| Tela / Área | Issue(s) | Layout e comportamento especificado |
| --- | --- | --- |
| **Topo, Abas e Foco global** | `#40`, `#43` | Header compacto em `#07080A` com logo `cras.atas` (`Cinzel Decorative`) + botão/pill de status clicável para abrir `"Conexão com o PC"` (alvo `>= 44 px`). `:focus-visible` contrastante por superfície: `2px solid var(--ink-on-dark)` (`#F2F5F7`) em `.site-header`, `.tab-bar`, `.capture-region` (inclusive sobre `.btn-primary` invertido) e `2px solid var(--ink-dark)` (`#0F1113`) em `.main-content`, `.delivery-surface`, `dialog`, `.site-footer` — mantendo a regra base `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }` em `app.css` para compatibilidade com `verify-frontend-static.ps1`. |
| **Captação / Gravação** | `#39`, `#43` | 1) Medidor de nível de áudio ao vivo (`<div class="audio-meter" role="meter" aria-label="Nível do microfone" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">`) com barra discreta monocromática (`#F2F5F7` sobre trilha `rgba(242,245,247,0.18)`), atualizada por `AnalyserNode` (Web Audio API) a cada ~120 ms. 2) Após `>= 4 s` contínuos de nível abaixo do limiar (`rms < 0.015`) durante gravação ativa, exibe texto de alerta acessível `"Sem captação de áudio — verifique o microfone"`. 3) Hierarquia dos botões durante gravação: linha principal com **`"Encerrar e enviar"`** (`.btn-primary`, cheio branco sobre preto, `56 px`) e **`"Pausar"`/`"Retomar"`** (secundário com borda, `56 px`); separado abaixo com margem `var(--space-6)`, botão discreto/terciário **`.btn-subtle-danger`** (`"Descartar"`, sem fundo cheio, borda suave ou link-button com alvo `>= 44 px`, nunca competindo com `"Encerrar e enviar"`). |
| **Importação de arquivo** | `#41`, `#43` | `<input id="import-file" type="file">` visualmente oculto (`.visually-hidden`, mantendo associação acessível). Substituído por controle Cras: botão **`"Escolher arquivo de áudio"`** (`min-height: 56px`, largura total no mobile), caixa de status em PT-BR (`"Nenhum arquivo escolhido"` ou nome + tamanho formatado em PT-BR) e ações **`"Trocar arquivo"`** e **`"Remover"`** (`>= 44 px`) quando um arquivo estiver selecionado. Zero string nativa em inglês (`Choose File` / `No file chosen`). |
| **Tela de Reunião Concluída (Entregável primeiro)** | `#38`, `#40`, `#42`, `#44`, `#45` | **Ordem real no DOM (WCAG 2.4.3):** Quando `meeting.status === "completed"` e `minutes` existe, a superfície de entrega (`.delivery-surface`, `#F2F5F7`) renderiza **no topo** (acima da área de apoio em `#E4E8EB`):<br>1. Selo discreto `"Ata pronta"` + título `<h2>` + linha compacta de metadados (`dd/mm/aaaa hh:mm · duração · origem`), **sem repetir** a seção `"Cabeçalho"` no corpo da tela (mantida apenas na exportação Markdown/JSON e em `@media print`);<br>2. **Barra de ações rápidas sticky** (`position: sticky; top: 0; z-index: 10`, respeitando safe-area): no mobile (`navigator.share` disponível ou viewport `<= 640px`), **`"Compartilhar"`** é `.btn-primary`; ao lado, `"Editar"`, `"Copiar"` e `"Baixar arquivo de texto"` (ou grupo secundário compacto sem quebra horizontal; zero `.md` nos rótulos);<br>3. Entregável imediato na primeira dobra: **Resumo executivo**, **Tópicos e decisões**, **Ações e próximos passos**;<br>4. Checkbox `"Incluir a transcrição completa..."` com `.check-row` `min-height: 44px`, padding vertical e área clicável contínua `>= 44×44 px` (`#40`);<br>5. Abaixo da ata, seções de apoio colapsáveis/abas (`Participantes` para renomear, `Transcrição`, e `Opções da reunião`: reprocessar com **padrão seguro `#42`** — pré-selecionando motor já pronto no PC e exigindo escolha explícita + aviso `~340 MB` antes de baixar Cohere —, `"Gerar ata novamente"`, e `"Excluir definitivamente"` rebaixado como ação discreta na base). |
| **Edição da Ata** | `#47` | Formulário estruturado mantém os campos atuais e ganha **barra sticky inferior** (`position: sticky; bottom: 0; padding: var(--space-3) 0 max(var(--space-3), env(safe-area-inset-bottom)); background: var(--bg-snow); border-top: 1px solid var(--border-light)`) com **`"Cancelar"`** e **`"Salvar ata"`** (`.btn-primary`) sempre visíveis durante a rolagem, mais `scroll-margin-bottom: 6rem` nos inputs/textareas para o foco nunca ficar encoberto pela barra fixa. |
| **Processamento e Histórico** | `#44` | **Histórico:** cada `.history-item` exibe o link do título/metadados ocupando a largura principal, e `"Excluir"` vira botão terciário compacto/discreto (`.btn-tertiary-danger`, sem borda pesada, `min-width: 44px; min-height: 44px`, afastado à direita com `margin-left: auto`, mantendo `aria-label="Excluir definitivamente: <título>"` e diálogo de confirmação).<br>**Processamento:** card exibe progresso + aviso de que pode sair da tela + ação secundária útil **`"Voltar ao histórico"`** (`button-link`), enquanto `"Excluir definitivamente"` é rebaixado para botão terciário discreto separado abaixo (nunca a única ação nem em destaque). |
| **Privacidade / Conectar Celular** | `#43`, RF-M02, RF-M03, RF-M08 | Mantém informações LGPD e diagnóstico do servidor; adiciona seção `"Acesso pelo celular"` com botão `"Configurar endereço do PC"` e, quando aberto no próprio PC em loopback com pareamento ativo, botão `"Mostrar QR code para parear celular"` (chama `POST /api/v1/auth/pair-ticket` e exibe `<svg>` local do QR por 5 minutos). |

### 6. Guia `"Como rodar e acessar do celular"` (`RF-M08`)

- **Arquivo principal:** `Docs/ACESSO-MOBILE.md` (linguagem direta em PT-BR para não-técnicos, estruturada em passos curtos com títulos escaneáveis):
  1. **Antes de começar (1 minuto):** requisitos mínimos (Windows 11 + `scripts/bootstrap.ps1` já rodado).
  2. **Opção 1 (Recomendada): Celular com microfone ao vivo (HTTPS via Tailscale Serve):** passo a passo no PC (`scripts/start-local.ps1 -ExposeTailscale`), habilitação de MagicDNS + HTTPS Certificates na tailnet, escanear o QR code exibido no terminal (ou digitar o código), e usar o microfone no Android/iOS.
  3. **Opção 2: Mesmo Wi-Fi sem Tailscale (importar gravações em LAN):** comando `scripts/start-local.ps1 -ExposeLan`, abrir a URL `http://<ip-do-pc>:8420/` (ou QR code), explicação em 2 linhas sobre por que Chrome/Safari exigem HTTPS para microfone ao vivo, e fluxo de gravar no app nativo do celular + importar via `"Escolher arquivo de áudio"`.
  4. **Instalar na tela inicial (PWA):** passos curtos para Android (Chrome → "Adicionar à tela inicial") e iPhone (Safari → Compartilhar → "Adicionar à Tela de Início").
  5. **Se o celular não conectar (Checklist rápido):** conferir mesmo Wi-Fi / Tailscale conectado, perfil de rede **Privada** no Windows 11, liberar porta TCP `8420` no Firewall do Windows Defender (comando PowerShell explícito para o usuário executar se quiser, com aviso de que requer perfil Privado e nunca deve abrir porta no roteador para a internet), conferir URL em `"Configurar conexão"` e tocar em **`"Tentar de novo"`**.
- **`README.md`:** incluir seção/atalho destacado logo após "Iniciar e acessar" apontando para [`Docs/ACESSO-MOBILE.md`](../../Docs/ACESSO-MOBILE.md) e documentando `-ExposeLan` e `CRAS_CORS_ORIGINS`.

---

## Decisões e alternativas descartadas

1. **[ADR-0007](../../Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md) — Acesso mobile, CORS opt-in, `API_BASE` configurável e pareamento por ticket efêmero + QR local:**
   - *Descartado:* `CRAS_ACCESS_TOKEN` em query string `?token=...` (vaza em histórico, logs e referer); serviço externo de geração de QR code (violação LGPD); `Access-Control-Allow-Origin: *` com credenciais (inseguro e bloqueado pela spec Fetch); certificado autoassinado `mkcert` na LAN (exige instalar CA raiz manualmente em cada smartphone).
2. **[ADR-0008](../../Docs/adr/0008-arquitetura-ui-mobile-entregavel-primeiro.md) — Reestruturação mobile entregável-primeiro na ordem real do DOM, incorporação de `#42` e medidor Web Audio API:**
   - *Descartado:* reordenar a ata ao topo usando apenas CSS `order: -1` (quebra WCAG 2.4.3 — ordem de foco divergente da ordem visual); deixar `#42` para onda futura (criaria conflito certo em `frontend/js/views.js` e deixaria risco de download acidental de ~340 MB no 4G/5G); usar bibliotecas externas de UI/componentes (contraria ADR-0001).

---

## Pontos de atenção

1. **Testes estritos existentes que precisam de atualização coordenada no G3/G4:**
   - `tests/unit/test_auth_and_config.py`: `PLAN_DEFAULTS` valida correspondência exata `1:1` entre `Settings.model_fields` e `.env.example` — adicionar `CRAS_CORS_ORIGINS` exige atualizar `Settings`, `.env.example` e `PLAN_DEFAULTS` na mesma fatia. `PUBLIC_API_PATHS` também é testado por igualdade estrita (`pair-ticket` **não** deve ser adicionado a `PUBLIC_API_PATHS`, usando verificação dedicada na rota ou autenticação normal + bypass loopback estrito).
   - `tests/unit/test_frontend_static_and_contracts.py`: valida literalmente `'credentials: "same-origin"'` e `globalThis.CRAS_API_BASE` em `frontend/js/api.js`. Ao suportar `credentials: isCrossOrigin(...) ? "include" : "same-origin"`, a string literal `"same-origin"` continua presente, mas o teste estrito deve ser verificado/expandido para cobrir o novo contrato de `getApiBase()`/`setApiBase()` e `credentials`.
   - `scripts/verify-frontend-static.ps1`: valida literalmente `outline: 2px solid currentColor; outline-offset: 4px` em `frontend/css/app.css` e proíbe gradientes/glassmorphism/cores quentes. A correção de `#40` deve **manter** a regra global base em `app.css` e adicionar as regras contrastantes específicas por superfície logo abaixo (sem apagar a regra base).
2. **Coordenação de arquivos com a frente paralela `ata-confiavel` (Onda 1, #50):**
   - `ata-confiavel` toca principalmente backend (`minutes.py`, `export.py`, `db.py`, `routes/meetings.py`, `worker.py`) e um único ponto em `frontend/js/views.js` (exibição do aviso `"Nenhuma fala detectada"` para `#30`).
   - `acesso-mobile` faz refatoração estrutural em `frontend/js/views.js`. Quando ambas as branches forem integradas posteriormente, haverá um ponto de merge localizado em `renderProcessingCard`/`statusLabel` de `views.js` — fácil de resolver mantendo as funções de status bem isoladas.
3. **Limitação estrutural de navegadores móveis (Safari iOS ITP em cross-origin & HTTP LAN):**
   - Mesmo com `CRAS_CORS_ORIGINS` e `SameSite=None; Secure`, o Safari iOS (ITP) pode bloquear cookies third-party em topologia cross-origin. Por isso, a arquitetura mantém **mesma origem via Tailscale Serve HTTPS** como caminho primário recomendado e documenta honestamente a limitação do cross-origin no ADR-0007 e no guia `Docs/ACESSO-MOBILE.md`.
4. **Higiene de repositório público (`scripts/verify-hygiene.ps1`):**
   - `verify-hygiene.ps1` bloqueia qualquer IPv4 privado (`10.x`, `192.168.x`, `172.16-31.x`, `100.64-127.x`) e qualquer hostname casando com `(?:[a-z0-9-]+\.){2,}ts\.net`. Todo exemplo em `Docs/ACESSO-MOBILE.md`, `README.md` e testes deve usar exclusivamente placeholders (`<ip-do-pc>`, `192.168.x.x`, `<seu-pc>.<sua-tailnet>.ts.net`).
5. **Compatibilidade Windows 11 Smart App Control:**
   - A geração do QR code no terminal e em SVG **não** deve introduzir bibliotecas com extensões C/DLL. Usar encoder pure-Python sem dependências extras em `backend/cras_atas/pairing.py`.

---

## Perguntas abertas do intent

1. **Mecanismo exato de pareamento rápido no celular:** **Respondida.** Adotado **ticket efêmero HMAC-SHA256 de uso único (TTL 5 min)** embutido no fragmento `#pair=<ticket>`, renderizado como **QR code Unicode local** no terminal por `scripts/start-local.ps1` (e opcionalmente em `<svg>` na tela local via `POST /api/v1/auth/pair-ticket` loopback-only). Ao abrir no celular, `app.js` remove `#pair=` da URL imediatamente via `history.replaceState` e troca o ticket em `POST /api/v1/auth/pair` pelo cookie `cras_session` `HttpOnly`, mantendo fallback manual para colar/digitar o código caso a câmera não esteja disponível. Detalhes no [ADR-0007](../../Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md).
2. **Coordenação com `#42` e issues adjacentes (`#34`, `#29`, `#31`, `#46`):** **Respondida.** O ajuste **`#42`** (padrão seguro no diálogo de reprocessar, evitando download acidental de ~340 MB no celular) **entra nesta frente (`RF-M09`)** porque `acesso-mobile` já refatora a tela de reunião em `frontend/js/views.js` por conta de `#38`, eliminando conflito futuro de arquivo e mitigando um risco direto de dados móveis. As issues **`#34`**, **`#29`**, **`#31`** e **`#46`** permanecem **fora de escopo** desta entrega (ondas seguintes), mantendo o foco na prontidão mobile ponta a ponta.

---

## Risco

- **Classificação:** **`alto` (`risk:high`)**
- **Justificativa:** Altera mecanismos de autenticação e pareamento (`POST /api/v1/auth/pair` com tickets efêmeros + `POST /api/v1/auth/pair-ticket` + política de cookies), introduz exposição configurável de CORS (`CRAS_CORS_ORIGINS`), manipula acesso em rede local/tailnet a dados pessoais de reuniões em repositório público (`afcc2000/cras-atas`) e promove refatoração estrutural da interface mobile (`frontend/index.html`, `app.js`, `views.js`, `recorder.js`, `api.js`). Exige revisão de segurança rigorosa no G3/G4 (perfil sênior nas fatias críticas de auth/CORS e refatoração principal de UI) e auditoria mobile real (`360px`–`430px`).

---

## Esforço

- **Esforço estimado (1–5):** **`4`**
- **Justificativa:** Abrange 3 trilhas coordenadas — (1) backend de conexão/segurança (CORS opt-in, ticket efêmero HMAC + store single-use, QR pure-Python + descoberta LAN no `start-local.ps1`), (2) cliente `api.js` com `API_BASE` configurável + estado offline `#43` + 8 ajustes de UI/UX mobile (`#38`–`#42`, `#44`, `#45`, `#47`) com medidor Web Audio API, e (3) guia completo `Docs/ACESSO-MOBILE.md` + atualização de `README.md`/`Docs/PRIVACY.md` + testes unitários, E2E e auditoria visual mobile.
- **WSJF recalibrado (`intent/BACKLOG.md`):** `(5 + 4 + 4) / 4 = 3.25` (valor `5`, urgência `4`, redução de risco `4`, esforço `4`).
