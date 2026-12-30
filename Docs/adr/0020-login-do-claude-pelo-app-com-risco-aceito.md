# ADR-0020: Login do Claude iniciado pelo app, pelo CLI oficial, com risco aceito pelo dono

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`)
- **Data:** 2026-12-29
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D13) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Revê** a decisão 2 e a alternativa 1 da [ADR-0019](0019-login-da-assinatura-pelo-app-so-chatgpt.md) · Relacionada: ADR-0018

## Contexto

`@afcc2000` pediu entrar na conta do Claude pelo app, do PC e do celular pareado. A ADR-0019 deixou o Claude de fora porque a Anthropic não permite.

## O conflito e o aceite

**O texto do provedor não permite.** Em [legal-and-compliance](https://code.claude.com/docs/en/legal-and-compliance), relido em 29/12/2026:

- "Anthropic does not permit third-party developers to offer Claude.ai login into their own applications, or to route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users."
- "developers may not collect, store, or intermediate Claude.ai credentials or session tokens — sign-in to a Claude account must complete through Anthropic's own flow."
- "Anthropic reserves the right to take measures to enforce these restrictions and may do so without prior notice."

Os [Consumer Terms](https://www.anthropic.com/legal/consumer-terms) (08/10/2025) permitem suspender ou encerrar o acesso, inclusive a assinatura, sem aviso e, em caso de violação, sem reembolso.

**Aceite do dono.** Em 29/12/2026, no chat com o Maestro, informado de que a leitura atual das regras não permite outro app iniciar esse login e de que a Anthropic pode bloquear a conta e ele perder a assinatura, `@afcc2000` respondeu: **"Aceito o risco. É para colocar"**. As palavras chegaram ao Arquiteto repassadas pelo Maestro.

**O aceite não torna o uso permitido.** Ele só registra que o dono da conta assume o risco, e revoga, só neste ponto, o limite de não especificar caminho que viole os termos.

**Também conflita com o intent**, que admite o login pela interface "se permitido" (RF-ATA-05) e põe fora de escopo oferecer login de assinatura a terceiros. O intent não muda nesta ADR.

## Decisão

1. O app executa só `claude auth login --claudeai`, no Claude Code oficial, sem modificação, na versão exata `2.1.332`.
2. O app mostra no aparelho o link oficial. A pessoa autoriza na página da Anthropic, copia o código de uso único e cola no app, que o escreve na entrada do CLI e o descarta.
3. Sem OAuth próprio. O app não lê, não guarda e não recebe token. O código não é token e não vale sem o segredo PKCE que fica no CLI, mas **o app o repassa**, e isso é intermediação nos termos acima.
4. **Desligado por padrão** (`CRAS_AI_CLAUDE_LOGIN=false`), no PC e no celular. No celular, exige também as condições da ADR-0018 (opção de controle, sessão pareada, HTTPS e mesma origem).
5. A tela avisa, antes do botão, que a conta pode ser bloqueada.
6. Só há login sem sessão válida; começar desliga o Claude e apaga o aceite do envio de dados.
7. Antes de ir para `main`, a opção é decidida de novo por `@afcc2000`.

## Viabilidade em `2.1.332`

Testado em 29/12 neste PC, sem conta, com perfil temporário e dados falsos: o login funciona sem terminal (link pela saída, código pela entrada); código recusado encerra com erro; a credencial que existia não é tocada; MCP, *hooks* e `apiKeyHelper` do usuário não rodam no `auth login` (rodam nos controles); a variável `BROWSER` decide o que abre no PC. **Não testado:** completar o login com conta real.

## Alternativas descartadas

1. **Manter fora do app (ADR-0019, só acesso remoto):** é o caminho sem este conflito e continua disponível, mas o dono pediu o botão sabendo do risco.
2. **OAuth próprio no app:** vetado; o app receberia o token.
3. **`claude setup-token`:** imprime um token de um ano que o app teria de capturar e guardar.
4. **Terminal web dentro do app:** vira comando remoto no PC.
5. **Só o retorno automático em `127.0.0.1`:** funciona apenas no navegador do próprio PC, não no celular.
6. **Chave de API:** não usa a assinatura.

## Consequências

- O pedido é atendido no Claude e no ChatGPT, do PC e do celular.
- A conta do dono pode ser suspensa a qualquer momento, sem aviso. Desligar a opção depois não desfaz um bloqueio.
- Quem clonar o repositório público pode ligar a opção na própria conta e assumir o mesmo risco.
- Se a Anthropic bloquear, avisar ou mudar o CLI, a opção volta a `false` e o login pelo terminal do PC continua valendo.
