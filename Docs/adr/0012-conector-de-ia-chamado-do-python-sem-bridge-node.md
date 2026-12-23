# ADR-0012: Conector de IA chamado direto do backend Python, sem bridge Node

- **Status:** Proposto (Gate G2 — `ata-ia-assinatura`)
- **Data:** 2026-12-23
- **Contexto:** `intent/ata-ia-assinatura/spec.md` · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · Mantém a ADR-0001

## Contexto

O dono quer gerar a ata com Claude ou ChatGPT, usando a própria conta. O guia usado como insumo propõe um serviço HTTP em Node entre o app e os provedores. A ADR-0001 fixa Python e PWA, sem Node. O uso é pessoal, em um PC, com uma chamada por vez.

O caminho de conexão (login no CLI oficial, API key ou login no app) depende de decisão de política do dono, ainda pendente.

## Decisão

1. O backend Python fala com o provedor por um **conector** próprio, em processo, com duas operações: verificar o estado e completar um pedido.
2. Não há bridge, porta nova, segredo interno nem Node.
3. O conector é o **único** módulo que conhece CLI, chave ou login. Montagem do pedido, validação, fallback, banco e tela não dependem do caminho.
4. Se o caminho for o CLI oficial: subprocesso sem shell, executável `.exe` em caminho absoluto, pedido por `stdin`, diretório vazio e descartável, ambiente por lista de permitidos, ferramentas e MCP desligados e Windows Job Object para encerrar a árvore de processos.
5. Se o caminho for API key: HTTPS direto com `httpx`, endereços fixos e nenhuma ferramenta no pedido.
6. O app nunca lê arquivo de credencial dos CLIs nem inicia login ou logout.

## Alternativas descartadas

1. **Bridge HTTP em Node:** contraria a ADR-0001 e acrescenta processo, porta, segredo e risco de processo órfão. O ganho dele, servir vários clientes, não existe aqui.
2. **Claude Agent SDK para Python:** executa o mesmo programa e acrescenta uma dependência. A documentação oficial aceita o CLI como subprocesso para outras linguagens.
3. **SDK Python do Codex:** traz um runtime fixado e outra dependência a validar no Smart App Control. Fica como opção se o isolamento do CLI não passar no G4.
4. **Reaproveitar o token do CLI em chamadas HTTP:** exigiria ler credencial e desviaria do fluxo oficial. Proibido pelos requisitos.

## Consequências

- **Positivas:** ADR-0001 preservada, nenhuma dependência nova, menor superfície de ataque e troca de caminho restrita a um módulo.
- **Negativas:** o app depende do formato de saída e das opções de programas que mudam com frequência; é preciso manter uma faixa de versões testadas.
- **Limite conhecido:** o Codex CLI não tem uma opção única que desligue todas as ferramentas. A vigia de eventos encerra a chamada, e o provedor só é oferecido se o teste de isolamento passar.
