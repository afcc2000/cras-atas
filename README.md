# Cras Atas

Aplicativo local para transcrever reuniões presenciais em português brasileiro, separar falantes e preparar atas editáveis. O padrão é processar os dados no próprio computador, sem GPU NVIDIA, CUDA ou conta de nuvem, e sem telemetria própria; a biblioteca ONNX Runtime, da Microsoft, tem telemetria que o app desativa só em parte ([detalhes](Docs/PRIVACY.md#telemetria-do-onnx-runtime)). A [ata com IA](#ata-com-ia-opcional), pelo Claude ou pelo ChatGPT, é opcional e vem desligada; ligada, ela envia o texto da reunião para fora do PC.

> **Estado do projeto:** MVP em desenvolvimento. Alguns fluxos de interface e publicação como aplicativo ainda dependem de etapas posteriores. Não use gravações reais até revisar a tela de consentimento, os controles de acesso e a política de privacidade da versão que pretende executar.

## Requisitos

- Windows 11 de 64 bits e Windows PowerShell 5.1.
- Git para obter o código.
- Conexão com a internet durante a primeira instalação, para baixar `uv`, dependências Python e modelos públicos.
- Espaço livre em disco para dependências, modelos e dados locais. O uso de RAM e o tempo de processamento dependem do modelo e da duração do áudio.
- Microfone para gravar pelo navegador, ou um arquivo de áudio compatível para importar.
- **Não é necessário** instalar Python, Node.js, Docker, FFmpeg ou CUDA manualmente. Não é necessária GPU NVIDIA; o pipeline de transcrição usa CPU.
- Para abrir no celular com gravação pelo navegador, use o modo HTTPS via Tailscale descrito abaixo. O app Tailscale precisa estar conectado no computador e no celular.

## Instalação no Windows 11

Abra PowerShell na pasta do repositório e execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1
```

O bootstrap instala ou localiza `uv` no escopo do usuário, prepara Python 3.12 e sincroniza as dependências travadas em `uv.lock`. Por padrão, também baixa os modelos de diarização e o modelo de transcrição `small`. O `uv` e o cache de pacotes ficam compartilhados entre worktrees; não é necessário instalar Python globalmente.

Para configurar apenas o ambiente, sem baixar os modelos ainda:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels
```

Baixe os modelos depois, quando houver conexão e espaço disponíveis:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1
```

Os modelos são guardados no cache compartilhado `%LOCALAPPDATA%\cras-atas\models`; os arquivos de reunião ficam separados em `.\data\` dentro da pasta do projeto. Para escolher um modelo menor para testes, use `-WhisperModel tiny`.

## Motor ASR alternativo: Cohere Transcribe 2 Nano (450M)

O motor padrão continua sendo `faster-whisper` em CPU. Ele não baixa o modelo Cohere. Como alternativa local, o projeto oferece o Cohere Transcribe 2 Nano (450M), distribuído sob Apache 2.0 e executado por ONNX Runtime com CPU e NumPy. Não requer GPU NVIDIA, CUDA, `PyAV`, `torch` ou `HF_TOKEN`. O export ONNX usado pelo projeto vem do repositório comunitário `whisperian/cohere-transcribe-2.0-nano-onnx`, fixado no commit imutável `0f160e8363f4febc59b4d8524a12239995f25b5f` e verificado por SHA-256; não é um pacote publicado pela organização Cohere.

> **Disponibilidade por fatia:** este suporte é entregue em etapas. A configuração e os comandos abaixo ficam disponíveis depois que as fatias que implementam o downloader e o motor forem integradas. Até lá, mantenha `faster-whisper` como motor.

Para selecionar Cohere como padrão do servidor, configure estas opções no arquivo `.env` local:

```dotenv
CRAS_ASR_PROVIDER=cohere_transcribe
CRAS_COHERE_TRANSCRIPT_MODE=verbatim
CRAS_COHERE_AUTO_DOWNLOAD=true
```

`CRAS_COHERE_TRANSCRIPT_MODE` aceita `verbatim` (preserva a fala de forma literal, padrão recomendado para atas) ou `clean` (saída mais normalizada). `CRAS_COHERE_AUTO_DOWNLOAD=true` permite baixar os pesos na primeira solicitação desse motor. Com `false`, prepare o cache antes; a transcrição continua local. Na PWA, **Opções avançadas de transcrição** > **Modo de transcrição** começa no padrão do servidor e permite escolher outro motor só para aquela reunião, ao importar ou gravar.

### Baixar o modelo antecipadamente

O download é opcional para quem usa apenas `faster-whisper`. Para preparar Cohere manualmente:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -IncludeCohere
```

São aproximadamente 340 MB transferidos (cerca de 546 MB após restauração), guardados em `%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano`, fora do repositório. O script valida SHA-256 dos arquivos e dos pesos restaurados. Após o cache estar completo, a inferência Cohere roda em CPU sem acesso à rede.

### Teste `ml_e2e` dos dois motores

O teste de integração usa áudio sintético PT-BR e valida tanto o motor Cohere em cache/offline quanto o `faster-whisper`. A preparação pode baixar modelos e o teste consome CPU:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny -IncludeCohere
$env:CRAS_TEST_WHISPER_MODEL = "tiny"
uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v
```

Se o download, a verificação de integridade ou a inferência Cohere falhar, o áudio original é preservado. Reprocesse a reunião com `faster-whisper`, o motor padrão, sem precisar importar o arquivo novamente.

### Windows Smart App Control e FFmpeg

O decoder de áudio usa `imageio-ffmpeg`, incluído como dependência do projeto. Ele fornece o binário FFmpeg do pacote Python; não instale `PyAV` nem é necessário adicionar `ffmpeg.exe` ao `PATH`. Essa escolha evita o problema conhecido de carregamento do `PyAV` em hosts com Windows Smart App Control ativo.

Se a política do computador bloquear o binário empacotado, o operador pode apontar para uma instalação local de FFmpeg confiável, sem alterar o código:

```powershell
$env:IMAGEIO_FFMPEG_EXE = "C:\caminho\aprovado\ffmpeg.exe"
```

O override vale para a sessão atual do PowerShell. Use somente um executável obtido de uma fonte confiável e conforme as políticas da máquina.

## Iniciar e acessar

Para o passo a passo completo de acesso no celular, incluindo pareamento, instalação e solução de problemas, consulte o [Guia: Como rodar e acessar do celular](Docs/ACESSO-MOBILE.md).

### No próprio computador

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1
```

Mantenha essa janela aberta enquanto usar o app. No mesmo computador, abra `http://127.0.0.1:8420/`. O backend escuta em loopback por padrão e não fica acessível aos demais dispositivos da rede.

### Celular com HTTPS via Tailscale Serve

Para usar gravação pelo navegador móvel, inicie o app com:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeTailscale
```

O script mantém o backend em loopback e configura Tailscale Serve para oferecer HTTPS somente aos dispositivos conectados à sua tailnet privada. O computador e o celular precisam estar conectados ao Tailscale; a opção de certificados HTTPS da tailnet também precisa estar habilitada. Abra no celular a URL HTTPS exibida pelo script.

O modo de exposição exige pareamento. O script cria ou reutiliza `CRAS_ACCESS_TOKEN` em `.env` local, arquivo ignorado pelo Git, e mostra o código no terminal para parear o celular. Trate-o como senha: não o publique, não o inclua em capturas de tela e não o envie a terceiros. As rotas da API exigem autenticação quando o token está configurado.

`Ctrl+C` para o servidor, mas não remove uma publicação do Tailscale Serve já configurada; ela continua ativa após reiniciar o PC. Se você voltar a iniciar o servidor na porta encaminhada, inclusive pelo modo padrão, ele poderá ser acessado pela tailnet e continuará exigindo pareamento. Se você não quiser mais permitir esse acesso, pare o servidor e remova o caminho HTTPS deste app:

```powershell
tailscale serve --https=443 --set-path=/ off
```

Esse comando remove somente o caminho `/` da porta HTTPS 443, usado pelo Cras Atas. Outros caminhos publicados nessa porta e as configurações de outras portas permanecem ativos.

### Alternativa: rede Wi-Fi local (`-ExposeLan`)

Se Tailscale não estiver disponível, inicie na interface de rede local:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeLan
```

O script lista endereços IPv4 ativos e exibe QR codes. `-ExposeLan` equivale a `-BindHost 0.0.0.0`; a forma antiga continua disponível. O modo LAN usa HTTP sem criptografia e não habilita gravação pelo microfone do navegador móvel. Use apenas em uma rede confiável e importe um arquivo gravado no celular. Não encaminhe a porta no roteador nem exponha o serviço à internet pública.

### CORS para uma origem diferente (opcional)

Por padrão, `CRAS_CORS_ORIGINS` fica vazio e CORS permanece desligado. Só configure quando a página do app e a API precisarem estar em origens diferentes: informe origens `http(s)://host[:porta]` exatas, separadas por vírgula, sem caminho ou curinga (`*`). Origens inválidas ou curinga impedem a inicialização. CORS não substitui autenticação. Para o uso normal no celular, prefira abrir diretamente a URL HTTPS do Tailscale, na mesma origem.

Configure a variável no `.env` local, substituindo `app.example` pela origem HTTPS exata da página do app:

```dotenv
CRAS_CORS_ORIGINS=https://app.example
```

Veja a [Política de privacidade](Docs/PRIVACY.md) para detalhes sobre o ticket de pareamento, CORS e dados guardados no navegador.

## Ata com IA (opcional)

Se você quiser, a ata pode ser escrita pelo Claude ou pelo ChatGPT, com a sua própria conta. O envio é opcional e vem desligado. Sem IA conectada, as reuniões ficam só com a transcrição, sem ata. No ChatGPT, o app inicia o login por código e não guarda token; no Claude, a entrada é pelo programa oficial, no terminal do PC (ou pelo app, com `CRAS_AI_CLAUDE_LOGIN=true`, desligado por padrão e não testado com conta real — risco: a Anthropic não permite e a conta pode ser bloqueada).

Em 23 de dezembro de 2026, Claude e ChatGPT ainda não foram avaliados. Na aba "Ajustes" eles aparecem como "Ainda não disponível" e não há promessa de que serão liberados.

- **O que é enviado:** o texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a Anthropic (Claude) ou para a OpenAI (ChatGPT).
- **Áudio:** O áudio nunca sai do PC.
- **Conta:** Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar este uso.
- **Como desligar:** toque em "Desligar" na aba "Ajustes", no PC ou em um celular pareado.
- **Celular pareado:** o controle vem ligado; pelo endereço HTTPS do PC, o celular pareado também verifica, liga e testa. Com `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e o app reiniciado, o celular pareado só vê, gera atas e desliga.
- **Depois de desligar:** Desligar não recolhe o que já foi enviado.

### Teste experimental

O dono do PC pode liberar o Claude e o ChatGPT só para teste, com reuniões fictícias. É uma escolha feita no próprio PC, não uma aprovação, e vem desligada.

- **Rótulo:** a tela mostra "Em teste — qualidade não avaliada" no cartão do provedor, no aviso ao ligar, na linha de envio, nas confirmações e na ata.
- **Como liberar:** `CRAS_AI_EXPERIMENTAL=true` no `.env` do PC, e reiniciar o app. Depois disso, ainda é preciso ligar o provedor na aba "Ajustes".
- **Versões aceitas:** exatamente Claude Code `2.1.332` e Codex CLI `0.180.0`. Outra versão fica bloqueada.
- **Como desligar:** toque em "Desligar", ou volte para `CRAS_AI_EXPERIMENTAL=false` e reinicie o app.
- **Estado oficial:** `ready` continua exigindo a avaliação completa (D9).

Passo a passo, limites e roteiro de avaliação: [Ata com IA](Docs/ATA-COM-IA.md).

## Testes e verificações

Execute os comandos na raiz do repositório. O bootstrap deve ter sido concluído primeiro.

```powershell
uv run ruff check backend tests
uv run pytest tests/unit -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

O teste real do pipeline de reconhecimento e diarização baixa os modelos necessários e usa áudio sintético:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny
$env:CRAS_TEST_WHISPER_MODEL = "tiny"
uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v
```

O teste `ml_e2e` pode demorar e consome CPU. As verificações não devem ser executadas com gravações reais nos fixtures. `verify-hygiene.ps1` audita arquivos versionados e padrões de segredos, dados privados e rede interna.

## Dados, privacidade e exclusão

Áudios, banco SQLite, transcrições, atas e logs de execução pertencem à instância local e ficam em `.\data\`, ignorada pelo Git. Não adicione esses arquivos a commits. O Service Worker deve armazenar somente os arquivos estáticos do app, nunca respostas da API ou reuniões.

Antes de iniciar uma gravação, informe os participantes e obtenha confirmação explícita conforme `RF-01`. Sem IA conectada, o app faz apenas a transcrição, sem gerar ata (e falha da IA não gera ata de reserva; atas antigas continuam salvas). O texto da reunião só sai do computador se alguém ligar a [ata com IA](#ata-com-ia-opcional) ou configurar um provedor LLM externo. Esse provedor só pode ser habilitado por configuração explícita, incluindo `CRAS_ALLOW_EXTERNAL_LLM=true`; nesse caso, conteúdo textual necessário à geração da ata pode sair do computador para o provedor configurado. Consulte [`Docs/PRIVACY.md`](Docs/PRIVACY.md) antes de usar dados pessoais.

Para excluir uma reunião pelo app, use a ação de exclusão e confirme (`RF-10`). Ela remove o áudio gerenciado e registros relacionados do SQLite, que é configurado com `secure_delete=ON`. Isso não substitui a exclusão de cópias que o usuário tenha exportado, backups do Windows ou arquivos fora da pasta de dados do aplicativo, e não apaga o texto que já foi enviado à IA.

## Rollback e remoção local

1. Pare o servidor com `Ctrl+C`.
2. Se Tailscale Serve foi habilitado, remova o caminho HTTPS do Cras Atas:

   ```powershell
   tailscale serve --https=443 --set-path=/ off
   ```

   Esse comando remove somente o caminho `/` da porta HTTPS 443, usado pelo Cras Atas. Outros caminhos publicados nessa porta e as configurações de outras portas permanecem ativos.

3. Para remover os dados, ambiente virtual, ferramentas locais e configuração do projeto (operação irreversível para os dados em `.\data\`), execute na raiz:

   ```powershell
   Remove-Item -Recurse -Force -ErrorAction SilentlyContinue .\data, .\.venv, .\.tools, .\.env
   ```

4. Opcionalmente, remova também o cache compartilhado de modelos e a cópia portátil de `uv`:

   ```powershell
   Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$env:LOCALAPPDATA\cras-atas"
   ```

O passo 4 afeta outras cópias locais do Cras Atas que compartilham esse cache. Não o execute se quiser preservar os modelos ou o `uv` portátil.

## Próximas referências

- [Plano da feature](intent/mvp-cras-atas/plan.md)
- [Especificação](intent/mvp-cras-atas/spec.md)
- [Política de privacidade e resumo Data Safety](Docs/PRIVACY.md)
- [Ata com IA: guia de uso e roteiro de avaliação](Docs/ATA-COM-IA.md)
- [Decisões de arquitetura](Docs/adr/)
