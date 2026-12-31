# ADR-0018: Controle da IA pelo celular pareado, ativado no PC

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`)
- **Data:** 2026-12-29
- **Revista em parte (31/12/2026):** a [ADR-0023](0023-controle-pelo-celular-ligado-por-padrao.md) muda o padrão de `CRAS_AI_REMOTE_CONTROL` para `true`, por decisão do dono. As demais condições continuam.
- **Número:** nasceu como 0016 neste PR; renumerada porque 0016 e 0017 já estão em uso na frente `primeiro-uso`
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D11) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Revê em parte a ADR-0015** (item 4, "ligar, verificar e testar continuam só no PC") · Relacionadas: ADR-0004 e ADR-0007

## Contexto

Hoje o celular pareado vê o estado da IA, desliga e gera atas com ela ligada. Ligar, trocar, verificar e testar exigem acesso direto em `127.0.0.1` no PC. Em 29/12/2026 `@afcc2000` pediu: "Eu deveria conseguir ligar e desligar, iniciar ou nao a conexao direto do celular". O intent deixou para o G2 definir o que o aparelho pareado pode fazer (premissa 4 e pergunta 4).

A autenticação atual (ADR-0004 e ADR-0007) limita o desenho:

- a sessão é um valor único, derivado de `CRAS_ACCESS_TOKEN`, igual em todos os aparelhos;
- o prazo de 180 dias é só o do cookie no navegador; o servidor aceita o valor até o token mudar;
- não há revogação por aparelho;
- a LAN pode ser HTTP, sem cifra;
- o app não sabe quem está segurando o celular.

## Decisão

1. O celular pareado pode ligar, trocar, verificar e testar Claude e ChatGPT, com o aceite dado no próprio celular. Desligar continua livre para qualquer sessão autorizada.
2. Essas quatro ações, fora do PC, só passam com **todas** estas condições: `CRAS_AI_REMOTE_CONTROL=true` no `.env` (padrão `false`, sem rota que altere); `CRAS_ACCESS_TOKEN` definido e sessão válida; HTTPS visto pelo servidor, aceito só de proxy no próprio PC; mesma origem (`Origin`, `Sec-Fetch-Site`); cabeçalho próprio; pedido fora do Tailscale Funnel (internet pública). Sem qualquer uma, `403 ai_pc_only`.
3. Há um limite de 10 ações remotas por 60 s, somadas entre aparelhos. `DELETE` nunca é limitado.
4. O aceite é o mesmo aviso, por provedor, com a caixa de treino. O banco grava de onde veio (`ai_settings.consent_origin`: `pc` ou `paired`) e a tela mostra.
5. Logout e troca de conta continuam só no PC. O app não passa a ler nem guardar token de provedor. O login pelo app é decidido à parte, na [ADR-0019](0019-login-da-assinatura-pelo-app-so-chatgpt.md): só no ChatGPT.

## Alternativas descartadas

1. **Qualquer sessão pareada, sem ativar no PC:** um passo a menos, mas todo mundo que usa o repositório público ficaria com o controle remoto aberto por padrão, e um celular perdido bastaria sem o dono ter escolhido isso.
2. **PIN a cada ação:** atrito, mais um segredo para guardar e regras de bloqueio. Protege pouco um aparelho que já abre todas as reuniões.
3. **Sessão por aparelho, com validade e revogação, antes de liberar:** é a melhor defesa contra celular perdido, mas muda a autenticação inteira (ADR-0004 e ADR-0007). Fica como trabalho próprio, recomendado antes de release público.
4. **Login com token guardado pelo app:** contra RF-SEG-02. O login em que o CLI oficial guarda o token está na ADR-0019.
5. **Aceitar HTTP na LAN:** sessão e aceite trafegariam sem cifra.
6. **Manter só no PC:** não atende o pedido.

## Consequências

- Exige uma ativação única no PC (`.env` e reinício). Depois, o uso é todo pelo celular, menos logout, troca de conta e o login do Claude (ADR-0019).
- Com a flag `false`, o comportamento é o de hoje.
- Quem tiver o celular desbloqueado, com a flag ligada, pode ligar a IA e aceitar o aviso. Contenção: desligar, remover o aparelho do Tailscale, trocar o token, desativar a flag.
- Coluna aditiva em `ai_settings`; nenhum dado é reescrito. Reverter o código não exige desfazer a migração.
- `start-local.ps1` passa a fixar os proxies confiáveis do Uvicorn (`--forwarded-allow-ips`), para que a variável `FORWARDED_ALLOW_IPS` não os amplie.

## Fontes conferidas em 29/12/2026

Código público, ramo principal; a versão instalada é conferida no G3 e no G4.

- [Uvicorn `proxy_headers.py`](https://github.com/encode/uvicorn/blob/master/uvicorn/middleware/proxy_headers.py): `X-Forwarded-Proto` só muda o esquema quando quem conecta está na lista de confiáveis.
- [Tailscale `serve.go`](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go): o Serve mantém o `Host` e define `X-Forwarded-Proto`.
