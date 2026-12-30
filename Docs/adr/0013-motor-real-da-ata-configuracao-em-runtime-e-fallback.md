# ADR-0013: Motor real por ata, configuração em runtime e fallback que não apaga trabalho

- **Status:** Proposto (Gate G2 — `ata-ia-assinatura`)
- **Data:** 2026-12-23
- **Contexto:** `intent/ata-ia-assinatura/spec.md` · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Complementa a ADR-0003**
- **Revista por:** [ADR-0021](0021-a-ata-so-e-gerada-com-ia.md) (30/12/2026): substitui as decisões 5 e 7 (fallback local e motor local como padrão)

## Contexto

A ADR-0003 definiu o motor local como padrão e um adaptador LLM opcional, configurado no `.env`. Hoje o worker guarda o gerador até reiniciar, o fallback não registra motivo e a regeneração grava sem conferir se a ata mudou durante a chamada. Com uma IA que pode levar até 180 s e ser ligada pela tela, isso permitiria usar o motor errado ou perder uma edição.

A ADR-0003 também exige temperatura `0.0`, ajuste que os CLIs oficiais não oferecem.

## Decisão

1. `minutes.provider` grava **quem gerou** a ata. Novos valores: `claude` e `chatgpt`. Duas colunas opcionais, `requested_provider` e `fallback_reason`, explicam o fallback e não entram na exportação.
2. A escolha fica no SQLite (`ai_settings`), com a versão do aviso aceito, a data em que o dono declarou ter conferido a opção de treino da conta e um contador `epoch`. O motor é resolvido a cada pedido; o worker não guarda gerador.
3. `epoch`, existência da reunião e revisão da ata são conferidos na mesma transação que grava. Se algo mudou, a resposta da IA é descartada.
4. Uma chamada por vez e uma tentativa por pedido.
5. **Processamento:** falha da IA gera ata local com motivo. **Regeneração:** falha da IA mantém a ata atual quando ela foi editada ou gerada por IA, e a ata local é oferecida como ação separada.
6. Para `claude` e `chatgpt`, a temperatura `0.0` é substituída por: schema fechado, evidência existente, responsável, prazo, números e nomes conferidos contra a transcrição, reprovação da resposta inteira e avaliação em 3 rodadas com zero fato sem suporte.
7. Tudo o mais da ADR-0003 continua: motor local como padrão e plano B, aceite explícito e regras do `openai_compatible`.

## Alternativas descartadas

1. **Um valor genérico para qualquer IA:** o usuário não saberia para onde o texto foi.
2. **Guardar a escolha no `.env` ou no navegador:** o primeiro exige reinício; o segundo cria uma escolha por aparelho.
3. **Aproveitar parte de uma resposta reprovada:** esconderia o que faltou.
4. **Substituir a ata editada pela local quando a IA falha:** perderia trabalho em troca de algo não pedido.

## Consequências

- **Positivas:** o rótulo sempre diz a verdade, desligar vale na hora e edição não se perde por falha externa.
- **Negativas:** a validação rígida pode reprovar respostas boas (meta: até 10%).
- **Volta de versão:** versões antigas não leem os valores novos. Antes de voltar, copiar o banco e trocar `claude` e `chatgpt` por `openai_compatible`.
