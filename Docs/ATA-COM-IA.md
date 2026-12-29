# Ata com IA: guia de uso e roteiro de avaliação

A ata com IA é **opcional** e vem desligada. Sem ela, a ata é escrita no próprio PC. Ligada, quem escreve a ata é o Claude (da Anthropic) ou o ChatGPT (da OpenAI), com a sua própria conta.

O app não faz login e não guarda token (a chave de acesso da conta). Você entra na conta pelo programa oficial do provedor, no terminal do PC, fora do app.

## Situação em 23 de dezembro de 2026

Claude e ChatGPT **ainda não foram avaliados**. Na aba "Ajustes" os dois aparecem como "Ainda não disponível" e não podem ser ligados. Cada um só fica disponível se passar na avaliação descrita no [roteiro](#roteiro-de-avaliação-etapa-manual-do-dono-do-pc), e não há promessa de que isso vai acontecer. A aba mostra a situação atual.

As seções "Ligar", "Desligar" e "Na tela" descrevem como o uso funciona quando um provedor estiver disponível.

## O que sai do PC

| Sai do PC | Não sai do PC |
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

## Antes de ligar

1. Instale o programa oficial e entre na sua conta (passos 1 e 2 do [roteiro](#roteiro-de-avaliação-etapa-manual-do-dono-do-pc)).
2. Confira a opção de treino da sua conta: [Claude](https://claude.ai/settings/data-privacy-controls) ou [ChatGPT](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance), no caminho "Settings > Data controls > Improve the model for everyone".
3. Avise quem participa das reuniões que o texto será enviado à empresa escolhida.

## Ligar (só no PC)

1. Abra o app no próprio PC (`http://127.0.0.1:8420/`) e vá à aba "Ajustes", seção "Ata com IA".
2. Toque em "Verificar" no provedor que quer usar.
3. Toque em "Ligar" e leia o aviso.
4. Marque "Conferi a opção de treino da minha conta". Sem essa marca, "Ligar" fica indisponível.
5. Confirme em "Ligar". O foco começa em "Agora não", que fecha o aviso sem ligar nada.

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

- As atas novas voltam a ser escritas no PC.
- Uma geração em andamento é encerrada.
- Desligar não recolhe o que já foi enviado. O provedor guarda e usa esse texto conforme a política dele e as opções da sua conta.
- As atas que a IA já escreveu continuam no seu PC.
- Desligar não sai da sua conta. Para apagar o login do PC, rode no terminal `claude auth logout` ou `codex logout`.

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
4. Siga [Ligar](#ligar-só-no-pc). O aviso tem um item a mais, no topo, e o aceite vale só para o teste.

A opção libera, mas não liga: a IA continua desligada até você aceitar o aviso na aba "Ajustes".

### O que muda na tela

- O cartão do provedor, o resumo da aba e o aviso ao ligar mostram "Em teste — qualidade não avaliada".
- A linha de envio e as confirmações terminam com a mesma frase.
- A ata mostra `Gerada por Claude (em teste — qualidade não avaliada)` ou `Gerada por ChatGPT (em teste — qualidade não avaliada)`.
- O celular pareado vê o rótulo, gera atas e desliga. Ligar, verificar e testar só funcionam no PC.

### Desligar o teste

- Toque em "Desligar" na aba "Ajustes", no PC ou em um celular pareado; ou
- volte para `CRAS_AI_EXPERIMENTAL=false` no `.env` e reinicie o app.

A próxima ata é escrita no PC. As atas feitas em teste continuam no PC e mantêm o rótulo.

### O que foi medido e o que não foi

- **Medido:** só a rodada 1. Cada provedor passou nos 2 testes de isolamento e deu 10 de 10 respostas válidas. Resposta válida quer dizer que o formato passou na conferência automática, não que a ata está certa.
- **Dispensado:** As rodadas 2 e 3 foram dispensadas pelo dono do projeto, só para este teste pessoal ([decisão](https://github.com/afcc2000/cras-atas/issues/105#issuecomment-8080600880)).
- **Não foi medido:** a qualidade das atas. Faltam as metas da D9 e a leitura às cegas pela QA.

`ready` continua exigindo a avaliação completa (D9), com as três rodadas do [roteiro](#roteiro-de-avaliação-etapa-manual-do-dono-do-pc). O teste não aprova nenhum provedor.

## Na tela

**Linha de envio**, ao gravar, ao importar um áudio, ao gerar a ata de novo e ao reprocessar. Com a IA ligada, o texto de um áudio importado também é enviado, e a linha de envio aparece também no formulário de importar, antes de enviar o arquivo.

- `O texto desta reunião será enviado à Anthropic para escrever a ata`
- `O texto desta reunião será enviado à OpenAI para escrever a ata`

**Quem escreveu a ata:**

- `Gerada no PC`, `Gerada por Claude` ou `Gerada por ChatGPT`, com o final `, editada por você` quando você mudou o texto.
- Toda ata de IA mostra: `Confira com a transcrição antes de compartilhar`.

**Se a IA falhar** ao processar uma reunião, a reunião não é perdida: o PC escreve a ata e mostra o motivo.

- `Gerada no PC. O Claude não respondeu: <motivo>`
- `Gerada no PC. O ChatGPT não respondeu: <motivo>`

**Ao gerar de novo uma ata que você editou**, o app pede confirmação:

- `Seu texto será substituído por uma ata nova do Claude. Se a IA falhar, seu texto fica como está.`
- `Seu texto será substituído por uma ata nova do ChatGPT. Se a IA falhar, seu texto fica como está.`

**"Gerar com o motor local"** refaz a ata no PC, sem enviar nada.

## Limites

- **Conta:** uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar, recusar ou suspender este uso, e este projeto não afirma que as regras do provedor o permitem.
- **Conteúdo:** o app confere a resposta para barrar dado inventado, mas não garante que a IA entendeu certo. Confira com a transcrição.
- **Uma tentativa por pedido:** não há repetição automática.
- **Uma chamada por vez** no app inteiro.
- **Tempo:** até 180 segundos por chamada (`CRAS_AI_TIMEOUT_SEC`, de 30 a 600).
- **Tamanho:** reunião longa demais (mais de 400 mil caracteres de dados) não é dividida. A ata é escrita no PC, com o motivo na tela.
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
