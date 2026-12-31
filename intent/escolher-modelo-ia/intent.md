# Intent: Escolher o modelo de IA da ata (`escolher-modelo-ia`)

Autor: André (@afcc2000) · Origem: pedido direto no chat · Status: draft

Base: `sandbox/visual-liquid-glass` @ `224e409b8edb9d1f96e1104a6c3513530deffe8d`. Refs #105. Issue: [#263](https://github.com/afcc2000/cras-atas/issues/263).

## Problema

Hoje o Cras Atas deixa escolher o provedor de IA da ata (Claude ou ChatGPT), mas não o modelo, e a ata não registra qual modelo escreveu o texto:

- Sem modelo configurado, o app não passa `--model` ao CLI e vale o padrão do CLI/conta (`backend/cras_atas/services/ai/connector.py:253` e `:298`; `contracts.py:37`; `build_connector` em `connector.py:664-678`).
- O único jeito de fixar modelo é editar o `.env` do PC (`CRAS_AI_CLAUDE_MODEL` e `CRAS_AI_CHATGPT_MODEL` em `backend/cras_atas/config.py:191-192`), e o código diz que esse valor nunca sai em API, tela ou log (`config.py:187`).
- No modo experimental, preencher uma dessas variáveis **desliga** o provedor: `contracts.py:79-84` só promove o perfil a `experimental` com o modelo vazio, e `runtime.py:750-752` recusa o uso com `TURNED_OFF` quando há modelo configurado; por isso o guia pede os dois vazios (`Docs/ATA-COM-IA.md:231`).
- A ata guarda provedor, provedor pedido, motivo de falha e se foi teste experimental (`backend/cras_atas/db.py:103-113`; `schemas.py:332-344`), mas não o modelo. A tela mostra só "Gerada por Claude" ou "Gerada por ChatGPT" (`frontend/js/ai-text.js:275-289`; `Docs/ATA-COM-IA.md:268`).
- A escolha de provedor fica na aba "Ajustes", seção "Ata com IA" (`frontend/index.html:285-291`); o cartão não oferece modelo.

Pergunta do André em 31/12/2026: "sim quero escolher o modelo", depois de saber que o app poderia mostrar em cada ata o modelo usado e deixar escolher.

Quem sente o problema: o dono do PC que usa a própria assinatura e quer decidir e enxergar qual modelo escreveu cada ata, sem editar arquivo do PC e sem perder a transcrição quando um modelo não está disponível.

## Resultado esperado

- Na aba "Ajustes", seção "Ata com IA", escolher o modelo **separadamente para Claude e para ChatGPT**, com a opção **"padrão da conta"** em cada um.
- Cada ata gerada por IA mostra, junto do provedor, **o modelo que a escreveu**; atas antigas mostram que o modelo não foi registrado, sem adivinhar.
- Se o modelo escolhido não estiver disponível na conta/assinatura ou o provedor recusá-lo, a pessoa entende o motivo em PT-BR, a transcrição continua salva e **outro modelo não é usado por conta própria**.
- A escolha vale para as próximas atas e não altera atas já geradas.
- O celular pareado mostra o modelo nas atas e só troca a escolha conforme a permissão que já vale para gerenciar a IA (`routes/ai.py:115-150`; `Docs/ATA-COM-IA.md:242`).

## Usuários e sistemas afetados

- **Dono do PC** que usa Claude ou ChatGPT (uso pessoal, conta própria): escolhe o modelo e lê qual foi usado.
- **Celular pareado:** lê o modelo nas atas; trocar a escolha depende da resposta a Q1.
- **Backend local:** configuração de IA, chamada ao CLI oficial, banco SQLite local e resposta da ata. **Frontend:** Ajustes, rótulo da ata e avisos.
- **Provedor (Anthropic ou OpenAI):** continua recebendo o mesmo texto da transcrição para o mesmo provedor escolhido; muda apenas qual modelo da conta escreve. Nenhum novo destino e nenhum novo dado da reunião.

## Estado atual verificado (base `224e409b`)

