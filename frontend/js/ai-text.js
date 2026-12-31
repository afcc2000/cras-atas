// Textos da ata com IA num só lugar (plan.md §4.9). A aba aparece como "Ajustes" (decisão 13);
// a rota continua `configuracoes`. Nenhum texto daqui pede ou mostra dado de acesso da conta.

// aviso:inicio
// Aviso ao ligar (N1 a N10). Qualquer mudança neste trecho exige subir AI_CONSENT_VERSION aqui e
// em backend/cras_atas/services/ai/contracts.py: o teste guarda o SHA-256 do trecho por versão.
export const AI_CONSENT_VERSION = "2026-12";

export const AI_PROVIDERS = Object.freeze({
  claude: Object.freeze({
    id: "claude",
    name: "Claude",
    company: "Anthropic",
    privacyUrl: "https://www.anthropic.com/legal/privacy",
    trainingUrl: "https://claude.ai/settings/data-privacy-controls",
    trainingLinkText: "Onde conferir a opção de treino do Claude",
    trainingPath: "",
  }),
  chatgpt: Object.freeze({
    id: "chatgpt",
    name: "ChatGPT",
    company: "OpenAI",
    privacyUrl: "https://openai.com/policies/privacy-policy/",
    trainingUrl: "https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance",
    trainingLinkText: "Onde conferir a opção de treino do ChatGPT",
    trainingPath: "Settings > Data controls > Improve the model for everyone",
  }),
});

export const AI_PROVIDER_ORDER = Object.freeze(["claude", "chatgpt"]);

export const AI_NOTICE_TRAINING_CHECK = "Conferi a opção de treino da minha conta";
export const AI_NOTICE_NOT_NOW = "Agora não";
export const AI_NOTICE_TURN_ON = "Ligar";

export function aiNoticeTitle(provider) {
  return `Ligar a ata com o ${provider.name}?`;
}

// Itens do aviso na ordem da tela. `link` abre fora do app; `path` é o caminho no site.
export function aiNoticeItems(provider) {
  return [
    { id: "N1", text: `O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a ${provider.company}.` },
    { id: "N2", link: { text: `Política de privacidade da ${provider.company}`, href: provider.privacyUrl } },
    { id: "N3", text: "O áudio nunca sai do PC." },
    { id: "N4", text: "Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar este uso." },
    { id: "N5", text: "Celulares pareados também usam a sua conta. Pareie só aparelhos seus." },
    { id: "N6", text: "Desligar não recolhe o que já foi enviado." },
    { id: "N7", text: "A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode treinar modelos. Confira antes de ligar." },
    { id: "N8", link: { text: provider.trainingLinkText, href: provider.trainingUrl }, path: provider.trainingPath },
  ];
}
// aviso:fim

// aviso-experimental:inicio
// Aviso ao ligar um provedor em teste (§4.9 e §4.12): X0 no topo e, sem mudar nada, N1 a N8. Fica
// fora do trecho acima, que segue com a versão oficial. Mudou algo aqui, ou mudou N1 a N8: suba
// AI_EXPERIMENTAL_CONSENT_VERSION aqui e em contracts.py; o teste guarda o SHA-256 por versão.
export const AI_EXPERIMENTAL_CONSENT_VERSION = "2026-12-exp";

export const AI_EXPERIMENTAL_LABEL = "Em teste — qualidade não avaliada";
export const AI_EXPERIMENTAL_SENTENCE = `${AI_EXPERIMENTAL_LABEL}.`;

export function aiExperimentalNoticeItems(provider) {
  return [
    { id: "X0", text: `${AI_EXPERIMENTAL_LABEL}. O ${provider.name} ainda não passou na avaliação de qualidade; as atas podem conter erros e servem só para teste.` },
    ...aiNoticeItems(provider),
  ];
}
// aviso-experimental:fim

