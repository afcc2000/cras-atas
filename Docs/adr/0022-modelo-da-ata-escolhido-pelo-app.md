# ADR-0022: Modelo da ata escolhido pelo app, em lista curta por versão do CLI e sem troca automática

- **Status:** Proposto (Gate G2 — `escolher-modelo-ia`)
- **Data:** 2026-12-31
- **Contexto:** `intent/escolher-modelo-ia/spec.md` · Issue [#263](https://github.com/afcc2000/cras-atas/issues/263) · **Revê** a regra de "modelo padrão" da D10 (`ata-ia-assinatura`) só para a escolha feita no app · Relacionadas: ADR-0012, ADR-0013, ADR-0015, ADR-0018, ADR-0021

## Contexto

O modelo da ata vem só do `.env` e não é registrado. O pedido é escolher o modelo por provedor no app e ver em cada ata qual foi usado (intent aprovado no PR #264).

Três fatos, conferidos nos binários fixados sem chamar provedor real:

- Não há comando do Claude Code que liste modelos; o Codex tem um catálogo embutido, que não prova o que a assinatura libera.
- O Claude Code informa em `modelUsage` o nome que enviou; o `codex exec` não informa modelo.
- No Codex `0.180.0`, todo modelo embutido recebe ferramentas mesmo com os argumentos de isolamento do app, e o conjunto muda com o modelo. O isolamento depende de o app abortar na primeira chamada. Se isso basta não é decidido aqui (PA-1 da spec).
- Uma conta logada pode oferecer lista diferente da embutida no CLI.

## Decisão

1. **Padrão da conta** (sem `--model`) é o valor inicial e continua sempre disponível.
2. As demais opções são uma constante do código, presa à versão exata do CLI, só com nomes publicados por ele. No Codex, só entra modelo que, na sonda, não recebe ferramenta que o padrão não receba. A lista não é cruzada com a da conta: nome não oferecido falha como modelo indisponível. Sem texto livre.
3. A escolha é por provedor, salva no SQLite e nunca altera a disponibilidade do provedor. O `.env` preenchido prevalece; no teste experimental continua deixando o provedor indisponível.
4. No teste experimental, a escolha feita no app pode passar `--model`.
5. Com modelo escolhido não há troca automática: fallback do Claude desligado, ata de outro modelo descartada quando detectável, nenhuma nova tentativa.
6. Cada ata grava o pedido e, quando o CLI informa, o nome enviado. A tela não apresenta nenhum dos dois como recibo do provedor.
7. "Modelo indisponível" é `unavailable` com um sinal extra, sem estado novo persistido.
8. Banco aditivo; um selo ligado a `updated_at` esconde o registro se a versão anterior regravar a ata.

## Alternativas descartadas

1. **Cruzar a lista com o `model/list` da conta:** método novo no `app-server`, cuja lista fechada de métodos é o controle de isolamento; consulta à conta para montar a tela; não confirmado que responde como o cache do CLI. Pode ser retomada por decisão do André. Ler o cache do CLI foi descartado: formato interno, na pasta da credencial.
2. **Campo de texto livre:** entrada arbitrária para a linha de comando e, no Codex, aborto em nome desconhecido.
3. **Oferecer todos os nomes visíveis:** incluiria modelos que recebem ferramenta que o padrão não recebe.
4. **Nomes completos do Claude fixados:** vira catálogo próprio e envelhece; o apelido é do próprio CLI.
5. **Estado `model_unavailable` em `AIStatus`:** a versão anterior falha ao ler o banco.
6. **Gatilho no SQLite para limpar o registro:** lógica escondida fora do código testado.

## Consequências

- **Positivas:** ata diz o que foi pedido; escolha sem editar `.env`; nenhuma chamada nova para montar a tela.
- **Negativas:** a lista só muda com código novo; modelos mais novos que o CLI fixado não aparecem; no ChatGPT, Padrão da conta continua sem nome; o nome do Claude é o enviado, não o confirmado pelo servidor.
- **Segurança:** cada atualização de CLI exige repetir a sonda de ferramentas por modelo, lendo o pedido inteiro (ferramentas também chegam fora do campo `tools`). Esta decisão não resolve o isolamento do Codex, que vale também para o Padrão da conta (PA-1).
- **Volta de versão:** o app anterior ignora tabela e colunas novas; ata editada nele passa a mostrar "modelo não registrado".
