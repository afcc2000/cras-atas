# Especificação Técnica (G2): Ajustes de avisos e texto da UI (`ajustes-avisos-ui`)

- **Issue viva:** [#161](https://github.com/afcc2000/cras-atas/issues/161) (`Refs #133, #147, #148, #105, #115`)
- **Intent aprovado (G1):** [`intent.md`](intent.md), PR #162, merge `7f52dab9`
- **Base dos documentos:** `sandbox/ajustes-avisos-ui` @ `7f52dab9e47eb0f219d3145ffd707da5f399177e`
- **Código lido:** o da `F2`, PR [#159](https://github.com/afcc2000/cras-atas/pull/159) @ `192ebe3f8b91a1d5c4dd64d695d86012c8ba128b`, ainda não mergeado. As linhas citadas são dele e serão reconferidas no G3 final
- **ADRs novos:** nenhum · **Data:** 2026-12-24 · **Autor:** Arquiteto (G2)

> **Resumo**
>
> 1. Resultado negativo de um pedido da reunião A, com A fora da tela, vira um aviso que **diz o nome da A**. Nunca abre diálogo nem mexe na reunião aberta.
> 2. Se já há um diálogo aberto, o aviso **espera ele fechar** e aparece no lugar de sempre, no topo da página.
> 3. "Já está pareado" só aparece quando **o servidor confirma** a sessão naquele momento.
> 4. Os textos da #148 são os do intent, sem mudança. A frase do CA-148.4 foi conferida no pacote instalado e é verdadeira.
> 5. Cache do Service Worker: **`v10`**. Uma fatia de código, sem backend e sem dependência nova.

## Requisitos funcionais

| RF | Requisito | Intent |
| --- | --- | --- |
| **RF-01** | Resultado negativo de "Reprocessar reunião" ou "Gerar ata novamente" da reunião A, com A fora da tela, mostra aviso que nomeia A. A tela, a rota e o editor da reunião aberta não mudam, e nenhum diálogo se abre. | CA-133.1 |
| **RF-02** | O `409 minutes_edited` de A com A fora da tela segue o RF-01. O app não envia `force`. | CA-133.2 |
| **RF-03** | O `409 minutes_edited` com qualquer diálogo já aberto não fecha, não troca e não confirma esse diálogo, e não envia `force`. O aviso aparece quando o diálogo fechar. | CA-133.3 |
| **RF-04** | Os resultados que a `F2` hoje descarta em silêncio com A fora da tela (`kept` e queda de conexão) também seguem o RF-01. | CA-133.1 |
| **RF-05** | Sucesso, plano B (`fallback`), textos com A na tela e edição da A ficam como na `F2`. | CA-133.4 |
| **RF-06** | "Este aparelho já está pareado com o PC." só aparece se o servidor respondeu com sucesso à conferência da sessão naquele momento. Sem essa resposta, o aviso do link continua na tela. | CA-147.1, CA-147.2 |
| **RF-07** | Textos exatos na `meta description`, no `README.md` e em dois pontos do `Docs/PRIVACY.md`. | CA-148.1 a CA-148.6 |

## Requisitos não funcionais

- **Segurança e LGPD:** nenhum dado, rota, permissão ou contrato muda. O nome da reunião aparece só na tela do aparelho que fez o pedido, por `textContent`; não vai para log nem para armazenamento.
- **Acessibilidade:** o aviso usa o `role="alert"` que já existe e só é escrito quando a página não está inerte, para o leitor de tela anunciar.
- **Desempenho e observabilidade:** sem requisição nova e sem evento novo.
- **Compatibilidade:** sem dependência nova. O título tem até 200 caracteres e não pode criar rolagem lateral em 320 px.

## Design

### D1. Aviso com a reunião certa (#133)

`T` é o título da reunião do pedido entre aspas curvas, como no diálogo de excluir: `“Reunião fictícia”`, ou `“Reunião sem título”` sem título. O app guarda o título **antes** de enviar o pedido.

"Fora da tela" é qualquer tela que não seja a da reunião A: outra reunião, Histórico, Gravar, Ajustes ou Privacidade.

| # | Resultado do pedido de A, com A fora da tela | Texto exato |
| --- | --- | --- |
| N1 | Gerar: `409 minutes_edited` | A ata da reunião T não foi trocada: ela foi editada em outro aparelho ou em outra aba. Se quiser trocar mesmo assim, peça de novo na tela dessa reunião. |
| N2 | Gerar: `409 already_processing` | A ata da reunião T não foi gerada: a reunião ainda está em processamento. |
| N3 | Gerar: `409 ai_busy` | A ata da reunião T não foi gerada: a IA já está em uso. Tente de novo em instantes. |
| N4 | Gerar: `409 minutes_changed` | A reunião T mudou enquanto a ata era gerada. Nada foi substituído. |
| N5 | Gerar: `outcome: "kept"` | *motivo da IA* A ata da reunião T ficou como está. |
| N6 | Gerar: queda de conexão | A conexão caiu. Não deu para saber se a ata da reunião T foi gerada. Abra essa reunião para conferir. |
| N7 | Gerar: qualquer outro erro | A ata da reunião T não foi gerada. *complemento* |
| N8 | Reprocessar: `409 already_processing` | A reunião T já está em processamento. |
| N9 | Reprocessar: queda de conexão | A conexão caiu. Não deu para saber se a reunião T foi reprocessada. Abra essa reunião para conferir. |
| N10 | Reprocessar: qualquer outro erro | A reunião T não foi reprocessada. *complemento* |

- **Motivo da IA (N5):** a frase que `aiFailureText` já monta, por exemplo "O Claude não respondeu: o limite de uso da conta foi atingido." Sem código de motivo, sai só a segunda frase.
- **Complemento (N7 e N10):** `401` e `429` usam a frase que o app já tem; `404` usa "Essa reunião não está mais no PC."; os demais, "Abra essa reunião e tente de novo." O texto cru do servidor não entra, porque pode dizer "esta reunião" e parecer falar da reunião aberta.
- **Plano B (`fallback`) com A fora da tela:** sem aviso. A ata nova foi feita e a tela de A já mostra de onde ela veio.
- **Queda de conexão ao gerar:** com A na tela, a espera de até 200 s da `F2` continua igual. Se a pessoa sair de A, a espera para e aparece o N6, em até 5 s.

**Duas bordas do mesmo defeito, na `F2`:**

1. `handleReprocess` lê `/health` e só depois abre o diálogo. Se a pessoa trocou de reunião nesse intervalo, o diálogo de A abriria sobre a B. Passa a conferir a reunião de novo depois da leitura e, se mudou, não abre nada nem envia (nenhum pedido foi feito, então não há aviso).
2. `handleRegenerate` lê `state.detail.minutes` depois do diálogo. Se a pessoa voltar no navegador com o diálogo aberto e confirmar, o código quebra sem aviso. A leitura passa para antes do diálogo.

### D2. Onde aparece o aviso com outro diálogo aberto (#133)

O aviso continua em `#app-alert`, no topo do conteúdo. Com um diálogo modal aberto, o resto da página fica inerte: um aviso escrito ali ficaria encoberto e o leitor de tela poderia não anunciá-lo.

**Regra:** se há qualquer `<dialog>` aberto (excluir, consentimento, pareamento, conexão, aviso da IA ou exemplo), o aviso novo espera o evento `close` desse diálogo e então aparece. Se outro abrir logo em seguida, espera de novo.

- Vale para os textos N1 a N10. Os avisos que já existem não mudam.
- O `409 minutes_edited` na própria A com um diálogo aberto usa o **mesmo N1**: ele serve com A na tela ou fora dela.
- Se a pessoa confirmar "Excluir definitivamente", a reunião é apagada, a tela muda e o aviso some junto, como todo aviso ao trocar de tela.

### D3. Pareamento com a rede caída (#147)

`ensurePaired` passa a devolver `true` só quando `GET /meetings` respondeu com sucesso; nos demais casos (rede caída, `401`, `5xx`, `/health` ainda não lido) devolve `false`. `pairWithTicket` usa essa resposta, e não `state.paired`, para limpar o aviso e anunciar.

| Situação ao abrir o link do QR | O que a pessoa vê |
| --- | --- |
| Rede caída, com ou sem sessão anterior | "Sem conexão com o PC local. Confira o servidor e a rede e leia o QR code de novo." Continua na tela; nada é anunciado |
| Link válido | "Aparelho pareado com o PC.", como hoje |
| Link vencido, sessão ainda válida | "Este aparelho já está pareado com o PC.", como hoje |
| Link vencido, sessão recusada (`401`) | "Link de pareamento expirado ou já usado. Gere um novo QR code no PC."; `state.paired` vira `false`, como hoje |

A queda de rede não zera `state.paired`: ela não prova que a sessão acabou.

### D4. Textos (#148)

Os textos exatos são os dos critérios CA-148.1, CA-148.3, CA-148.4 e CA-148.5 do [`intent.md`](intent.md); não são repetidos aqui para não haver duas fontes.

**CA-148.4, conferido:** no `onnxruntime` 1.32.0 do `uv.lock`, os binários instalados não têm nenhum nome do SDK 1DS nem do coletor, não importam biblioteca de rede do Windows e não têm a variável `ORT_DISABLE_TELEMETRY`, que segundo o documento da Microsoft só vale nas versões com 1DS. O que existe é o registro ETW. A frase fica como está no intent. O limite da prova (leitura dos arquivos, sem captura de rede) já está escrito no fim da mesma seção do `PRIVACY.md`.

A conclusão vale para essa versão. Um teste compara a versão citada no `PRIVACY.md` com a do `uv.lock` e falha se a biblioteca mudar sem nova conferência.

### D5. Cache

`frontend/sw.js` passa de `v9` (da `F2`) para **`cras-atas-shell-v10`**. Se o número tiver mudado quando a fatia abrir, vale o seguinte ao que estiver na sandbox; nunca se reusa um número.

## Critérios e testes que provam

`B` = navegador real com API simulada (`tests/integration/`), nos dois tamanhos de tela já usados. `U` = estático (`tests/unit/`), que roda também no CI. Todos com dados fictícios.

| Critério | Prova |
| --- | --- |
| CA-133.1 | `B`: A com pedido retido, B aberta com texto digitado no editor. Para N2 a N10: texto exato, editor da B aberto com o mesmo texto, rota da B, nenhum diálogo aberto |
| CA-133.2 | `B`: mesma cena com o `409 minutes_edited`: N1, só um pedido, sem `force` |
| CA-133.3 | `B`: "Excluir definitivamente" aberto e chega o `409`. O diálogo não muda; ao cancelar, aparece o N1; ao confirmar, sai um só `DELETE` e nenhum `force` |
| CA-133.4 | `B`: sucesso e `fallback` de A com B aberta não criam aviso; os testes de navegador da Onda 4 e da `F2` passam sem edição. `B`: as duas bordas do D1 |
| CA-147.1 | `B`: sessão válida, rede cortada, link aberto: aviso visível, "já está pareado" nunca escrito |
| CA-147.2 | `B`: as outras três linhas da tabela do D3 |
| CA-148.1, 148.2 | `U`: frase exata; ausência de "processamento no seu PC" |
| CA-148.3 | `U`: frase exata e link na linha 3; ausência de "conta de nuvem ou telemetria" |
| CA-148.4, 148.5 | `U`: frases exatas no lugar certo, título de destino do link existe, versão igual à do `uv.lock` |
| CA-148.6 | `U`: `test_ai_docs.py` e `test_onnx_telemetry.py` passam sem edição |

## Decisões e alternativas descartadas

| Decisão | Descartada | Motivo |
| --- | --- | --- |
| Aviso nomeado no lugar de sempre | Aviso flutuante ou botão "Abrir reunião" | É tela nova, e o visual (#115) redesenha esse ponto logo depois |
| Esperar o diálogo fechar | Escrever o aviso dentro do diálogo aberto | Mudaria seis diálogos e misturaria o pedido de A com a pergunta de excluir |
| Texto próprio por resultado | Prefixo "Sobre a reunião T:" antes do texto atual | Os textos atuais dizem "esta reunião", que é o defeito da #133 |
| `ensurePaired` devolve a confirmação | Zerar `state.paired` na queda de rede | Esconderia "Desconectar" e afirmaria que a sessão acabou, sem prova |

Não há decisão de arquitetura, então não há ADR.

## Pontos de atenção

1. **Frase parecida fora do intent (precisa do ok do Maestro).** `frontend/manifest.webmanifest:5` diz "Atas de reuniões presenciais, com dados mantidos localmente.", que também deixa de valer com a IA ligada e aparece ao instalar o app. Recomendo trocar, na mesma fatia, pela frase do CA-148.1. Sem o ok, fica como está.
2. **Aviso no topo da página.** Quem está rolando o meio da tela não vê o aviso na hora; o leitor de tela anuncia. Já é assim com todos os avisos gerais. Recomendo que a versão final do visual (#115) resolva o lugar do aviso para todos.
3. **CI.** O workflow não monitora `sandbox/ajustes-avisos-ui`. A autorização para mudar `.github/` foi pedida ao André. Sem ela, a prova é a bateria local do Dev e do QA.
4. **Ordem.** O código começa logo depois do merge da `F2` e do sync desta sandbox. **Não espera a `Q2` nem a `M1`.** O visual (#115) vem depois.

## Perguntas abertas do intent

| Pergunta | Resposta |
| --- | --- |
| Texto dos avisos da #133 | Respondida: N1 a N10, no D1 |
| Onde aparece o aviso com outro diálogo aberto | Respondida: em `#app-alert`, quando o diálogo fechar (D2) |

## Risco

**Baixo.** Só texto e estado de tela. Não muda dado pessoal, autenticação do servidor, banco, contrato nem dependência. O ponto mais delicado é a ordem das respostas em `handleRegenerate`, coberta por testes de navegador que já existem e pelos novos.

## Esforço

**2** (era `3 (est.)`): uma fatia, uma função nova pequena, três funções ajustadas, quatro textos e testes. `WSJF = (3 + 2 + 2) / 2 = 3.50`.

| Item | Esforço | WSJF |
| --- | --- | --- |
| #133 | 2 | 3.50 |
| #147 | 1 | 6.00 |
| #148 | 1 | 6.00 |
| **Consolidado** | **2** | **3.50** |
