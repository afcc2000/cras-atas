# ADR-0021: A ata só é gerada com IA; sem IA, o app entrega só a transcrição

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`)
- **Data:** 2026-12-30
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D14) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Revê** a [ADR-0003](0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md) (motor local como padrão e no fallback) e as decisões 5 e 7 da [ADR-0013](0013-motor-real-da-ata-configuracao-em-runtime-e-fallback.md) · Relacionadas: ADR-0011, ADR-0015, ADR-0019, ADR-0020

## Contexto

Em 30/12/2026, `@afcc2000` decidiu: **"a ata NÃO deve ser gerada se não tiver IA conectada. Só deve ser gerada com IA. Caso contrário vai fazer só a transcrição da reunião"**.

Hoje o app gera ata sem IA em vários caminhos: gravação e importação sem IA ligada, falha da IA, IA desligada no meio, reprocessar, **Gerar ata**, **Gerar com o motor local** e a reserva interna do `openai_compatible`.

## Decisão

1. Toda ata nova vem de uma IA: `claude`, `chatgpt` ou o `openai_compatible` do `.env` quando utilizável (modelo definido e URL local, ou URL externa com `CRAS_ALLOW_EXTERNAL_LLM=true`).
2. **IA conectada** é o motor efetivo: provedor ligado no app, com aceite, ou `.env` utilizável. Login feito no CLI sem **Ligar** não conta.
3. Sem IA conectada, o processamento salva a transcrição e conclui sem ata, com o motivo `ai_not_connected`.
4. Falha da IA (qualquer código, inclusive IA desligada ou app fechando) salva a transcrição, grava o motivo e **não gera ata de reserva**. Uma tentativa por pedido.
5. Gerar depois é ação do usuário, reunião por reunião (**Gerar ata**). Nada automático nem em lote.
6. Ata existente nunca é apagada nem trocada por falta ou falha de IA. Leitura, edição manual e exportação continuam.
7. O gerador extrativo local sai do produto. Fica como linha de base da avaliação (CA-ATA-09) e dublê de teste. O valor `local_extractive` continua no banco e na API para atas antigas, e em `/health` significa "nenhuma IA".
8. A mudança de comportamento só entra na sandbox depois de existir caminho para conectar a IA pelo app (fatia `L2` integrada e conferida no PC do dono).

## Alternativas descartadas

1. **Manter o motor local como botão opcional:** contraria "só com IA".
2. **Apagar o gerador local:** perde a linha de base da avaliação e obriga a reescrever muitos testes.
3. **Gerar sozinho quando a IA for conectada:** enviaria, sem pedido do usuário, texto de reuniões gravadas sem o aviso de envio.
4. **Bloquear gravação e importação sem IA:** o pedido é fazer a transcrição.
5. **Gravar uma ata vazia:** a tela e a exportação a tratariam como ata.
6. **Salvar a transcrição numa transação antes de chamar a IA:** mais estados intermediários; a falha da IA já salva a transcrição.

## Consequências

- **Positivas:** ata nova sempre é de IA e o rótulo diz qual; nenhum envio automático a mais.
- **Negativas:** sem conectar uma IA, o app não faz ata. Instalação de fábrica e clone público entregam só a transcrição enquanto os provedores forem `not_evaluated` e `CRAS_AI_EXPERIMENTAL=false`. Reunião acima de 400.000 caracteres fica só com a transcrição.
- **Dados:** colunas novas e aditivas em `meetings` (2) e `minutes` (1). Nenhuma ata é reescrita na migração.
- **Volta de versão:** o app antigo ignora as colunas; reunião sem ata volta a oferecer **Gerar ata** com o motor local.
