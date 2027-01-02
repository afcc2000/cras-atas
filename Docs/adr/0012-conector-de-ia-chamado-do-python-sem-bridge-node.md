# ADR-0012: Conector de IA chamado direto do backend Python, sem bridge Node

- **Status:** Proposto (Gate G2 — `ata-ia-assinatura`)
- **Data:** 2026-12-23
- **Contexto:** `intent/ata-ia-assinatura/spec.md` · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · Mantém a ADR-0001

## Contexto

O dono quer gerar a ata com Claude ou ChatGPT, usando a própria conta. O guia usado como insumo propõe um serviço HTTP em Node entre o app e os provedores. A ADR-0001 fixa Python e PWA, sem Node. O uso é pessoal, em um PC, com uma chamada por vez.

Em 23/12/2026, `@afcc2000` escolheu o login no CLI oficial, fora do app, para os dois provedores, e aceitou o risco de política como dono das contas. Isso não significa que os provedores permitam o uso de forma expressa.

## Decisão

1. O backend Python fala com o provedor por um **conector** próprio, em processo, com duas operações: verificar o estado e completar um pedido.
2. Não há bridge, porta nova, segredo interno nem Node.
3. O conector é o **único** módulo que conhece o CLI e o estado do login. Montagem do pedido, validação, fallback, banco e tela não dependem dele.
4. O conector executa o CLI oficial: subprocesso sem shell, executável `.exe` em caminho absoluto, pedido por `stdin`, diretório vazio e descartável, ambiente por lista de permitidos, ferramentas e MCP desligados (no Codex, **não todas** as ferramentas: [ADR-0024](0024-chatgpt-mantido-com-ferramentas-e-aborto.md)) e Windows Job Object para encerrar a árvore de processos.
5. O app nunca lê arquivo de credencial dos CLIs nem inicia login ou logout.

## Alternativas descartadas

1. **Bridge HTTP em Node:** contraria a ADR-0001 e acrescenta processo, porta, segredo e risco de processo órfão. O ganho dele, servir vários clientes, não existe aqui.
2. **Claude Agent SDK para Python:** executa o mesmo programa e acrescenta uma dependência. A documentação oficial aceita o CLI como subprocesso para outras linguagens.
3. **SDK Python do Codex:** traz um runtime fixado e outra dependência a validar no Smart App Control. Fica como opção se o isolamento do CLI não passar no G4.
4. **Reaproveitar o token do CLI em chamadas HTTP:** exigiria ler credencial e desviaria do fluxo oficial. Proibido pelos requisitos.
5. **API key própria, por HTTPS:** política mais clara e sem processo filho, mas não usa a assinatura e é paga por uso. Primeira alternativa se o CLI deixar de ser viável, com nova decisão do dono.
6. **Login dentro do app:** proibido pela Anthropic sem aprovação prévia; na OpenAI, exigiria guardar token, contra os requisitos.

## Consequências

- **Positivas:** ADR-0001 preservada, nenhuma dependência nova, menor superfície de ataque e detalhes do CLI restritos a um módulo.
- **Negativas:** o app depende do formato de saída e das opções de programas que mudam com frequência; é preciso manter uma faixa de versões testadas.
- **Risco aceito pelo dono:** o provedor pode limitar ou suspender a conta. Mudança de regra reabre a decisão.
- **Limite conhecido:** o Codex CLI não tem uma opção única que desligue todas as ferramentas. A vigia de eventos encerra a chamada, e o provedor só é oferecido se o teste de isolamento passar. **Revisto em 01/01/2027:** o Codex `0.180.0` recebe ferramentas, e o dono manteve o ChatGPT na sandbox com esse risco ([ADR-0024](0024-chatgpt-mantido-com-ferramentas-e-aborto.md)).