- **Modelo:** vem só de `CRAS_AI_CLAUDE_MODEL` / `CRAS_AI_CHATGPT_MODEL` no `.env` (`config.py:191-192`), com valor vazio virando `None` (`connector.py:670-678`); sem modelo, o CLI decide (`contracts.py:37`). O valor configurado é omitido de propósito em API, tela e log (`config.py:187`), e não existe campo de modelo em `MinutesOut` nem na tabela `minutes` (`schemas.py:332-344`; `db.py:103-113`).
- **Experimental:** com `CRAS_AI_EXPERIMENTAL=true`, modelo configurado tira o provedor do estado `experimental` (`contracts.py:79-84`) e o uso cai em `TURNED_OFF` (`runtime.py:750-752`). O guia manda deixar as duas variáveis vazias (`Docs/ATA-COM-IA.md:231`).
- **Registro e rótulo da ata:** a tela decide o rótulo por `minutes.provider` e `minutes.provider_experimental` (`frontend/js/ai-text.js:275-289`); o guia documenta "Gerada por Claude" ou "Gerada por ChatGPT" (`Docs/ATA-COM-IA.md:268`).
- **Quem gerencia:** o PC (loopback) sempre pode; o celular pareado só com `CRAS_AI_REMOTE_CONTROL=true`, token, HTTPS e mesma origem, com limite de frequência nas ações de escrita (`routes/ai.py:115-150`). Sem esse controle, o celular só vê o estado, gera atas e desliga (`Docs/ATA-COM-IA.md:242`); desligar continua valendo pelo celular (`Docs/PRIVACY.md:106`).
- **`.env` prevalecendo:** quando `CRAS_MINUTES_PROVIDER=openai_compatible` está no `.env`, ele vale sozinho e a aba mostra "Definido no arquivo de configuração do PC" (`Docs/ATA-COM-IA.md:67`).
- **Não confirmado:** não há no repositório fonte oficial que liste os modelos de cada assinatura, nem como o CLI oficial expõe essa lista ao app; os perfis de provedor não trazem catálogo (`contracts.py:44-51`, `model=None`). Nenhum nome real de modelo é fixado neste intent.

## Escopo (produto)

- **Escolha por provedor:** Claude e ChatGPT têm escolha própria de modelo; a escolha de um não muda a do outro.
- **"Padrão da conta":** opção explícita em cada provedor, que devolve o comportamento atual (sem modelo fixo; vale o padrão do CLI/conta, `connector.py:253` e `:298`). É o valor inicial de quem nunca escolheu.
- **Registro e exibição em cada ata:** toda ata gerada por IA passa a mostrar provedor e modelo usado; o rótulo de ata editada e o de provedor em teste continuam. O rótulo da ata reflete o registro daquela geração, não a escolha atual.
- **Modelo indisponível:** erro claro em PT-BR, transcrição preservada, sem gerar ata com outro modelo e sem trocar a escolha em silêncio; a pessoa pode escolher outro modelo ou "padrão da conta".
- **Atas antigas:** continuam como estão; o que não tinha modelo registrado mostra "não registrado" (ou equivalente definido na spec), sem supor modelo por data, provedor ou escolha atual.
- **Celular e permissão:** o modelo aparece nas atas no PC e no celular; trocar a escolha segue Q1 e é aplicado no servidor, não só escondido na tela.
- **Relação com o `.env`:** escolher modelo pelo app no modo experimental **não** pode desligar o provedor (hoje `contracts.py:79-84` e `runtime.py:750-752` desligam). Se o `.env` fixa o modelo, ele prevalece e a tela informa isso, como já faz com `CRAS_MINUTES_PROVIDER` (`Docs/ATA-COM-IA.md:67`).
- **Documentação:** atualizar `Docs/ATA-COM-IA.md` e, se o texto de privacidade mudar, `Docs/PRIVACY.md` e `README.md`.
- **Preservar:** opt-in e consentimento, aviso de envio, ausência de ata sem IA (D14), rótulo "Em teste — qualidade não avaliada", login, ligar/desligar, exportação, edição e dados existentes.

## Fora de escopo

- Trocar provedor, login, consentimento, transcrição/ASR, diarização ou áudio.
- Escolha automática de modelo, roteamento por custo/qualidade, benchmark, avaliação de qualidade ou mudar as instruções da ata (`ata.md`).
- Catálogo próprio de modelos, preços, limites ou promessa do que cada assinatura libera; nomes inventados.
- API key, Ollama, modelo local, multiusuário, nuvem; mudar o `--model` de outros comandos ou do avaliador.
- Editar ou reclassificar atas antigas; mudar a exportação além do que a spec decidir.
- Código, spec ou plano neste G1.

