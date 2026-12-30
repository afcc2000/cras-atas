# ADR-0019: Login da assinatura pelo app só no ChatGPT, pelo código do CLI oficial

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`). **A decisão 2 (Claude) e a alternativa 1 são revistas pela [ADR-0020](0020-login-do-claude-pelo-app-com-risco-aceito.md)**; o resto continua.
- **Data:** 2026-12-29
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D12) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Revê em parte** a decisão de 23/12 sobre o login (D2 e ADR-0012) · Relacionada: ADR-0018

## Contexto

Em 23/12/2026 `@afcc2000` escolheu o login no CLI oficial, fora do app. Em 29/12 pediu: "independente de onde eu acesso eu devo conseguir fazer o login com o claude (ou chatgpt) oauth e ele usar minha assinatura para tal". O intent proíbe o app de ler, guardar ou repassar o token da assinatura (RF-ATA-05, RF-SEG-02) e deixa o "login pela interface com o CLI oficial (se permitido)" para o G2.

As regras dos provedores são diferentes:

- **Anthropic** não permite que um app de terceiro ofereça o login do Claude.ai nem que intermedeie credencial: o login "must complete through Anthropic's own flow" ([legal-and-compliance](https://code.claude.com/docs/en/legal-and-compliance)).
- **OpenAI** documenta o login por código no `codex app-server`, com o app mostrando link e código, para app local ou *open source*; recomenda migrar para o Sign in with ChatGPT e nunca permitiu esse login em serviço comercial ou hospedado ([app-server](https://learn.chatgpt.com/docs/app-server)).

## Decisão

1. **ChatGPT:** o app inicia o login com `codex app-server` por *stdio*, método `account/login/start`, tipo `chatgptDeviceCode`, e mostra no aparelho o link oficial e o código. O Codex conclui o login e guarda o token; o app não o vê.
2. **Claude:** o app não inicia nem intermedeia o login. De longe, o dono usa acesso remoto ao próprio PC e entra pelo Claude Code, com o app fora do caminho.
3. Só há login quando não há sessão válida. Logout e troca de conta são no PC. Começar um login desliga o ChatGPT e apaga o aceite.
4. O pedido segue as condições da ADR-0018 (no PC, ou celular pareado com o controle ativado e HTTPS).
5. Se o teste do G4 mostrar que o `app-server` sobe MCP ou *hooks* da configuração do usuário e não der para desligar, o botão não é entregue.

## Correção de 29/12: o que isola o `app-server`

Informado pelo Dev-1 no passo zero da fatia `L1` (Codex `0.180.0`, `CODEX_HOME` temporário, sem conta; não reproduzido pelo Arquiteto):

- Só com `initialize`, `initialized`, `account/login/start` e `account/login/cancel`, o critério de isolamento passou.
- Com `thread/start`, que a `L1` não envia, o MCP do `config.toml` rodou **mesmo com `-c mcp_servers={}`**.
- Logo, o isolamento vem da **lista fechada de métodos**, não dessa opção. Ela não pode ser contada como proteção, e qualquer método novo exige refazer o teste.
- O comportamento depois do login não foi testado (exige conta real).

## Alternativas descartadas

1. **Repassar o link e o código do Claude pelo app:** contra o texto atual da Anthropic. Só com autorização escrita.
2. **Terminal web do Claude Code dentro do app:** a mesma página exige os Termos Comerciais para executar o Claude Code num produto, e o app passaria a oferecer comando remoto no PC.
3. **Sign in with ChatGPT no app:** permitido em *preview* para app local ou *open source*, mas o app guardaria o token, o retorno é em `127.0.0.1` no PC e a ata usaria outra API.
4. **`codex login --device-auth`:** obriga a ler texto feito para pessoas e, na versão `0.180.0`, apaga o login atual antes de pedir o código.
5. **Só acesso remoto ao PC, nos dois:** não atende o pedido no ChatGPT, onde há caminho oficial dentro do app.

## Consequências

- O pedido é atendido por inteiro no ChatGPT e só por fora do app no Claude.
- Entra um protocolo novo (`app-server`), usado só para o login, com a versão exata do CLI.
- O login por código é beta e precisa ser ativado na segurança da conta ChatGPT.
- Quem tiver a sessão do celular, sem sessão válida no PC, pode conectar outra conta. O aceite novo e o "Ligada pelo celular em" reduzem o risco, não o eliminam.
- Se o app for hospedado, vendido ou a OpenAI retirar essa autenticação, o login pelo app sai e o do terminal continua.

## Fontes conferidas em 29/12/2026

- [Anthropic, legal-and-compliance](https://code.claude.com/docs/en/legal-and-compliance) e [authentication](https://code.claude.com/docs/en/authentication).
- [OpenAI, app-server](https://learn.chatgpt.com/docs/app-server), [auth](https://learn.chatgpt.com/docs/auth) e [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source).
- Código público do Codex na tag `rust-v0.180.0`: [`account.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server-protocol/src/protocol/v2/account.rs), [`account_processor.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server/src/request_processors/account_processor.rs) e [`login.rs`](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/cli/src/login.rs). Nada foi executado neste PC.
