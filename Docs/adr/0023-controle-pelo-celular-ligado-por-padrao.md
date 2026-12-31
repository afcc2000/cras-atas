# ADR-0023: Controle da IA pelo celular pareado vem ligado por padrão

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`)
- **Data:** 2026-12-31
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D11) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Revê em parte a [ADR-0018](0018-controle-da-ia-pelo-celular-pareado.md)** (o padrão da decisão 2 e a alternativa descartada 1) · Relacionadas: ADR-0019 e ADR-0020

## Contexto

A ADR-0018 liberou o controle da IA pelo celular pareado com uma ativação única no PC (`CRAS_AI_REMOTE_CONTROL=true`, padrão `false`). Ela descartou abrir por padrão porque todo mundo que usa o repositório público ficaria com o controle remoto aberto, e um celular perdido bastaria sem o dono ter escolhido isso.

Em 31/12/2026, às 12:19, `@afcc2000` decidiu sobre esse controle (no chat com o Maestro, repassado ao Arquiteto): "Pode deixar sempre ligado, sempre por padrao".

## Decisão

1. `CRAS_AI_REMOTE_CONTROL` passa a ter padrão `true`, e o `.env.example` traz `true`.
2. Leitura do valor, na partida do app, sem rota que altere:

   | Valor | Resultado |
   | --- | --- |
   | Ausente ou vazio | ligado |
   | `true`, `1`, `yes`, `on` (sem diferenciar maiúsculas; espaços nas pontas não contam) | ligado |
   | `false`, `0`, `no`, `off` ou **qualquer outro** texto, inclusive erro de digitação | desligado, sem derrubar a partida |

3. Um valor já escrito no `.env` vale sobre o padrão. Nem o app nem o `start-local.ps1` reescrevem essa linha.
4. Nada mais muda: `CRAS_ACCESS_TOKEN` com sessão válida, HTTPS vindo de proxy no próprio PC, mesma origem, cabeçalho próprio, recusa ao Tailscale Funnel, 10 ações remotas por 60 s, aceite por provedor com a caixa de treino, **Desligar** livre, logout e troca de conta com sessão válida só no PC.
5. `CRAS_AI_CLAUDE_LOGIN` e `CRAS_AI_EXPERIMENTAL` continuam com padrão `false`.

## Risco aceito pelo dono

- **Quem é alcançado:** toda instalação com `CRAS_ACCESS_TOKEN` e acesso HTTPS por um proxy no PC, inclusive clones do repositório público. O `start-local.ps1` gera o token em `-ExposeTailscale` e `-ExposeLan` e o guarda no `.env`; o `tailscale serve --bg` fica configurado. Ou seja: quem usa o caminho de celular recomendado passa a ter o controle aberto sem escolher. Sem token ou sem HTTPS, continua recusado.
- **O que um aparelho pareado pode, sem nenhum ato no PC:** verificar; com o provedor `ready` ou `experimental`, ligar (aceitando o aviso no próprio aparelho), trocar, testar e, sem sessão válida, entrar no ChatGPT, **inclusive com outra conta**, para onde as reuniões seguintes passam a ir. São dados pessoais de terceiros.
- **Contenção que existe hoje:** com os provedores em `not_evaluated` e `CRAS_AI_EXPERIMENTAL=false`, uma instalação nova só deixa o celular **Verificar** e **Desligar**; ligar, testar e entrar respondem `409`. Essa contenção acaba quando um provedor virar `ready`.
- **Login do Claude:** quem já ligou `CRAS_AI_CLAUDE_LOGIN` passa a expor esse login ao celular pareado sem uma segunda ativação.
- **Celular perdido, ou código de pareamento vazado junto com acesso à tailnet:** passa a bastar. A sessão é a mesma em todos os aparelhos, não expira no servidor e não se revoga por aparelho (ADR-0004 e ADR-0007). Contenção: **Desligar**, tirar o aparelho do Tailscale, trocar o token, `CRAS_AI_REMOTE_CONTROL=false`.
- **Outros túneis ou proxies no PC** que terminem HTTPS e repassem por `127.0.0.1` não são detectados. Antes, o passo no PC também segurava esse caso.
- **Política do provedor:** a conta é pessoal. O app não sabe quem segura o celular; o aviso continua pedindo para parear só os próprios aparelhos.

## Alternativas descartadas

1. **Manter o padrão `false` (ADR-0018):** é a opção mais segura. O dono decidiu o contrário.
2. **Ligar só no `.env` do PC do dono:** resolve o PC dele, mas não o "sempre por padrão".
3. **O `start-local.ps1` gravar `true` ao criar o pareamento:** mesmo efeito prático, com dois lugares definindo o padrão e o script mexendo no `.env`.
4. **Trocar o `false` de `.env` já existente:** apagaria uma recusa escrita.
5. **Sessão por aparelho com revogação antes de abrir por padrão:** continua recomendada como trabalho próprio antes de release público; não condiciona esta decisão.

## Consequências

- O celular pareado passa a controlar a IA sem passo no PC além do pareamento e do HTTPS.
- Quem tem `CRAS_AI_REMOTE_CONTROL=false` no `.env` continua desligado até editar. Isso vale para `.env` criado a partir do exemplo anterior, o que pode incluir o PC do dono.
- Para desligar numa instalação: `false` no `.env` e reiniciar.
- Reverter o código volta o padrão a `false`, mas um `.env` criado com o exemplo novo tem `true` escrito e continua ligado até ser editado.
- Sem mudança de banco, rota, contrato de API ou frontend.
