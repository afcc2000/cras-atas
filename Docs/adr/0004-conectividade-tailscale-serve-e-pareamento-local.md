# ADR-0004: Conectividade Celular ↔ PC Local via `Tailscale Serve` e Pareamento por Token Local

- **Status:** Proposto (Gate G2 — `mvp-cras-atas`)
- **Data:** 2026-12-14
- **Contexto:** `intent/mvp-cras-atas/spec.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1)

## Contexto

Navegadores mobile modernos (Chrome Android e Safari iOS) exigem **Contexto Seguro (HTTPS com certificado confiável)** para habilitar:
- `navigator.mediaDevices.getUserMedia({ audio: true })` (gravação presencial pelo celular — `RF-02`);
- Instalação de PWA e Service Worker (`RNF-03`);
- Screen Wake Lock API (`navigator.wakeLock`).

Acessar o PC local via IP de rede local em HTTP puro (`http://192.168.x.x:8420`) bloqueia todas essas APIs. Ao mesmo tempo, o backend roda no computador Windows 11 pessoal do usuário (onde `C:\Program Files\Tailscale\tailscale.exe` v1.104.7 já está instalado) e não pode ficar exposto abertamente na internet pública.

## Decisão

1. **Bind seguro por padrão em loopback (`127.0.0.1:8420`):** o Uvicorn nunca escuta na internet aberta por padrão.
2. **Topologia primária via `Tailscale Serve`:** o script `scripts/start-local.ps1 -ExposeTailscale` executa `tailscale serve --bg 8420`, expondo o backend **exclusivamente dentro da tailnet privada do usuário** com certificado TLS válido (`https://<host>.<tailnet>.ts.net`). Isso habilita `getUserMedia`, PWA e Wake Lock tanto no Wi-Fi local quanto em reuniões presenciais externas (celular no 4G/5G conectado ao PC de casa/escritório via WireGuard).
3. **Proteção leve por token de pareamento local (`CRAS_ACCESS_TOKEN`):** quando exposto fora de loopback puro, `start-local.ps1` gera automaticamente um token aleatório de 32 bytes hex no `.env` local (nunca versionado) e exibe a URL/código de pareamento no terminal. O celular realiza `POST /api/v1/auth/pair` uma única vez e recebe um cookie `HttpOnly; SameSite=Strict` (`Secure` em HTTPS). Em loopback local puro (`127.0.0.1`) sem `CRAS_ACCESS_TOKEN`, o acesso para testes locais permanece sem fricção.
4. **Topologia fallback (LAN / sem Tailscale):** caso o usuário suba com `CRAS_BIND_HOST=0.0.0.0` em HTTP LAN, a UI detecta `!window.isSecureContext`, exibe orientação clara para ativar HTTPS via Tailscale Serve e destaca imediatamente o fluxo de **Importar arquivo de áudio (`RF-03`)**, mantendo o produto utilizável.

## Alternativas descartadas

1. **HTTP puro na rede Wi-Fi local (`http://<ip-lan>:8420`) como solução principal:**
   - *Motivo da rejeição:* bloqueado pelos navegadores mobile para `getUserMedia` e instalação de PWA, inviabilizando `RF-02` e `RNF-03` sem flags inseguras de desenvolvedor no celular.
2. **Certificado autoassinado (`mkcert` / OpenSSL) na LAN:**
   - *Motivo da rejeição:* exige gerar CA local, transferir e instalar manualmente o certificado raiz nas configurações de confiança do Android/iOS, e quebra quando o IP local da rede muda.
3. **Túneis públicos de terceiros (ngrok / Cloudflare Quick Tunnel):**
   - *Motivo da rejeição:* expõem um endpoint contendo gravações confidenciais na internet pública, aumentam a superfície de ataque (LGPD) e geram URLs efêmeras que quebram o PWA instalado.

## Consequências

- **Positivas:** aproveita `tailscale.exe` já presente na máquina; TLS confiável nativo no Android e iOS sem instalar CA manual; funciona inclusive em reuniões presenciais fora do escritório (4G/5G); zero exposição pública na internet; zero cadastro complexo de contas.
- **Negativas / Trade-offs:** exige que o usuário mantenha HTTPS Certificates ativado na sua tailnet e o app Tailscale ativo no smartphone (mitigado pelo diagnóstico guiado em `start-local.ps1` e pelo fallback funcional de importação de arquivo).
