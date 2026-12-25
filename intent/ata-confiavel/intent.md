# Intent: Onda 1 — Confiabilidade da Ata Extrativa e Eliminação de Falhas Silenciosas
Autor: André (@afcc2000) · Origem: ticket · Status: draft

Refs #28, #33, #30, #32 (Issue de acompanhamento da onda: #50)

## Problema
Na avaliação prática com uso e testes reais do **Cras Atas** sobre o baseline `v0.2.0` (`sandbox/cohere-transcribe-asr`, nota geral `6,5/10`), quatro falhas de produto reduzem diretamente a confiança na ata entregue e criam falhas silenciosas durante o uso cotidiano:

1. **Ata extrativa omite decisões/ações reais e gera falsos positivos (#28 — `P0`):** No roteiro sintético em PT-BR com 2 vozes (`37,9 s`, contendo decisão e ação explícitas), a qualidade da ata recebeu nota `4/10`. A frase explícita `"fica decidido que vamos aprovar o orçamento"` não entrou em **Tópicos e decisões** (a seção saiu vazia / `"Nenhuma registrada na transcrição"`). Em **Ações**, a fala de abertura da reunião entrou como falso positivo, enquanto a ação mais clara do diálogo (`"eu fico responsável por enviar o cronograma até quarta-feira"`) ficou de fora. Além disso, o **Resumo executivo** limita-se a concatenar falas literais em primeira pessoa em vez de entregar uma síntese em terceira pessoa. Sem corrigir isso, o aplicativo entrega apenas transcrição diarizada acompanhada de rascunho frágil, e não uma ata pronta confiável.
2. **Reprocessamento apaga `expected_speakers` silenciosamente (#33 — `P1`):** Ao reprocessar uma reunião sem reenviar manualmente a contagem esperada de participantes, o campo `expected_speakers` volta para `null`, descartando a dica informada originalmente pelo usuário e arriscando piorar a diarização justamente na segunda tentativa.
3. **Áudio sem fala conclui em silêncio com ata vazia (#30 — `P1`):** Um áudio sem voz reconhecida (como um tom curto de `0,2 s` ou gravação muda) termina hoje com status `"Concluída"`, ata vazia e nenhum alerta de ausência de fala, fazendo parecer que o aplicativo falhou sem explicação ou perdeu a conversa.
4. **Exportação Markdown sai com data ISO/UTC crua e excesso de escapes (#32 — `P1`):** O texto Markdown exportado exibe timestamp UTC cru e barras invertidas desnecessárias em palavras comuns (`2026\-12\-17T18:32:52\+00:00`, `materiais\.`, `quarta\-feira`). Embora renderize em visualizadores Markdown, parece corrompido ao abrir em editor de texto simples ou ao colar diretamente no WhatsApp.

## Resultado esperado
Consolidar na **Onda 1 (`ata-confiavel`)** a confiabilidade do entregável principal do Cras Atas e eliminar esses quatro comportamentos silenciosos/degradados, garantindo que:
- O motor local padrão (`local_extractive`) reconheça decisões e compromissos explícitos em PT-BR sem transformar saudações/aberturas em ações falsas e apresente resumo impessoal em terceira pessoa (#28);
- O reprocessamento preserve `expected_speakers` e demais metadados previamente informados pelo usuário quando não forem explicitamente substituídos (#33);
- Gravações ou arquivos com `0` segmentos de fala terminem com diagnóstico explícito de **"nenhuma fala detectada"** e orientação prática de correção (#30);
- A exportação em Markdown apresente data/hora legível em `pt-BR` no fuso horário local e texto limpo sem escapes supérfluos para colagem direta em mensagens (#32).

## Usuários e sistemas afetados
- **Anfitrião / dono ou gestor de PME não-técnico (persona primária):** passa a receber uma ata com decisões e ações reais já separadas em terceira pessoa, texto limpo pronto para enviar no WhatsApp com data/hora local compreensível, diagnóstico claro se o microfone/arquivo estiver mudo e preservação do número de participantes ao reprocessar.
- **Participantes e destinatários da ata:** recebem atas legíveis em texto puro/mensageiros sem artefatos técnicos (`\-`, `\.`, timestamps UTC) nem ações falsas extraídas da saudação inicial.
- **Componentes de produto afetados no `afcc2000/cras-atas`:**
  - Extração local determinística de atas em PT-BR (#28);
  - Fluxo de reprocessamento e persistência de metadados da reunião (#33);
  - Tratamento e comunicação de resultado quando a transcrição retorna `0` segmentos de fala (#30);
  - Formatação de data/hora e sanitização/escape na exportação Markdown da ata (#32).

## Restrições
- **Governança de branches e trava na `main`:** O Gate G1 depende da aprovação do André (`@afcc2000`). Como `main` permanece no commit inicial (`e43f12bd`) sob trava G5, esta onda parte da baseline consolidada `v0.2.0` na branch isolada `sandbox/ata-confiavel` (`a3c1fb6120aefdc8997104e76b19ce79b3877891`), sem tocar código no G1 e sem mergear em `main`.
- **Operação 100% local e anti-alucinação preservadas:** A evolução da ata extrativa (#28) deve continuar funcionando 100% offline no computador local Windows 11 (sem exigir LLM externo nem GPU NVIDIA) e manter fidelidade estrita ao que foi dito na transcrição (`0` decisões, prazos ou responsáveis inventados).
- **Privacidade, LGPD e higiene de repositório público:** Zero áudios reais, dados pessoais, credenciais, endereços privados de rede ou e-mails pessoais em código, testes ou fixtures (`scripts/verify-hygiene.ps1` obrigatório).
- **Padrão visual Cras e acessibilidade:** Qualquer mensagem ou estado exibido na interface (como o aviso de `"nenhuma fala detectada"` de #30) deve respeitar o Design System Cras (*"O Amanhecer do Corvo"*), linguagem clara em PT-BR sem jargão técnico, zero `innerHTML` e contraste WCAG 2.2 AA (`>= 4.5:1`).

## Fora de escopo
- **Ondas 2 e 3 do backlog** (serão tratadas em intents próprios em seguida), incluindo: demo/ganho na primeira tela e ocultação de jargão de motor ASR (#29), estimativa de tempo/ETA e notificação de conclusão (#31), promoção de importar áudio a ação primária (#34), melhorias gerais de layout/ergonomia e prontidão de conexão mobile (#38, #39, #40, #41, #42, #43, #44, #45, #46, #47) e avaliação de novos modelos de diarização (#48).
- **Itens explicitamente adiados por decisão do André neste ciclo:** instalador 1-clique para não-técnicos (#27), decisão de nome do produto junto com Hodius (#35), pacote completo de fontes locais + título da aba (#36) e seleção rápida `2, 3, 4+` participantes (#37).
- Substituição do motor extrativo local por dependência obrigatória de LLM generativo externo ou em nuvem.

## Critérios de sucesso (mensuráveis)

### Issue #28 — Ata extrativa: decisões, ações reais e resumo em terceira pessoa (`P0`)
- **CA-28.1 (Captura de decisão explícita):** Na transcrição do caso avaliado (e em frases equivalentes com verbos/marcadores explícitos de decisão, como `"fica decidido"`, `"ficou decidido"`, `"aprovado"`, `"combinado"`, `"combinamos"`), a decisão `"fica decidido que vamos aprovar o orçamento"` aparece registrada em **Tópicos e decisões** (`0` omissão como `"Nenhuma registrada"`).
- **CA-28.2 (Eliminação de falso positivo de abertura):** Falas de saudação, abertura ou condução da reunião não são classificadas como item de **Ações** (`0` ações falsas oriundas da abertura no caso de avaliação).
- **CA-28.3 (Captura de ação explícita sem duplicar decisão):** A fala `"eu fico responsável por enviar o cronograma até quarta-feira"` (e compromissos explícitos equivalentes com responsável/prazo) é registrada em **Ações / próximos passos** com responsável e referência de prazo preservados, sem transformar uma mesma frase de decisão simultaneamente em ação.
- **CA-28.4 (Resumo em terceira pessoa):** O resumo gerado apresenta síntese em terceira pessoa (`0` concatenação crua de falas em primeira pessoa como `"eu acho"` / `"eu fico"`), mantendo `0` fatos inventados fora da transcrição.
- **CA-28.5 (Regressão automatizada):** Teste automatizado dedicado com a transcrição exata do roteiro sintético avaliado valida decisão capturada, ação real com responsável/prazo, ausência do falso positivo de abertura e resumo em terceira pessoa.

### Issue #33 — Preservação de `expected_speakers` ao reprocessar (`P1`)
- **CA-33.1 (Preservação por padrão):** Ao acionar reprocessamento sem enviar novo valor de `expected_speakers`, `100%` das reuniões mantêm o `expected_speakers` (e demais metadados informados pelo usuário) previamente salvo, sem zerá-lo para `null`.
- **CA-33.2 (Sobrescrita explícita):** Quando o usuário informa um novo valor válido de `expected_speakers` no reprocessamento, o novo valor prevalece e fica persistido.
- **CA-33.3 (Cobertura automatizada):** Testes automatizados verificam tanto a preservação na omissão quanto a atualização quando um novo valor é informado.

### Issue #30 — Aviso explícito em áudio sem fala (`P1`)
- **CA-30.1 (Detecção de `0` segmentos de fala):** Quando o processamento de um áudio encerra com `0` segmentos de fala reconhecidos, o resultado expõe estado/aviso explícito de **"nenhuma fala detectada"** em vez de concluir silenciosamente como ata comum vazia.
- **CA-30.2 (Orientação acionável ao usuário):** O aviso orienta em linguagem clara o próximo passo prático (conferir microfone, volume ou arquivo gravado e tentar novamente / reenviar).
- **CA-30.3 (Zero falso alerta em reuniões válidas):** Reuniões com fala detectada (`>= 1` segmento) continuam concluindo normalmente com `0` alertas indevidos de ausência de fala.

### Issue #32 — Exportação Markdown legível em `pt-BR` e fuso local (`P1`)
- **CA-32.1 (Data e hora locais em `pt-BR`):** A ata exportada em Markdown formata a data/hora no padrão brasileiro considerando o fuso horário local (ex.: `17/12/2026 às 15:32`), com `0` timestamps ISO/UTC crus expostos no texto destinado à leitura humana.
- **CA-32.2 (Texto limpo para leitura crua e WhatsApp):** Palavras e pontuações comuns do texto corrido (como `"quarta-feira"`, `"materiais."`) saem sem barras invertidas supérfluas (`0` ocorrências de `quarta\-feira` ou `materiais\.` em frases comuns).
- **CA-32.3 (Integridade Markdown e higiene):** O arquivo exportado continua renderizando corretamente como Markdown válido (mantendo sanitização apenas onde indispensável à estrutura do documento), com `scripts/verify-hygiene.ps1` em `exit 0` e suíte existente sem regressões.

## Perguntas abertas
1. **Posicionamento do rótulo caso a confiança extrativa seja parcial em reuniões ambíguas (nota de #28, não bloqueante para G2):** Caso uma reunião real não contenha verbos explícitos de decisão/ação, mantém-se o marcador honesto `"Nenhuma registrada na transcrição"` com convite claro à revisão/edição rápida pelo usuário, sem prometer inferência generativa implícita no modo extrativo offline.
2. **Semântica exata do estado `"nenhuma fala detectada"` (#30 — decisão técnica para o Arquiteto no G2):** Definir na spec (G2) se `"nenhuma fala detectada"` será modelado como subestado/aviso explícito dentro da reunião processada ou como status específico na API/UI, desde que preserve o áudio enviado e permita reprocessar ou excluir normalmente.
3. **Promoção futura à `main`:** Como `origin/main` ainda está no commit inicial (`e43f12bd`) aguardando promoção G5 das releases em sandbox, a Onda 1 parte de `sandbox/ata-confiavel` (`a3c1fb61`); caso `main` receba o merge G5 antes do início do Build, a base poderá ser alinhada diretamente para `main`.
