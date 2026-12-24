# Especificação Técnica (G2): Instalador e primeiro uso para não técnicos (`primeiro-uso`)

> **Onda adiada em 24/12/2026.** `@afcc2000` passou todas as atividades do instalador para o fim do backlog ([decisão](https://github.com/afcc2000/cras-atas/issues/154#issuecomment-8031764367)). Esta spec fica como documentação; plano (G3) e código não começam antes da retomada.
>
> **Situação das decisões:**
>
> - **Pendente:** a ressalva do CA-27.1.1 com o Smart App Control ligado e a assinatura digital ([D9](#d9-smart-app-control-e-assinatura-decisão-de-afcc2000)). `@afcc2000` não aprovou nem recusou. Mergear esta spec não muda isso.
> - **Autorizado, a criar só na retomada:** o workflow separado de montagem do instalador, sem segredos e sem publicar release.
> - **Não decidido:** as linhas do `ci.yml` para `sandbox/primeiro-uso`.
>
> **Conferir na retomada:**
>
> 1. Versões, hashes, licenças e preços citados: são de 24/12/2026.
> 2. Regras do Smart App Control, do SmartScreen e dos provedores de assinatura.
> 3. Base do código: sincronizar a sandbox e rever arquivos, linhas e `uv.lock` citados. A spec foi escrita sobre `49e489f4`, antes da `F2`, de `ajustes-avisos-ui` e do novo visual.
> 4. Decisão D9, com `@afcc2000`, antes do plano.

- **Slug:** `primeiro-uso` · **Issue viva:** [#154](https://github.com/afcc2000/cras-atas/issues/154) · **Refs:** #27, #105, #115
- **Intent aprovado (G1):** [`intent.md`](intent.md) (PR #155, `sandbox/primeiro-uso` @ `49e489f4`)
- **ADRs novas:** [ADR-0015](../../Docs/adr/0015-instalador-por-usuario-com-ambiente-pronto.md) (instalador e ambiente pronto), [ADR-0016](../../Docs/adr/0016-app-instalado-sem-janela-com-icone-na-bandeja.md) (app sem janela), [ADR-0017](../../Docs/adr/0017-preparo-com-download-retomavel-e-manifesto.md) (download retomável). O número 0014 já está em uso em `sandbox/visual-liquid-glass`.
- **ADRs relacionadas:** ADR-0001, ADR-0002, ADR-0006, ADR-0007
- **Data:** 2026-12-24 · **Autor:** Arquiteto (Gate G2)

> **Resposta curta sobre o Smart App Control:** com ele **ligado** e sem assinatura digital, **não dá para cumprir CA-27.1.1**. O Windows bloqueia o instalador e não oferece botão para continuar. Com ele desligado ou em avaliação, aparece no máximo o aviso do SmartScreen, e a pessoa pode seguir. Opções e custo em [D9](#d9-smart-app-control-e-assinatura-decisão-de-afcc2000). A decisão é de `@afcc2000`.

**Como ler as afirmações:** *documentado* tem link oficial; *medido* foi testado em 24/12/2026 em protótipo descartável, num PC de desenvolvimento com Windows 11 x64 e Smart App Control ligado; *não verificado* está em [Não verificado](#não-verificado-e-o-teste-que-resolve), com o teste que resolve.

## Requisitos funcionais

| RF | Requisito | Rastreabilidade no intent |
| --- | --- | --- |
| **RF-01** | Um arquivo de instalador, aberto por duplo clique, instala o app em PT-BR, por usuário, sem elevação, sem terminal e sem internet. | CA-27.1.1, CA-27.1.2 |
| **RF-02** | O instalador já leva o ambiente pronto. No PC da pessoa não rodam `uv`, `winget`, PowerShell nem compilação. | CA-27.1.1, CA-27.1.2 |
| **RF-03** | O atalho "Cras Atas" sobe o servidor sem janela e abre o navegador. Um segundo clique só reabre a página. | CA-27.1.4 |
| **RF-04** | Um ícone perto do relógio oferece **Abrir** e **Encerrar**. Encerrar com reunião em processamento pede confirmação. | CA-27.1.4 |
| **RF-05** | Se faltar algum arquivo, a primeira página é a de preparo: o que baixa, por que, quanto pesa, que é uma vez só e que as reuniões ficam no PC. | CA-27.1.3, CA-27.2.2 |
| **RF-06** | O download mostra progresso real e pode ser pausado. Depois de queda, pausa ou fechamento do app, continua dos bytes já gravados. | CA-27.2.1 |
| **RF-07** | Todo arquivo baixado só entra em uso depois de conferir tamanho e SHA-256. Arquivo inválido é apagado e baixado de novo. | CA-27.2.4 |
| **RF-08** | Arquivo já existente e válido no cache é aproveitado, inclusive o do ambiente de desenvolvimento. Nada do cache é apagado sem pedido. | CA-27.1.5, CA-27.2.5 |
| **RF-09** | Falha de rede, disco cheio, arquivo com defeito, arquivo ausente e bloqueio têm mensagem própria e uma ação por botão. | CA-27.2.3 |
| **RF-10** | No fim do preparo, a tela oferece gravar ou importar um áudio. | CA-27.1.3 |
| **RF-11** | No app instalado não existe download escondido: a transcrição só abre arquivos já conferidos. | CA-27.2.2, CA-27.2.4 |
| **RF-12** | Nenhum texto do primeiro uso contém os termos proibidos pelo CA-27.2.2, caminho de arquivo ou número de versão. | CA-27.2.2, CA-27.2.3 |
| **RF-13** | Os dados do app instalado ficam em pasta própria do usuário. A pasta `.\data\` do repositório nunca é lida, movida ou apagada. | CA-27.1.5 |
| **RF-14** | Atualizar é rodar o instalador novo por cima, sem perder atas, áudios ou modelos. | CA-27.1.4, CA-27.1.5 |
| **RF-15** | Desinstalar remove o programa. Atas e modelos só saem com escolha explícita, separada, com "manter" como padrão. | CA-27.1.5 |
| **RF-16** | O guia em PT-BR mostra o aviso do Windows, diz quando a pessoa pode seguir e quando deve parar, e nunca manda desligar proteção. | CA-27.4.2, CA-27.4.4 |
| **RF-17** | Um registro versionado traz tempo por fase, tempo total e a repetição com queda de rede. | CA-27.3.1 a CA-27.3.3 |
| **RF-18** | `bootstrap.ps1`, `download-models.ps1`, `start-local.ps1` e a porta 8420 continuam como estão. | CA-27.1.5, CA-27.4.3 |

## Requisitos não funcionais

- **Tamanho:** o primeiro uso baixa 572 MB (tabela de D8). Instalador estimado em até 104 MB (*medido* com gzip; a compressão final deve ficar abaixo). Em disco: cerca de 430 MB de programa e 530 MB de modelos. O preparo exige 1,5 GB livres antes de começar.
- **Desempenho:** a página de preparo aparece em até 15 s depois do clique, em PC de referência. Os módulos levaram cerca de 8 s para carregar a frio (*medido*). O progresso atualiza a cada segundo.
- **Segurança:** só loopback; `Host` e `Origin` conferidos (D3); sem elevação, sem serviço, sem regra de firewall, sem início automático com o Windows. Nenhuma defesa do Windows é desligada, contornada ou questionada.
- **LGPD:** nada de áudio, transcrição, ata, título ou identificador sai do PC. O download é um pedido HTTPS comum: o servidor de origem vê o endereço de rede, como em qualquer acesso.
- **Telemetria:** zero no instalador, no launcher e no preparo. A do ONNX Runtime é desligada nos dois motores de fala (D7).
- **Observabilidade:** só log local. Eventos `setup_started`, `setup_item_finished`, `setup_failed` e `setup_finished`, com `duration_ms`, `status`, `error_code` e `count`, campos que `SAFE_FIELDS` já permite. Sem URL, caminho ou nome de usuário.
- **Acessibilidade:** instalador, ícone e preparo operáveis só com teclado e com o Narrador; progresso também em texto.
- **Dependências:** nenhuma dependência Python nova. Inno Setup só na máquina de build.
- **Compatibilidade:** Windows 11 x64. `/api/v1/health` e os contratos atuais não mudam.

## Design

### D1. Instalador

Detalhe e alternativas na [ADR-0015](../../Docs/adr/0015-instalador-por-usuario-com-ambiente-pronto.md).

- **Tecnologia:** Inno Setup 7.1.1, fixado por SHA-256. Tem [Português do Brasil oficial](https://jrsoftware.org/inno-setup/translations) e licença que [permite uso comercial](https://jrsoftware.org/files/is/license.txt).
- **Escopo:** por usuário, com [`PrivilegesRequired=lowest`](https://jrsoftware.org/ishelp/topic_setup_privilegesrequired.htm). Nunca pede administrador. Pasta `%LOCALAPPDATA%\Programs\Cras Atas`.
- **Limites:** [`ArchitecturesAllowed=x64os`](https://jrsoftware.org/ishelp/topic_setup_architecturesallowed.htm) e Windows 11 como mínimo.
- **O que cria:** atalho no menu Iniciar, atalho opcional na área de trabalho e entrada em "Aplicativos instalados". Nada mais.
- **PC gerenciado por empresa:** se a política proibir programas por usuário, o Windows recusa. O guia orienta falar com quem administra o PC.

### D2. Ambiente pronto, montado no build

O build monta uma pasta fechada: Python 3.12.16 do `python-build-standalone`, as dependências de `uv.lock` sem o grupo de desenvolvimento e com conferência de hash, o pacote `cras_atas`, `frontend/` e os avisos de licença. Sem `venv`, sem `pip`, sem `Scripts\*.exe`.

- *Medido:* a pasta copiada para outro lugar funcionou, com `pythonw.exe`, sem console, com `/api/v1/health` em `ok`, `/` em 200 e encerramento limpo.
- *Medido:* `Scripts\*.exe` gerados na hora são bloqueados pelo Smart App Control. Por isso tudo roda por `pythonw.exe -I -m …`.
- **DLLs da Microsoft:** os motores pedem `msvcp140.dll` e `msvcp140_1.dll`, que não vêm nos pacotes nem no Python. Elas vão ao lado de `pythonw.exe`, assinadas pela Microsoft, o que [a documentação permite](https://learn.microsoft.com/en-us/cpp/windows/determining-which-dlls-to-redistribute), embora prefira o instalador central, que pede administrador. Ver Pontos de atenção, item 4.
- **FFmpeg não vai no instalador.** O executável do pacote fixado é GPLv3, e quem o distribui precisa [entregar também o código-fonte correspondente](https://ffmpeg.org/legal.html). Ele vem no preparo, direto do PyPI, e o app o encontra por `IMAGEIO_FFMPEG_EXE`, que `services/audio.py` já aceita.
- **Reparo:** rodar o mesmo instalador de novo. Ele troca a pasta do programa inteira.

### D3. App sem janela

Detalhe na [ADR-0016](../../Docs/adr/0016-app-instalado-sem-janela-com-icone-na-bandeja.md).

```mermaid
flowchart TD
  A[Atalho Cras Atas] --> B{Já está aberto?}
  B -- sim --> C[Abre a página no navegador]
  B -- não --> D[Sobe o servidor em 127.0.0.1]
  D --> E{Falta algum arquivo?}
  E -- sim --> F[Página de preparo]
  E -- não --> G[App]
  F -- pronto --> G
  D --> H[Ícone perto do relógio: Abrir e Encerrar]
```

- Um processo `pythonw.exe`: servidor em uma thread, ícone na principal, feito com a API do Windows por `ctypes`. Mutex por usuário garante instância única.
- **Configuração:** valores explícitos, sem ler `.env`. Dados em `%LOCALAPPDATA%\cras-atas\data`, modelos no cache atual `%LOCALAPPDATA%\cras-atas\models`.
- **Porta:** 8421; se ocupada, 8431 ou 8441. A escolhida é guardada, porque mudar de porta muda a origem do navegador e perde as preferências locais. O ambiente de desenvolvimento segue em 8420.
- **Log:** só em arquivo. Sem console, a configuração padrão de log do Uvicorn falha (*medido*); usar `log_config=None` e `to_stdout=False`.
- **Segurança:** só `127.0.0.1`. Em qualquer rota, `Host` diferente de `127.0.0.1:<porta>` ou `localhost:<porta>` recebe 400. As rotas de preparo exigem chamada direta do próprio PC, com a checagem de `Origin` e `Sec-Fetch-Site` que `auth.py` já tem.
- **Falha ao abrir:** caixa de mensagem do Windows em PT-BR, com uma ação. Sem ela, um erro sem janela seria invisível.

### D4. Preparo e download

Detalhe na [ADR-0017](../../Docs/adr/0017-preparo-com-download-retomavel-e-manifesto.md).

1. Um manifesto versionado lista cada arquivo com URL fixa, tamanho, SHA-256 e licença. Whisper fica preso à revisão, não a `main`.
2. Antes de baixar, o app procura o arquivo no cache, inclusive no formato da biblioteca do Whisper, e confere o SHA-256.
3. O que falta vai para um `.part` de nome fixo. A continuação pede `Range: bytes=N-` ([RFC 9110, seção 14](https://www.rfc-editor.org/rfc/rfc9110#section-14)):

| Resposta | O que o app faz |
| --- | --- |
| `206` com início e total esperados | Continua do byte N |
| `200` | Recomeça aquele arquivo |
| `206` com início ou total errado | Recomeça aquele arquivo uma vez; se repetir, erro |
| `416` | Confere o `.part` pelo hash; se inválido, recomeça |

4. Com o tamanho completo, confere o SHA-256 do arquivo inteiro e só então move com `os.replace`. Hash errado apaga e baixa de novo uma vez.
5. Queda de rede: três novas tentativas automáticas, com espera crescente; depois, botão.
6. Trava entre processos evita dois downloads do mesmo arquivo.
7. Em cada abertura, compara tamanho e data com o recibo gravado; só refaz o hash se algo mudou.

*Medido:* as três origens (Hugging Face, GitHub Releases e PyPI) respondem `206`. Na segmentação de vozes, um download cortado em 3.000.000 bytes continuou com os 3.958.444 restantes. O pacote do FFmpeg, baixado em duas partes, também fechou com o SHA-256 correto. O `model.bin` só teve um pedido de 100 bytes.

### D5. Contrato da API de preparo

Rotas novas em `/api/v1/setup`, só no app instalado. No modo de desenvolvimento respondem 404.

| Rota | Efeito |
| --- | --- |
| `GET /status` | Estado atual |
| `POST /start` | Começa ou continua. Repetir não duplica. Responde 202 |
| `POST /pause` | Pausa e guarda o que baixou. Responde 202 |

```json
{
  "state": "downloading",
  "error_code": null,
  "bytes_done": 120000000,
  "bytes_total": 572321943,
  "needed_free_bytes": null,
  "items": [
    {"id": "transcription", "state": "downloading", "bytes_done": 120000000, "bytes_total": 486212372},
    {"id": "voices", "state": "needed", "bytes_done": 0, "bytes_total": 47215727},
    {"id": "audio_reader", "state": "needed", "bytes_done": 0, "bytes_total": 38893844}
  ]
}
```

- `state`: `needed`, `downloading`, `paused`, `checking`, `ready` ou `error`.
- `error_code`: `network`, `disk_full`, `corrupted`, `blocked` ou `unknown`.
- A resposta nunca traz URL, caminho, versão ou texto de exceção.
- **Banco:** nenhuma tabela ou coluna nova. O estado é o próprio disco (arquivos, `.part` e recibo), então sobrevive a fechamento e queda de energia.

### D6. Tela e textos

- Página própria, `frontend/preparo.html`, com JS próprio e as cores de `tokens.css`. `index.html` e `app.js` não mudam. Ela não entra na lista do `sw.js`, para nunca vir do cache.
- Textos-base, com revisão final no G4:

| Situação | Texto | Botão |
| --- | --- | --- |
| Início | "Falta baixar os arquivos que transformam a fala em texto e separam as vozes. São cerca de 570 MB, uma vez só. Depois, tudo funciona neste PC e suas reuniões não saem dele." | **Baixar agora** |
| Baixando | "Baixando o modelo de transcrição: 120 de 486 MB" | **Pausar** |
| Pausado | "Pausado. O que já foi baixado está guardado." | **Continuar** |
| `network` | "A internet caiu ou está instável. O que já foi baixado está guardado." | **Continuar** |
| `disk_full` | "Falta espaço no disco. Libere cerca de X GB e tente de novo." | **Tentar de novo** |
| `corrupted` | "Um arquivo chegou com defeito e foi descartado." | **Baixar de novo** |
| `blocked` | "O Windows ou o antivírus impediu o uso de um arquivo. Não desligue a proteção. Tente de novo ou veja o guia." | **Tentar de novo** |
| `unknown` | "Não deu para terminar o preparo. O que já foi baixado está guardado." | **Tentar de novo** |
| Pronto | "Tudo pronto. Grave uma reunião ou importe um áudio." | **Começar** |

- "Começar" abre o app na tela que já reúne gravar e importar.
- **Mensagens do backend que mudam:** `diarization.py:86-92` e `worker.py` (`DIARIZATION_FAILED_MESSAGE`) deixam de citar scripts: "Falta terminar o preparo do Cras Atas. Abra o app pelo ícone e continue." A orientação para quem desenvolve vai para o log.
- **"Conectado, com recursos limitados"** (`views.js`): no app instalado, quando faltam arquivos, vira "Falta terminar o preparo", com link. Essa mudança fica na parte com tela.

### D7. Telemetria do ONNX Runtime

`Docs/PRIVACY.md:40` diz que ela é desligada. O código só faz isso no caminho do Cohere (`asr_cohere.py:551`). O caminho padrão também carrega o ONNX Runtime, para detectar silêncio (`vad_filter=True` em `asr.py:264`), e não a desliga.

A [política da versão 1.32.0](https://github.com/microsoft/onnxruntime/blob/v1.32.0/docs/Privacy.md) diz que ela vem ligada nas versões oficiais. Na busca por texto dentro do binário instalado, só apareceu sinal do registro de eventos do próprio Windows, sem sinal de envio direto pela rede. É indício, não prova.

**Requisito:** definir `ORT_DISABLE_TELEMETRY=1` antes de qualquer carga e chamar `ort.disable_telemetry_events()` antes da primeira sessão, nos dois motores. Teste automatizado para as duas coisas e captura de rede no QA. A correção também serve ao app atual e saiu desta onda: está na [#157](https://github.com/afcc2000/cras-atas/issues/157). Na retomada, conferir se ela já cobre este requisito.

### D8. Origem, licença e hash de cada componente

**Dentro do instalador (montado no build):**

| Componente | Origem | Licença | Conferência |
| --- | --- | --- | --- |
| Python 3.12.16, `20261215`, `x86_64-pc-windows-msvc-install_only_stripped` | GitHub Releases, `astral-sh/python-build-standalone` | PSF e [licenças dos componentes](https://gregoryszorc.com/docs/python-build-standalone/main/running.html) | `51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da` |
| 42 pacotes Python | PyPI | De cada pacote, reunidas em `NOTICE` | SHA-256 de `uv.lock`, com `--require-hashes` e só binários prontos |
| `msvcp140.dll`, `msvcp140_1.dll` | Visual Studio da máquina de build | Termos do Visual Studio | Assinatura da Microsoft válida e hash registrado no build |
| `cras_atas`, `frontend/` | Este repositório | Repositório sem `LICENSE` hoje | Commit do build |

**Só na máquina de build:**

| Ferramenta | Conferência |
| --- | --- |
| Inno Setup 7.1.1 x64 | `8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0` |
| `uv` 0.14.0, ZIP x64 ([Apache-2.0 ou MIT](https://docs.astral.sh/uv/reference/policies/license/)) | `4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f` |

**Baixado no primeiro uso:**

| Arquivo | Origem | Licença | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| Whisper small, `model.bin` | Hugging Face, `Systran/faster-whisper-small` @ `536b0662742c02347bc0e980a01041f333bce120` | MIT | 483.546.902 | `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671` |
| `config.json` | Idem | MIT | 2.370 | `b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828` |
| `tokenizer.json` | Idem | MIT | 2.203.239 | `fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab` |
| `vocabulary.txt` | Idem | MIT | 459.861 | `34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913` |
| Segmentação de vozes (`.tar.bz2`) | GitHub Releases, `k2-fsa/sherpa-onnx` | MIT (arquivo `LICENSE` do pacote) | 6.958.444 | `24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488` |
| TitaNet small (`.onnx`) | GitHub Releases, `k2-fsa/sherpa-onnx` | [Licença do NeMo](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/nemo/models/titanet_small), hoje Apache-2.0 | 40.257.283 | `ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e` |
| FFmpeg (wheel `imageio-ffmpeg` 0.8.2) | PyPI | GPLv3 no executável | 38.893.844 | `c5d528e1daa9c17c71d7a600c31e1a0983ca739a20dd014159b2b7431b0b1ea7` |

Total: **572.321.943 bytes**. Da segmentação só entra em uso `model.int8.onnx` (`d582f4b4c6b48205de7e0643c57df0df5615a3c176189be3fc461e9d18827b5d`). Do wheel, só o executável (`3256173f3f8bffd7df12227c68adf68025edb1832273a9530688a7bb1ed8edec`). A extração lê apenas esses nomes exatos, o que impede arquivo fora da pasta.

### D9. Smart App Control e assinatura (decisão de `@afcc2000`)

**O que cada proteção faz com o instalador sem assinatura:**

| Situação do PC | Resultado | CA-27.1.1 |
| --- | --- | --- |
| Smart App Control **ligado** | Bloqueia, [sem exceção por app](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003) | **Não cumpre** |
| Em **avaliação** (como um Windows recém-instalado começa) | Só observa, mas o Windows pode ligar a proteção depois | Possível, com aviso do SmartScreen |
| **Desligado** | [SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) avisa; "Mais informações" e "Executar assim mesmo" | Possível, com aviso |

- *Documentado:* código "unknown, unsigned" é [bloqueado por padrão](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview).
- *Medido:* um `.exe` novo e sem assinatura foi bloqueado no PC com a proteção ligada (evento 3077). Os componentes do ambiente pronto carregaram, porque já têm reputação. Reputação pode mudar a cada versão.
- Quantos PCs do público têm a proteção ligada: não sabemos.
- **Descartado por segurança:** pedir para desligar a proteção; entregar ZIP, script ou atalho para escapar da checagem.

**Opções** (preços em dólar publicados pela [Microsoft](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options), lidos em 24/12/2026; não são cotação):

| Opção | Custo | Com a proteção ligada | O que pesa |
| --- | --- | --- | --- |
| **A. Seguir sem assinatura** | US$ 0 | Bloqueado | Exclui parte do público, sem saída para a pessoa |
| **B. Certificado OV** | US$ 150 a 300 por ano, mais a guarda da chave | Deve funcionar, a testar | Chave em [módulo de hardware ou nuvem](https://cabforum.org/working-groups/code-signing/requirements/); validade máxima de 460 dias; SmartScreen pode avisar até ganhar reputação |
| **C. Microsoft Store (MSIX)** | [Conta sem taxa](https://learn.microsoft.com/en-us/windows/apps/publish/partner-center/open-a-developer-account); a loja assina | Deve funcionar, a testar | Loja está fora do escopo do intent; muda o local dos dados e refaz o empacotamento |
| **D. SignPath Foundation** | US$ 0 | Deve funcionar, a testar | Exige [licença open source](https://signpath.org/terms.html) no repositório e aprovação; o nome exibido seria "SignPath Foundation" |
| **E. Azure Artifact Signing** | Cerca de US$ 9,99 por mês | Deve funcionar, a testar | [Brasil não está na lista de países](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart) hoje |

Em B, D e E é preciso assinar o instalador, o desinstalador e os binários sem assinatura do pacote. No protótipo eram 104 arquivos. Um especialista da Microsoft, em blog pessoal, avisa que [assinar só o instalador não basta](https://textslashplain.com/2026/04/28/smart-app-control/).

**Recomendação:** construir a onda sem assinatura, como já decidido, e testar em PCs onde a proteção já esteja desligada ou em avaliação. Antes da distribuição pública, contratar **B**. O build nasce com um passo de assinatura desligado, para B entrar sem redesenho.

**Efeito no aceite:** sem assinatura, CA-27.1.1 só pode ser declarado cumprido "com o Smart App Control desligado ou em avaliação". Essa ressalva está **pendente**: `@afcc2000` não a aprovou nem recusou, e ela volta a ele na retomada.

### D10. Atualização, convivência e remoção

- **Atualização:** o instalador novo pede ao app para encerrar. Se houver reunião em processamento, avisa e espera a escolha. Depois troca a pasta do programa. Na primeira abertura, o app copia o banco antes de qualquer migração e guarda uma cópia. Sem busca automática por versão nova.
- **Voltar de versão:** reinstalar a anterior. As migrações do banco são só de acréscimo.
- **Com ambiente de desenvolvimento no mesmo PC:** porta, dados e programa separados; só o cache de modelos é comum. As atas de `.\data\` não aparecem no app instalado, e o guia diz isso.
- **Cache parcial:** `.part` antigos dos scripts são ignorados, não apagados.
- **Remoção:** duas perguntas separadas, com "manter" como padrão: atas e áudios; modelos (avisa que outro uso no mesmo PC pode precisar deles). Em remoção silenciosa, mantém tudo.

### D11. Onde testar o PC limpo

| Ambiente | Serve para | Não serve para | Depende de `@afcc2000` |
| --- | --- | --- | --- |
| **1. Windows Sandbox** | Instalar do zero, DLLs, fluxo completo, remoção | Provar Smart App Control, até verificar o estado lá dentro | Sim: [ligar o recurso](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install) pede administrador e talvez reinício |
| **2. PC ou VM com Windows 11 recém-instalado** | Tudo, inclusive CA-27.4.4 e a medição oficial | | Sim: indicar um PC, ou aceitar VM com a [avaliação de 90 dias](https://www.microsoft.com/en-us/evalcenter/evaluate-windows-11-enterprise), que pede cadastro |
| **3. PC de desenvolvimento** | Repetir o bloqueio com o instalador real | Contar como PC limpo | Não |
| **4. Runner do GitHub** | Montar o instalador e testar instalação silenciosa | SmartScreen e Smart App Control (é Windows Server) | Não: workflow já autorizado, a criar na retomada |

**Recomendação:** 1 para o dia a dia e 2 para o aceite. O teste registra o estado da proteção com `citool.exe -lp` e os eventos 3076 e 3077, como na [documentação](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/test-your-app-with-smart-app-control), sem mudar configuração de segurança do PC de ninguém.

### D12. Medição

Registro em `Docs/avaliacoes/primeiro-uso/`. Uma pessoa cronometra o total, do duplo clique à ata pronta; o log local dá as fases por `duration_ms`. O registro traz data, processador, memória, tipo de disco, velocidade da rede, bytes baixados e fases. Não traz nome de usuário, do PC, da rede ou caminho.

Duas execuções: normal e com a rede cortada perto da metade do `model.bin`. A comparação com o baseline da #27 diz que aquele teste usou outro modelo (`tiny`) e não incluía o ambiente.

## Decisões e alternativas descartadas

| # | Decisão | Alternativa descartada e motivo |
| --- | --- | --- |
| 1 | **Inno Setup, por usuário** | **WiX/MSI:** mais complexo e voltado a implantação por administrador. **NSIS:** mais script próprio para o mesmo resultado. **MSIX:** exige assinatura e muda o local dos dados. **PyInstaller:** cria executável novo, sem reputação, bloqueado como o instalador |
| 2 | **Sem elevação** | **Por máquina:** pede administrador, que a pessoa pode não ter, sem ganho para um usuário |
| 3 | **Ambiente pronto no instalador** | **Rodar `uv` no PC:** depende de rede, a retomada dele não é documentada e cria executáveis que o Smart App Control bloqueia. **Python do python.org ou *embeddable*:** o primeiro mexe no sistema; o segundo não dá suporte a `pip` |
| 4 | **FFmpeg baixado à parte** | **Embutir:** obriga a publicar o código-fonte GPL correspondente. **Trocar por build LGPL:** novo binário para validar, sem necessidade agora |
| 5 | **Processo com ícone** | **Serviço do Windows:** pede administrador. **Agendador de Tarefas:** deixa o app ligado sem a pessoa pedir. **Sem ícone:** ninguém saberia encerrar. **Biblioteca de bandeja:** dependência nova para duas opções de menu |
| 6 | **Porta 8421 com reservas** | **Reusar 8420:** choca com o desenvolvimento. **Porta sorteada:** perde as preferências do navegador a cada abertura |
| 7 | **Downloader próprio, com manifesto** | **Biblioteca do Hugging Face:** retoma, mas não confere o hash do projeto nem alimenta a tela, e não cobre as outras origens. **Download pelo Inno:** retomada não documentada e sem reparo depois. **BITS:** mais uma API do Windows para um ganho que `Range` já dá |
| 8 | **Baixar modelos no app** | **Instalador com tudo:** passaria de 600 MB e recomeçaria do zero a cada queda ou versão |
| 9 | **Página de preparo separada** | **Dentro de `index.html`/`app.js`:** conflita com duas frentes abertas |
| 10 | **Rotas próprias de preparo** | **Ampliar `/health`:** é público e consultado pelo celular; mudaria um contrato existente |

## Cobertura dos critérios de aceite

| CA | Requisito | Como verificar |
| --- | --- | --- |
| **CA-27.1.1** | RF-01, RF-02 | Pessoa não técnica, sozinha, em ambiente 2 e com áudio fictício; roteiro sem terminal. **Ressalva de D9 pendente** |
| **CA-27.1.2** | RF-02 | Ambiente 1, sem ferramentas; instalar com a rede desligada |
| **CA-27.1.3** | RF-05, RF-10 | Teste de API por estado; percurso no navegador até a ata; teclado e Narrador |
| **CA-27.1.4** | RF-03, RF-04, RF-14 | Teste de integração do launcher; nenhuma janela de console; fechar, abrir e comparar a ata |
| **CA-27.1.5** | RF-08, RF-13, RF-15, RF-18 | Hash de `.\data\` e do cache antes e depois de instalar, atualizar e remover; scripts atuais executados depois |
| **CA-27.1.6** | RF-01, RF-16 | Aceite feito no ambiente 2, sem empresa do piloto e sem suporte |
| **CA-27.2.1** | RF-06 | Servidor de teste que corta a conexão: bytes da segunda tentativa menores que o total; repetição com rede real |
| **CA-27.2.2** | RF-05, RF-12 | Teste estático dos termos proibidos em página, mensagens, instalador e ícone; revisão de texto |
| **CA-27.2.3** | RF-09 | Um teste por código de erro, com texto e botão; arquivo ausente leva ao preparo |
| **CA-27.2.4** | RF-07, RF-11, D7 | Corromper um byte: arquivo descartado, nunca aberto; testes da telemetria; captura de rede no QA |
| **CA-27.2.5** | RF-08 | Cache completo, parcial e no formato da biblioteca: zero bytes baixados do que já é válido |
| **CA-27.3.1** | RF-17, D12 | Registro versionado, execução completa em ambiente 2 |
| **CA-27.3.2** | RF-06, RF-17 | Mesmo registro, com corte de rede e bytes da continuação |
| **CA-27.3.3** | RF-17 | Revisão do registro e `verify-hygiene.ps1` |
| **CA-27.4.1** | D3, D4, D7 | Captura de rede: só as origens de D8, por HTTPS, nenhum envio com conteúdo |
| **CA-27.4.2** | RF-01, RF-16 | Instalar sem elevação; revisão do guia e das telas; `Host` e `Origin` estranhos recusados |
| **CA-27.4.3** | RF-06, RF-12, RF-18 | Testes no CI, `verify-hygiene.ps1`, `git diff --check`; pessoa não técnica repete o guia |
| **CA-27.4.4** | RF-16, D9, D11 | Instalador real no ambiente 2 com a proteção ligada; captura do bloqueio sem dado pessoal; decisão registrada |

## Ordem com as outras frentes

**Ordem atual, por decisão de `@afcc2000`:** `F2`, `Q2` e `M1` da #105 → `ajustes-avisos-ui` (#133, #147, #148) → `visual-liquid-glass` (#115) → #48 → `primeiro-uso`. A análise abaixo mostra só as dependências técnicas; com a onda no fim da fila, todas já estarão atendidas na retomada.

1. **Todo código espera a `F2` da #105**, como pede o intent.
2. **O sync com o `visual-liquid-glass` não é necessário para as partes sem tela.** A spec daquela frente declara backend, API, banco, autenticação e CSP sem mudança; ela só altera `frontend/` e testes de tela. Isto revisa a premissa reversível do intent.
3. **Podem começar logo depois da `F2`:** download e API de preparo; launcher e ícone; instalador e build; correção da telemetria (hoje na #157).
4. **Esperam `ajustes-avisos-ui` e o sync com o `visual-liquid-glass`:** `preparo.html`, texto de "recursos limitados" e `sw.js`.
5. **Por último:** guia, medição e aceite no PC limpo.

Antes da primeira fatia, a sandbox recebe a `F2` por merge de `sandbox/ata-ia-assinatura`, sem force-push.

## O que o G4 precisa no CI (não alterado aqui)

`.github/workflows/ci.yml` não roda para `sandbox/primeiro-uso`. São **duas linhas iguais**, uma em cada lista:

- `on.pull_request.branches`: depois da linha 8
- `on.push.branches`: depois da linha 13 do arquivo atual (14, já com a primeira)

```yaml
      - sandbox/primeiro-uso
```

O instalador precisa também de um **workflow novo e separado**, por exemplo `.github/workflows/installer.yml`: `windows-latest`, `permissions: contents: read`, sem secrets, ações presas por SHA, saída como artefato com o SHA-256. Não publica release.

**Situação em 24/12/2026:** o workflow separado está autorizado por `@afcc2000` e só será criado na retomada. As duas linhas do `ci.yml` não foram decididas.

## Não verificado e o teste que resolve

| O que falta provar | Teste |
| --- | --- |
| Bloqueio do instalador real em PC limpo | Ambiente 2, proteção ligada, evento 3077 (CA-27.4.4) |
| Desinstalador sem assinatura com a proteção ligada depois da instalação | Instalar em avaliação, repetir a remoção em PC com ela ligada |
| `msvcp140.dll` e `msvcp140_1.dll` em Windows limpo | Ambiente 1: abrir com e sem as cópias locais |
| Smart App Control dentro do Sandbox ou de VM | `citool.exe -lp` lá dentro, antes de confiar no resultado |
| Instalador assinado com OV aceito pela proteção | Só depois da compra; repetir CA-27.4.4 |
| Narrador e teclado no Inno Setup e no ícone | Roteiro manual no ambiente 1 |
| Tamanho final, tempo total e tempo até a página abrir | Build do G4 e medição de D12 |
| Antivírus de terceiros | Piloto; registrar o produto e a mensagem |
| Corte e continuação do `model.bin` inteiro, com rede real caindo | Segunda execução de D12 |
| Todos os binários da versão exata do pacote com a proteção ligada (o protótipo usou o Python 3.12.16 já instalado pelo `uv`) | Abrir o app do build final no ambiente 3 e procurar eventos 3077 |
| Nenhum envio do ONNX Runtime | Captura de rede numa transcrição completa, antes e depois de D7 |

## Pontos de atenção

1. **CA-27.1.1 contra "sem assinatura agora":** com o Smart App Control ligado, os dois não cabem juntos. Opções em D9. **Pendente** com `@afcc2000`.
2. **Repositório público sem `LICENSE`:** quem baixa o instalador não recebe permissão de uso clara. Também impede a opção D. Decisão de `@afcc2000` antes da distribuição pública.
3. **Atualizações sem assinatura:** cada versão é um arquivo novo, sem reputação. Um PC que instalou em avaliação pode ficar sem conseguir atualizar.
4. **DLLs da Microsoft:** a [página de download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) limita a redistribuição a usuários com licença do Visual Studio. Não sabemos se a licença do runner cobre este uso. Se o teste mostrar que o Windows limpo já as tem, saem do pacote. Se não, `@afcc2000` confirma a licença antes da distribuição pública. Quando forem embutidas, atualizá-las passa a ser nossa tarefa.
5. **Privacidade documentada e código divergem** na telemetria (D7). Vale para o app atual; correção na #157.
6. **ADR-0002 diz que o modelo `small` tem cerca de 244 MB.** O download fixado tem 486 MB. A ADR aceita não foi editada; vale o número desta spec.
7. **Celular:** o app instalado só atende o próprio PC. O pareamento atual continua pelo caminho de desenvolvimento. O guia precisa dizer isso, para ninguém esperar o celular depois de instalar.
8. **Outra conta do Windows no mesmo PC** pode alcançar o endereço local enquanto o app estiver aberto. Uso multiusuário está fora do escopo; o guia recomenda encerrar o app em PC compartilhado.
9. **Reputação e origens externas:** GitHub, Hugging Face ou PyPI podem sair do ar ou remover um arquivo. O hash protege contra troca, não contra ausência. Não há espelho nesta onda.
10. **CI desligado nesta sandbox:** nenhuma fatia de código deve ser mergeada antes das linhas acima.

## Perguntas abertas do intent

| # | Pergunta | Situação |
| --- | --- | --- |
| 1 | Tecnologia, escopo e elevação | **Respondida:** D1, ADR-0015 |
| 2 | `uv`, Python, dependências, reparo e sem internet | **Respondida:** D2. Instalar funciona sem internet; o preparo precisa dela uma vez |
| 3 | Servidor sem janela, segurança, atualização e encerramento | **Respondida:** D3, D10, ADR-0016 |
| 4 | Progresso, retomada e SHA-256 | **Respondida:** D4, ADR-0017 |
| 5 | PWA atual e novo visual | **Respondida:** D6 e "Ordem com as outras frentes" |
| 6 | Onde aparece "faltam modelos" e quais mensagens mudam | **Respondida:** D5 e D6 |
| 7 | Aviso do Windows, teste e devolução da decisão | **Respondida em parte:** D9 e D11. Teste no G4; assinatura **carregada adiante** para `@afcc2000` |
| 8 | Medição sem telemetria | **Respondida:** D12 |
| 9 | Instalação de desenvolvimento, cache parcial, atualização e remoção | **Respondida:** D10 |

Do "O que não foi confirmado" do intent: a biblioteca do Hugging Face **já retoma** downloads internamente, mas sem o hash do projeto nem progresso na tela. `winget` deixa de importar, porque o app instalado não o usa.

## Risco

**Alto (`risk:high`).** O instalador põe código no PC de pessoas não técnicas, baixa binários de terceiros, passa a guardar atas em local novo, copia e atualiza banco com dado pessoal e depende de uma decisão externa para chegar a parte do público. Reduzem o risco: sem elevação, hash fixo, loopback e nada apagado por padrão.

## Esforço

**5** (era `3 (est.)`). `WSJF = (5 + 4 + 3) / 5 = 2,40` (era 4,00).

- O número anterior não contava build do ambiente, launcher com ícone, atualização e remoção, nem testes fora do CI comum.
- São quatro superfícies novas, todas no caminho do aceite: instalador, launcher, downloader com API e página.
- Valor, urgência e redução de risco não mudaram. A ordem de execução é decisão de `@afcc2000`, não do WSJF: a onda foi para o fim do backlog.