// Estado de cada provedor (D5). `unknown` e `connected` não têm texto no backend: a tela define.
export const AI_STATUS_TEXT = Object.freeze({
  unknown: "Ainda não verificado neste PC.",
  connected: "Conectado neste PC.",
  cli_missing: "O programa oficial não foi encontrado neste PC.",
  cli_unsupported: "A versão instalada precisa ser verificada antes do uso.",
  not_logged_in: "Falta entrar na conta, no PC.",
  session_expired: "A sessão expirou. Entre de novo no PC.",
  auth_method_mismatch: "O PC está usando outra forma de acesso, diferente da escolhida.",
  usage_limit: "O limite de uso da conta foi atingido.",
  refused: "O provedor recusou o pedido.",
  timeout: "A IA demorou demais.",
  unavailable: "O serviço está fora do ar no momento.",
  network: "O PC está sem conexão com o provedor.",
  invalid_output: "A resposta da IA não passou na conferência.",
  input_too_large: "A reunião é longa demais para a IA.",
  turned_off: "A IA foi desligada durante a geração.",
});

export const AI_NOT_EVALUATED_TEXT = "Ainda não disponível.";

// Erros HTTP das rotas da IA (§4.2). A tela usa só o código: nunca o texto que veio na resposta.
export const AI_HTTP_ERROR_TEXT = Object.freeze({
  ai_pc_only: "Faça isso no PC, com o app aberto em 127.0.0.1.",
  ai_consent_required: "Confirme o aviso e a opção de treino para ligar.",
  ai_not_available: "Ainda não disponível.",
  ai_managed_by_env: "Definido no arquivo de configuração do PC.",
  ai_busy: "A IA já está em uso. Tente de novo em instantes.",
  minutes_changed: "A reunião mudou enquanto a ata era gerada. Nada foi substituído.",
  ai_test_too_soon: "Espere 30 segundos para testar de novo.",
  rate_limited: "Muitas ações seguidas. Espere um minuto e tente de novo.",
  ai_already_connected: "Já há uma conta conectada. Para trocar, saia no PC.",
  ai_login_in_progress: "Já há um login em andamento.",
  ai_login_disabled: "O login do Claude pelo app está desligado neste PC.",
  ai_login_not_pending: "Este login não está mais esperando um código.",
  ai_model_invalid: "Este modelo não está na lista. Atualize a tela.",
  ai_not_connected: "Nenhuma IA está conectada. Conecte uma em Ajustes para gerar a ata.",
});