## Critérios de sucesso (verificáveis)

- **CA-MOD-01 (padrão da conta):** cada provedor tem a opção "padrão da conta", inicial para quem nunca escolheu. Com ela, a próxima ata mantém o comportamento de hoje (sem `--model`; `connector.py:253` e `:298`) e a ata mostra "padrão da conta" quando o nome concreto não é conhecido, ou o nome concreto quando o CLI o informa.
- **CA-MOD-02 (escolha por provedor e persistência):** escolher um modelo fictício só para Claude não altera a escolha do ChatGPT; cada escolha sobrevive a recarregar a tela e a reiniciar o app; a próxima ata do provedor usa o modelo escolhido e o rótulo mostra provedor + modelo (ex.: "Claude · modelo-ficticio-a"). Voltar a "padrão da conta" devolve o comportamento sem `--model`.
- **CA-MOD-03 (modelo em cada ata):** toda ata nova gerada por IA registra o modelo usado (ou "padrão da conta") e o exibe no PC e no celular pareado; trocar a escolha depois não muda o rótulo de atas já geradas; ata editada mantém ", editada por você"; ata em teste mantém "em teste — qualidade não avaliada".
- **CA-MOD-04 (modelo indisponível):** com um erro simulado de modelo indisponível/recusado para a conta, a tela diz em PT-BR que o modelo não está disponível para aquela conta/assinatura e sugere escolher outro ou "padrão da conta"; a transcrição é preservada; nenhuma ata é gerada com outro modelo ou provedor; não há nova tentativa automática; a escolha não é trocada em silêncio.
- **CA-MOD-05 (atas antigas):** uma ata gravada antes da mudança, sem modelo registrado, continua com o mesmo conteúdo, edição e provedor, e mostra o modelo como "não registrado" (ou equivalente definido na spec); nunca exibe a escolha atual nem um modelo suposto. Atas novas continuam legíveis por quem não tem o campo.
- **CA-MOD-06 (celular e permissão):** o celular pareado vê o modelo em cada ata; se Q1 for confirmada como recomendado, trocar a escolha pelo celular só funciona com `CRAS_AI_REMOTE_CONTROL=true`, HTTPS e mesma origem, e sem isso o servidor recusa com o mesmo motivo de hoje (`routes/ai.py:115-150`), não apenas a tela esconde o controle. O PC sempre pode trocar.
- **CA-MOD-07 (`.env` e experimental):** com `CRAS_AI_EXPERIMENTAL=true` e as duas variáveis de modelo vazias, escolher modelo pelo app **não** desliga o provedor; com a variável do provedor preenchida no `.env`, esse valor prevalece e a tela informa "definido no arquivo de configuração do PC", sem deixar a pessoa achar que a escolha no app mudou algo.
- **CA-MOD-08 (sem vazamento, sem regressão):** a tela e os logs não trazem token, caminho do CLI nem erro bruto do provedor; nenhum teste chama provedor real (dublê e dados fictícios); consentimento, aviso de envio, login, ligar/desligar, geração sem IA (D14), rótulo experimental, exportação e contratos atuais continuam passando; a documentação de uso foi atualizada.

**Métricas de sucesso:** 100% das novas atas de IA com modelo registrado (nome ou "padrão da conta"); 0 atas antigas alteradas; 100% dos casos de modelo indisponível com mensagem acionável e transcrição preservada; 0 provedores experimentais desligados por escolha de modelo no app; 0 chamadas reais a provedor na suíte de testes.

## Premissas reversíveis

- "Padrão da conta" é o valor inicial de cada provedor; a mudança não escolhe modelo por ninguém.
- `.env` que fixa modelo continua tendo prioridade e a tela só informa, espelhando `CRAS_MINUTES_PROVIDER` (`Docs/ATA-COM-IA.md:67`).
- O app registra o modelo que pediu ao provedor; a spec decide se usa também um nome efetivo devolvido pelo CLI, se houver fonte confiável.
- A lista oferecida não será inventada nem fixada sem fonte oficial: o Arquiteto define na spec como a escolha é apresentada e de onde vem (lista oficial do CLI/conta ou catálogo curto documentado), sem afirmar o que cada assinatura libera.
- O nome do modelo é metadado local da ata, sem credencial; o destino do texto continua o mesmo provedor.

