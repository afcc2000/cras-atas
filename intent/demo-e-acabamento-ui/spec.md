# Especificação Técnica (G2): Onda 4 — Demo de Ata e Acabamento da UI (`demo-e-acabamento-ui`)

- **Slug:** `demo-e-acabamento-ui`
- **Issue viva:** [#101](https://github.com/afcc2000/cras-atas/issues/101) (`Refs #29, #36, #37, #99, #100` e 2 Nits da `#51`)
- **Intent aprovado (G1):** [`intent.md`](intent.md) (PR #102 mergeado)
- **Escopo acrescentado depois do G1:** confirmação antes de substituir a ata (achado DC-17), por decisão de `@afcc2000` em 23/12/2026, registrada na [#101](https://github.com/afcc2000/cras-atas/issues/101). O `intent.md` fica como foi aprovado; o item vive aqui, em `RF-11` e [D8](#d8-dc-17-confirmar-antes-de-substituir-a-ata)
- **Base:** `sandbox/demo-e-acabamento-ui` @ `64191f36ddc0b939c1f6f32eae7aafd09dc93822` (código da Onda 3 com G4 PASS)
- **ADRs novos:** nenhum ([motivo](#decisões-e-alternativas-descartadas)) · **Relacionados:** ADR-0001, ADR-0002, ADR-0005, ADR-0006, ADR-0010
- **Data:** 2026-12-23 · **Autor:** Arquiteto (Gate G2)

> **Resumo das decisões**
>
> 1. O exemplo de ata é um `<dialog>` estático no `index.html`, aberto por um botão na primeira tela.
> 2. `expected_speakers` é número **exato** na diarização. Por isso `4+` envia **`null`**, com um número exato opcional (4 a 20) escolhido em lista. A opção `1` entra na seleção.
> 3. As três fontes têm licença SIL OFL 1.1 confirmada na fonte oficial e são embarcadas: 119.004 bytes, cache `cras-atas-shell-v5`. A Cinzel foi aprovada pelo André, com exceção restrita na auditoria de e-mails ([ponto de atenção 1](#pontos-de-atenção)).
> 4. O erro de áudio passa a pertencer a uma fonte. Erro de fonte antiga é ignorado; erro da fonte atual realinha a fala focada sem mexer no foco.
> 5. A tela escolhe a mensagem de erro de transcrição pelo `error_code`. Mensagens antigas do banco deixam de aparecer sem migração.
> 6. Se já existe ata, `"Reprocessar reunião"` e `"Gerar ata novamente"` sempre pedem confirmação, em **um** diálogo que diz o que será refeito. Sem ata, seguem direto.
>
> **Correções em critérios do intent, sem mudar o escopo:** `CA-37.2` (valor de `4+`) e `CA-100.1` (o erro fica **acima** da fala, dentro do player). Ver [Critérios ajustados](#critérios-ajustados).

## Requisitos funcionais

| RF | Requisito | Rastreabilidade no intent |
| --- | --- | --- |
| **RF-01** | Botão `"Ver exemplo de ata"` na primeira tela abre, em 1 clique, um exemplo fictício, somente leitura e rotulado. Fechar devolve o foco ao botão. | `RF-O4-01`, `CA-29.1`–`29.4` |
| **RF-02** | Seleção de um toque `1`, `2`, `3`, `4+`, `"Não sei"` em importar e em gravar. `"Não sei"` é o estado inicial. | `RF-O4-03`, `CA-37.1`, `CA-37.3` |
| **RF-03** | `1`, `2`, `3` enviam o próprio número. `4+` e `"Não sei"` omitem o campo. Com `4+`, uma lista opcional permite informar o número exato, de 4 a 20. | `RF-O4-04`, `CA-37.2` |
| **RF-04** | Três famílias servidas pela própria origem, no `APP_SHELL`, com o texto da licença no repositório. | `RF-O4-05`, `RF-O4-06`, `CA-36.1`–`36.3` |
| **RF-05** | Título `"Cras Atas — transforme a gravação da reunião em ata"` no HTML e na rota inicial. As demais rotas terminam em `· Cras Atas`. | `RF-O4-07`, `CA-36.4` |
| **RF-06** | Erro de mídia de uma fonte já substituída não muda a tela. | `RF-O4-08`, `CA-99.1`–`99.3` |
| **RF-07** | Depois que o erro da fonte atual aparece, a fala focada continua visível e focada, e o anúncio é preservado. | `RF-O4-09`, `CA-100.1`–`100.3` |
| **RF-08** | Mensagens de transcrição sem jargão, inclusive para reuniões que falharam antes desta onda. | `RF-O4-02`, `CA-ERR.1`–`ERR.3` |
| **RF-09** | 401 em `ensurePaired({ quiet: true })` zera `state.paired`. | `RF-O4-10`, `CA-N51.1` |
| **RF-10** | O cabeçalho de `scripts/start-local.ps1` descreve o token do `.env`. | `RF-O4-11`, `CA-N51.2` |
| **RF-11** | Nenhuma ata existente é substituída por reprocessamento ou nova geração sem confirmação. O diálogo diz se tudo será refeito a partir do áudio ou se só a ata muda. Sem ata, a ação segue direto. Cancelar não muda nada e devolve o foco ao botão. | **Fora do intent.** Decisão do André em 23/12/2026, depois do G1 (DC-17, #101); `CA-DC17.1`–`DC17.6` |

## Requisitos não funcionais

- **Desempenho:** fontes somam no máximo **125.000 bytes**. `font-display: swap`: o texto aparece antes da fonte. O exemplo não faz nenhuma requisição.
- **Segurança:** zero `innerHTML`/`eval`; nenhuma origem externa em runtime; nenhuma rota, schema ou regra de autenticação do servidor muda. O RF-09 só reduz o que a tela afirma: a sessão continua decidida pelo servidor.
- **LGPD:** nenhum dado pessoal novo é coletado, guardado ou enviado. Fontes locais evitam expor o IP do usuário a um CDN. Exemplo e testes usam só dados fictícios.
- **Observabilidade:** nenhum evento novo. Os códigos `asr_model_unavailable` e `asr_failed` continuam nos logs como hoje.
- **Acessibilidade:** contraste `>= 4.5:1`, alvos `>= 44 px`, seleção visível sem depender de cor, foco visível nos dois fundos, sem animação nova.
- **Compatibilidade:** sem dependência nova em runtime ou em desenvolvimento; nada de binário nativo que o Smart App Control possa barrar.

## Design

### D1. `#29`: exemplo de ata

**Onde vive.** `<dialog id="example-dialog" aria-labelledby="example-heading">` com o conteúdo escrito em `frontend/index.html`. Como `index.html` já está no `APP_SHELL`, funciona offline e com o PC desligado, sem arquivo JS novo e sem `fetch`.

**Como abre.** `<button type="button" id="btn-example" aria-haspopup="dialog">Ver exemplo de ata</button>`, em linha própria logo **abaixo** de `"Importar áudio"` e `"Nova gravação"`, com estilo secundário. A hierarquia da `#34` não muda. O botão segue a mesma regra de visibilidade de `#btn-import-audio` (`app.js:920`): some durante a captação e fora da tela de captação. Ele não depende do servidor, então fica habilitado offline.

**Comportamento.** Reusa `views.openDialog`/`closeDialog`. O foco inicial vai para o título (`tabindex="-1"`), para a leitura começar do topo. `Esc` e `"Fechar exemplo"` fecham e devolvem o foco a `#btn-example`. Não há rota nem mudança no hash, então o exemplo não entra no histórico do navegador nem no Histórico do app.

**O que ele não tem:** data, horário, áudio, tempos clicáveis, botões de editar, enviar, exportar ou excluir. É isso, com o rótulo e o aviso no topo, que o separa de uma reunião real.

**Conteúdo completo e final** (texto literal; os títulos de seção são os mesmos da ata real):

> `Exemplo` *(rótulo com borda e texto, não só cor)*
>
> **Exemplo de ata** *(título, `h2`)*
>
> Esta ata é inventada: pessoas, empresa e decisões são fictícias. A ata da sua reunião segue este formato, com o que foi dito nela.
>
> **Planejamento da semana na Padaria Exemplo** *(`h3`)*
>
> **Participantes**
> - Ana
> - Bruno
> - Carla
>
> **Resumo executivo**
>
> A equipe tratou da fila no balcão pela manhã e do prazo das encomendas. Bruno relatou que a fila cresce entre 7h e 9h. O grupo decidiu testar um segundo caixa nesse horário e definir um prazo mínimo para bolos.
>
> **Tópicos e decisões**
> - **Fila no balcão:** abrir um segundo caixa das 7h às 9h, em teste por duas semanas.
> - **Encomendas:** aceitar encomendas de bolo com pelo menos dois dias de antecedência.
> - **Cardápio:** manter o cardápio atual até o fim do teste.
>
> **Ações e próximos passos**
> - Montar a escala do segundo caixa. Responsável: Bruno. Prazo: sexta-feira.
> - Preparar o aviso sobre o prazo das encomendas. Responsável: Carla. Prazo: amanhã.
> - Apresentar o resultado do teste. Responsável: Ana. Prazo: daqui a duas semanas.
>
> Em uma ata real, confira nomes, decisões e prazos antes de enviar.
>
> `Fechar exemplo` *(botão)*

### D2. `#37`: participantes

**O que o código faz hoje.** `num_clusters_for` (`diarization.py:43-50`) transforma o número recebido em `num_clusters` do agrupamento: é a **quantidade exata** de vozes, nem teto nem dica. `None` vira `-1`, que é a contagem automática por limiar (`0.55`). O worker repassa `expected_speakers` sem ajuste.

| Escolha | Enviado | Efeito na separação de vozes |
| --- | --- | --- |
| `1` | `1` | Toda a fala vai para um participante. |
| `2` / `3` | `2` / `3` | Exatamente 2 ou 3 vozes. |
| `4+`, sem número | campo omitido (`null`) | Contagem automática. |
| `4+`, com número de 4 a 20 | o número | Exatamente essa quantidade. |
| `"Não sei"` (inicial) | campo omitido (`null`) | Contagem automática. |

**Por que `4+` não envia 4:** em uma reunião com 6 pessoas, enviar 4 juntaria vozes de pessoas diferentes no mesmo participante, e a ata poderia atribuir ações à pessoa errada. Contar automaticamente pode errar, mas não obriga o erro.

**O que `4+` oferece:** uma resposta verdadeira em um toque e o acesso ao número exato. Sem o número, o resultado é igual ao de `"Não sei"`, e a dica diz isso com clareza.

**Componente** (o mesmo nos dois formulários; prefixo `import` ou `consent`):

- `<fieldset id="{prefixo}-speakers">` com `<legend>Quantas pessoas falam? (opcional)</legend>` e cinco `<input type="radio">` nativos, com `name` próprio por formulário. Rádio nativo já dá setas do teclado, nome do grupo e anúncio da seleção.
- O rótulo inteiro é o alvo, com `>= 44 x 44 px`. O ponto do rádio continua visível e a borda engrossa na seleção: o estado não depende de cor. A linha quebra (`flex-wrap`) em telas estreitas.
- Com `4+`, aparece `<label>Número exato (opcional)</label>` com `<select id="{prefixo}-speakers-exact">`: primeira opção `"Não sei o número exato"` (valor vazio) e depois 4 a 20. Lista em vez de campo numérico: não exige digitar e não aceita valor inválido.
- Ao sair de `4+`, a lista some e volta ao valor vazio. O foco não se move sozinho.

**Dicas** (ligadas por `aria-describedby`):

- Padrão: `"Ajuda a separar as vozes. Se não souber, o app conta sozinho."`
- Com `4+`: `"Sem o número exato, o app conta as vozes sozinho. Informe o número só se tiver certeza."`

**Leitura do valor.** `readSpeakers(fieldset)` substitui a leitura do campo numérico e continua devolvendo inteiro de 1 a 20 ou `null`. Nada muda em `recorder.js:571-573`, `api.js`, schemas ou banco. O reinício (`askConsent` e `importForm.reset()`) volta para `"Não sei"` e esconde a lista.

**Reprocessar** segue reenviando o número gravado na reunião. Trocar o número no reprocessamento não faz parte do intent.

### D3. `#36`: fontes e título

#### D3.1 Licenças conferidas na fonte oficial em 2026-12-23

As três são **SIL Open Font License 1.1**: permite redistribuir e embutir, desde que o copyright e o texto da licença acompanhem os arquivos.

| Família | Fonte oficial e licença | Copyright | Nome reservado (RFN) |
| --- | --- | --- | --- |
| Cinzel Decorative | [google/fonts `ofl/cinzeldecorative`](https://github.com/google/fonts/tree/main/ofl/cinzeldecorative) (`OFL.txt`, commit `5d2cc6c3`); projeto [NDISCOVER/Cinzel](https://github.com/NDISCOVER/Cinzel) | 2012 Natanael Gama | **Sim:** "Cinzel" |
| Cormorant Garamond | [google/fonts `ofl/cormorantgaramond`](https://github.com/google/fonts/tree/main/ofl/cormorantgaramond) (`OFL.txt`, commit `28bc5f04`); projeto [CatharsisFonts/Cormorant](https://github.com/CatharsisFonts/Cormorant) | 2015 the Cormorant Project Authors | Não |
| Roboto Flex | [google/fonts `ofl/robotoflex`](https://github.com/google/fonts/tree/main/ofl/robotoflex) (`OFL.txt`, commit `ea38d571`); projeto [googlefonts/roboto-flex](https://github.com/googlefonts/roboto-flex) | 2017 The Roboto Flex Project Authors | Não |

**Consequência do nome reservado:** recortar caracteres é modificação, e versão modificada não pode usar o nome reservado sem autorização ([OFL FAQ](https://openfontlicense.org/ofl-faq/), 2.6). Por isso a Cinzel Decorative entra com o **arquivo oficial completo, byte a byte**. As outras duas podem ser recortadas.

#### D3.2 Arquivos a embarcar em `frontend/fonts/`

| Arquivo | Origem | Conteúdo | Peso | Medido como |
| --- | --- | --- | --- | --- |
| `CinzelDecorative-Regular.ttf` | google/fonts no commit acima | Completo, peso 400 (só `.brand-logo`) | 60.408 bytes | Medido: tamanho no repositório oficial |
| `CormorantGaramond-MediumItalic-latin.woff2` | Google Fonts, subconjunto `latin` | Itálico 500 (só `h1`, `h2`) | 23.924 bytes | Medido: `Content-Length` por `HEAD` |
| `RobotoFlex-wght300-700-latin.woff2` | Google Fonts, subconjunto `latin` | Variável, eixo `wght` 300 a 700 (corpo) | 34.672 bytes | Medido: `Content-Length` por `HEAD` |
| **Total** | | | **119.004 bytes** | Soma dos medidos |

- O subconjunto `latin` cobre `U+0000–00FF` e a pontuação usada no app; todos os acentos do PT-BR estão nele. O único caractere da interface fora dele é `→`, que usa a fonte de reserva. Nomes com letras fora do `latin` também usam a reserva.
- Cada família tem seu `OFL-<Familia>.txt`, copiado sem alteração. O `FONTLOG.txt` da Cinzel é recomendado pelo projeto, não exigido pela licença: fica só o link no `README.md`. Um `frontend/fonts/README.md` registra URL de origem, data, bytes e SHA-256 de cada arquivo.
- **Exceção necessária em `verify-hygiene.ps1`:** o aviso de copyright obrigatório da Cinzel contém o e-mail público do autor, e a auditoria barra e-mails. A exceção, **aprovada pelo André em 23/12/2026**, vale só para o caminho `frontend/fonts/OFL-CinzelDecorative.txt` e só para esse endereço literal; as demais regras e qualquer outro e-mail continuam barrados, inclusive nesse arquivo. Cormorant e Roboto Flex não precisam dela.
- Se o arquivo baixado no G4 divergir do peso acima, o Dev registra o peso real. O limite de 125.000 bytes continua valendo.
- **Nenhuma fonte foi baixada nem versionada neste PR.** Nenhum substituto é necessário.

#### D3.3 CSS e Service Worker

- Três `@font-face` em `frontend/css/tokens.css`, com URL local, `font-display: swap` e os pesos reais (`400`; `500` com `font-style: italic`; `300 700`). As pilhas `--f-logo`, `--f-display` e `--f-body` não mudam, então Georgia e `system-ui` continuam como reserva.
- `APP_SHELL` ganha os três arquivos: de cerca de 244 KB para cerca de 363 KB (medido pela soma dos principais arquivos atuais). Os textos de licença ficam fora do `APP_SHELL`.
- `CACHE_NAME` passa de `cras-atas-shell-v4` para **`cras-atas-shell-v5`**, uma única vez na onda. Atualizam-se os quatro testes que fixam `v4`: `test_fullstack_e2e.py`, `test_frontend_wave2_safety.py`, `test_frontend_wave3_player.py` e `test_frontend_wave3_progress.py`. Na sandbox da ata com IA eles já viraram padrão `v\d+`: no sync, fica o padrão.
- O PDF continua em Georgia (`print.css`).

#### D3.4 Título

- `<title>` e rota `gravar`: `"Cras Atas — transforme a gravação da reunião em ata"`. É verdadeiro em todos os modos, porque não fala de privacidade nem de onde o texto é processado.
- `app.js:959` troca o título assim que a primeira rota carrega. Mudar só o HTML não teria efeito visível; por isso o RF-05 cobre os dois pontos e também `:1379`.
- Demais telas: `"Histórico · Cras Atas"`, `"<título da reunião> · Cras Atas"` e assim por diante. O logotipo `cras.atas` não muda (`#35`).

### D4. `#99` e `#100`: player

**`#99`, causa.** `player.js` já numera cada fonte (`generation`), mas não informa o número no aviso de erro. Se o `/status` demora e a pessoa toca de novo, `stillShowing()` ainda vê a mesma reunião e o mesmo `epoch`, e mostra o erro sobre o áudio que está tocando.

**`#99`, correção.**

1. `mediaFailed()` chama `onMediaError(meetingId, source)`, com `source = generation`.
2. O player expõe `isCurrentSource(source)`: verdadeiro só se essa ainda é a fonte carregada.
3. `stillShowing()` em `handlePlayerMediaError` passa a exigir `player.isCurrentSource(source)`. Como ele já é conferido depois de cada espera, cobre `/status` e pareamento.

Resultado por caso: fonte antiga não muda nada na tela; se a nova fonte também falhar, ela gera o próprio erro; 401 da fonte atual abre o pareamento como hoje; falha de rede continua no banner offline. `noteBackendResult` continua sendo chamado também para a fonte antiga, porque informa o estado do servidor.

**`#100`, causa.** A caixa de erro fica dentro do player, **acima** das falas. Quando reaparece, empurra a fala para baixo.

**`#100`, correção.** Em torno do único `player.showError(...)`:

1. Antes, guarda o elemento focado se ele for `.segment` ou `.time-link` dentro de `#apoio-transcricao` e estiver visível.
2. Mostra o erro.
3. Se o elemento ainda tem o foco e deixou de caber inteiro entre a base do player e o fim da janela, rola com `scrollIntoView({ block: "start" })`. Se o player ainda o cobrir, rola a diferença mais 8 px.

Sem animação e sem chamar `focus()`: o foco não muda, então o `role="alert"` é anunciado normalmente. Se a pessoa rolou para longe ou focou outra coisa, a tela não se mexe. `scroll-margin-top` e o player fixo de `917bedc` ficam como estão.

**Prova de viabilidade (2026-12-23, Edge headless, sem alterar o repositório).** Página de teste com o `player.js`, o CSS e o `handlePlayerMediaError` reais, áudio e `/status` simulados. No protótipo, o realinhamento era incondicional; a condição do passo 3 fica para o G4.

| Cenário | Código atual | Com a correção |
| --- | --- | --- |
| `#99`: erro atrasado após novo `"Tocar"` | Erro visível, botão `"Tocar"` | Sem erro, botão `"Pausar"` |
| Erro da fonte atual | Erro visível | Erro visível |
| `#100`, janela `640x400` (1280x800 a 200%): fala 1 | 407 a 484 px (fora da janela) | 240 a 317 px, base do player em 224, focada |
| `#100`, janela `195x422` (390x844 a 200%): fala 1 | 449 a 526 px (fora da janela) | 340 a 417 px, base do player em 332, focada |

**Teste de regressão.** O mesmo método vira teste em `tests/integration/`: Python sobe um servidor em `127.0.0.1`, abre Edge ou Chrome já instalado em modo headless e recebe o resultado. O teste usa o código real, sem Node e sem dependência nova. Se não houver navegador, é pulado com aviso; no G4 o QA precisa mostrar que ele **rodou**. Um teste estático em `tests/unit/` fixa o contrato (`source` repassado e conferido).

### D5. Mensagens de erro de transcrição

**Textos finais**

| `error_code` | Texto |
| --- | --- |
| `asr_model_unavailable` | `"O modo alternativo de transcrição não está disponível neste PC. Processe de novo no modo padrão."` |
| `asr_failed` | `"Não foi possível transcrever este áudio no modo alternativo. Processe de novo no modo padrão ou tente o modo alternativo outra vez."` |

Só o modo alternativo levanta esses dois erros hoje (`asr_cohere.py`), então o texto é verdadeiro.

- **Backend:** as constantes `ASR_MODEL_UNAVAILABLE_MESSAGE` e `ASR_FAILED_MESSAGE` de `worker.py` recebem os textos acima. São elas que chegam ao banco. As duas mensagens internas de `asr_cohere.py:60-64` são descartadas pelo worker e só aparecem em log; também perdem os nomes de motor.
- **Mensagens antigas:** ficam no banco como estão, **sem migração**. `renderProcessingCard` escolhe o texto pelo `error_code` para esses dois códigos e usa `error_message` nos demais. A reunião antiga mostra o texto novo ao ser aberta. Reprocessar já limpa os dois campos.
- **Dica abaixo do erro:** para esses dois códigos, fica só `"O áudio original continua guardado no PC."`, porque o resto repetiria a mensagem. A dica atual continua nos outros erros do modo alternativo.
- Um teste compara os textos de `worker.py` e `views.js`, para não divergirem.
- Quem lê a API direto ainda recebe a mensagem antiga de reuniões antigas. Não há consumidor conhecido além da PWA.

### D6. Nits da `#51`

- **401 em `quiet`:** no `catch` de `ensurePaired`, no ramo `quiet`, `if (error.status === 401) state.paired = false;` junto de `noteBackendResult(error)`, que continua valendo para rede e demais erros. `pairWithTicket` só apaga o aviso com `state.paired` verdadeiro, então não muda.
- **`start-local.ps1:6`:** `"- Padrao: loopback puro (http://127.0.0.1:8420). Usa o CRAS_ACCESS_TOKEN do .env quando ele existe; sem token configurado, nao pede pareamento."` Só o comentário muda. Não existe hoje verificador automático de AST para esse arquivo, então a prova é o comando da tabela abaixo.

### D7. Contratos, dados e dependências

Nenhuma rota, campo, tabela ou dependência muda. Só o **texto** de `error_message` muda, para dois códigos.

### D8. `DC-17`: confirmar antes de substituir a ata

**O que o código faz hoje** (`app.js` e `views.js` iguais nesta sandbox e na da ata com IA, em `a3dbbdf`):

- `handleReprocess` (`app.js:1652`) só confirma com ata editada ou participante renomeado, e só quando a chamada traz `confirmIfEdited`. Os botões da tela de falha não trazem.
- `handleRegenerate` (`app.js:1777`) só confirma com ata editada. O servidor guarda uma versão só: a anterior se perde.
- **A tela de falha pode ter ata.** O servidor só apaga o resultado anterior quando o novo fica pronto (`save_pipeline_result`) ou quando não há fala (`clear_pipeline_result`). Se um reprocessamento falha por outro motivo, a ata antiga continua no banco, mas a tela mostra só a falha. Por isso a regra olha **se a ata existe**, não qual tela está aberta.

**Regra.** Um toque abre no máximo um diálogo, escolhido nesta ordem (a única exceção é o `409`, abaixo):

| Ação | Estado de `state.detail` | Diálogo |
| --- | --- | --- |
| Reprocessar (qualquer botão, inclusive na falha) | Ata editada, participante renomeado ou edição aberta na tela | **Forte**, texto atual |
| Reprocessar | Ata existe, sem nada disso | **Simples: tudo** |
| Reprocessar | Sem ata e sem renomeação | Nenhum |
| Gerar ata novamente | Ata editada ou edição aberta na tela | **Forte**, texto atual |
| Gerar ata novamente | Ata existe, sem edição | **Simples: só a ata** |
| Gerar ata | Sem ata | Nenhum |

**Textos**

| Diálogo | Título | Mensagem | Botão |
| --- | --- | --- | --- |
| Simples: tudo | `"Reprocessar e substituir a ata?"` | `"Reprocessar com <modo> refaz tudo a partir do áudio guardado no PC: transcrição, participantes e ata. O resultado atual será substituído e não dá para recuperá-lo."` | `"Reprocessar e substituir"` |
| Simples: só a ata | `"Substituir a ata atual?"` | `"Só a ata será refeita, a partir da transcrição. A transcrição e os nomes dos participantes não mudam. A ata atual será substituída e não dá para recuperá-la."` | `"Substituir ata"` |
| Forte: reprocessar | `"Descartar as edições e reprocessar?"` | Sem mudança | `"Reprocessar e descartar edições"` |
| Forte: gerar | `"Substituir a ata editada?"` | Sem mudança | `"Substituir edições"` |

**Implementação**

- Uma função em `app.js`, `replaceMinutesPrompt(action, detail)`, devolve `{ title, message, confirmLabel, strong }` ou `null`. Os dois handlers só perguntam a ela. É o ponto único que a ata com IA vai completar.
- `confirmIfEdited` sai de `handleReprocess` e de `views.js`: quem decide é o estado, não o botão. Mudam os dois testes que fixam esse nome (`test_frontend_wave2_safety.py` e `test_fullstack_e2e.py`).
- `force: true` só é enviado depois de um diálogo **forte**. O simples envia `force: false`. Se a ata foi editada em outro aparelho, o servidor responde `409 minutes_edited` e o diálogo forte aparece. É o único caso com dois diálogos, e o segundo traz informação nova.
- `confirmWithDialog` ganha `opener` opcional, e os dois handlers passam o botão tocado. Hoje ele devolve o foco a `document.activeElement`. Se o toque não deu foco ao botão, o foco volta ao `body`: observado em 23/12/2026 no Edge headless, com o `views.js` real e o foco retirado antes de abrir. O Safari costuma se comportar assim ao tocar em botões.
- O foco inicial continua em `"Cancelar"`; `Esc` cancela. O áudio só para, e o botão só é desabilitado, depois da confirmação, como hoje.

#### Convivência com a ata com IA (`D7` e fatia `F2`)

**Divisão:** a Onda 4 entrega a regra e os textos do motor local. A `F2` só completa a mensagem **dentro do mesmo diálogo**, porque só ela conhece o provedor ativo. Nenhuma das duas cria um segundo diálogo.

| Caso com a IA ligada | Regra desta onda | O que a `F2` muda no texto |
| --- | --- | --- |
| Gerar de novo, ata local sem edição | Confirma | Soma a linha de envio à empresa |
| Gerar de novo, ata de IA sem edição | Confirma | Soma a linha de envio e troca o fim por "Se a IA falhar, a ata atual fica como está." |
| Gerar de novo, ata editada | Confirma, forte | Usa a frase da `D7` e a linha de envio |
| "Gerar com o motor local" depois da falha | Confirma: a ata existe e é outra ação | Diz que a ata será refeita no PC, sem linha de envio |
| Reprocessar | Confirma | Soma a linha de envio: o processamento também manda o texto à IA |

A `D7` já exige confirmação para ata editada. Esta regra a amplia para a ata sem edição e não muda nenhum resultado da tabela de lá.

**Sync.** `handleRegenerate` vira o **terceiro ponto real de conflito** em `app.js`, junto de `askConsent` e `ROUTE_TITLES`.

- **Ordem recomendada:** mergear esta onda e fazer o sync antes de abrir a `F2`. Assim a `F2` já parte de `replaceMinutesPrompt`.
- **Se a `F2` entrar antes:** quem faz o sync mantém o `engine`, o `outcome` e os textos dela e põe a decisão de confirmar em `replaceMinutesPrompt`. Escolher um lado inteiro do conflito é errado: um perde a confirmação, o outro perde o aviso de envio.
- **Trava:** os testes `CA-DC17.*` precisam passar depois do sync, nas duas ordens. Eles conferem comportamento e contam os diálogos.

**Proposta para os artefatos da ata com IA, sem alterá-los aqui.** Depois deste G2, um PR curto no `plan.md` dela, antes de a `F2` começar:

1. §2.2: incluir `handleRegenerate` e `handleReprocess` como ponto de conflito, com a regra acima.
2. `F2`: usar `replaceMinutesPrompt` e somar o teste `test_frontend_ai_minutes.py::test_existing_minutes_get_one_dialog_with_provider_notice`.
3. Texto `T1` (envio à empresa): mostrar também ao reprocessar. Hoje o plano cita só gravação e regeneração.

## Critérios do item novo (`DC-17`)

| CA | Critério |
| --- | --- |
| **CA-DC17.1** | Com ata sem edição, `"Reprocessar reunião"` abre um diálogo que cita áudio, transcrição, participantes e ata. Nada é enviado antes de confirmar. |
| **CA-DC17.2** | Com ata sem edição, `"Gerar ata novamente"` abre um diálogo que diz que só a ata muda. Nada é enviado antes de confirmar. |
| **CA-DC17.3** | Com ata editada, participante renomeado (ao reprocessar) ou edição aberta, aparece **só** o diálogo forte. |
| **CA-DC17.4** | Sem ata e sem renomeação, `"Gerar ata"` e os botões da tela de falha seguem com 1 toque. Se a reunião falhou e ainda tem ata guardada, confirma. |
| **CA-DC17.5** | `"Cancelar"` e `Esc` não enviam nada, não param o áudio, não mudam a tela e devolvem o foco ao botão tocado, mesmo se o toque não o focou. |
| **CA-DC17.6** | A confirmação simples envia `force: false`. Com `409 minutes_edited`, aparece o diálogo forte; cancelar ali preserva a edição. |

## Critérios ajustados

Aprovados pelo Maestro no G2, em modo autônomo, em 23/12/2026. O escopo não muda.

| CA | Texto do intent | Passa a valer |
| --- | --- | --- |
| **CA-37.1** | `2`, `3`, `4+`, `"não sei"`; extras se o G2 decidir | `1`, `2`, `3`, `4+`, `"Não sei"` em um toque; número exato de 4 a 20 opcional, por lista, com `4+`. |
| **CA-37.2** | `4+` envia um valor em `1..20` | `1`, `2`, `3` enviam o número. **`4+` sem número e `"Não sei"` omitem o campo; `4+` com número exato envia esse número.** Vale para importar e gravar. |
| **CA-100.1** | Fala visível "acima do erro" | Com o erro aberto, a fala fica inteira **abaixo da base do player** (que contém o erro) e acima do fim da janela, e continua focada. O erro fica no topo por desenho de `917bedc`. |

## Como cada critério se prova

`U` = `tests/unit`, `I` = `tests/integration`, `N` = navegador, registrado no PR com viewport e resultado.

| CA | Como se prova |
| --- | --- |
| CA-29.1 | `U`: botão e diálogo existem, e a função de abrir não chama `api` nem gravação. `N` em `390x844` e desktop: 1 clique e `Enter`; painel de rede sem requisição. |
| CA-29.2 | `U`: o diálogo contém `Exemplo` e `fictícias`, e não contém `@`, telefone nem data. |
| CA-29.3 | `U`: o único botão do diálogo é o de fechar, sem `data-play-from`. `N`: mesmo total no Histórico antes e depois; foco volta a `#btn-example` por `Esc` e pelo botão. |
| CA-29.4 | `U`: lista `JARGON` ausente do diálogo. `N`: abre com o servidor parado; em `360x800` e `430x932`, `scrollWidth <= clientWidth`. |
| CA-37.1 | `U`: cinco rádios por formulário, `"Não sei"` marcado, nenhum `type="number"`. `N`: escolha por toque e por setas. |
| CA-37.2 | `U`: `readSpeakers` e os dois envios. `N`: corpo do envio capturado para as cinco linhas da tabela de D2, nos dois fluxos. Os testes de API atuais seguem passando. |
| CA-37.3 | `U`: `fieldset`, `legend` e `aria-describedby`. `N`: árvore de acessibilidade, alvos medidos, estado visível em escala de cinza, retorno a `"Não sei"` após envio e cancelamento. |
| CA-36.1 | `U`: três `@font-face`, só URL local, arquivos existentes e dentro do limite. `N`: rede sem origem externa. |
| CA-36.2 | `N`: `document.fonts.check(...)` para as três, online e com o servidor parado após o cache. |
| CA-36.3 | `U`: um `OFL-*.txt` por família e SHA-256 iguais aos do `README.md`. `verify-hygiene.ps1` com exit 0; com um segundo e-mail fictício no mesmo arquivo, ou o mesmo e-mail em outro arquivo, volta a falhar. |
| CA-36.4 | `U`: `<title>` exato, `ROUTE_TITLES` e sufixo `· Cras Atas`; nenhuma afirmação de nuvem ou privacidade. |
| CA-99.1, 99.3 | `I`: cenário de D4 com `/status` retido. **Falha no código atual**, o que já foi observado no protótipo. |
| CA-99.2 | `I`: erro da fonte atual, 401 da fonte atual, falha de rede e troca de reunião. |
| CA-100.1, 100.3 | `I`: `640x400`, `195x422`, `390x844` e `1280x800`. **Falha no código atual** nas duas primeiras. |
| CA-100.2 | `I`: `role="alert"` com o texto, `document.activeElement` inalterado e nenhuma chamada a `focus()` depois do erro. Fala real do leitor: aparelho real. |
| CA-ERR.1, ERR.2 | `U`: textos exatos nos dois lados, sem termos proibidos. `N`: reunião com `error_message` **antigo** no banco mostra o texto novo. |
| CA-ERR.3 | `U`/`I`: testes atuais de falha e reprocessamento em `test_meetings_api.py` e `test_fullstack_e2e.py`. |
| CA-N51.1 | `U`: ordem no ramo `quiet`. `N`: sessão caducada com ticket inválido mantém o aviso; repetir com rede caída e com ticket válido. |
| CA-N51.2 | `[System.Management.Automation.Language.Parser]::ParseFile` sem erros e diff só dentro do bloco de comentário. |
| CA-DC17.1 a DC17.6 | `I`: `tests/integration/test_frontend_wave4_browser.py::test_existing_minutes_are_never_replaced_without_confirmation`, no método de D4, com as seis linhas da tabela de D8, falha com ata guardada, `409`, cancelar e `Esc`; conta diálogos e requisições. **As linhas "simples" falham no código atual.** |
| CA-DC17.1 a DC17.3, DC17.6 | `U`: `tests/unit/test_frontend_wave4_replace_minutes.py::test_replace_prompt_texts_and_single_decision_point` (textos exatos, uma decisão, `confirmIfEdited` ausente) e `::test_force_only_after_strong_prompt`. |
| CA-DC17.5 | `N`: `390x844` e desktop, por toque e por teclado. iPhone: aparelho real. |
| Todos | `ruff`, `pytest`, `verify-frontend-static.ps1 -Stage all`, `verify-hygiene.ps1` e `git diff --check` com exit 0. |

### Só se prova em aparelho real

- NVDA, VoiceOver e TalkBack: anúncio do erro de áudio, do grupo de participantes e do exemplo.
- iPhone e iPad (Safari): foco de volta ao botão ao cancelar a substituição da ata, fontes, atualização de `v4` para `v5` na PWA instalada e rolagem do diálogo.
- Android: toque nos rádios e na lista, e a mesma atualização da PWA.
- Zoom de 200% pelo menu do navegador. A janela reduzida simula o tamanho, não o zoom.

## Decisões e alternativas descartadas

**ADR:** nenhum. Todas as escolhas são locais à interface e reversíveis por `git revert`. A diarização segue a ADR-0002 e o contrato não muda.

| Decisão | Motivo | Descartado |
| --- | --- | --- |
| Exemplo em `<dialog>` no `index.html` | Offline sem código novo, foco e `Esc` já resolvidos | Tela com rota (parece reunião, entra no histórico do navegador); seção expansível (alonga a primeira tela); JSON com o renderizador real (traz botões e tempos que não valem no exemplo) |
| `4+` omite o número | O número é exato no agrupamento | Enviar 4 (força 4 vozes); enviar 20 (força 20); mudar a diarização para teto (fora do escopo) |
| Lista opcional para 4 a 20 | Preserva o que o campo atual permite, sem digitar | Campo numérico; perder a opção |
| Incluir `1` | Hoje é possível e muda o resultado, por exemplo ao ditar | Só `2`, `3`, `4+` (perda de função) |
| `"Não sei"` marcado no início | Igual ao campo vazio atual, e rádio sem seleção não pode ser desfeito | Nada marcado |
| Cinzel completa em TTF | Respeita o nome reservado e permite conferir o hash com o oficial | Recortar (exige renomear ou autorização); converter para WOFF2 (menor, mas exige ferramenta nova) |
| Roboto Flex só com eixo `wght` | O app usa quatro pesos | Arquivo completo (1,8 MB); versão com `opsz` (84.764 bytes) |
| Identificador da fonte no player | Reusa `generation` e cobre todas as esperas | Checar `audio.paused` em `showError` (falha com áudio ainda carregando); incrementar `epoch` a cada toque (mistura saída de tela com troca de fonte) |
| Rolar sem mexer no foco | Não interrompe o anúncio | Chamar `focus()` de novo; aumentar `scroll-margin-top` (vetado no intent) |
| Confirmar pela existência da ata | Cobre também a falha com ata guardada | Decidir pela tela ou por parâmetro do botão (foi o que deixou a lacuna) |
| Um diálogo, com texto por estado | Diz o que muda sem somar toques | Diálogo simples seguido do forte; botão "Desfazer" ou histórico de versões (exige guardar versões no banco: outra feature) |
| Regra aqui, texto do provedor na `F2` | Protege já e não antecipa a IA | Deixar tudo para a `F2` (a perda continua até lá); pôr textos de IA nesta onda (não há provedor aqui) |
| Texto por `error_code` na tela | Corrige as reuniões antigas sem tocar no banco | `UPDATE` no banco (migração por causa de texto); só trocar constantes (mantém o jargão antigo) |

## Pontos de atenção

1. **Auditoria de e-mail contra licença da Cinzel: decidido.** A auditoria barra qualquer e-mail, e a OFL obriga a manter o aviso de copyright, que traz um. **Decisão do André em 23/12/2026:** a Cinzel Decorative entra, com exceção restrita ao arquivo `frontend/fonts/OFL-CinzelDecorative.txt` e só àquele endereço (D3.2). É um contato publicado pelo próprio autor na licença, não dado de usuário. `CA-36.3` prova que qualquer outro caso continua barrado.
2. **Mensagem de diarização ainda cita um script.** `DIARIZATION_FAILED_MESSAGE` diz `"scripts/download-models.ps1"` e não tem acentos; as de áudio e de falha inesperada também não têm. Estão fora de `RF-O4-02`. **Encaminhamento:** item pequeno no BACKLOG, fora desta onda, como recomendado. Aprovado pelo Maestro no G2, em modo autônomo, em 23/12/2026.
3. **Contagem automática pode errar.** `4+` sem número depende do limiar atual. Melhorar isso é a `#48`.
4. **Reuniões já gravadas** mantêm o número antigo ao reprocessar.
5. **Tipo MIME.** Neste PC, o Python não reconhece `.woff2` nem `.ttf` e pode servi-los com tipo genérico. Navegadores aceitam fontes assim; `CA-36.2` comprova. Não mudar o backend por isso.
6. **CI.** O workflow roda só em PRs para `sandbox/mvp-cras-atas` e só `tests/unit`. O teste de navegador depende do G4 até o CI mudar.
7. **Nome do produto (`#35`).** Se o nome mudar, título e exemplo precisam de revisão. Não bloqueia.
8. **Ata escondida depois de um reprocessamento que falhou.** Ela continua no banco, mas a tela de falha não a mostra nem permite exportá-la. Esta onda só impede que seja substituída sem aviso. **Encaminhamento:** mostrar a ata anterior na tela de falha é item próprio de BACKLOG; não bloqueia este gate.
9. **Edição em outro aparelho ao reprocessar.** Só `regenerate` responde `409` para ata editada; `reprocess` não. Se a tela estiver desatualizada, aparece o diálogo simples, que já avisa que todo o resultado será substituído. Mudar o contrato do servidor fica fora desta onda.

## Perguntas abertas do intent

| # | Pergunta | Decisão e motivo | Descartado |
| --- | --- | --- | --- |
| 1 | Desenho do exemplo | **Respondida (D1):** diálogo estático no `index.html`, com o conteúdo acima. Offline e sem parecer uma reunião. | Rota, seção expansível, JSON |
| 2 | Valor de `4+` | **Respondida (D2):** `null`, com número exato opcional; `1` incluído; início em `"Não sei"`. O número é exato na diarização. | Enviar 4 ou 20 |
| 3 | Licença, arquivos e título | **Respondida (D3):** OFL 1.1 nas três, 119.004 bytes, `v5`, copy do título confirmada. | Recortar a Cinzel, CDN |
| 4 | Estratégia de `#99`/`#100` | **Respondida (D4):** fonte identificada e rolagem sem mexer no foco, na **mesma fatia**. | `audio.paused`, `focus()` repetido |
| 5 | Mensagens de erro | **Respondida (D5):** mesmo texto no worker e na tela, escolhido por código. | Migração do banco |
| 6 | 401 em `quiet` | **Respondida (D6):** sugestão do PR #74 confirmada; `pairWithTicket` não muda e `noteBackendResult` permanece. | Usar `callApi` no ramo `quiet` (abriria o pareamento sobre o aviso) |
| 7 | `start-local.ps1` | **Respondida (D6):** só o cabeçalho. Não há verificador de AST hoje; prova por comando. | Criar verificador novo |

**Decisões abertas para o gate:** nenhuma. Em 23/12/2026, o André aprovou a Cinzel com a exceção e a entrada do `DC-17`. O Maestro aprovou no G2, em modo autônomo, `CA-37.1`, `CA-37.2`, `CA-100.1` e o encaminhamento da mensagem de diarização ao BACKLOG.

## Rollback e cache

- **Onda inteira:** na branch em que ela for mergeada, `git revert -m 1 --no-edit <merge>`. Sem passo de banco: não há migração.
- **Cache:** o revert devolve `sw.js` a `v4`. O navegador vê o arquivo diferente, instala `v4` de novo e apaga `v5`.
- **Reverter só uma fatia:** se ela muda arquivo do `APP_SHELL` e o revert não altera `sw.js`, o mesmo PR precisa subir `CACHE_NAME` para um número nunca usado. `v6` a `v8` são da ata com IA, então o primeiro livre hoje é `cras-atas-shell-v9`. Sem isso, a PWA instalada continua com o arquivo antigo.
- **Mensagens:** reuniões que falharem durante a onda guardam o texto novo, que continua legível após o rollback.
- **Confirmação da ata:** o revert traz de volta a substituição sem aviso. Nenhum dado muda.
- **Participantes:** `null` e 1 a 20 já eram aceitos pela versão anterior.

## Risco: baixo

- Sem migração, contrato novo, dado pessoal novo ou mudança irreversível.
- **Autenticação:** o RF-09 toca no estado de pareamento da **tela**, não na autenticação. A mudança só faz a tela parar de afirmar uma sessão que o servidor já recusou. Mesmo assim, essa fatia deve ter revisão atenta do caminho de pareamento.
- Maior risco técnico: `#99`/`#100`, por ser corrida assíncrona. O teste já demonstrou que distingue o código atual do corrigido.
- Maior risco externo: licença das fontes, conferida em D3.1, com a exceção da auditoria já aprovada.
- **DC-17:** reduz risco de perda de dado e não muda servidor nem contrato. O cuidado é o sync com a `F2` (D8).

## Esforço: 3

`WSJF = (valor + urgência + redução de risco) / esforço`. Valor, urgência e risco são os do intent; só o esforço foi recalculado. O `DC-17` não estava no intent: os valores dele são deste G2.

**Reavaliado com o `DC-17`: nada muda no total.** O esforço fica em 3 porque o item reusa o diálogo existente, toca dois handlers em arquivos que a onda já altera e não mexe em servidor, banco ou contrato. O teste de navegador reusa o método de D4. O WSJF fica em 3,00 porque valor, urgência e risco da onda são as notas do conjunto aprovadas no G1. A ordem das frentes também não mudaria: a onda já está à frente da ata com IA (2,75).

| Item | V + U + R | Esforço | WSJF | Prévia |
| --- | --- | --- | --- | --- |
| **Onda 4** | 3 + 3 + 3 | **3** | **3,00** | 3,00 |
| 401 em `quiet` | 2 + 2 + 3 | 1 | **7,00** | 2,33 |
| `DC-17` confirmar substituição | 4 + 3 + 4 | 2 | **5,50** | — |
| `#29` exemplo | 4 + 3 + 2 | 2 | **4,50** | 3,00 |
| `#37` participantes | 3 + 3 + 2 | 2 | **4,00** | 2,67 |
| Comentário `start-local.ps1` | 1 + 1 + 2 | 1 | **4,00** | 1,33 |
| `#99` erro atrasado | 2 + 2 + 3 | 2 | **3,50** | 2,33 |
| `error_message` | 3 + 2 + 2 | 2 | **3,50** | 2,33 |
| `#36` fontes e título | 2 + 2 + 2 | 2 | **3,00** | 2,00 |
| `#100` zoom de 200% | 2 + 1 + 2 | 2 | **2,50** | 1,67 |

Se faltar tempo, `#100` é o primeiro candidato a sair, mas ele divide a fatia e o teste com a `#99`: separá-los economiza pouco. O `DC-17` não é candidato a sair.