export const AI_SETTINGS_TEXT = Object.freeze({
  tabName: "Ajustes",
  sectionTitle: "Ata com IA",
  intro: "A ata só é escrita com IA. Sem ligar o Claude ou o ChatGPT, o app faz apenas a transcrição.",
  loading: "Lendo o estado da ata com IA…",
  summaryOff: "Desligada. As reuniões ficam só com a transcrição, sem ata.",
  summaryOn: (provider) => `Ligada. As atas novas são escritas pelo ${provider.name}.`,
  // `.env` decide: vale com e sem serviço externo, sem prometer ata local nem externa (§4.6, regra 1).
  summaryEnv: "Definida no arquivo de configuração do PC. A IA desta aba não é usada; o arquivo decide se a ata é escrita por um serviço externo ou se fica só a transcrição.",
  howToConnectTitle: "Como conectar",
  howToConnectSteps: Object.freeze([
    "no .env do PC, CRAS_AI_EXPERIMENTAL=true (guia em Docs/ATA-COM-IA.md);",
    "entrar na conta: ChatGPT pelo botão Entrar no app; Claude pelo botão Entrar, se a opção estiver ligada, ou pelo Claude Code no PC;",
    "Verificar e Ligar.",
  ]),
  activeBadge: "Ligada",
  checkedAt: (when) => `Última verificação: ${when}.`,
  neverChecked: "Nunca verificado.",
  pcOnly: "Faça isso no PC: ligar, verificar e testar só funcionam no computador onde o app roda.",
  // D11: sem `canManage`, o cartão mostra o motivo do bloqueio; `pcOnly` fica de reserva.
  manageBlocked: Object.freeze({
    remote_disabled: "Para ligar pelo celular, ative uma vez no PC (veja o guia) e reinicie o app.",
    pairing_required: "Configure o pareamento no PC para ligar pelo celular.",
    public_access: "Pela internet pública, só dá para desligar.",
    https_required: "Para ligar pelo celular, abra o app pelo endereço https do PC.",
    cross_origin: "Para ligar, abra o app direto pelo endereço do PC.",
  }),
  // D11: explicação do aviso no celular, fora dos marcadores `aviso:` (o hash não muda).
  phoneNotice: 'No celular: onde o aviso diz "este PC", é o computador onde o app roda.',
  pairedConsent: (when) => `Ligada pelo celular em ${when}`,
  managedByEnv: "Definido no arquivo de configuração do PC.",
  consentOutdated: "O aviso da ata com IA mudou. Recarregue o app para ler o aviso novo antes de ligar.",
  staleOffline: "Sem conexão com o PC. Este é o último estado lido; as ações voltam com a conexão.",
  // F2 (review do PR #131): sem prometer ata no PC, que é falso com o serviço do `.env`.
  notFound: "A ata com IA ainda não existe neste servidor.",
  loadFailed: "Não foi possível ler o estado da ata com IA. Abra esta aba de novo mais tarde.",
  offline: "Sem conexão com o PC. Conecte para ver o estado da ata com IA.",
  notPaired: "Pareie este aparelho com o PC para ver o estado da ata com IA.",
  actionOffline: "Sem conexão com o PC. Nada foi alterado; tente de novo com a conexão.",
  check: "Verificar",
  test: "Testar conexão",
  turnOn: "Ligar",
  turnOff: "Desligar",
  checkLabel: (provider) => `Verificar o ${provider.name}`,
  testLabel: (provider) => `Testar conexão com o ${provider.name}`,
  turnOnLabel: (provider) => `Ligar o ${provider.name}`,
  turnOffLabel: (provider) => `Desligar o ${provider.name}`,
  working: "Aguarde…",
  checkResult: (provider, text) => `${provider.name}: ${text}`,
  testOk: (provider) => `Teste concluído: o ${provider.name} respondeu.`,
  testFailed: (provider, text) => `Teste do ${provider.name}: ${text}`,
  turnedOn: (provider) => `Ata com IA ligada. As atas novas são escritas pelo ${provider.name}.`,
  turnedOff: "IA desligada. As próximas reuniões ficam só com a transcrição.",
  turnOnUnconfirmed: "Sem conexão com o PC. Não deu para confirmar se a IA ligou. Tente de novo, ou toque em \"Agora não\" para desligar.",
  gaveUpTurnedOff: "Você desistiu de ligar. A ata com IA está desligada.",
  gaveUpOffFailed: "Você desistiu de ligar, mas não deu para confirmar que a IA ficou desligada. Ela pode estar ligada: toque em \"Desligar\".",
  unknownStatus: "Estado desconhecido.",
  actionFailed: "Não foi possível concluir. Tente de novo.",
  trainingPath: (path) => `Caminho: ${path}`,
  externalLinkHint: "(abre em outra aba)",
  // D12: login do ChatGPT por código (RF-15, CA-ATA-28 e CA-ATA-33).
  loginNoAccount: "Falta entrar na conta.",
  loginSessionExpired: "A sessão expirou. Entre de novo.",
  claudeLoginPc: "Entrar no Claude é feito no Claude Code, no PC. De longe, use o acesso remoto ao PC (veja o guia).",
  loginStart: (provider) => `Entrar no ${provider.name}`,
  loginStartLabel: (provider) => `Entrar no ${provider.name}`,
  loginCancel: "Cancelar",
  loginCancelLabel: "Cancelar o login",
  loginWaiting: "Aguardando o código do login no ChatGPT…",
  loginLinkText: "Abrir a página oficial do ChatGPT",
  loginCodeLabel: "Código:",
  loginCodeWarning: "Digite este código só se você acabou de tocar em Entrar. Não envie a ninguém.",
  loginExpires: (when) => `Válido até ${when}.`,
  loginSucceeded: "Conta conectada. Falta ligar.",
  loginFailed: "Não deu para entrar na conta. Tente de novo.",
  loginExpired: "O código expirou. Toque em Entrar no ChatGPT para começar de novo.",
  loginCanceled: "Login cancelado.",
  loginUnavailable: "Não deu para abrir o login. Confira se o login por código está ativado na segurança do ChatGPT.",
  // D13: login do Claude pelo CLI oficial (RF-16, RF-17, CA-ATA-33 a CA-ATA-39).
  claudeLoginWarning: "A Anthropic não permite que outro app abra este login. Sua conta pode ser bloqueada e você pode perder a assinatura.",
  claudeLoginLinkText: "Abrir a página da Anthropic",
  claudeLoginCodeLabel: "Cole aqui o código que a página mostrar",
  claudeLoginSubmit: "Enviar",
  claudeLoginSubmitLabel: "Enviar o código do Claude",
  claudeLoginChecking: "Conferindo o código…",
  claudeLoginInvalidCode: "Confira o código: cole inteiro, como aparece na página.",
  claudeLoginCodeWarning: "Use só o link que o app mostrar. Não envie o código a ninguém.",
  claudeLoginWaiting: "Aguardando o link do login no Claude…",
  claudeLoginExpired: "O prazo acabou. Toque em Entrar de novo.",
  claudeLoginCodeRejected: "O código não foi aceito. Toque em Entrar e tente de novo.",
  claudeLoginCliUnsupported: "Para entrar pelo app, o PC precisa do Claude Code 2.1.332.",
  claudeLoginCliMissing: "Claude Code não encontrado no PC.",
  claudeLoginNetwork: "Sem conexão com a Anthropic. Tente de novo.",
  claudeLoginFailed: "Não deu para abrir o login. Entre pelo Claude Code, no PC.",
  // M3: escolha do modelo da ata por provedor (plan.md, tabela Textos).
  modelLabel: "Modelo",
  modelDefault: "Padrão da conta",
  modelHint: "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer todos. O consumo da conta muda conforme o modelo.",
  modelReadOnly: (model) => `Modelo: ${model}`,
  modelOptionUnavailable: (model) => `${model} (não disponível nesta versão)`,
  modelManagedByEnv: "Definido no arquivo de configuração do PC.",
  modelManagedByEnvExperimental: " No teste experimental, deixe a variável do modelo vazia.",
  modelUnavailableNamed: (model) => `O modelo ${model} não está disponível para esta conta ou assinatura. Escolha outro modelo ou Padrão da conta em Ajustes.`,
  modelUnavailableDefault: "O modelo padrão desta conta não está disponível. Escolha um modelo em Ajustes.",
  modelUnavailableEnv: "O modelo definido no arquivo de configuração do PC não está disponível para esta conta ou assinatura.",
  modelUnavailableTryAnother: "Se continuar, escolha outro modelo ou Padrão da conta.",
  modelSaved: (provider, modelName) => `Modelo do ${provider.name}: ${modelName}.`,
});

