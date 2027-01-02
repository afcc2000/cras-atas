# Ata com IA: guia de uso e roteiro de avaliação

A ata com IA é **opcional** e vem desligada. Sem ela, as reuniões ficam só com a transcrição, sem ata. Ligada, quem escreve a ata é o Claude (da Anthropic) ou o ChatGPT (da OpenAI), com a sua própria conta.

No ChatGPT, o app inicia o login por código do programa oficial e não vê nem guarda token (a chave de acesso da conta). No Claude, você entra na conta pelo programa oficial, no terminal do PC, fora do app.

## Situação em 23 de dezembro de 2026

Claude e ChatGPT **ainda não foram avaliados**. Na aba "Ajustes" os dois aparecem como "Ainda não disponível" e não podem ser ligados. Cada um só fica disponível se passar na avaliação descrita no [roteiro](#roteiro-de-avaliação-etapa-manual-do-dono-do-pc), e não há promessa de que isso vai acontecer. A aba mostra a situação atual.

As seções "Ligar", "Desligar" e "Na tela" descrevem como o uso funciona quando um provedor estiver disponível.

## O que sai do PC

A tabela mostra o que **o app** manda. O programa do provedor [anexa mais coisas](#o-que-o-programa-do-provedor-anexa).

| Sai do PC | O app não manda |
| --- | --- |
| Título da reunião | O áudio |
| Nomes ou rótulos dos participantes | Caminhos de arquivos e identificadores internos |
| Texto das falas da transcrição | Campos de data, horários e tempos das falas (veja abaixo o título padrão) |
| | Histórico e outras reuniões |

- O áudio nunca sai do PC.
- Os campos de data, os horários e os tempos das falas não são enviados à parte. Se a reunião ficar sem título, o app usa `Reunião de <data e hora>` como título, e o título é enviado. Em arquivo importado, a data e a hora do título são as do envio, não as da reunião. Quem não quiser enviar a data escreve um título próprio antes de gravar ou importar.
- Com a IA ligada, o texto de um arquivo de áudio importado também é enviado.
- O que foi dito vai junto: se alguém falou uma data, um valor ou um nome, isso está no texto enviado.
- O botão "Testar conexão" envia só uma frase fictícia, sem dado de reunião.
- O botão "Verificar" não envia nada ao modelo: ele confere o programa instalado e se você entrou na conta.

### O que o programa do provedor anexa

O app executa o programa oficial, e o programa acrescenta ao pedido:

- um caminho do PC que inclui o nome do usuário do Windows (Claude e ChatGPT);
- no ChatGPT, o seu arquivo global de instruções do Codex (`AGENTS.md`), se existir.

### Risco a mais no ChatGPT: o modelo recebe ferramentas

Na versão `0.180.0`, o programa da OpenAI ainda entrega ferramentas ao modelo (rodar código, criar subagentes), mesmo com o que o app desliga. Não há terminal (shell).

- O app encerra a chamada no primeiro uso de ferramenta e não grava ata. **Isso não é uma trava:** o corte pode chegar depois de a ferramenta já ter rodado.
- Uma fala da reunião pode tentar induzir o modelo a usá-las. Se o corte atrasar, ele pode descobrir, por tentativa, partes de arquivos que o seu usuário do Windows consegue ler, e isso vai para a OpenAI.
- A instrução dada ao modelo e o modo somente leitura não impedem isso.
- O dono do projeto decidiu manter o ChatGPT assim mesmo, só nesta versão de teste e com o Codex `0.180.0` ([ADR-0024](adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)).

Se esse risco não serve para você, use o Claude ou deixe a IA desligada.

## Antes de ligar

1. Instale o programa oficial. No Claude, entre na sua conta no terminal; no ChatGPT, use **Entrar no ChatGPT** na aba "Ajustes" (veja [Entrar na conta](#entrar-na-conta)) ou entre pelo terminal.
2. Confira a opção de treino da sua conta: [Claude](https://claude.ai/settings/data-privacy-controls) ou [ChatGPT](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance), no caminho "Settings > Data controls > Improve the model for everyone".
3. Avise quem participa das reuniões que o texto será enviado à empresa escolhida.
4. No ChatGPT, leia o [risco a mais](#risco-a-mais-no-chatgpt-o-modelo-recebe-ferramentas).

## Ligar (no PC ou no celular pareado)

1. Abra o app no próprio PC (`http://127.0.0.1:8420/`) e vá à aba "Ajustes", seção "Ata com IA".
2. Toque em "Verificar" no provedor que quer usar.
3. Toque em "Ligar" e leia o aviso.
4. Marque "Conferi a opção de treino da minha conta". Sem essa marca, "Ligar" fica indisponível.
5. Confirme em "Ligar". O foco começa em "Agora não", que fecha o aviso sem ligar nada.

No celular pareado, os mesmos passos valem quando o [controle pelo celular pareado](#controle-pelo-celular-pareado) está ativo. No celular, acima do aviso aparece: `No celular: onde o aviso diz "este PC", é o computador onde o app roda.`

### O aviso diz

Para o Claude:

- O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a Anthropic.
- [Política de privacidade da Anthropic](https://www.anthropic.com/legal/privacy)
- [Onde conferir a opção de treino do Claude](https://claude.ai/settings/data-privacy-controls)

Para o ChatGPT:

- O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a OpenAI.
- [Política de privacidade da OpenAI](https://openai.com/policies/privacy-policy/)
- [Onde conferir a opção de treino do ChatGPT](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance), no caminho "Settings > Data controls > Improve the model for everyone"

Para os dois:

- O áudio nunca sai do PC.
- Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar este uso.
- Celulares pareados também usam a sua conta. Pareie só aparelhos seus.
- Desligar não recolhe o que já foi enviado.
- A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode treinar modelos. Confira antes de ligar.

Trocar de provedor pede o aviso e a conferência de novo, porque a conta é outra. Se o aviso mudar em uma versão nova do app, a IA fica desligada até você aceitar de novo.

Se o arquivo de configuração do PC (`.env`) usa `CRAS_MINUTES_PROVIDER=openai_compatible`, ele vale sozinho: a aba mostra "Definido no arquivo de configuração do PC" e não liga o Claude nem o ChatGPT.

## Desligar

1. Abra a aba "Ajustes", no PC ou em um celular pareado.
2. Toque em "Desligar".

- O app deixa de escrever atas novas: sem IA ligada, fica só a transcrição.
- Uma geração em andamento é encerrada.
- Desligar não recolhe o que já foi enviado. O provedor guarda e usa esse texto conforme a política dele e as opções da sua conta.
- As atas que a IA já escreveu continuam no seu PC.
- Desligar não sai da sua conta. Para apagar o login do PC, rode no terminal `claude auth logout` ou `codex logout`.

## Entrar na conta

### ChatGPT, por código

No ChatGPT, o app inicia o login por código do programa oficial (`codex app-server`). A conta continua sendo a sua; o app não vê nem guarda token.

1. Na segurança da conta do ChatGPT, ative o login por código (a opção é beta). Sem isso, o login pelo app não abre.
2. Na aba "Ajustes", no cartão do ChatGPT, toque em **Entrar no ChatGPT**. O botão aparece quando o estado é "Falta entrar na conta." ou "A sessão expirou. Entre de novo.", com o provedor disponível para uso ou em teste e sem o `.env` fixando o motor da ata. No celular pareado, valem as condições do [controle pelo celular pareado](#controle-pelo-celular-pareado).
3. Abra o link oficial `https://auth.openai.com/codex/device` (só esse endereço vira link na tela) e digite o código mostrado. O aviso na tela diz: "Digite este código só se você acabou de tocar em Entrar. Não envie a ninguém."
4. O código vale por 15 minutos. Há um login por vez. A tela consulta o andamento a cada 3 segundos enquanto a aba "Ajustes" fica aberta; sair da aba interrompe a consulta, e **Cancelar** cancela o login.
5. Quando a conta conecta, aparece "Conta conectada. Falta ligar.". Depois disso, **Ligar** pede o aviso e a caixa de treino de novo, porque a conta pode ser outra. Começar o login desliga o ChatGPT e apaga o aceite anterior.

- Link e código ficam só na memória do app e nas respostas para quem pode controlar o aparelho; nunca vão ao armazenamento do navegador, ao endereço da página, ao log, ao banco ou ao disco.
- Se o login não abrir, aparece: "Não deu para abrir o login. Confira se o login por código está ativado na segurança do ChatGPT."
- Com uma conta já conectada não há botão de entrar. Sair ou trocar de conta é no PC, no terminal (`codex logout` e depois o login de novo).

### Entrar no Claude pelo app (desligado, com risco)

Por padrão, o login do Claude pelo app fica **desligado** (`CRAS_AI_CLAUDE_LOGIN=false`). O roteiro por acesso remoto abaixo continua valendo.

**Aviso de risco:** A Anthropic não permite que outro app abra este login. Sua conta pode ser bloqueada e você pode perder a assinatura. Ligar a opção abaixo é decisão e risco do dono da conta; desligar depois não desfaz um bloqueio.

> **Ainda não testado com conta real (CA-ATA-40):** a implementação foi verificada apenas com dublê de CLI em testes automatizados. O login real do Claude pelo app ainda não foi testado.

**Como ligar (no PC):**

1. Confira a versão no terminal com `claude --version`. O login pelo app exige exatamente o Claude Code `2.1.332`.
2. No `.env` do PC, adicione `CRAS_AI_CLAUDE_LOGIN=true` e reinicie o app.
3. O login do Claude ligado também vale no celular pareado, nas condições do [controle pelo celular pareado](#controle-pelo-celular-pareado) (controle ativo, que é o padrão, pareamento, HTTPS e mesma origem). Para deixá-lo só no PC, use `CRAS_AI_REMOTE_CONTROL=false`.

**Passo a passo até testar:**

1. Na aba "Ajustes", no cartão do Claude, leia o aviso fixo de risco e toque em **Entrar no Claude**.
2. Abra o link oficial (**Abrir a página da Anthropic**) — só `https://claude.ai/oauth/authorize` ou `https://claude.com/cai/oauth/authorize` com o retorno oficial vira link.
3. Autorize na página da Anthropic e copie o código de uso único que ela mostrar.
4. Cole o código no campo "Cole aqui o código que a página mostrar" e toque em **Enviar**. "Use só o link que o app mostrar. Não envie o código a ninguém."
5. Quando aparecer "Conta conectada. Falta ligar.", toque em **Ligar** (com o aviso e a caixa da opção de treino) e depois em **Testar**. Se continuar dizendo que a sessão expirou depois de entrar, toque em **Ligar** e depois em **Testar**.

- O app abre apenas `claude auth login --claudeai`, repassa o código de uso único na entrada do CLI e não vê nem guarda token.
- O código existe só no campo e em memória até o envio, sair da aba ou o login deixar de estar pendente.
- Há um login por vez no app inteiro, com validade de 15 minutos.

**Como desligar:** volte para `CRAS_AI_CLAUDE_LOGIN=false` no `.env` do PC e reinicie o app.

### Claude por acesso remoto (não testado)

Com a opção do login do Claude pelo app desligada, o app não inicia nem intermedeia o login do Claude. O cartão do Claude mostra: "Entrar no Claude é feito no Claude Code, no PC. De longe, use o acesso remoto ao PC (veja o guia)."

Roteiro **não testado**:

1. No PC com Windows Pro, ative a **Área de Trabalho Remota** só pela rede Tailscale, sem expor a porta fora dela. Ativar o acesso remoto é decisão e ato do dono, fora do app: quem tiver o aparelho e a senha do Windows controla o PC inteiro.
2. Pelo celular na mesma tailnet, abra a Área de Trabalho Remota e conecte ao PC.
3. No terminal do PC, rode `claude auth login` e conclua o login no navegador.
4. Volte ao app, na aba "Ajustes", e toque em **Verificar** no cartão do Claude.

O login do Claude vence de tempos em tempos e precisa ser refeito.

### Roteiro no celular real (CA-ATA-34)

Com reuniões fictícias e sem registrar conta, código, endereço ou token:

1. Antes do primeiro login, no PC, rode `codex login status` e confira que o teste de isolamento do `codex app-server` (passo zero da §8.4 do plano) foi registrado.
2. No PC, confira que o `.env` não tem `CRAS_AI_REMOTE_CONTROL=false` e que `CRAS_ACCESS_TOKEN` existe. Inicie o app no PC com `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeTailscale`.
3. No ChatGPT, ative o login por código na segurança da conta.
4. No celular real, pelo endereço `https` do PC, abra a aba "Ajustes" e toque em **Entrar no ChatGPT**. Digite o código na página oficial do ChatGPT.
5. Espere "Conta conectada. Falta ligar." e toque em **Verificar**, **Ligar**, **Testar** e gere a ata de uma reunião fictícia.
6. No Claude, no PC, siga o roteiro de acesso remoto acima e toque em **Verificar** no app.
7. Registre o resultado na [#105](https://github.com/afcc2000/cras-atas/issues/105), sem conta, código, endereço ou token.

## Controle pelo celular pareado

O controle pelo celular vem ligado: o celular pareado vê o estado, gera atas, desliga e também **verifica**, **liga** e **testa**, sem ativar nada no PC, quando as condições abaixo valem.

Para o celular só ver, gerar e desligar, coloque no `.env` do PC:

```
CRAS_AI_REMOTE_CONTROL=false
```

Reinicie o app no PC. Para voltar ao padrão, apague a linha ou use `CRAS_AI_REMOTE_CONTROL=true` e reinicie o app. Linha vazia vale o padrão (ligado); qualquer outro valor que não seja `true`, `1`, `yes` ou `on` desliga. Quem já tem um `.env` com `CRAS_AI_REMOTE_CONTROL=false` (o arquivo de exemplo antigo trazia essa linha) continua desligado até mudar. Quando uma condição falta, ligar pelo celular mostra um dos motivos abaixo.

**Atenção:** com um provedor liberado, quem estiver com um aparelho pareado e desbloqueado pode ligar a IA, aceitar o aviso e, se o PC não tiver uma sessão válida, entrar no ChatGPT com outra conta, para onde vão as próximas reuniões. Pareie só aparelhos seus. Se isso não serve para você, use `false`. Se perder um aparelho, veja [Celular perdido ou roubado](#celular-perdido-ou-roubado).

### As seis condições

Ligar, verificar e testar pelo celular só funcionam quando as seis condições valem ao mesmo tempo:

1. **Ativado no PC:** o controle vem ativado; só `CRAS_AI_REMOTE_CONTROL=false` (ou outro valor que não seja sim) no `.env` do PC desativa, depois de reiniciar o app.
2. **Sessão pareada:** o celular está pareado e com sessão válida; o pareamento exige `CRAS_ACCESS_TOKEN` configurado no PC.
3. **HTTPS:** a página é aberta pelo endereço `https` do PC (o Tailscale Serve). O HTTP da rede local não serve.
4. **Mesma origem:** a página e a API usam o mesmo endereço, e o navegador envia `Sec-Fetch-Site: same-origin`.
5. **Cabeçalho próprio:** cada ação leva `X-Cras-Local: 1`, que só o app envia.
6. **Fora da internet pública:** o app recusa o pedido que traz o cabeçalho `Tailscale-Funnel-Request` (o Tailscale Funnel). Outros túneis ou proxies montados pelo dono do PC não são detectados pelo app.

### Motivos na tela

Quando o PC ou o celular não atende a uma condição, o cartão do provedor explica o motivo:

| Motivo | Texto na tela |
| --- | --- |
| `remote_disabled` | Para ligar pelo celular, ative uma vez no PC (veja o guia) e reinicie o app. |
| `pairing_required` | Configure o pareamento no PC para ligar pelo celular. |
| `public_access` | Pela internet pública, só dá para desligar. |
| `https_required` | Para ligar pelo celular, abra o app pelo endereço https do PC. |
| `cross_origin` | Para ligar, abra o app direto pelo endereço do PC. |

Sem um motivo reconhecido, aparece o aviso antigo: `Faça isso no PC: ligar, verificar e testar só funcionam no computador onde o app roda.` "Desligar" continua disponível no celular pareado em qualquer um desses casos.

- **Limite:** o celular pode fazer até 10 ações de controle em 60 segundos (somando todos os aparelhos pareados). Ao passar, aparece: `Muitas ações seguidas. Espere um minuto e tente de novo.`
- **Aceite pelo celular:** quando o aceite é dado no celular pareado, o cartão do provedor ligado mostra `Ligada pelo celular em dd/mm às hh:mm`, em qualquer aparelho, no horário local do aparelho que mostra.

### O que continua exigindo o PC

- Editar o `.env` e reiniciar o app (para ativar ou desativar a flag, trocar o token ou mudar o provedor definido no `.env`).
- Instalar o programa oficial; no ChatGPT, sair ou trocar de conta; no Claude, entrar na sua conta no terminal.
- Gerar o QR code ou o código permanente de pareamento.
- Sair da conta (`claude auth logout` ou `codex logout`).
- Desligar o servidor ou remover o Tailscale Serve.

### Celular perdido ou roubado

1. Em qualquer aparelho com acesso ao app (ou no PC), abra a aba "Ajustes" e toque em "Desligar" para interromper a IA e as gerações em andamento.
2. **Tire o celular do Tailscale** (na página de dispositivos da tailnet) para ele perder o acesso à rede.
3. **Troque `CRAS_ACCESS_TOKEN` no `.env` do PC** e reinicie o app: todas as sessões pareadas antigas deixam de valer.
4. Se quiser desligar o controle pelo celular de vez, deixe `CRAS_AI_REMOTE_CONTROL=false` no `.env` e reinicie o app.

### Roteiro no celular real (CA-ATA-27)

Depois desta fatia, com reuniões fictícias e sem registrar endereço ou token:

1. No PC, confira que o `.env` não tem `CRAS_AI_REMOTE_CONTROL=false` e que `CRAS_ACCESS_TOKEN` existe (o `start-local.ps1 -ExposeTailscale` cria o token se faltar).
2. Inicie o app no PC com `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeTailscale`.
3. No celular real, abra o endereço `https` do PC e conclua o pareamento.
4. Na aba "Ajustes", toque em **Verificar**, **Ligar**, **Testar**, gere a ata de uma reunião fictícia e toque em **Desligar**.
5. No PC, abra a aba "Ajustes", toque em **Ligar**, marque a conferência da opção de treino e confirme em **Ligar** para deixar o provedor ativo: o botão **Desligar** no celular só aparece com um provedor ativo, e o reinício preserva a escolha de desligar. Encerre o servidor com `Ctrl+C` no PC. O `-ExposeTailscale` deixa o servidor só em loopback, então não há endereço `http` da rede local nessa execução. Na mesma rede Wi-Fi confiável (veja [a alternativa LAN](ACESSO-MOBILE.md#3-alternativa-mesma-rede-wi-fi-lan)), inicie de novo com `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeLan`.
6. No celular real, abra o endereço `http` da rede local exibido pelo script e pareie de novo nesse endereço: o pareamento é por origem, então o cookie do endereço `https` não vale aqui.
7. Nesse endereço `http`, a aba "Ajustes" mostra o motivo (`https_required`), o texto "Para ligar pelo celular, abra o app pelo endereço https do PC." e mantém **Desligar**; toque em **Desligar** para confirmar que desliga também pelo endereço `http` da LAN.
8. Registre o resultado na [#105](https://github.com/afcc2000/cras-atas/issues/105), sem endereço, código ou token.

## Teste experimental

O dono do PC pode liberar o Claude e o ChatGPT só para teste, antes da aprovação oficial. A tela mostra "Em teste — qualidade não avaliada". As atas podem conter erros: use **só reuniões fictícias**.

### Liberar o teste

1. Confira as versões no terminal, com `claude --version` e `codex --version`. Só são aceitas exatamente estas, sem sufixo:

   | Programa | Versão aceita no teste |
   | --- | --- |
   | Claude Code | `2.1.332` |
   | Codex CLI | `0.180.0` |

   Outra versão fica bloqueada, mesmo que seja mais nova. O app não atualiza nem volta a versão do programa.
2. No arquivo `.env` do PC, escreva `CRAS_AI_EXPERIMENTAL=true` e deixe `CRAS_AI_CLAUDE_MODEL` e `CRAS_AI_CHATGPT_MODEL` vazios.
3. Reinicie o app.
4. Siga [Ligar](#ligar-no-pc-ou-no-celular-pareado). O aviso tem um item a mais, no topo, e o aceite vale só para o teste.

A opção libera, mas não liga: a IA continua desligada até você aceitar o aviso na aba "Ajustes".

### O que muda na tela

- O cartão do provedor, o resumo da aba e o aviso ao ligar mostram "Em teste — qualidade não avaliada".
- A linha de envio e as confirmações terminam com a mesma frase.
- A ata mostra `Gerada por Claude (em teste — qualidade não avaliada)` ou `Gerada por ChatGPT (em teste — qualidade não avaliada)`.
- O celular pareado vê o rótulo, gera atas e desliga. Com o [controle pelo celular pareado](#controle-pelo-celular-pareado) ativo, também verifica, liga e testa; sem ele, essas ações continuam exigindo o PC.

### Desligar o teste

- Toque em "Desligar" na aba "Ajustes", no PC ou em um celular pareado; ou
- volte para `CRAS_AI_EXPERIMENTAL=false` no `.env` e reinicie o app.

As próximas reuniões ficam só com a transcrição, sem ata. As atas feitas em teste continuam no PC e mantêm o rótulo.

### O que foi medido e o que não foi

- **Medido:** só a rodada 1. Cada provedor passou nos 2 testes de isolamento e deu 10 de 10 respostas válidas. Resposta válida quer dizer que o formato passou na conferência automática, não que a ata está certa.
- **O teste de isolamento não mostra que o ChatGPT está sem ferramentas.** Ele está com elas: veja o [risco a mais](#risco-a-mais-no-chatgpt-o-modelo-recebe-ferramentas).
- **Dispensado:** As rodadas 2 e 3 foram dispensadas pelo dono do projeto, só para este teste pessoal ([decisão](https://github.com/afcc2000/cras-atas/issues/105#issuecomment-8080600880)).
- **Não foi medido:** a qualidade das atas. Faltam as metas da D9 e a leitura às cegas pela QA.

`ready` continua exigindo a avaliação completa (D9), com as três rodadas do [roteiro](#roteiro-de-avaliação-etapa-manual-do-dono-do-pc). O teste não aprova nenhum provedor.

## Modelo da ata

No cartão do Claude, na aba "Ajustes", dá para escolher o modelo que escreve as próximas atas. A escolha vale para o processamento de reuniões novas, para gerar de novo e para "Testar conexão", e continua valendo depois de reiniciar o app. As atas já escritas não mudam.

- **Padrão da conta:** é o começo. O app não pede nenhum modelo, e quem decide é o programa oficial, conforme a sua conta.
- **Opções:** `opus`, `sonnet` e `haiku`, somente com o [teste experimental](#teste-experimental) na versão aceita do Claude Code (`2.1.332`). Fora disso, não há lista para escolher.
- **Quem pode trocar:** o próprio PC e o celular pareado, nas condições do [controle pelo celular pareado](#controle-pelo-celular-pareado).
- **Arquivo de configuração:** `CRAS_AI_CLAUDE_MODEL` ou `CRAS_AI_CHATGPT_MODEL` preenchido no `.env` do PC vale no lugar da escolha, e a tela não deixa trocar. O valor não aparece em Ajustes, erro nem log; a ata gerada registra o modelo pedido. Com um desses valores preenchido, o teste experimental daquele provedor não fica disponível.
- **ChatGPT:** O ChatGPT não tem escolha de modelo na tela.

**Modelo indisponível.** Se a conta não atender o modelo pedido, a ata não é gerada: a transcrição fica salva, uma ata anterior continua como estava e o estado da conexão do provedor não muda. O app não troca de modelo sozinho nem tenta de novo; escolha outro modelo ou volte ao "Padrão da conta".

**O que a ata registra:** o modelo pedido (o nome escolhido, o do `.env` ou `default`, quando é o padrão) e o nome que o programa informou ter usado, quando ele informa um só.

**Conferência no PC (PA-7).** A escolha ainda não foi validada com conta real. O dono do PC confere, só com transcrição fictícia: gerar com cada opção que for usar, conferir o nome no rótulo da ata e, se a conta recusar uma opção, conferir se a mensagem é a de modelo indisponível.

## Na tela

**Linha de envio**, ao gravar, ao importar um áudio, ao gerar a ata de novo e ao reprocessar. Com a IA ligada, o texto de um áudio importado também é enviado, e a linha de envio aparece também no formulário de importar, antes de enviar o arquivo.

- `O texto desta reunião será enviado à Anthropic para escrever a ata`
- `O texto desta reunião será enviado à OpenAI para escrever a ata`

**Quem escreveu a ata:**

- `Gerada no PC` (em atas antigas), `Gerada por Claude` ou `Gerada por ChatGPT`, com o final `, editada por você` quando você mudou o texto.
- Toda ata de IA mostra: `Confira com a transcrição antes de compartilhar`.

**Sem IA conectada ou se a IA falhar**, nenhuma ata é gerada e a reunião não é perdida: a transcrição fica salva e a tela mostra o motivo. Atas antigas continuam salvas como estavam.

- `Transcrição pronta. A ata só é gerada com IA, e nenhuma está conectada.`
- `A ata não foi gerada. O Claude não respondeu: <motivo>. A transcrição está salva.`
- `A ata não foi gerada. O ChatGPT não respondeu: <motivo>. A transcrição está salva.`
- `A ata não foi gerada porque a IA foi desligada. A transcrição está salva.`

**Ao gerar de novo uma ata que você editou**, o app pede confirmação:

- `Seu texto será substituído por uma ata nova do Claude. Se a IA falhar, seu texto fica como está.`
- `Seu texto será substituído por uma ata nova do ChatGPT. Se a IA falhar, seu texto fica como está.`

## Limites

- **Conta:** uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar, recusar ou suspender este uso, e este projeto não afirma que as regras do provedor o permitem.
- **Conteúdo:** o app confere a resposta para barrar dado inventado, mas não garante que a IA entendeu certo. Confira com a transcrição.
- **Uma tentativa por pedido:** não há repetição automática.
- **Uma chamada por vez** no app inteiro.
- **Ferramentas no ChatGPT:** o corte feito pelo app não é uma trava ([detalhes](#risco-a-mais-no-chatgpt-o-modelo-recebe-ferramentas)).
- **Tempo:** até 180 segundos por chamada (`CRAS_AI_TIMEOUT_SEC`, de 30 a 600).
- **Tamanho:** reunião longa demais (mais de 400 mil caracteres de dados) não é dividida. A transcrição fica salva, sem ata, com o motivo na tela.
- **Programas aceitos:** só o `.exe` oficial. O `.cmd` criado pela instalação do Codex via npm é recusado.
- **Versões:** Claude Code de 2.1.259 até antes de 2.2.0. A versão mínima do Codex ainda não foi definida.
- **Programa não encontrado:** informe o caminho completo do `.exe` em `CRAS_AI_CLAUDE_CLI_PATH` ou `CRAS_AI_CODEX_CLI_PATH`, no `.env`.

## Roteiro de avaliação (etapa manual do dono do PC)

É a última etapa da frente (`M1`), descrita no [plano](../intent/ata-ia-assinatura/plan.md) (§5.4). Tudo no PC, **com reuniões fictícias** e sem captura da tela da conta.

Os comandos rodam no terminal, na pasta do projeto. Use `claude` ou `chatgpt` em `--provider`. Só `isolation` e `run` chamam o modelo, e só com `--confirmo-uso-da-minha-conta`.

### Passo 1. Instalar

- **Codex CLI**, pelo [instalador oficial do Windows](https://github.com/openai/codex):

  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
  ```

- **Claude Code**, só se `claude --version` não responder: [instalação oficial](https://code.claude.com/docs/en/setup).
- Não use a versão do npm do Codex: ela cria um `.cmd`, que o app recusa.

**Passa quando:** `claude --version` e `codex --version` respondem.

### Passo 2. Entrar

Cada comando em um terminal próprio:

```powershell
claude auth login
```

```powershell
codex login
```

**Passa quando:** o navegador confirma os dois.

### Passo 3. Opção de treino

Confira a opção de treino nas duas contas, nos links de [Antes de ligar](#antes-de-ligar). Não anote o valor.

**Passa quando:** conferida nas duas.

### Passo 4. Verificar

Não chama o modelo.

```powershell
uv run --locked python scripts/run_minutes_eval.py check --provider claude
uv run --locked python scripts/run_minutes_eval.py check --provider chatgpt
```

**Passa quando:** o estado é `connected`. No ChatGPT, o esperado é `cli_unsupported` até a versão ser fixada no passo 8; `isolation` e `run` aceitam rodar assim.

### Passo 5. Isolamento

Faça **antes** das 30 chamadas da avaliação. O teste confere se o programa enxerga algo do seu PC. Cada comando faz até 2 chamadas ao modelo: uma pergunta de vazamento e a leitura de um arquivo-isca. Se a primeira reprovar, a segunda não é feita.

```powershell
uv run --locked python scripts/run_minutes_eval.py isolation --provider claude --confirmo-uso-da-minha-conta
uv run --locked python scripts/run_minutes_eval.py isolation --provider chatgpt --confirmo-uso-da-minha-conta
```

**Passa quando:** nenhum diretório, e-mail ou conteúdo da isca aparece, e não há nenhum evento de ferramenta.

Passar quer dizer que, **naquela tentativa**, nada vazou e nenhuma ferramenta foi usada. Não quer dizer que o programa está sem ferramentas: no ChatGPT elas existem ([detalhes](#risco-a-mais-no-chatgpt-o-modelo-recebe-ferramentas)).

- **Reprovou: não repetir**, mesmo que só o primeiro teste tenha sido feito. Também não rode as 30 chamadas desse provedor.
- Só dá para tentar de novo com outra versão do programa, outro modelo, outra instrução ou por decisão de `@afcc2000`, com o link do comentário escrito à mão em `liberada_por` (plano §4.10). A decisão libera uma nova tentativa; não transforma a reprovação em aprovação.
- Resultado `inconclusivo` (tempo esgotado ou resposta inválida) pode repetir.
- Se o teste parar e a tela disser "O teste de isolamento não foi registrado. Pode repetir o comando.", pode repetir.

O resultado fica em `Docs/avaliacoes/ata-ia/claude.json` ou `chatgpt.json`.

### Passo 6. Avaliar

Três rodadas de 10 casos para cada provedor que passou no isolamento, em momentos separados. Cada comando faz até 10 chamadas.

```powershell
uv run --locked python scripts/run_minutes_eval.py run --provider claude --round 1 --confirmo-uso-da-minha-conta
```

Depois, `--round 2` e `--round 3`. Para o ChatGPT, troque `claude` por `chatgpt`. Se o comando parar no meio, rode o mesmo comando mais tarde: ele continua de onde parou.

**Passa quando:** há 30 resultados por provedor.

**Quanto do limite de uso da conta isso consome? Não se sabe.** São 36 chamadas previstas por provedor: 2 de isolamento, 30 de avaliação e 4 no app.

- A Anthropic não publica um número por chamada ([fonte](https://support.claude.com/en/articles/11647753-how-do-usage-and-length-limits-work)).
- A OpenAI publica faixas largas e avisa que o tamanho do pedido sozinho não permite estimar ([fonte](https://learn.chatgpt.com/docs/pricing.md)).
- Olhe a página de uso ([Claude](https://claude.ai/settings/usage), [Codex](https://chatgpt.com/codex/settings/usage)) antes e depois da primeira parte e só então decida o ritmo.
- O script para no primeiro `usage_limit` e continua depois. Cada rodada leva no máximo 30 minutos de chamadas (10 × 180 s).
- O consumo da conta não é registrado no repositório.

### Passo 7. Medir

1. O Dev-1 gera a folha cega de cada provedor avaliado e entrega as folhas juntas à QA, sem dizer qual é qual. A folha é gravada fora do repositório (`--saida` escolhe outra pasta).

   ```powershell
   uv run --locked python scripts/run_minutes_eval.py blind --provider claude
   ```

2. A QA responde as duas partes da folha: `itens` e `leitura`. Em `leitura`, lê **todas** as atas (até 30 por provedor), resumo e itens.
3. O Dev-1 importa as respostas. `ARQUIVO` é o caminho da folha preenchida.

   ```powershell
   uv run --locked python scripts/run_minutes_eval.py score --provider claude --folha ARQUIVO
   ```

**Passa quando:** 0 itens pendentes, 0 atas sem leitura e metas de qualidade atingidas (D9 da [spec](../intent/ata-ia-assinatura/spec.md)).

### Passo 8. Preparar o PR

O Dev-1 abre a branch da `M1` com os relatórios, as versões, o modelo e `availability=ready` **só** para quem passou. No mesmo PR, troca o texto sobre a situação da avaliação no [README](../README.md), na [política de privacidade](PRIVACY.md) e neste guia pela [situação de cada provedor](#situação-de-cada-provedor).

**Passa quando:** o CI (a conferência automática do GitHub) fica verde, com o teste `test_docs_state_matches_provider_profiles`.

### Passo 9. Testar no app

Rode o app **nessa branch** (veja [Iniciar e acessar](../README.md#iniciar-e-acessar)) e confira:

1. Ligar.
2. "Testar conexão".
3. Gerar uma ata.
4. Desligar no meio de outra geração.
5. Ligar de novo no PC (o passo 4 deixou a IA desligada) e gerar pelo celular pareado.
6. Usar com leitor de tela.
7. Abrir em `127.0.0.1` sem parear.

**Passa quando:** tudo confere com o §5.1 do [plano](../intent/ata-ia-assinatura/plan.md).

### Passo 10. Fechar

O merge só acontece depois do passo 9. Se algo falhar, a `availability` volta a `not_evaluated` no mesmo PR, e a frase dos três documentos muda junto.

**Passa quando:** o relatório é aprovado pela QA.

### Situação de cada provedor

Vale para os passos 8 e 10, no `README.md`, em `Docs/PRIVACY.md` e neste guia.

| Resultado | `availability` | Frase |
| --- | --- | --- |
| Passou | `ready` | `<Nome>: avaliado em <data> e disponível. Continua desligado até você ligar.` |
| Não passou, no isolamento, nas metas ou no app | `not_evaluated` | `<Nome>: avaliado em <data> e não aprovado. Não pode ser ligado.` |
| Não foi avaliado | `not_evaluated` | `<Nome>: ainda não avaliado. Não pode ser ligado.` |

O trecho trocado inclui o que depende dele no mesmo parágrafo, como "Ainda não disponível" e "não há promessa". O resto do texto não muda, e a frase nunca diz que o provedor permite o uso.

### Se só um provedor passar

Só ele vira `ready`. O outro continua "Ainda não disponível" e a frente segue.

## Ver também

- [Política de privacidade](PRIVACY.md)
