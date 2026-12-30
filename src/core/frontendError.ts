import { tr } from './i18n';
/** Redact secrets from frontend-visible/logged error strings. Pure helper: no DOM/Decky dependency. */
export function sanitizeFrontendError(value: unknown): string {
  let text = String(value ?? tr('Erreur inconnue','Unknown error'));
  text = text.replace(/\bhttps?:\/\/[^\s/@]+(?::[^\s/@]*)?@/gi, (m) => m.replace(/\/\/[^@]+@/, '//'));
  // A secret is not always in a query string: « Error: token=… » carries none (bench of the server list).
  text = text.replace(/((?:^|[?&\s"'(\[{,;])(?:token|access_token|refresh_token|passkey|auth|authkey|api[_-]?key|signature|sig|secret|password|passwd|key)=)[^&#\s"']*/gi, '$1********');
  text = text.replace(/\b(Bearer|Basic)\s+[A-Za-z0-9._~+\/-]+=*/gi, '$1 ********');
  text = text.replace(/\/home\/[^/\s]+\//g, '/home/<user>/');
  text = text.replace(/\/run\/media\/[^/\s]+\//g, '/run/media/<user>/');
  return text.slice(0, 1000);
}


/** Turn common low-level failures into short, controller-oriented recovery hints. */
export function actionableFrontendError(value: unknown): string {
  const safe=sanitizeFrontendError(value);const low=safe.toLowerCase();
  if(/interactive_required|captcha|anti.bot|connexion requise|login required/.test(low))return safe;
  if(/no space|enospc|disk full|espace insuffisant|not enough space/.test(low))return tr('Espace insuffisant · libérer de la place ou choisir un autre disque','Not enough space · free some space or choose another drive');
  if(/401|403|unauthor|forbidden|expired|token|cookie/.test(low))return tr('Accès refusé ou session expirée · vérifier la source puis réessayer','Access refused or session expired · check the source, then try again');
  if(/timeout|timed out|network|\bdns\b|could not resolve host|name or service not known|temporary failure in name resolution|connection|connexion/.test(low))return tr('Connexion indisponible · vérifier le réseau puis réessayer','Connection unavailable · check the network, then try again');
  if(/qbittorrent|webui/.test(low)&&/error|failed|refused|unavailable|indisponible/.test(low))return tr('Le téléchargeur de torrents ne répond pas · voir Paramètres › Téléchargements','The torrent downloader does not answer · open Settings › Downloads');
  if(/archive|rar|zip|7z|crc|corrupt|damaged/.test(low))return tr('Archive invalide ou incomplète · vérifier le téléchargement puis réessayer','Invalid or incomplete archive · check the download, then try again');
  if(/permission|eacces|readonly|read-only|permission denied/.test(low))return tr('Écriture refusée · vérifier le dossier d’installation ou choisir un autre emplacement','Write refused · check the install folder or choose another location');
  return safe;
}