export function aiStatusText(code) {
  return Object.hasOwn(AI_STATUS_TEXT, code) ? AI_STATUS_TEXT[code] : AI_SETTINGS_TEXT.unknownStatus;
}

export function aiHttpErrorText(code) {
  return Object.hasOwn(AI_HTTP_ERROR_TEXT, code) ? AI_HTTP_ERROR_TEXT[code] : AI_SETTINGS_TEXT.actionFailed;
}

// D12: `login_unavailable` tem texto próprio; os demais códigos de login são os de estado.
export function aiLoginErrorText(code) {
  if (code === "login_unavailable") {
    return AI_SETTINGS_TEXT.loginUnavailable;
  }
  if (code && Object.hasOwn(AI_STATUS_TEXT, code)) {
    return AI_STATUS_TEXT[code];
  }
  return AI_SETTINGS_TEXT.loginFailed;
}

// D13: textos específicos do fim sem sucesso no login do Claude (plan.md §9.4).
export function aiClaudeLoginErrorText(code) {
  if (code === "code_rejected") {
    return AI_SETTINGS_TEXT.claudeLoginCodeRejected;
  }
  if (code === "cli_unsupported") {
    return AI_SETTINGS_TEXT.claudeLoginCliUnsupported;
  }
  if (code === "cli_missing") {
    return AI_SETTINGS_TEXT.claudeLoginCliMissing;
  }
  if (code === "network") {
    return AI_SETTINGS_TEXT.claudeLoginNetwork;
  }
  return AI_SETTINGS_TEXT.claudeLoginFailed;
}

