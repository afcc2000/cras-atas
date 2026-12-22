# Plano de Implementação (G3): Prontidão para Uso Mobile (`acesso-mobile`)

- **Slug:** `acesso-mobile`
- **Issue:** [#51](https://github.com/afcc2000/cras-atas/issues/51) (`Refs #38, #39, #40, #41, #42, #43, #44, #45, #47`)
- **Base aprovada (G2):** `sandbox/acesso-mobile` · SHA `1d1f0a91e06dcedc4f0eea745ff3105cb28fe967` (PR #54 mergeado)
- **Revisão G3 rev. 2 (`M1b`):** reconciliação `spec.md` ↔ `plan.md` sobre `sandbox/acesso-mobile` · SHA `c12a9dfed3ae585c5d8b977de68f7418801af88c` (inclui fatia `M1b` de rate limiting defensivo em `/api/v1/auth/pair*`, dependente de `M1`, sem bloquear PR #63)
- **Artefatos vinculantes:** [`intent.md`](intent.md), [`spec.md`](spec.md), [`spec-kit.yaml`](spec-kit.yaml), [ADR-0007](../../Docs/adr/0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md), [ADR-0008](../../Docs/adr/0008-arquitetura-ui-mobile-entregavel-primeiro.md)
- **Risco:** `alto` (`risk:high`) · **Esforço:** `4` · **WSJF:** `3.25` · **Zero novas dependências Python/Node** (`pyproject.toml` e `uv.lock` permanecem **inalterados**)
- **Data:** 2026-12-21 · **Autor:** Arquiteto (Gate G3 rev. 2)

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia | Responsabilidade resumida |
| --- | --- | --- | --- |
| `.env.example` | alterado | `M1` | Adiciona `CRAS_CORS_ORIGINS=` (vazio por padrão) sem segredos |
| `backend/cras_atas/config.py` | alterado | `M1` | Campo `cors_origins`, validador estrito anti-`*` e propriedade `cors_origins_list` |
| `backend/cras_atas/logging_utils.py` | alterado | `M1` | Redaction para `ticket`, `pair_ticket` e formato `v1.<exp>.<nonce>.<sig>` |
| `backend/cras_atas/schemas.py` | alterado | `M1`, depois `M1b` | `M1`: `PairRequest` (`token` ou `ticket`, mutuamente exclusivos) e `PairTicketResponse`; `M1b`: `ErrorCode.RATE_LIMITED = "rate_limited"` |
| `backend/cras_atas/auth.py` | alterado | `M1`, depois `M1b` | `M1`: Ticket HMAC-SHA256 TTL 300s, `PairingTicketStore` single-use, `is_direct_loopback_request`, política `SameSite` cross-origin HTTPS, bypass `OPTIONS`; `M1b`: `PairingRateLimiter` in-memory thread-safe + `rate_limited_response` (`429` + `Retry-After`) |
| `backend/cras_atas/pairing.py` | novo | `M1` | Encoder QR pure-Python (Byte mode ECC-L/M, v1..v10, zero DLLs), render Unicode terminal, `<path d="...">` SVG e CLI `python -m cras_atas.pairing` |
| `backend/cras_atas/routes/auth.py` | alterado | `M1`, depois `M1b` | `M1`: `POST /api/v1/auth/pair` + `POST /api/v1/auth/pair-ticket`; `M1b`: aplica `PairingRateLimiter` em ambos os endpoints com `429`, `Retry-After`, `Cache-Control: no-store` e evento `pair_rate_limited` |
| `backend/cras_atas/main.py` | alterado | `M1`, depois `M1b` | `M1`: `CORSMiddleware` opt-in mais externo + `app.state.pairing_store`; `M1b`: inicializa `app.state.pairing_rate_limiter` |
| `tests/unit/test_auth_and_config.py` | alterado | `M1`, depois `M1b` | `M1`: `PLAN_DEFAULTS` (`CRAS_CORS_ORIGINS`), anti-`*`, ticket HMAC/TTL/reuso e redaction; `M1b`: testes unitários de `PairingRateLimiter` (janela deslizante, teto por IP/global, `max_keys`, reset determinístico) |
| `tests/unit/test_health_and_auth_routes.py` | alterado | `M1`, depois `M1b` | `M1`: `/auth/pair` com ticket, `/auth/pair-ticket` loopback vs. `X-Forwarded-*`, preflight `OPTIONS` e CORS; `M1b`: rajada de falhas `429` + `Retry-After` em `/auth/pair`, limite em `/auth/pair-ticket`, fluxo válido liberado e zero leak em log `pair_rate_limited` |
| `tests/unit/test_pairing_qr.py` | novo | `M1` | Testa encoder QR pure-Python, renderização Unicode, SVG path e CLI `--url` |
| `frontend/js/api.js` | alterado | `M2` | `getApiBase()`, `setApiBase()`, `resetApiBase()`, `normalizeApiBase()`, `isCrossOrigin()`, `credentials` condicional, `pairTicket()`, `requestPairTicket()`, `checkHealthAt()` |
| `frontend/js/recorder.js` | alterado | `M2` | Medidor Web Audio API (`AnalyserNode`, RMS ~120 ms, evento `level` com detecção de silêncio `>= 4 s`, degradação graciosa, `AudioContext.close()` no teardown) |
| `tests/unit/test_frontend_static_and_contracts.py` | alterado | `M2` | Estende contrato estático de `api.js` e `recorder.js` (mantendo zero `innerHTML` e compatibilidade com tokens/SW) |
| `frontend/css/app.css` | alterado | `M3` | Foco contrastante por superfície (`#40`, preservando regra base), `.audio-meter` (`#39`), `.file-picker` (`#41`), `.delivery-actions-bar` (`#38`), `.editor-sticky-bar` (`#47`), `.btn-subtle-danger`/`.btn-tertiary-danger` (`#44`), `.offline-banner` (`#43`), `.check-row` `>= 44px`, safe areas e zero overflow `360px`–`430px` |
| `frontend/css/print.css` | alterado | `M3` | Oculta barras sticky, banner offline e modal QR na impressão; garante seção de metadados legível em `@media print` |
| `frontend/index.html` | alterado | `M4` | Banner `#offline-banner`, status clicável no header, `#audio-meter` + `#audio-silence-alert`, `#btn-discard` rebaixado, upload PT-BR `#btn-choose-file` / `#import-file-info`, `<dialog id="connection-dialog">`, container `#view-reuniao` entregável-primeiro na ordem real do DOM e painel QR na aba Privacidade |
| `frontend/js/views.js` | alterado | `M4` | Entregável da ata no topo (`#38`), `"Compartilhar"` primário no mobile + `"Baixar arquivo de texto"` (`#45`), reprocessamento com padrão seguro (`#42`), ações destrutivas rebaixadas no Histórico/Processamento (`#44`), barra sticky de edição (`#47`), `.check-row` `>= 44px` (`#40`), QR SVG seguro via `createElementNS` |
| `frontend/js/app.js` | alterado | `M4` | Consumo imediato de `#pair=` + `history.replaceState`, estado `offline`/`online` com bloqueio de ações + `"Tentar de novo"` sem reload (`#43`), diálogo `"Conexão com o PC"`, wiring medidor (`#39`), upload PT-BR (`#41`), QR sob demanda no PC |
| `frontend/sw.js` | alterado | `M4` | Bump `CACHE_NAME` para `"cras-atas-shell-v3"` mantendo lista fechada de App Shell e bypass absoluto de `/api/` e origens externas |
| `tests/integration/test_fullstack_e2e.py` | alterado | `M4` | Testes full-stack de CORS opt-in + pareamento via ticket + reuso bloqueado + `/pair-ticket` loopback + marcadores atualizados de `sw.js` v3 e UI mobile |
| `scripts/start-local.ps1` | alterado | `M5` | Parâmetro `-ExposeLan`, descoberta real de IPv4 ativos (sem `0.0.0.0`/APIPA/loopback), QR Unicode local via `python -m cras_atas.pairing` em `-ExposeTailscale` e `-ExposeLan`, checklist de Firewall Windows 11 |
| `Docs/ACESSO-MOBILE.md` | novo | `M6` | Guia completo `"Como rodar e acessar do celular"` em PT-BR claro (Tailscale HTTPS, LAN Wi-Fi, pareamento QR, PWA Android/iOS, Firewall Windows 11 e diagnóstico; zero IPs privados reais / hostnames `.ts.net` reais) |
| `README.md` | alterado | `M6` | Destaque/link para `Docs/ACESSO-MOBILE.md`, documentação de `-ExposeLan` e `CRAS_CORS_ORIGINS` |
| `Docs/PRIVACY.md` | alterado | `M6` | Documentação de ticket efêmero de pareamento, CORS opt-in e `localStorage["cras_api_base"]` sem dados pessoais/tokens |

> **Invariante de isolamento:** nenhum arquivo aparece em mais de uma fatia **paralela na mesma leva**. A fatia `M1b` modifica um subconjunto dos arquivos backend de `M1`, mas depende explicitamente de `M1` já mergeado na `sandbox/acesso-mobile` e possui **interseção vazia** com `M2`, `M3`, `M4`, `M5` e `M6`, podendo rodar em paralelo com `M4` e `M5` na Leva 2 (ou antes do G5) sem conflito. Todas as mudanças que tocam `frontend/index.html`, `frontend/js/views.js` e `frontend/js/app.js` (`#38`, `#39`, `#40`, `#41`, `#42`, `#43`, `#44`, `#45`, `#47`, consumo `#pair=`, modal de conexão) permanecem consolidadas em **`M4` (Dev-1 sênior)**.

---

## 2. Ordem do trabalho (DAG em 3 Levas)

```mermaid
flowchart LR
    subgraph L1["Leva 1 (3 fatias em paralelo · 0 conflitos)"]
        M1["M1 · Senior (Dev-1)<br/>Backend Auth/Ticket/CORS/QR"]
        M2["M2 · Padrao (Dev-2)<br/>api.js + recorder.js + contratos"]
        M3["M3 · Padrao (Dev-3)<br/>app.css + print.css"]
    end
    subgraph L2["Leva 2 (ate 3 fatias em paralelo · 0 conflitos)"]
        M1b["M1b · Senior (Dev-1 sugerido)<br/>Rate limiting /auth/pair*"]
        M4["M4 · Senior (Dev-1)<br/>PWA Integrada + Full-Stack E2E"]
        M5["M5 · Padrao (Dev-2)<br/>scripts/start-local.ps1"]
    end
    subgraph L3["Leva 3 (Fechamento e validacao real)"]
        M6["M6 · Padrao (Dev-3)<br/>Docs/ACESSO-MOBILE.md + README + PRIVACY"]
    end

    M1 --> M1b
    M1 --> M4
    M2 --> M4
    M3 --> M4
    M1 --> M5
    M1b --> M6
    M4 --> M6
    M5 --> M6
```

---

## 3. Fatias

| Fatia | Leva | Perfil do Dev | Depende de | Risco | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **M1** | 1 | `sênior` (Dev-1) | — | alto | `.env.example`, `backend/cras_atas/config.py`, `backend/cras_atas/logging_utils.py`, `backend/cras_atas/schemas.py`, `backend/cras_atas/auth.py`, `backend/cras_atas/pairing.py` (novo), `backend/cras_atas/routes/auth.py`, `backend/cras_atas/main.py`, `tests/unit/test_auth_and_config.py`, `tests/unit/test_health_and_auth_routes.py`, `tests/unit/test_pairing_qr.py` (novo) | `CRAS_CORS_ORIGINS` (validação estrita anti-`*` + `CORSMiddleware` opt-in mais externo), ticket efêmero HMAC-SHA256 (TTL 300s, uso único em `PairingTicketStore`), `/api/v1/auth/pair` aceitando `token` ou `ticket`, `/api/v1/auth/pair-ticket` loopback-only/autenticado, `SameSite=None; Secure` exclusivo para cross-origin HTTPS autorizado, redaction de ticket nos logs, encoder QR pure-Python + CLI `python -m cras_atas.pairing`. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py tests/unit/test_pairing_qr.py -v`; `uv run pytest tests/unit -v` |
| **M1b** | 2 | `sênior` (Dev-1 sugerido; alternativo Dev-2 após `M5`) | `M1` | médio | `backend/cras_atas/schemas.py`, `backend/cras_atas/auth.py`, `backend/cras_atas/routes/auth.py`, `backend/cras_atas/main.py`, `tests/unit/test_auth_and_config.py`, `tests/unit/test_health_and_auth_routes.py` | Rate limiting defensivo leve em memória (`PairingRateLimiter`, 100% stdlib com `threading.Lock`, clock injetável e `max_keys` limitado): `/api/v1/auth/pair` contabiliza falhas (`10/60s` por `client.host` e `30/60s` global, sem confiar em `X-Forwarded-For`) e `/api/v1/auth/pair-ticket` limita emissões (`10/60s` por `client.host`); retorna `429 Too Many Requests` com envelope `ErrorCode.RATE_LIMITED` (`"rate_limited"`), `Retry-After`, `Cache-Control: no-store` e evento `pair_rate_limited` sem credenciais. Zero novas dependências, zero migração SQLite. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py -v`; `uv run pytest tests/unit -v` |
| **M2** | 1 | `padrão` (Dev-2) | — | baixo | `frontend/js/api.js`, `frontend/js/recorder.js`, `tests/unit/test_frontend_static_and_contracts.py` | `API_BASE` dinâmico (`localStorage["cras_api_base"]` > `globalThis.CRAS_API_BASE` > `""`) com `getApiBase`, `setApiBase`, `resetApiBase`, `normalizeApiBase`, `isCrossOrigin`, `credentials` condicional (`"same-origin"` vs `"include"`), `pairTicket`, `requestPairTicket`, `checkHealthAt`; medidor Web Audio API em `MeetingRecorder` (`AnalyserNode`, RMS ~120 ms, evento `level` com detecção de silêncio `>= 4s`, degradação graciosa e `AudioContext.close()`). | `uv run ruff check tests`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` |
| **M3** | 1 | `padrão` (Dev-3) | — | baixo | `frontend/css/app.css`, `frontend/css/print.css` | CSS responsivo `360px`–`430px` (zero overflow horizontal, safe areas, `100dvh`), foco contrastante por superfície (`#40`, mantendo regra base `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`), `.check-row` `>= 44px`, `.audio-meter` e `.audio-silence-alert` (`#39`), `.file-picker` (`#41`), `.delivery-actions-bar` sticky (`#38`), `.editor-sticky-bar` sticky (`#47`), `.btn-subtle-danger` e `.btn-tertiary-danger` (`#44`), `.offline-banner` (`#43`), `.qr-panel`, e ajustes `@media print`. | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v` |
| **M4** | 2 | `sênior` (Dev-1) | `M1`, `M2`, `M3` | alto | `frontend/index.html`, `frontend/js/views.js`, `frontend/js/app.js`, `frontend/sw.js`, `tests/integration/test_fullstack_e2e.py` | Integração completa da PWA mobile (consolidando `index.html`/`views.js`/`app.js` sem conflito): consumo automático `#pair=` com `history.replaceState`, estado offline com bloqueio preventivo + `"Tentar de novo"` sem reload (`#43`), modal `"Conexão com o PC"`, QR sob demanda na aba Privacidade, entregável da ata primeiro na ordem real do DOM com selo `"Ata pronta"` e barra sticky (`#38`), `"Compartilhar"` primário no mobile + `"Baixar arquivo de texto"` (`#45`), medidor ao vivo + `"Descartar"` discreto (`#39`), upload PT-BR `"Escolher arquivo de áudio"` (`#41`), reprocessamento com padrão seguro (`#42`), rebaixamento de `"Excluir"` no Histórico/Processamento (`#44`), barra sticky de edição (`#47`), `sw.js` v3, full-stack E2E + auditoria visual `openbot_browser` (`360×800` e `390×844`). | `uv run ruff check backend tests`; `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; auditoria visual `openbot_browser` em `360×800` e `390×844` |
| **M5** | 2 | `padrão` (Dev-2) | `M1` | baixo | `scripts/start-local.ps1` | Parâmetro `-ExposeLan` (equivalente a `-BindHost 0.0.0.0`, preservando retrocompatibilidade), descoberta real de IPv4 ativos (Wi-Fi/Ethernet, filtrando `127.*`, `169.254.*` e interfaces desconectadas — nunca exibindo apenas `0.0.0.0`), chamada a `uv run --locked python -m cras_atas.pairing --url <url>` para gerar ticket efêmero + imprimir QR Unicode no terminal em `-ExposeTailscale` e `-ExposeLan`, aviso de HTTP/microfone e orientação curta de Firewall do Windows 11. | Execução de smoke PowerShell validando sintaxe AST, descoberta LAN e geração de QR com token sintético em variável de ambiente; `scripts/verify-hygiene.ps1` |
| **M6** | 3 | `padrão` (Dev-3) | `M1b`, `M4`, `M5` | baixo | `Docs/ACESSO-MOBILE.md` (novo), `README.md`, `Docs/PRIVACY.md` | Guia passo a passo `"Como rodar e acessar do celular"` validado contra os comandos reais de `M5` e rótulos reais da UI de `M4` (Tailscale HTTPS, LAN Wi-Fi + explicação HTTP/microfone, pareamento QR/manual, instalação PWA Android/iOS, Firewall Windows 11 e diagnóstico `"Tentar de novo"`), atualização de `README.md` e transparência LGPD em `Docs/PRIVACY.md` (ticket efêmero, CORS opt-in, `localStorage["cras_api_base"]`). | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1`; `git diff --check`; revisão 1:1 dos comandos e rótulos contra `scripts/start-local.ps1` e `frontend/` |

---

## 4. Contratos e assinaturas exatas entre fatias

Esta seção trava interfaces, assinaturas, rotas, seletores CSS e IDs DOM para que `M1`, `M2` e `M3` rodem em paralelo na Leva 1 e se encaixem em `M4` e `M5` na Leva 2 sem retrabalho.

### 4.1 Contrato Backend (`M1` → `M4`, `M5`)

#### `backend/cras_atas/config.py` e `.env.example`
- Novo campo em `Settings`:
  ```python
  cors_origins: str = ""
  ```
- Validador `@field_validator("cors_origins")`:
  - Faz split por `,`, remove espaços e ignora itens vazios apenas se a string inteira estiver vazia; caso contrário, rejeita entrada vazia entre vírgulas ou qualquer origem inválida com `ValueError`.
  - **Rejeita obrigatoriamente:** `*`, qualquer item contendo `*`, esquemas fora de `{"http", "https"}`, ausência de `hostname`, ou presença de `path` (exceto `""`), `params`, `query`, `fragment`, `username` ou `password`.
  - Normaliza removendo barra final (`/`) e mantendo minúsculas no esquema/host.
- Propriedade derivada:
  ```python
  @property
  def cors_origins_list(self) -> tuple[str, ...]: ...
  ```
- `.env.example`: adicionar `CRAS_CORS_ORIGINS=` na seção `# --- Rede ---` (e atualizar `PLAN_DEFAULTS` em `tests/unit/test_auth_and_config.py`).

#### `backend/cras_atas/logging_utils.py`
- Adicionar ao `_TOKEN_PATTERNS`:
  - `(re.compile(r"\bv1\.\d+\.[0-9a-fA-F]{16}\.[0-9a-fA-F]{32}\b"), REDACTED)`
  - Incluir `pair[_-]?ticket|ticket` no grupo de chaves sensíveis `key=valor`.
- Não adicionar nenhum campo PII em `SAFE_FIELDS`.

#### `backend/cras_atas/schemas.py`
- `PairRequest`:
  ```python
  class PairRequest(_Model):
      token: Annotated[str, StringConstraints(min_length=1, max_length=512)] | None = None
      ticket: Annotated[str, StringConstraints(min_length=1, max_length=512)] | None = None

      @model_validator(mode="after")
      def _exactly_one_credential(self) -> PairRequest:
          if bool(self.token) == bool(self.ticket):
              raise ValueError("Informe exatamente um campo: token ou ticket.")
          return self
  ```
- `PairTicketResponse`:
  ```python
  class PairTicketResponse(_Model):
      ticket: str
      expires_in_sec: int = Field(ge=1)
      qr_size: int = Field(ge=21)
      qr_svg_path: str
  ```
  *(Nota: `HealthResponse` mantém exatamente os 11 campos atuais — zero alteração em `/api/v1/health`.)*

#### `backend/cras_atas/auth.py`
- Constantes:
  - `PAIR_TICKET_TTL_SEC = 300`
  - `PAIR_TICKET_MAX_FUTURE_SEC = 600`
  - `_PAIR_TICKET_CONTEXT = "cras-pair-v1"`
  - `PUBLIC_API_PATHS` **permanece inalterado**: `frozenset({"/api/v1/health", "/api/v1/auth/pair", "/api/v1/auth/logout"})` (preservando o teste estrito em `test_auth_and_config.py`).
- Funções e classes exportadas:
  - `create_pair_ticket(access_token: str, *, ttl_sec: int = PAIR_TICKET_TTL_SEC, now: int | None = None) -> str`: retorna `f"v1.{exp}.{nonce}.{sig}"` onde `nonce = secrets.token_hex(8)` e `sig = hmac.new(access_token.encode("utf-8"), f"cras-pair-v1:{exp}:{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]`.
  - `class PairingTicketStore`: thread-safe (`threading.Lock`), armazena `dict[str, int]` (`nonce -> exp_unix`), limita tamanho (ex.: `max_entries=4096` com purga automática de expirados) e expõe `consume(ticket: str, access_token: str, *, now: int | None = None) -> bool` (valida formato, expiração `now <= exp <= now + PAIR_TICKET_MAX_FUTURE_SEC`, HMAC em tempo constante via `hmac.compare_digest`, e rejeita `nonce` já consumido).
  - `is_direct_loopback_request(scope: Mapping[str, Any]) -> bool`: retorna `True` **somente** quando `client[0] in {"127.0.0.1", "::1"}` **E** nenhum dos cabeçalhos `x-forwarded-for`, `x-forwarded-host`, `x-forwarded-proto`, `forwarded` está presente na requisição (garantindo que Tailscale Serve / proxies externos nunca passem como loopback direto sem autenticação!).
  - `is_allowed_cross_origin_https(scope: Mapping[str, Any], allowed_origins: Sequence[str]) -> bool`: retorna `True` somente quando `is_https_request(scope)` é `True`, existe cabeçalho `Origin` em `allowed_origins`, e `Origin` difere da origem do `Host` atual.
  - `session_cookie_params(secure: bool, *, cross_origin_https: bool = False) -> dict[str, Any]`: retorna `samesite="none"` e `secure=True` **apenas** se `cross_origin_https and secure`; em todos os outros casos mantém `samesite="strict"` e `secure=secure` (100% retrocompatível com assinatura existente `session_cookie_params(secure=...)`).
  - `LocalTokenAuthMiddleware`:
    - Quando `scope["type"] == "http"` e `scope.get("method") == "OPTIONS"`: se o middleware externo de CORS estiver ativo, `CORSMiddleware` já intercepta preflights antes; adicionalmente, para `/api/v1/auth/pair-ticket`, permite passar se `is_direct_loopback_request(scope)` ou `is_authorized(scope, self._access_token)`.

#### `backend/cras_atas/routes/auth.py` e `backend/cras_atas/main.py`
- `POST /api/v1/auth/pair`:
  - Se `payload.token`: valida `verify_token(payload.token, settings.access_token)`.
  - Se `payload.ticket`: valida `store.consume(payload.ticket, settings.access_token)` (reuso ou expirado → `401 unauthorized`, sem ecoar o ticket).
  - Emite cookie `cras_session` com `session_cookie_params(secure=https, cross_origin_https=is_allowed_cross_origin_https(request.scope, settings.cors_origins_list))`.
  - Registra `log_event` sem PII/token/ticket (`pair_succeeded` / `pair_failed`).
- `POST /api/v1/auth/pair-ticket`:
  - Requer `settings.auth_required` (senão `400 validation_error`).
  - Valida novamente `is_direct_loopback_request(request.scope)` ou `is_authorized(request.scope, settings.access_token)` (defesa em profundidade; senão `401 unauthorized`).
  - Gera ticket via `create_pair_ticket(settings.access_token)`, gera matriz QR do `url` opcional enviado (ou da origem da requisição + `/#pair=<ticket>` — para não exigir body, aceita body opcional `{"base_url": "..."}` validado em `http(s)://`, default `""` devolvendo `qr_size` e `qr_svg_path` para o fragmento/URL construída) e retorna `PairTicketResponse` com `Cache-Control: no-store`.
- `POST /api/v1/auth/logout`: usa os mesmos atributos `secure`/`samesite` ao deletar o cookie.
- `main.py`:
  - Inicializa `app.state.pairing_store = PairingTicketStore()`.
  - Ordem de registro de middlewares (lembrando que em Starlette o último adicionado executa primeiro):
    1. `app.add_middleware(ApiNoStoreMiddleware)`
    2. `app.add_middleware(LocalTokenAuthMiddleware, access_token=settings.access_token)`
    3. Se `settings.cors_origins_list`:
       ```python
       app.add_middleware(
           CORSMiddleware,
           allow_origins=list(settings.cors_origins_list),
           allow_credentials=True,
           allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
           allow_headers=["Content-Type", "Accept", "X-Cras-Token"],
           expose_headers=["Content-Disposition"],
           max_age=600,
       )
       ```

#### `backend/cras_atas/pairing.py` (QR pure-Python + CLI para `M5`)
- Zero dependências externas (100% stdlib Python: Reed-Solomon sobre `GF(256)` polinômio `0x11D`, Byte mode, ECC Level L, versões 1–10 suportando até 271 bytes UTF-8 — URL HTTPS Tailscale + `#pair=v1.<10d>.<16h>.<32h>` tem ~105 bytes, cabendo confortavelmente na versão 5–6!).
- API pública:
  - `encode_qr_matrix(data: str) -> list[list[bool]]` (matriz quadrada com quiet zone ou parâmetro `border: int = 2`)
  - `render_qr_unicode(data: str, *, border: int = 2) -> str` (usa blocos `█`, `▀`, `▄`, ` ` em pares de linhas para manter proporção 1:1 no terminal PowerShell)
  - `render_qr_svg_path(data: str, *, border: int = 2) -> tuple[int, str]` (retorna `(size, path_d)` para renderização segura via `document.createElementNS("http://www.w3.org/2000/svg", "path")` — zero `innerHTML`!)
- CLI `python -m cras_atas.pairing`:
  - Argumentos: `--url <base_url>` (obrigatório, `http://` ou `https://`), `--ttl <segundos>` (default `300`), lê `CRAS_ACCESS_TOKEN` do ambiente (nunca passa o token na linha de comando/argv!).
  - Saída padrão (UTF-8): imprime o QR Unicode de `<base_url>/#pair=<ticket>` e a validade (`5 min`, uso único), **nunca** imprimindo o `CRAS_ACCESS_TOKEN` na URL do QR.

### 4.1b Contrato de Rate Limiting Defensivo (`M1b`, pós-`M1`)

Reconcilia integralmente o requisito *"Rate limiting defensivo leve"* de `spec.md` (Design → RF-M03, Segurança) sem introduzir dependências externas nem alterar `.env.example`, `PUBLIC_API_PATHS`, `HealthResponse` ou o schema SQLite:

- **`backend/cras_atas/schemas.py`:**
  - Adicionar `RATE_LIMITED = "rate_limited"` em `ErrorCode`.
- **`backend/cras_atas/auth.py`:**
  - Constantes:
    - `PAIR_RATE_WINDOW_SEC = 60`
    - `PAIR_FAIL_LIMIT_PER_IP = 10`
    - `PAIR_FAIL_LIMIT_GLOBAL = 30`
    - `PAIR_TICKET_LIMIT_PER_IP = 10`
    - `PAIR_RATE_MAX_KEYS = 4096`
    - `RATE_LIMITED_MESSAGE = "Muitas tentativas em pouco tempo. Aguarde antes de tentar novamente."`
  - Helper `rate_limited_response(retry_after_sec: int) -> JSONResponse`: retorna status `429`, payload `error_payload(ErrorCode.RATE_LIMITED, RATE_LIMITED_MESSAGE)` e headers `{"Retry-After": str(max(1, int(retry_after_sec))), "Cache-Control": "no-store"}`.
  - Classe `PairingRateLimiter`: thread-safe (`threading.Lock`), 100% stdlib (`collections.deque`, `time.monotonic` com parâmetro opcional `now: float | None = None` para testes determinísticos), com purga automática de entradas expiradas e limite de cardinalidade `max_keys` (em saturação de chaves novas, falha fechado usando o teto global — nunca cresce memória sem limite):
    - `check_pair(client_ip: str, *, now: float | None = None) -> int`: retorna `0` se permitido, ou `retry_after_sec >= 1` se o `client_ip` atingiu `PAIR_FAIL_LIMIT_PER_IP` ou se o contador global atingiu `PAIR_FAIL_LIMIT_GLOBAL` na janela de `60 s`.
    - `record_pair_failure(client_ip: str, *, now: float | None = None) -> None`: registra timestamp de falha para `client_ip` e para o balde global (sucessos **não** consomem cota de erro).
    - `check_and_record_pair_ticket(client_ip: str, *, now: float | None = None) -> int`: retorna `0` registrando a emissão se abaixo de `PAIR_TICKET_LIMIT_PER_IP` na janela de `60 s`, ou `retry_after_sec >= 1` sem emitir novo ticket caso atingido.
- **`backend/cras_atas/routes/auth.py` e `backend/cras_atas/main.py`:**
  - `main.py` inicializa `app.state.pairing_rate_limiter = PairingRateLimiter()`.
  - `routes/auth.py` obtém via `_pairing_rate_limiter(request)` (com fallback lazy idêntico a `_pairing_store`) e deriva `client_ip = request.client.host if request.client else "unknown"` (**nunca** confiar em `X-Forwarded-For` como chave de rate limit, evitando spoof de IP na LAN; atrás de Tailscale Serve em loopback, o teto global complementa a proteção).
  - Em `POST /api/v1/auth/pair`: chama `check_pair(client_ip)` antes de validar `token`/`ticket`; se bloqueado, emite `log_event(logger, "pair_rate_limited", logging.WARNING, pair_method=method, status_code=429)` (zero token/ticket) e retorna `rate_limited_response(retry_after)`; em caso de `401`, chama `record_pair_failure(client_ip)`.
  - Em `POST /api/v1/auth/pair-ticket`: após validar `settings.auth_required` e autorização (`is_direct_loopback_request` ou `is_authorized`), chama `check_and_record_pair_ticket(client_ip)`; se bloqueado, emite `log_event(logger, "pair_rate_limited", logging.WARNING, status_code=429)` e retorna `rate_limited_response(retry_after)`.

### 4.2 Contrato Frontend Rede e Áudio (`M2` → `M4`)

#### `frontend/js/api.js`
- Constante de storage: `const API_BASE_STORAGE_KEY = "cras_api_base";` (armazena somente URL `http(s)://host[:port]`, **nunca** tokens).
- Exports preservados e novos (todos usados em `M4` e validados em `test_frontend_static_and_contracts.py`):
  - `export const API_BASE` (valor inicial para retrocompatibilidade)
  - `export function normalizeApiBase(raw)` → retorna `""` para vazio, ou `"http(s)://host[:port]"` removendo `/` final e sufixo `/api/v1`; lança `ApiError` com `code: "invalid_api_base"` se esquema não for `http:`/`https:` ou tiver credenciais embutidas.
  - `export function getApiBase()` → precedência: `localStorage[API_BASE_STORAGE_KEY]` (se disponível e válido) > `globalThis.CRAS_API_BASE` > `""`.
  - `export function setApiBase(raw)` → normaliza e salva em `localStorage` (ou remove se vazio); retorna a base normalizada.
  - `export function resetApiBase()` → remove `localStorage[API_BASE_STORAGE_KEY]`.
  - `export function isCrossOrigin(baseUrl = getApiBase())` → compara `new URL(baseUrl).origin !== window.location.origin` quando `baseUrl` não é vazio.
  - `request(...)`: usa `getApiBase()` em `buildUrl(...)` e define `credentials: isCrossOrigin(base) ? "include" : "same-origin"` (mantendo a string literal `"same-origin"` para o contrato).
  - `export function checkHealthAt(baseUrl, { signal } = {})` → valida `normalizeApiBase(baseUrl)` e consulta `${base}/api/v1/health` sem mutar o `localStorage` ainda (permite testar antes de salvar no modal `"Conexão com o PC"`).
  - `export function pairToken(token, { signal } = {})` (preservado)
  - `export function pairTicket(ticket, { signal } = {})` → `POST /auth/pair` com `{ ticket }`.
  - `export function requestPairTicket({ baseUrl = "", signal } = {})` → `POST /auth/pair-ticket` com `{ base_url: baseUrl }`.

#### `frontend/js/recorder.js`
- `MeetingRecorder` adiciona monitoramento não-bloqueante via Web Audio API:
  - Constantes: `LEVEL_INTERVAL_MS = 120`, `SILENCE_THRESHOLD_RMS = 0.015`, `SILENCE_ALERT_MS = 4000`.
  - Em `start()`, após obter `stream`: inicializa `AudioContext` + `createMediaStreamSource(stream)` + `AnalyserNode` (`fftSize = 256`) dentro de `try { ... } catch { this._emit("level", { supported: false, rms: 0, percent: 0, silentMs: 0, isSilent: false }); }`.
  - Durante `recording`, a cada `LEVEL_INTERVAL_MS`, lê `getByteTimeDomainData(buf)`, calcula RMS normalizado `[0..1]`, converte em `percent = Math.min(100, Math.round(rms * 350))`, acumula `silentMs` quando `rms < SILENCE_THRESHOLD_RMS` (zerando ao detectar sinal) e emite:
    ```js
    this._emit("level", {
      supported: true,
      rms,
      percent,
      silentMs,
      isSilent: silentMs >= SILENCE_ALERT_MS,
    });
    ```
  - Em `pause()`: pausa amostragem sem disparar alerta de silêncio; em `resume()`: retoma resetando `silentMs = 0`.
  - Em `_teardown()` (chamado por `stop()` e `discard()`): limpa timer do medidor, desconecta nós e chama `audioContext.close().catch(() => {})`.

### 4.3 Contrato CSS / DOM (`M3` ↔ `M4`)

Para que `M3` (`app.css`, `print.css`) rode em paralelo na Leva 1 e `M4` (`index.html`, `views.js`, `app.js`) encaixe exatamente na Leva 2, ficam travados os seguintes seletores e IDs:

| Componente / Issue | Classes CSS (`M3`) | IDs / Atributos DOM (`M4`) |
| --- | --- | --- |
| **Foco contrastante (`#40`)** | Manter regra base `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }` em `app.css`; sobrescrever `.site-header :focus-visible, .tab-bar :focus-visible, .capture-region :focus-visible { outline: 2px solid var(--ink-on-dark); outline-offset: 4px; }` e `.main-content :focus-visible, .delivery-surface :focus-visible, dialog :focus-visible, .site-footer :focus-visible { outline: 2px solid var(--ink-dark); outline-offset: 4px; }`. | Todos os botões, links, inputs, selects, `<summary>`, abas e diálogos. |
| **Checkbox `>= 44 px` (`#40`)** | `.check-row { display: flex; min-height: var(--target-min); align-items: center; gap: var(--space-3); padding: var(--space-2) 0; cursor: pointer; }` + `.check-row input[type="checkbox"] { width: 1.5rem; height: 1.5rem; min-height: 0; margin: 0; flex: none; accent-color: var(--ink-dark); }`. | `#consent-check`, `#include-transcript`. |
| **Banner Offline (`#43`)** | `.offline-banner` (faixa de alerta clara com `.btn-row` inline, botão primário `"Tentar de novo"` e secundário `"Configurar conexão"`), `.health-trigger` (botão no header `min-height: 44px`, borda discreta, clicável para abrir `#connection-dialog`), `.offline-action-hint` (explicação junto às ações desabilitadas). | `#offline-banner`, `#btn-retry-connection`, `#btn-open-connection`, `#connection-dialog`, `#connection-form`, `#connection-url`, `#connection-reset`, `#connection-status`, `#health-status`. |
| **Medidor de Áudio + Descartar (`#39`)** | `.audio-meter-wrap`, `.audio-meter-track` (altura `0.625rem`, borda `var(--border-dark)`, fundo transparente), `.audio-meter-fill` (fundo `var(--ink-on-dark)`, transição curta desativada em `prefers-reduced-motion`), `.audio-silence-alert` (texto `var(--state-recording-dark)`), `.capture-secondary-actions` (`margin-top: var(--space-6); display: flex; justify-content: flex-start;`), `.btn-subtle-danger` (sem fundo cheio, borda suave `var(--border-dark)` no escuro ou `var(--border-light)` no claro, `min-height: var(--target-min)`, menor peso visual). | `#audio-meter-wrap`, `#audio-meter` (`role="meter"`, `aria-valuemin="0"`, `aria-valuemax="100"`, `aria-valuenow`), `#audio-meter-fill`, `#audio-silence-alert`, `#btn-discard`. |
| **Upload PT-BR (`#41`)** | `.file-picker` (coluna com botão `.btn-file-choose` `min-height: var(--target-primary)` largura total, `.file-picker-summary` exibindo nome/tamanho em PT-BR e `.file-picker-actions` com `"Trocar arquivo"` / `"Remover"` `min-height: var(--target-min)`). | `#import-file` (`.visually-hidden`), `#btn-choose-file`, `#import-file-name`, `#btn-change-file`, `#btn-remove-file`. |
| **Reunião Entregável-Primeiro (`#38`, `#45`, `#42`)** | `.meeting-ready-badge` (selo monocromático `"Ata pronta"`), `.meeting-meta-compact` (linha enxuta de data · duração · origem), `.delivery-actions-bar` (`position: sticky; top: 0; z-index: 10; background: var(--bg-snow); border-bottom: 1px solid var(--border-light); padding: var(--space-3) 0;`), `.support-section` (acordeões `<details class="card support-card">` para Participantes, Transcrição e Opções da reunião). | `#view-reuniao` renderiza primeiro `.delivery-surface` (ata + barra sticky com `"Compartilhar"` primário no mobile + `"Baixar arquivo de texto"`) e depois `.support-section` (Participantes, Transcrição, `#reprocessar-motor` com padrão seguro `#42`). |
| **Ações Destrutivas Rebaixadas (`#44`)** | `.btn-tertiary-danger` (borda transparente ou hairline sutil, texto `var(--ink-muted-light)`, `min-height: var(--target-min); min-width: var(--target-min); padding: var(--space-2) var(--space-3);`, hover sublinhado/borda; no Histórico alinhado à direita com `margin-left: auto`; no Processamento em `.danger-footer` separado abaixo da ação útil `"Voltar ao histórico"`). | Botões de exclusão no Histórico e em `#processamento`. |
| **Barra Sticky de Edição (`#47`)** | `.editor-sticky-bar` (`position: sticky; bottom: 0; z-index: 10; margin-top: var(--space-4); padding: var(--space-3) 0 max(var(--space-3), env(safe-area-inset-bottom)); background: var(--bg-snow); border-top: 1px solid var(--border-light);`), `.minutes-editor input, .minutes-editor textarea, .minutes-editor select { scroll-margin-bottom: 6.5rem; }`. | `#editor-sticky-bar` dentro de `.minutes-editor` com `"Cancelar edição"` e `"Salvar ata"`. |
| **QR Local no PC (`RF-M03`)** | `.qr-panel` (card claro `#F2F5F7` com `<svg class="qr-svg">` `width: min(240px, 100%); height: auto;`, fundo branco e módulo `#07080A` para alto contraste de leitura pela câmera). | `#btn-show-qr`, `#qr-panel`, `#qr-svg-host`, `#qr-countdown`. |

---

## 5. Estratégia de bootstrap, runtime e cache no Windows 11

- **Zero novas dependências:** `pyproject.toml` e `uv.lock` não mudam (`git diff 1d1f0a91e06dcedc4f0eea745ff3105cb28fe967 -- pyproject.toml uv.lock` deve ser vazio).
- **Bootstrap reproduzível:** em qualquer worktree de Dev/QA no Windows 11 PowerShell 5.1:
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels
  ```
- **Cache compartilhado de modelos:** permanece em `%LOCALAPPDATA%\cras-atas\models` (compartilhado entre worktrees, fora do Git); esta feature **não** altera pipeline ML nem requer download extra de modelos para validar `M1`–`M6`.
- **Smart App Control:** nenhuma biblioteca nativa/DLL adicionada; `backend/cras_atas/pairing.py` é 100% Python padrão.

---

## 6. Testes que provam

| RF / CA | Teste | Comando (Windows PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- |
| `RF-M02` / `CA-M01` | Validação de `CRAS_CORS_ORIGINS` (aceita origens válidas, rejeita `*` e inválidas), preflight `OPTIONS` sem `401`, headers `Access-Control-Allow-Origin` + `Allow-Credentials` apenas para allowlist | `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py -v` | Exit 0; `*` rejeitado com `ValidationError`; `OPTIONS` retorna `200` com headers CORS; origem não autorizada não recebe `Access-Control-Allow-Origin`. |
| `RF-M03` / `CA-M01`, `CA-M03` | Ticket HMAC-SHA256 TTL 300s, consumo único (reuso -> `401`), expiração (`401`), `/auth/pair-ticket` bloqueado se houver `X-Forwarded-For` sem auth, redaction do ticket nos logs, encoder QR pure-Python + CLI `--url` | `uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py tests/unit/test_pairing_qr.py -v` | Exit 0; 1º uso do ticket retorna `200` + cookie `HttpOnly`; 2º uso retorna `401`; `CRAS_ACCESS_TOKEN` e ticket ausentes nos logs; QR Unicode e SVG path gerados sem rede nem DLLs. |
| `RF-M03` (`M1b` / `AC-M06`) | Rate limiting defensivo leve em `/api/v1/auth/pair` (falhas: `10/60s` por IP, `30/60s` global, sem confiar em `X-Forwarded-For`) e `/api/v1/auth/pair-ticket` (`10/60s` por IP), reset determinístico após janela e redaction em `pair_rate_limited` | `uv run ruff check backend tests; uv run pytest tests/unit/test_auth_and_config.py tests/unit/test_health_and_auth_routes.py -v` | Exit 0; após limite retorna `429` com `error.code == "rate_limited"`, `Retry-After >= 1` e `Cache-Control: no-store`; janela reseta após `60s`; pareamento legítimo abaixo do limite retorna `200`; zero token/ticket em log `pair_rate_limited`. |
| `RF-M02`, `RF-M06` (base JS) | Contrato estático de `api.js` (`getApiBase`/`setApiBase`/`resetApiBase`/`isCrossOrigin`/`credentials`/`pairTicket`/`checkHealthAt`) e `recorder.js` (`AnalyserNode`, evento `level`, silêncio `4000 ms`, `close()`) + zero `innerHTML` | `uv run pytest tests/unit/test_frontend_static_and_contracts.py -v; powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all` | Exit 0; 0 ocorrências de `innerHTML`/`outerHTML`/`eval`; tokens Cras, regra `:focus-visible`, alvos `44px`/`56px` e bypass `/api/` no `sw.js` íntegros. |
| `RF-M01`, `RF-M03` / `CA-M03` | Smoke de `scripts/start-local.ps1` (parse PowerShell sem erros, descoberta de IPv4 real excluindo `0.0.0.0`/`127.*`/`169.254.*`, CLI `pairing` gerando QR sem vazar token bruto na URL) | `$env:CRAS_ACCESS_TOKEN='0'*64; uv run python -m cras_atas.pairing --url https://exemplo.invalid` + verificação AST de `scripts/start-local.ps1` | Exit 0; QR Unicode impresso com `#pair=v1....`, sem o token bruto na saída. |
| `RF-M01`..`RF-M09` / `CA-M01`..`CA-M04` | Ciclo full-stack com Uvicorn real (CORS cross-origin + pareamento via ticket + reuso bloqueado + upload/status/edição/export/delete LGPD + marcadores UI mobile e SW v3) | `uv run ruff check backend tests; uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v` | Exit 0; 100% da suíte unitária + integração verde sem regressão e sem resíduos em disco/SQLite/logs. |
| `RF-M04`..`RF-M07`, `RF-M09` / `CA-M02`, `CA-M04` | Auditoria mobile real no `openbot_browser` em `360×800` e `390×844` contra `http://127.0.0.1:8420` | Subir servidor local (`scripts/start-local.ps1`) e inspecionar via `openbot_browser`: (1) `scrollWidth <= innerWidth` em todas as telas; (2) reunião concluída mostra `"Ata pronta"`, resumo/decisões/ações e `"Compartilhar"` na 1ª dobra sem rolagem, sem `"Baixar .md"`; (3) foco visível em `#btn-record` (fundo `#07080A`, outline `#F2F5F7`) e controles claros; (4) checkbox + label `>= 44px`; (5) `"Escolher arquivo de áudio"` 100% PT-BR sem `"Choose File"`; (6) reprocessar pré-seleciona motor pronto (zero download automático); (7) barra sticky de salvar/cancelar visível ao rolar editor longo; (8) histórico e processamento com `"Excluir"` discreto; (9) simular backend offline → botões desabilitados + `"Tentar de novo"` reconecta sem reload. | 0 erros de console/rede, 0 overflow horizontal, 100% dos itens `CA-M02` e `CA-M04` comprovados por evidência DOM/visual. |
| `RF-M08` / `CA-M05` | Higiene de repositório público e conformidade do guia `Docs/ACESSO-MOBILE.md` + `README.md` + `Docs/PRIVACY.md` | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1; git diff --check; git diff 1d1f0a91e06dcedc4f0eea745ff3105cb28fe967 -- pyproject.toml uv.lock` | Exit 0; `[PASS] Repository hygiene audit passed.`; zero IPs privados reais ou hostnames `.ts.net` hardcoded; `pyproject.toml`/`uv.lock` sem diff. |

---

## 7. Riscos, mitigações e alternativas não escolhidas

| Risco | Severidade | Fatia(s) | Mitigação obrigatória |
| --- | --- | --- | --- |
| **Vazamento de credencial em URL/QR/logs** | Alto | `M1`, `M4`, `M5` | Ticket HMAC-SHA256 nunca contém `CRAS_ACCESS_TOKEN`; TTL 300s + uso único; fragmento `#pair=` nunca trafega em HTTP e é apagado com `history.replaceState` antes do término da requisição; `logging_utils.py` redige `v1.<exp>.<nonce>.<sig>`. |
| **Exposição indevida de `/api/v1/auth/pair-ticket` via proxy Tailscale Serve** | Alto | `M1` | `is_direct_loopback_request` exige `client.host in {"127.0.0.1", "::1"}` **E** ausência total de `X-Forwarded-For`/`X-Forwarded-Host`/`X-Forwarded-Proto`/`Forwarded`; qualquer requisição vinda atrás de Tailscale Serve sem sessão válida recebe `401`. |
| **CORS permissivo ou preflight `OPTIONS` bloqueado por auth** | Alto | `M1` | `CRAS_CORS_ORIGINS` vazio por padrão, validador rejeita `*`, `CORSMiddleware` montado como middleware mais externo (executa antes de `LocalTokenAuthMiddleware`). |
| **Força bruta em `CRAS_ACCESS_TOKEN` manual ou flood de logs `pair_failed` via LAN (`-ExposeLan`)** | Médio | `M1b` | `PairingRateLimiter` in-memory em `auth.py`/`routes/auth.py` com janela deslizante de `60s` (`10` falhas/min por `client.host` e `30`/min global em `/auth/pair`, `10` emissões/min em `/auth/pair-ticket`), `max_keys` limitado, ignore de `X-Forwarded-For` e retorno `429` + `Retry-After`. |
| **Divergência de seletores CSS/DOM entre `M3` (Leva 1) e `M4` (Leva 2)** | Médio | `M3`, `M4` | Seção 4.3 trava exatamente classes CSS e IDs DOM; qualquer ajuste fino de markup/estilo fica na revisão de `M4` sem tocar arquivos fora do escopo. |
| **Quebra de testes estritos existentes (`PLAN_DEFAULTS`, `verify-frontend-static.ps1`, `test_fullstack_e2e.py`)** | Médio | `M1`, `M2`, `M3`, `M4` | `M1` atualiza `PLAN_DEFAULTS` junto com `.env.example`; `M3` mantém a regra base `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }`; `M4` atualiza o marcador `cras-atas-shell-v3` em `test_fullstack_e2e.py`. |
| **Quebra da ordem de foco WCAG 2.4.3 ao promover a ata para o topo (`#38`)** | Médio | `M4` | A ata é renderizada primeiro na ordem real do DOM (e não apenas via CSS `order: -1`). |
| **Bloqueio de cookies third-party (Safari iOS ITP) em cross-origin** | Médio | `M1`, `M2`, `M6` | Topologia primária documentada e recomendada continua sendo mesma origem via Tailscale Serve HTTPS; limitação de cross-origin no iOS explicitada em `Docs/ACESSO-MOBILE.md` e ADR-0007. |
| **Vazamento de IP privado real ou hostname `.ts.net` no guia `Docs/ACESSO-MOBILE.md`** | Médio | `M6` | Usar apenas placeholders `<ip-do-pc>`, `192.168.x.x` e `<seu-pc>.<sua-tailnet>.ts.net`, validado por `scripts/verify-hygiene.ps1`. |

- **Alternativas não escolhidas e por quê:**
  - *Dividir `frontend/js/views.js` entre 2 Devs em paralelo (`#38/#45` vs `#42/#44/#47`):* descartado porque geraria conflito garantido no mesmo arquivo e risco de quebrar a ordem de foco WCAG 2.4.3; consolidar em `M4` (Dev-1 sênior) mantém 0 conflitos e máxima qualidade.
  - *Usar dependência externa de QR (`qrcode`/`segno`/`pillow`):* descartado para manter `pyproject.toml`/`uv.lock` imutáveis e eliminar qualquer risco de incompatibilidade com Smart App Control.
  - *Alterar `HealthResponse` ou schema SQLite:* descartado por desnecessário — mantém 100% de retrocompatibilidade com testes estritos de `/health` e `EXPECTED_COLUMNS`.

---

## 8. Rollback

- **No repositório (`sandbox/acesso-mobile`):** reverter o(s) merge commit(s) da(s) fatia(s) `M1`, `M1b`, `M2`..`M6` mantendo o histórico auditável em um único comando:
  ```powershell
  git revert -m 1 <sha-do-merge-da-fatia>
  ```
  Ou, para retornar a `sandbox/acesso-mobile` integralmente ao estado pré-G4 (`1d1f0a91e06dcedc4f0eea745ff3105cb28fe967` pós-G2):
  ```powershell
  git revert --no-commit 1d1f0a91e06dcedc4f0eea745ff3105cb28fe967..HEAD; git commit -m "revert: rollback acesso-mobile build slices"
  ```
- **No ambiente local Windows 11:**
  1. Encerrar servidor com `Ctrl+C` e remover encaminhamento Tailscale se ativo: `tailscale serve reset`.
  2. Se tiver configurado `CRAS_CORS_ORIGINS` no `.env` local, removê-lo ou deixá-lo vazio (`CRAS_CORS_ORIGINS=`).
  3. No celular, limpar `cras_api_base` tocando em `"Usar mesma origem (padrão)"` (ou limpando dados do site no navegador) para recarregar o App Shell anterior.
  4. `main` nunca é tocada durante G1–G4 (trava G5 exclusiva de `@afcc2000`).
