# Intent: Ajustes de avisos e texto da UI (`ajustes-avisos-ui`)

Autor: André (@afcc2000) · Origem: issues #133, #147 e #148 · Status: draft

Base: `911e2f0251102475e4c67fccdf7118c39939621e`. Refs #133, #147, #148, #105, #115, #101.

## Problema

Três correções pequenas de comportamento e texto ficaram fora da Onda 4 porque exigem decisão de texto novo ou tratamento de corrida na UI. Todas estão abertas e reproduzidas em `frontend/js/app.js` e `frontend/index.html`:

- **#133:** ao pedir "Gerar ata novamente" ou "Reprocessar reunião" na reunião A e abrir a reunião B antes da resposta, o erro de A aparece como aviso geral sobre a B, sem dizer de qual reunião é. O mesmo vale para `409 minutes_edited` com a B aberta (o pedido some sem aviso) e com outro diálogo já aberto na própria A (o pedido é descartado sem aviso).
- **#147:** com sessão válida antes e a rede caída, abrir um link de pareamento apaga o aviso "Sem conexão" e a tela anuncia "já está pareado", porque `state.paired` só é zerado no `401` (`pairWithTicket`/`ensurePaired`).
- **#148:** a descrição da página em `frontend/index.html` diz "com processamento no seu PC local". Com a ata com IA ligada, o texto da transcrição sai para o provedor externo, então a frase não é verdadeira em todos os modos.

## Resultado esperado

- O aviso de erro ou de `409 minutes_edited` identifica a reunião de origem pelo nome; não parece ser da reunião aberta, não fecha a edição aberta e não abre diálogo sobre outra reunião.
- Sem resposta do servidor, o pareamento não afirma sucesso: o aviso de conexão continua visível e "já está pareado" não aparece.
- A descrição da página passa a ter a frase final, verdadeira também com a IA ligada: **"Grave ou importe reuniões presenciais em português e transforme a gravação em uma ata editável."**

## Critérios de sucesso (verificáveis)

### #133 — Aviso de erro com a reunião certa
- **CA-133.1 (erro de A com B aberta):** com A processando e B aberta antes da resposta, um erro de A (ex.: 500) mostra aviso que nomeia a reunião A; o aviso não usa texto que pareça ser da B, não fecha a edição aberta na B, não abre diálogo sobre a B e não é escondido.
- **CA-133.2 (`409 minutes_edited` de A com B aberta):** o pedido de A não é descartado em silêncio; a pessoa recebe aviso nomeando A, a edição da B permanece aberta e nenhum diálogo é aberto sobre a B.
- **CA-133.3 (`409 minutes_edited` na própria A com outro diálogo aberto):** o pedido não é descartado sem aviso; a pessoa fica sabendo que não foi concluído, sem fechar ou substituir o diálogo que já estava aberto (por exemplo, "Excluir definitivamente").
- **CA-133.4 (sem regressão):** os fluxos de sucesso, os demais erros e o comportamento atual de edição da reunião A continuam iguais; há teste de regressão para os três casos com dados fictícios.

### #147 — Pareamento com rede caída
- **CA-147.1 (sem falso sucesso):** com sessão válida antes e rede caída, abrir um link de pareamento não exibe "já está pareado" nem anuncia pareamento válido; o aviso de conexão ("Sem conexão" ou equivalente do estado atual) continua visível.
- **CA-147.2 (fluxos reais preservados):** com o servidor respondendo, ticket válido continua pareando; ticket inválido ou expirado mostra o aviso próprio; o `401` continua zerando `state.paired`; há teste de regressão para a rede caída.

### #148 — Descrição da página
- **CA-148.1 (frase exata):** `frontend/index.html`, `meta name="description"`, contém exatamente: **"Grave ou importe reuniões presenciais em português e transforme a gravação em uma ata editável."**
- **CA-148.2 (verdade em todos os modos):** a descrição não promete processamento local nem privacidade absoluta; a mesma frase vale com a ata local e com a ata com IA ligada. Teste estático confere a frase e a ausência da promessa antiga.

## Ordem, escopo e fora de escopo

- **Ordem obrigatória:** o código só começa **depois que a `F2` da #105 estiver mergeada** (a feature da ata com IA também altera `frontend/js/app.js` e `frontend/index.html`).
- **Antes ou depois do `visual-liquid-glass` (#115)?** **Antes.** Recomendo mergear estes três ajustes antes de o visual começar a redesenhar as mesmas telas: o diff é pequeno, corrige comportamento e texto que o novo visual deve herdar, e evita refazer a correção dentro de uma frente de risco alto. Se o visual já tiver começado quando o código abrir, a sandbox dele deve ser sincronizada com estes ajustes antes da primeira fatia de tela correspondente.
- **Fora de escopo:** mudar a decisão de `replaceMinutesPrompt` (DC-17, confirmação antes de substituir ata editada); redesenhar telas; alterar backend, contratos da API, autenticação ou privacidade; qualquer solução técnica (foco, estado, copy de outros textos), que fica para o Arquiteto na spec.
- Sem solução técnica neste intent. `Docs/STATE.md` e `intent/BACKLOG.md` não são editados neste passo.

## Riscos e perguntas abertas

- A copy exata dos avisos de #133 (além do nome da reunião) será definida na spec; o critério exige que nomeie a reunião e não pareça ser da reunião aberta.
- Se o `409 minutes_edited` da própria A com outro diálogo aberto não puder exibir o aviso sem competir com o diálogo existente, o Arquiteto define na spec onde o aviso aparece; o critério continua sendo não descartar em silêncio.
- Não há pergunta que só o André responda: a frase da #148 está registrada no intent da Onda 5 (`primeiro-uso`) e reproduzida aqui; as três issues têm comportamento esperado escrito.

## WSJF prévio (não gravado no BACKLOG neste passo)

Sem estimativa formal do Arquiteto, esforço `3 (est.)` nos itens.

| Item | Valor 1–5 | Urgência 1–5 | Redução de risco 1–5 | Esforço 1–5 | WSJF |
| --- | --- | --- | --- | --- | --- |
| #133 (aviso com a reunião certa) | 3 | 2 | 2 | 3 (est.) | 2.33 |
| #147 (pareamento sem falso sucesso) | 2 | 2 | 2 | 3 (est.) | 2.00 |
| #148 (descrição verdadeira em todos os modos) | 3 | 2 | 1 | 3 (est.) | 2.00 |
| **Consolidado `ajustes-avisos-ui`** | **3** | **2** | **2** | **3 (est.)** | **2.33** |
