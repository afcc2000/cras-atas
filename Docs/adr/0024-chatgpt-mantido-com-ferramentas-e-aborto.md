# ADR-0024: ChatGPT mantido mesmo recebendo ferramentas, com o aborto como barreira (risco aceito pelo dono, só na sandbox)

- **Status:** Proposto (registra a decisão do dono de 01/01/2027; vale com o merge por `@afcc2000`)
- **Correção planejada (02/01/2027):** a [ADR-0025](0025-chatgpt-em-thread-isolada-do-app-server.md) tira as ferramentas e depois abre a escolha de modelo. Este aceite continua valendo **até a correção ser integrada**.
- **Data:** 2027-01-01
- **Contexto:** PA-1 de `intent/escolher-modelo-ia/spec.md` · Issues [#105](https://github.com/afcc2000/cras-atas/issues/105) e [#263](https://github.com/afcc2000/cras-atas/issues/263) · **Revê**, só no ChatGPT, a D2, a D4 e o CA-ATA-10 de `ata-ia-assinatura` e o isolamento descrito na [ADR-0012](0012-conector-de-ia-chamado-do-python-sem-bridge-node.md) · Relacionadas: ADR-0015 e ADR-0022

## Contexto

A spec da #105 exigia o ChatGPT sem ferramentas, sem MCP e sem disco (D4), e mandava não oferecê-lo se o modelo ainda alcançasse leitura de disco (D2, CA-ATA-10).

Uma sonda offline em 31/12/2026 (Codex `0.180.0`, argumentos do app, servidor falso, dados fictícios) mostrou que essa exigência **não é cumprida**:

- Todos os modelos embutidos, inclusive o padrão, recebem ferramentas: executar código (que chama, entre outras, `apply_patch` e a leitura de recursos MCP), subagentes, mensagens e espera. Não há shell.
- O que impede o uso é o app encerrar o processo no primeiro evento de ferramenta.

Dois caminhos zeraram as ferramentas na sonda; nenhum está implementado ([comentário no PR #265](https://github.com/afcc2000/cras-atas/pull/265#issuecomment-8257730325)).

## Decisão

Em 01/01/2027, às 19:22, `@afcc2000` respondeu no chat com o Maestro, que repassou ao Arquiteto: **"Manter e colocar no backlog os testes reais para eu fazer com uma conta real"**.

Antes da resposta, o Maestro explicou que o ChatGPT recebe ferramentas, que o corte pode chegar tarde, que o aviso no prompt não é trava e que o modo somente leitura não impede tentativa de leitura, e recomendou suspender. É a opção (a) da PA-1.

1. O ChatGPT continua oferecido no teste experimental (D10), com os mesmos argumentos e o aborto no primeiro evento de ferramenta ou evento desconhecido (SEC-07). Nenhum código muda.
2. Para este caso, "sem ferramentas" e "sem leitura de disco" deixam de ser condição de oferta (D2, D4, CA-ATA-10). Isso **não** torna o ChatGPT `ready`.
3. A vigia de eventos é o que sustenta o aceite: nenhuma mudança pode enfraquecê-la.
4. Os testes com conta real ficam na [#273](https://github.com/afcc2000/cras-atas/issues/273), a cargo do dono, só com reuniões fictícias.

## Limites do aceite

- Vale só na sandbox (`sandbox/visual-liquid-glass`) e só com o Codex `0.180.0`.
- Trocar a versão do Codex ou levar para `main` exige **nova decisão** de `@afcc2000`.
- A etapa 2 da `escolher-modelo-ia` (escolha de modelo no ChatGPT) **continua fechada**: só vem depois da correção do isolamento, por emenda da spec, com plano e G3 próprios.

## Risco que sobra

- **Corrida no corte.** O app só encerra o processo depois de ler o evento, e parte das chamadas só gera o evento depois de executada. Na sonda, 10 de 10 gerações terminaram em `refused` sem o resultado sair para o servidor. É uma observação, não uma garantia.
- **Leitura parcial de disco por palpite.** O erro de uma das ferramentas deixa o modelo testar palpites sobre arquivos que o usuário do Windows consegue ler, fora da pasta da chamada: se o arquivo existe e se uma linha está nele. `--sandbox read-only` recusou as escritas testadas, mas não impede isso. Se o resultado sair antes do corte, vai para a OpenAI.
- **`AGENTS.md` global.** O arquivo global de instruções do Codex do usuário vai no pedido junto com a ata, em toda geração, sem precisar de ataque.
- **Caminho local.** O pedido leva um caminho do PC que inclui o nome do usuário do Windows. Vale também para o Claude.
- **Gatilho.** O texto da reunião é entrada não confiável: uma fala pode tentar levar o modelo a usar as ferramentas. A instrução `ata.md` manda tratar as falas como dados, mas o modelo pode não obedecer.
- **Quem é afetado.** O dono do PC e qualquer pessoa com dados em arquivos que o usuário dele lê, além de quem falou na reunião.
- **Não verificado.** O comportamento com o servidor real e o login da assinatura. O teste de isolamento do G4 confere o resultado de uma tentativa (nada vazou, nenhum evento de ferramenta), **não** que o modelo esteja sem ferramentas.

## Alternativa recomendada e recusada

**Suspender o ChatGPT até ele rodar sem ferramentas** (opção (b) da PA-1, recomendada pelo Arquiteto na spec e pelo Maestro ao dono). Cumpria a D2 e o CA-ATA-10 como estavam escritos, ficando só o Claude. O dono escolheu manter.

## Melhoria futura, sem início aprovado

| Caminho | O que é | O que pesa |
| --- | --- | --- |
| **A** | Thread isolada do `app-server` | API experimental; `CODEX_HOME` e login próprios do app; muda a D2 e a D12. Esforço 3/5 (estimativa) |
| **B** | `codex exec` com catálogo de modelos sem ferramentas e duas chaves | Depende de campos internos do catálogo; pede `CODEX_HOME` próprio para não levar o `AGENTS.md`. Esforço 2/5 (estimativa) |

Os dois deram zero ferramentas na sonda; falta o teste com conta real. Qualquer um pede emenda de spec, plano e G3. O caminho local no pedido do ChatGPT sai, na sonda, com `skills.include_instructions=false`, também não aplicado.

## Consequências

- O ChatGPT segue gerando atas na sandbox, com o risco acima.
- Os documentos deixam de dizer que ele roda sem ferramentas e que nenhum caminho do PC sai.
- O aviso de ligar, na tela, não cita ferramentas, `AGENTS.md` nem caminho local. Mudar esse texto exige nova versão do aceite e fica fora desta ADR.
- Quem clonar o repositório público e ligar o teste experimental assume o mesmo risco nos próprios arquivos.