// --- Tela da ata (F2, §4.9: T1 a T6) ----------------------------------------------------------

// Motor da ata lido de `/health` (`minutes_provider`). Só `claude` e `chatgpt` contam como IA
// ligada: qualquer outro valor, inclusive o serviço do `.env`, é IA desligada para estes textos.
export function aiMinutesProvider(id) {
  return AI_PROVIDER_ORDER.includes(id) ? AI_PROVIDERS[id] : null;
}

// T1: gravação, importar, gerar de novo e reprocessar.
function sendNoticeText(provider) {
  return `O texto desta reunião será enviado à ${provider.company} para escrever a ata.`;
}

// `provider.experimental` vem de `aiProvider()`, em app.js: em teste, a linha diz isso (X2-L).
export function aiSendNotice(provider) {
  const text = sendNoticeText(provider);
  return provider.experimental ? `${text} ${AI_EXPERIMENTAL_SENTENCE}` : text;
}

// T2 e T3: de onde veio a ata. A tela nunca mostra o texto de erro do servidor, só o código.
export const MINUTES_ORIGIN_LOCAL = "Gerada no PC";
export const MINUTES_ORIGIN_EXTERNAL = "Gerada por um serviço externo configurado no PC";
export const MINUTES_EDITED_SUFFIX = ", editada por você";

function lowerFirst(text) {
  return text.charAt(0).toLowerCase() + text.slice(1);
}

export function aiFailureText(provider, code) {
  const who = provider ? `O ${provider.name}` : "A IA";
  return `${who} não respondeu: ${lowerFirst(aiStatusText(code))}`;
}

export function aiModelUnavailableText(modelUnavailable) {
  const value = typeof modelUnavailable === "string" ? modelUnavailable.trim() : "";
  if (!value) {
    return "";
  }
  if (value === "default") {
    return AI_SETTINGS_TEXT.modelUnavailableDefault;
  }
  if (value === "env") {
    return AI_SETTINGS_TEXT.modelUnavailableEnv;
  }
  return AI_SETTINGS_TEXT.modelUnavailableNamed(value);
}

export function minutesModelLabel(minutes) {
  const reported = typeof minutes.model_reported === "string" ? minutes.model_reported.trim() : "";
  if (reported) {
    return reported;
  }
  const requested = typeof minutes.model_requested === "string" ? minutes.model_requested.trim() : "";
  if (requested === "default") {
    return "padrão da conta";
  }
  if (requested) {
    return `modelo pedido: ${requested}`;
  }
  return "modelo não registrado";
}

export function minutesOriginText(minutes) {
  if (!minutes) {
    return "";
  }
  const edited = minutes.is_edited ? MINUTES_EDITED_SUFFIX : "";
  const ai = aiMinutesProvider(minutes.provider);
  if (ai) {
    const label = minutesModelLabel(minutes);
    // Vale o registro da ata, não o estado de hoje: ata em teste guarda o rótulo (X3-A).
    if (minutes.provider_experimental === true) {
      return `Gerada por ${ai.name} (${lowerFirst(AI_EXPERIMENTAL_LABEL)}) · ${label}${edited}`;
    }
    return `Gerada por ${ai.name} · ${label}${edited}`;
  }
  if (minutes.provider === "openai_compatible") {
    return `${MINUTES_ORIGIN_EXTERNAL} · ${minutesModelLabel(minutes)}${edited}`;
  }
  const requested = aiMinutesProvider(minutes.requested_provider);
  if (requested && minutes.fallback_reason) {
    return `${MINUTES_ORIGIN_LOCAL}${edited}. ${aiFailureText(requested, minutes.fallback_reason)}`;
  }
  return `${MINUTES_ORIGIN_LOCAL}${edited}`;
}