## Perguntas abertas para o André (cada uma com recomendação)

- **Q1. Quem pode trocar o modelo?** Recomendo: no PC sempre; no celular pareado só com `CRAS_AI_REMOTE_CONTROL=true` e HTTPS, a mesma regra de verificar, ligar e testar; sem isso, o celular só lê. Motivo: mantém a regra de segurança que já existe, sem exceção nova.
- **Q2. O que fazer quando o modelo escolhido não estiver disponível na assinatura?** Recomendo: não trocar sozinho; mostrar o motivo em PT-BR, manter a transcrição salva e deixar a pessoa escolher outro modelo ou voltar a "padrão da conta". Motivo: evita uma ata gerada com modelo diferente do que ela pediu e preserva o trabalho.
- **Q3. A escolha vale só para as próximas atas, por provedor, sem reescrever o histórico?** Recomendo: sim; cada ata mantém o registro de quando foi gerada, e mudar de modelo não altera atas antigas. Motivo: o registro precisa dizer a verdade sobre o que escreveu cada ata.

## Riscos

- **Catálogo incerto:** modelos mudam de nome e disponibilidade; o app não pode prometer que um modelo existe ou que a assinatura o libera. Não está confirmado no repositório como o CLI oficial expõe a lista — o Arquiteto precisa conferir em fonte oficial antes do G3.
- **Acoplamento com o experimental:** se a escolha pelo app for tratada como o `.env`, o provedor em teste é desligado (`contracts.py:79-84`; `runtime.py:750-752`); o CA-MOD-07 é a trava.
- **Dado novo no banco local:** o nome do modelo por ata é metadado; a mudança precisa ser aditiva e o banco precisa continuar abrindo se o código anterior voltar. Nada de reescrever atas antigas.
- **Erro confundível:** modelo indisponível pode ser lido como falta de login, limite ou falha de rede; a mensagem precisa distinguir os casos.
- **Custo e consumo:** o modelo escolhido muda o consumo da conta do André; o app não estima preço nem promete limite.
- **Permissão pelo celular:** se ficar só na tela, vira brecha; o critério exige a mesma recusa no servidor.
- **Privacidade:** não há novo dado da reunião nem novo destino; o nome do modelo não pode virar desculpa para expor token, caminho do CLI ou erro bruto.

## Referências

- Issue: [#263](https://github.com/afcc2000/cras-atas/issues/263) (`feat: escolher-modelo-ia`). PR do G1: [#264](https://github.com/afcc2000/cras-atas/pull/264).
- Feature relacionada: [#105](https://github.com/afcc2000/cras-atas/issues/105) (`ata-ia-assinatura`). Base: `sandbox/visual-liquid-glass` @ `224e409b8edb9d1f96e1104a6c3513530deffe8d`.
- Código citado: `backend/cras_atas/config.py:187-192`; `backend/cras_atas/services/ai/connector.py:231-298,664-678`; `contracts.py:37,44-51,79-84`; `runtime.py:750-752`; `routes/ai.py:115-150`; `backend/cras_atas/db.py:103-113`; `schemas.py:332-344`; `frontend/js/ai-text.js:275-289`; `frontend/index.html:285-291`; `Docs/ATA-COM-IA.md:67,231,242,268`; `Docs/PRIVACY.md:106`.

## WSJF (prévio)

Sem estimativa do Arquiteto, esforço `3 (est.)`.

| Valor 1–5 | Urgência 1–5 | Redução de risco 1–5 | Esforço 1–5 | WSJF |
| --- | --- | --- | --- | --- |
| 4 | 3 | 2 | 3 (est.) | **3.00** |

Pedido direto do André; valor 4 pela escolha e rastreabilidade do modelo em cada ata; urgência 3 porque não há prazo nem incidente e a feature depende da linha da #105; redução de risco 2 porque registra o modelo e evita troca silenciosa. `intent/BACKLOG.md` não é alterado neste PR (só `intent.md` e `Docs/STATE.md`).
