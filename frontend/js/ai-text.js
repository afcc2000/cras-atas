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
});

export const AI_SETTINGS_TEXT = Object.freeze({
  tabName: "Ajustes",
  sectionTitle: "Ata com IA",
  intro: "Por padrão, a ata é escrita neste PC. Se quiser, ligue o Claude ou o ChatGPT para escrever a ata com a sua própria conta.",
  loading: "Lendo o estado da ata com IA…",
  summaryOff: "Desligada. As atas são escritas neste PC.",
  summaryOn: (provider) => `Ligada. As atas novas são escritas pelo ${provider.name}.`,
  // `.env` decide: vale com e sem serviço externo, sem prometer ata local nem externa (§4.6, regra 1).
  summaryEnv: "Definida no arquivo de configuração do PC. A IA desta aba não é usada; o arquivo decide se a ata é escrita neste PC ou por um serviço externo.",
  activeBadge: "Ligada",
  checkedAt: (when) => `Última verificação: ${when}.`,
  neverChecked: "Nunca verificado.",
  pcOnly: "Faça isso no PC: ligar, verificar e testar só funcionam no computador onde o app roda.",
  managedByEnv: "Definido no arquivo de configuração do PC.",
  consentOutdated: "O aviso da ata com IA mudou. Recarregue o app para ler o aviso novo antes de ligar.",
  staleOffline: "Sem conexão com o PC. Este é o último estado lido; as ações voltam com a conexão.",
  notFound: "A ata com IA ainda não existe neste servidor. As atas continuam sendo escritas no PC.",
  loadFailed: "Não foi possível ler o estado da ata com IA. As atas continuam sendo escritas no PC. Abra esta aba de novo mais tarde.",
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
  turnedOff: "Ata com IA desligada. As atas novas são escritas neste PC.",
  turnOnUnconfirmed: "Sem conexão com o PC. Não deu para confirmar se a IA ligou. Tente de novo, ou toque em \"Agora não\" para desligar.",
  gaveUpTurnedOff: "Você desistiu de ligar. A ata com IA está desligada.",
  gaveUpOffFailed: "Você desistiu de ligar, mas não deu para confirmar que a IA ficou desligada. Ela pode estar ligada: toque em \"Desligar\".",
  unknownStatus: "Estado desconhecido.",
  actionFailed: "Não foi possível concluir. Tente de novo.",
  trainingPath: (path) => `Caminho: ${path}`,
  externalLinkHint: "(abre em outra aba)",
});

export function aiStatusText(code) {
  return Object.hasOwn(AI_STATUS_TEXT, code) ? AI_STATUS_TEXT[code] : AI_SETTINGS_TEXT.unknownStatus;
}

export function aiHttpErrorText(code) {
  return Object.hasOwn(AI_HTTP_ERROR_TEXT, code) ? AI_HTTP_ERROR_TEXT[code] : AI_SETTINGS_TEXT.actionFailed;
}