// T4: em toda ata escrita por IA (Claude, ChatGPT ou o serviço do `.env`).
export const MINUTES_CHECK_NOTICE = "Confira com a transcrição antes de compartilhar.";

export function isAiWrittenMinutes(minutes) {
  return Boolean(minutes) && Boolean(minutes.provider) && minutes.provider !== "local_extractive";
}

// D14.6: textos de reunião sem ata, aviso antes de gravar/importar e ata da transcrição anterior.
export const NO_MINUTES_NO_AI_TEXT = "Transcrição pronta. A ata só é gerada com IA, e nenhuma está conectada.";
export const CONNECT_AI_LABEL = "Conectar uma IA";
export const NO_MINUTES_AFTER_CONNECT_HINT = "Depois de conectar, volte aqui e toque em Gerar ata.";
export const NO_MINUTES_WITH_AI_TEXT = "Transcrição pronta, sem ata.";
export const NO_AI_BEFORE_ACTION_NOTICE = "Sem IA conectada: você terá só a transcrição, sem ata.";
export const MINUTES_FROM_PREVIOUS_TRANSCRIPT = "Ata feita com a transcrição anterior";
export const MINUTES_SKIPPED_TURNED_OFF = "A ata não foi gerada porque a IA foi desligada. A transcrição está salva.";
export const REGENERATE_BUTTON_LABEL = "Gerar ata novamente";
export const REGENERATE_DESCRIPTION_NO_AI = "Sem IA conectada, não é possível gerar uma nova ata. A ata atual continua salva.";
export const REGENERATE_DESCRIPTION_WITH_AI = "Cria uma nova ata a partir da transcrição atual, sem refazer a transcrição.";
export const REPROCESS_DESCRIPTION_NO_AI = "Refaz a transcrição e a separação de vozes a partir do áudio guardado no PC. Sem IA conectada, só a transcrição é refeita; a ata atual fica, marcada como feita com a transcrição anterior.";
export const REPROCESS_DESCRIPTION_WITH_AI = "Refaz a transcrição, a separação de vozes e a ata a partir do áudio guardado no PC. A ata atual é substituída.";
export const REPROCESS_NO_AI_TITLE = "Reprocessar só a transcrição?";
export const REPROCESS_NO_AI_CONFIRM_LABEL = "Reprocessar transcrição";

export function reprocessNoAiMessage(modeLabel, { hasEdits = false, hasMinutes = true } = {}) {
  const ending = hasMinutes
    ? "Sem IA conectada, só a transcrição é refeita; a ata atual fica, marcada como feita com a transcrição anterior."
    : "Sem IA conectada, você terá só a transcrição, sem ata.";
  if (hasEdits) {
    return `Reprocessar com ${modeLabel} refaz a transcrição e os participantes a partir do áudio guardado no PC; nomes dados aos participantes serão descartados. ${ending}`;
  }
  return `Reprocessar com ${modeLabel} refaz a transcrição e os participantes a partir do áudio guardado no PC. ${ending}`;
}

export function minutesSkippedText(provider, code, { modelUnavailable = null, hasAppModel = false } = {}) {
  if (code === "turned_off") {
    return MINUTES_SKIPPED_TURNED_OFF;
  }
  if (!code || code === "ai_not_connected") {
    return NO_MINUTES_NO_AI_TEXT;
  }
  if (code === "unavailable" && modelUnavailable) {
    return `A ata não foi gerada. ${aiModelUnavailableText(modelUnavailable)} A transcrição está salva.`;
  }
  if (code === "unavailable" && hasAppModel) {
    return `A ata não foi gerada. ${aiFailureText(aiMinutesProvider(provider), code)} ${AI_SETTINGS_TEXT.modelUnavailableTryAnother} A transcrição está salva.`;
  }
  return `A ata não foi gerada. ${aiFailureText(aiMinutesProvider(provider), code)} A transcrição está salva.`;
}

