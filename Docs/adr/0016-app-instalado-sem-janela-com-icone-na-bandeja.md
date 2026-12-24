# ADR-0016: App instalado sem janela, com ícone na bandeja

- **Status:** Proposto, adiado em 24/12/2026 com a onda `primeiro-uso` ([decisão](https://github.com/afcc2000/cras-atas/issues/154#issuecomment-8031764367)); rever na retomada
- **Data:** 2026-12-24
- **Contexto:** `intent/primeiro-uso/spec.md` · Issue [#154](https://github.com/afcc2000/cras-atas/issues/154) · Mantém a ADR-0001

## Contexto

O app é um servidor local com página no navegador. Hoje ele vive numa janela do PowerShell. Sem essa janela, a pessoa precisa de outro jeito de abrir, saber que está ligado e encerrar.

## Decisão

1. O atalho inicia **um processo `pythonw.exe`**: Uvicorn em uma thread e ícone de bandeja na principal, pela API do Windows com `ctypes`.
2. O ícone tem **Abrir** e **Encerrar**. Com reunião em processamento, encerrar pede confirmação.
3. **Instância única** por mutex do usuário. Novo clique abre a página da instância existente.
4. **Porta 8421**, com reservas 8431 e 8441. A escolhida é guardada. O desenvolvimento continua em 8420.
5. **Só loopback.** O app instalado recusa `Host` fora de `127.0.0.1` e `localhost` na própria porta. As rotas de preparo exigem chamada direta do PC.
6. Configuração por valores explícitos, sem `.env`. Dados em `%LOCALAPPDATA%\cras-atas\data`.
7. Log só em arquivo, sem a configuração padrão do Uvicorn, que falha sem console.
8. Não inicia com o Windows.
9. O instalador pede o encerramento por um sinal local antes de atualizar ou remover.

## Alternativas descartadas

1. **Serviço do Windows:** pede administrador e roda fora da sessão da pessoa.
2. **Agendador de Tarefas ou início automático:** liga o app sem pedido e esconde o estado.
3. **Janela nativa com navegador embutido:** dependência e superfície novas; o app já é uma PWA.
4. **Janela em Tk:** já vem no Python, mas ocupa a barra de tarefas e o acesso por leitor de tela é incerto.
5. **Biblioteca de bandeja:** dependência nova para um menu de dois itens.
6. **Encerrar só pela página:** se a página não abrir, não há como encerrar.
7. **Porta aleatória:** muda a origem do navegador e perde preferências locais.

## Consequências

- **Positivas:** sem administrador, sem dependência nova, encerramento visível.
- **Negativas:** código específico de Windows para manter e testar. Um erro antes de o servidor subir precisa de caixa de mensagem, porque não há console.
- O app instalado não atende o celular nesta onda.
- Outra conta do mesmo PC pode alcançar o endereço local com o app aberto. Risco registrado na spec.
