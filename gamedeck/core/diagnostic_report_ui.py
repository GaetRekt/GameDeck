"""« Navigation & affichage » section of RAPPORT_DIAGNOSTIC.md (frontend ui_trace).

Pure functions over the redacted frontend payload: findings a reader can act on, and a
readable dump of what was on screen, which controller presses moved the focus where,
and the decisions GameDeck took. Sizes are bounded; nothing here touches the system.
"""
from __future__ import annotations

FILES = ('src/core/uiTrace.ts, src/core/uiTraceDescribe.ts (trace), src/core/steamFocus.ts, src/core/steamGeometryNav.ts, '
         'src/steamDownloadsPanel.tsx, src/steamDownloadsNav.ts, src/steamCatalogPageNav.ts, src/steamCatalogPatch.tsx, src/steamCatalogPlayPortal.tsx, src/controllerLinearNav.ts')

GUIDE = (
    'Lecture : chaque appui manette est noté `[bouton] focus avant → focus après` (propriétaire **Steam** ou **GameDeck**, '
    'sélecteur, «libellé», position `@x,y` et taille). Un appui répété dont le focus ne change pas peut signaler un blocage (sauf fin de liste volontaire) ; un saut vers un '
    'élément lointain = ordre de navigation Steam ≠ ordre affiché. Les lignes « GameDeck: » expliquent ce que GameDeck a décidé '
    'pour cet appui. « Écran » liste chaque arrêt de focus visible de haut en bas (◀ = focus) ; « Ordre Steam » donne l’ordre '
    'réel de l’arbre de navigation autour du focus (c’est lui que suivent ↑/↓ natifs).'
)


def _lines(value, limit):
    return [str(x)[:500] for x in (value or [])][-limit:] if isinstance(value, list) else []


def ui_findings(fe: dict) -> list[tuple[str, str]]:
    """(severity, message) pairs derived from the trace."""
    out: list[tuple[str, str]] = []
    trace = (fe or {}).get('ui_trace')
    if not isinstance(trace, dict):
        return out
    if not trace.get('attached_documents'):
        out.append(('attention', 'Trace d’interface non attachée au document Steam (composant global gamedeck-ui-trace absent).'))
    notes = ' '.join(_lines(trace.get('notes'), 80)) + ' ' + ' '.join(_lines(trace.get('presses'), 120))
    if 'REPLI index' in notes or 'NON INSÉRÉ' in notes:
        out.append(('attention', 'Fiche Steam : bloc Jouer natif introuvable parmi les enfants du conteneur → GameDeck inséré en repli '
                                 '(ordre affiché possiblement Jouer sous GameDeck). Voir « placement GameDeck » ci-dessous.'))
    sources = (fe or {}).get('sources')
    portal = sources.get('steam_play_portal') if isinstance(sources, dict) else None
    if isinstance(portal, dict) and int(portal.get('active') or 0) > 0 and not portal.get('hostFound'):
        err = str(portal.get('lastError') or '').strip()
        detail = f' ({err[:180]})' if err else ''
        out.append(('attention', 'Fiche Steam : le portail GameDeck de secours est actif mais le bouton Jouer rendu reste introuvable' + detail + '.'))
    stuck = [p for p in _lines(trace.get('presses'), 120) if '[↑]' in p or '[↓]' in p]
    frozen = [p for p in stuck if '→' in p and 'aucun suivant' not in p and p.split('  →  ')[0].split('] ', 1)[-1] == p.split('  →  ')[-1].split('\n')[0]]
    if len(frozen) >= 3:
        out.append(('attention', f'{len(frozen)} appui(s) ↑/↓ sans déplacement du focus (curseur bloqué ?) ; voir « Appuis manette ».'))
    return out


def render_ui_trace(fe: dict) -> list[str]:
    trace = (fe or {}).get('ui_trace')
    L: list[str] = ['## Navigation & affichage (trace d’interface)']
    if not isinstance(trace, dict):
        return L + ['Aucune trace (interface plus ancienne ou rapport généré hors de GameDeck).', '']
    L += [GUIDE, '', f'Fichiers : {FILES}', '']
    routes = _lines(trace.get('routes'), 25)
    if routes:
        L += ['### Pages visitées', '```text', *routes, '```', '']
    for snap in (trace.get('snapshots') or [])[-7:]:
        if not isinstance(snap, dict):
            continue
        L += [f'### Écran · {snap.get("route", "?")} · {snap.get("reason", "")} · {snap.get("t", "")}']
        blocks = _lines(snap.get('gamedeck_blocks'), 20)
        if blocks:
            L += ['Blocs GameDeck affichés :', '```text', *blocks, '```']
        L += ['```text', *_lines(snap.get('screen'), 140), '```']
        order = _lines(snap.get('steam_order'), 50)
        if order:
            L += ['Ordre Steam autour du focus :', '```text', *order, '```']
        L.append('')
    presses = _lines(trace.get('presses'), 120)
    L += [f'### Appuis manette ({len(presses)} derniers)', '```text', *(presses or ['(aucun)']), '```', '']
    notes = _lines(trace.get('notes'), 80)
    if notes:
        L += ['### Décisions GameDeck hors appui (placements, repli…)', '```text', *notes, '```', '']
    return L


__all__ = ['render_ui_trace', 'ui_findings', 'GUIDE', 'FILES']