// T5: diálogo forte de gerar de novo com a IA ligada.
export function aiReplaceEditedText(provider) {
  return `Seu texto será substituído por uma ata nova do ${provider.name}. Se a IA falhar, seu texto fica como está.`;
}

// Fim da mensagem simples da Onda 4 (`replaceMinutesPrompt`, em app.js). Um teste confere que a
// frase existe lá: se mudar, a troca abaixo deixa de acontecer e o teste avisa.
export const ONDA4_REPLACED_ENDING = "A ata atual será substituída e não dá para recuperá-la.";
export const AI_KEEPS_CURRENT_ENDING = "Se a IA falhar, a ata atual fica como está.";
export const KEPT_MINUTES_ENDING = "A ata atual ficou como está.";
// IA falhou com o editor aberto e a ata salva foi mantida: o texto digitado continua no editor.
export const EDITOR_KEPT_ENDING = "O texto que você digitou continua no editor.";

// Completa a mensagem do diálogo decidido por `replaceMinutesPrompt` (§4.9). Pura: sem `prompt`
// ou com a IA desligada devolve o próprio `prompt`; nos outros casos troca só `message`. Com o
// provedor em teste, toda mensagem que termina no T1 ganha a frase de teste (X2-L).
export function completeReplacePrompt(prompt, { type, provider = null, minutes = null, experimental = false } = {}) {
  const ai = aiMinutesProvider(provider);
  if (!prompt || !ai) {
    return prompt;
  }
  let message;
  if (type === "regenerate" && prompt.strong) {
    message = `${aiReplaceEditedText(ai)} ${aiSendNotice(ai)}`;
  } else if (type === "regenerate" && isAiWrittenMinutes(minutes)) {
    message = `${prompt.message.replace(ONDA4_REPLACED_ENDING, AI_KEEPS_CURRENT_ENDING)} ${aiSendNotice(ai)}`;
  } else {
    message = `${prompt.message} ${aiSendNotice(ai)}`;
  }
  if (experimental) {
    message = `${message} ${AI_EXPERIMENTAL_SENTENCE}`;
  }
  return { ...prompt, message };
}

// Resposta `kept`: a IA falhou e a ata atual (de IA ou editada) não mudou.
export function keptMinutesText(provider, code, { modelUnavailable = null, hasAppModel = false } = {}) {
  if (!code) {
    return KEPT_MINUTES_ENDING;
  }
  if (code === "unavailable" && modelUnavailable) {
    return `${aiModelUnavailableText(modelUnavailable)} ${KEPT_MINUTES_ENDING}`;
  }
  if (code === "unavailable" && hasAppModel) {
    return `${aiFailureText(provider, code)} ${AI_SETTINGS_TEXT.modelUnavailableTryAnother} ${KEPT_MINUTES_ENDING}`;
  }
  return `${aiFailureText(provider, code)} ${KEPT_MINUTES_ENDING}`;
}

export function regeneratedWithEditorText(minutes) {
  return `${regeneratedText(minutes)} ${EDITOR_KEPT_ENDING}`;
}

// Aviso depois de gerar de novo. Com a ata local e sem falha, o texto é o de antes.
export function regeneratedText(minutes) {
  const ai = aiMinutesProvider(minutes && minutes.provider);
  if (ai) {
    return `Ata gerada novamente pelo ${ai.name}.`;
  }
  const requested = aiMinutesProvider(minutes && minutes.requested_provider);
  if (requested && minutes.fallback_reason) {
    return `Ata gerada novamente no PC. ${aiFailureText(requested, minutes.fallback_reason)}`;
  }
  return "Ata gerada novamente.";
}
