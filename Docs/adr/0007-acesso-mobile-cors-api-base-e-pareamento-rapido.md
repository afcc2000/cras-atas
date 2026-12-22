# ADR-0007: Acesso Mobile, CORS Opt-in, Base URL Configurável e Pareamento Rápido por Ticket Efêmero + QR Local

- **Status:** Proposto (Gate G2 — `acesso-mobile`, estende [ADR-0004](0004-conectividade-tailscale-serve-e-pareamento-local.md))
- **Data:** 2026-12-21
- **Contexto:** `intent/acesso-mobile/spec.md` · Issue [#51](https://github.com/afcc2000/cras-atas/issues/51) (Refs `#43`)

## Contexto

O [ADR-0004](0004-conectividade-tailscale-serve-e-pareamento-local.md) estabeleceu o modelo base de conectividade local (loopback padrão, `Tailscale Serve` para HTTPS na tailnet privada, e `CRAS_ACCESS_TOKEN` com cookie `HttpOnly`). Em validação prática no celular, quatro barreiras operacionais permaneceram:

1. **Pareamento manual inviável no teclado mobile:** `scripts/start-local.ps1` exibe um token hexadecimal de 64 caracteres no terminal do PC, exigindo digitação ou transferência manual insegura para o smartphone.
2. **Descoberta de endereço incompleta na LAN:** ao rodar com `-BindHost 0.0.0.0`, o terminal imprime `http://0.0.0.0:8420/`, endereço que não funciona no celular, sem listar o IP IPv4 real da rede Wi-Fi nem orientar sobre Firewall do Windows 11.
3. **Ausência de CORS opt-in e de configuração amigável de `API_BASE`:** embora o padrão recomendado seja mesma origem, cenários de acesso mobile/WebView/preview em origem distinta precisam de CORS explícito no backend e ajuste/diagnóstico da URL da API na própria interface.
4. **Falha silenciosa de conectividade (`#43`):** quando o PC local fica inacessível, o cliente mostra aviso no topo mas mantém os botões de gravação e envio clicáveis até falharem.

## Decisão

1. **Manter mesma origem via `Tailscale Serve` HTTPS como topologia primária recomendada:**
   - Evita CORS, garante `window.isSecureContext === true` para microfone (`getUserMedia`), `WakeLock` e instalação PWA, e permite cookie `cras_session` com `HttpOnly; Secure; SameSite=Strict` sem interferência de bloqueios de cookies third-party (como ITP no Safari iOS).
   - Em rede local (Wi-Fi) sem Tailscale, oferecer o atalho `scripts/start-local.ps1 -ExposeLan` (equivalente a `-BindHost 0.0.0.0`), enumerando endereços IPv4 reais de interfaces ativas (filtrando loopback/APIPA/desconectadas), alertando sobre ausência de criptografia e microfone em HTTP, e orientando sobre Firewall do Windows 11 (rede Privada).

2. **Pareamento rápido via ticket efêmero HMAC-SHA256 de uso único + QR Code Unicode local:**
   - **Formato do ticket:** `v1.<exp_unix>.<nonce_16hex>.<sig_32hex>`, assinado com `CRAS_ACCESS_TOKEN` sobre `cras-pair-v1:<exp>:<nonce>`, com TTL de **300 segundos (5 minutos)** e **uso único** (nonces consumidos ficam registrados em memória no `PairingTicketStore` até expirarem).
   - **Transporte seguro:** o QR code gerado 100% localmente em Python puro (zero serviço externo, zero DLL nativa sob Smart App Control) aponta para `<url>/#pair=<ticket>`. O fragmento `#...` nunca trafega em requisições HTTP ao servidor (RFC 3986).
   - **Consumo imediato no cliente:** ao carregar `#pair=<ticket>`, `app.js` limpa a barra de endereço com `history.replaceState(null, "", "#/gravar")` antes de concluir o fluxo e envia `POST /api/v1/auth/pair` com `{"ticket": "..."}`, recebendo o cookie de sessão `HttpOnly`.
   - **Reemissão sem reinício:** `POST /api/v1/auth/pair-ticket` permite gerar novo ticket/QR na aba Privacidade do próprio PC, restrito estritamente a conexões loopback reais (`127.0.0.1`/`::1` sem cabeçalhos `X-Forwarded-*`/`Forwarded`) ou sessões já autenticadas.
   - **Fallback manual preservado:** `POST /api/v1/auth/pair` continua aceitando `{"token": "<CRAS_ACCESS_TOKEN>"}` para quem preferir colar o código manualmente.

3. **CORS estritamente opt-in (`CRAS_CORS_ORIGINS`) e `API_BASE` configurável no cliente:**
   - Nova variável `CRAS_CORS_ORIGINS` (default vazio `""`, desligado). Quando preenchida, aceita apenas lista explícita de origens `http(s)://host[:port]` separadas por vírgula; **rejeita curinga `*`** e origens malformadas (`fail-closed`).
   - Quando ativa, `CORSMiddleware` é montado como camada mais externa da pilha ASGI (antes de `LocalTokenAuthMiddleware` e `ApiNoStoreMiddleware`), permitindo `GET, POST, PATCH, DELETE, OPTIONS`, headers `Content-Type, Accept, X-Cras-Token`, `expose_headers=["Content-Disposition"]` e `allow_credentials=True`.
   - Em `routes/auth.py`, `SameSite=None; Secure` só é usado quando a requisição for HTTPS **e** vier de uma `Origin` cross-origin explicitamente autorizada em `CRAS_CORS_ORIGINS`; em mesma origem mantém-se sempre `SameSite=Strict`.
   - No cliente (`frontend/js/api.js`), `API_BASE` segue a precedência `localStorage["cras_api_base"]` > `globalThis.CRAS_API_BASE` > `""` (mesma origem), com validação de esquema `http(s)://` e teste prévio contra `/api/v1/health` no diálogo `"Conexão com o PC"`. `localStorage` nunca armazena tokens ou dados de reuniões.

4. **Estado offline acionável (`#43`):**
   - O cliente bloqueia preventivamente ações dependentes do servidor quando `/api/v1/health` falha por erro de rede, exibe explicação junto às ações e fornece `"Tentar de novo"` (revalidação sem reload) + `"Configurar conexão"`, preservando `"Salvar áudio no aparelho"` ativo se houver gravação local pendente.

## Alternativas descartadas

1. **Colocar `CRAS_ACCESS_TOKEN` permanente em query string (`?token=...`) no QR code:**
   - *Motivo da rejeição:* vaza o segredo permanente da instância no histórico do navegador, sugestões da barra de endereço, proxies e capturas de tela; uma foto antiga do QR daria acesso perpétuo até rotação manual do `.env`.
2. **Usar API externa para gerar imagem de QR code (ex.: serviços web públicos):**
   - *Motivo da rejeição:* viola o princípio de privacidade local (LGPD) ao enviar URLs da tailnet/LAN e credenciais de pareamento a terceiros.
3. **Habilitar `Access-Control-Allow-Origin: *` por padrão:**
   - *Motivo da rejeição:* incompatível com `allow_credentials=True` na especificação Fetch e abriria a API local a qualquer aba/site visitado no mesmo navegador.
4. **Exigir pacote QR com extensão C/DLL nativa (ex.: bindings C/Pillow nativos):**
   - *Motivo da rejeição:* risco de bloqueio sob Windows 11 Smart App Control (lição do ADR-0002 com `PyAV`); um encoder QR em Python puro resolve o requisito com zero novas DLLs.

## Consequências

- **Positivas:** pareamento no celular em segundos apontando a câmera para o terminal do PC; zero vazamento do token permanente na URL; URLs LAN reais sem `0.0.0.0`; suporte seguro e auditável a `API_BASE` + CORS quando necessário; zero novas dependências nativas; experiência offline clara e recuperável sem reload.
- **Negativas / Trade-offs:**
  - Tickets efêmeros expiram em 5 minutos (mitigado pelo botão de gerar novo QR no PC via `POST /api/v1/auth/pair-ticket` e pelo fallback de colar o código).
  - Em topologia cross-origin no Safari iOS, o ITP pode bloquear cookies third-party mesmo com `SameSite=None; Secure` (mitigado mantendo mesma origem via Tailscale Serve como recomendação principal no guia `Docs/ACESSO-MOBILE.md`).
