"""CAPTCHA of a download link, answered on a phone and relayed to GameSourceHub's human-challenge session.

The phone page is plain HTML without any script: the picture of the widget is an image button, so a touch posts
its coordinates; GameDeck normalises them and forwards the action. A slide is two touches (start, then end).
When GameSourceHub reports that the provider accepted the answer, GameDeck asks it to continue the resolution
and keeps the resolved targets for the next installation of that method. Nothing here solves a challenge.
"""
import json
import threading
import time
import urllib.parse

SETTLE = 0.9  # A widget often redraws just after a touch: one fresh picture is fetched after this pause.
MAX_FRAME = 3 * 1024 * 1024
UNPRESENTABLE = ('human_widget_unsupported', 'human_source_unsupported', 'human_authentication_required', 'human_browser_origin_changed')
INTRO = ('Ce lien est protégé par un CAPTCHA. Toucher « Afficher le CAPTCHA », répondre en touchant l’image, puis attendre : '
         'GameDeck récupère le lien et prépare le téléchargement sur la console. Trois minutes par CAPTCHA.')


class PhoneChallenge:
    def __init__(self, client, steps, build, finish, sleep=time.sleep, manual=None, intro=INTRO, begin='Afficher le CAPTCHA', fallback=None):
        """`steps`: [(file name, published context, uri)]; `build(doc, name)` -> parts; `finish(parts)` stores them.

        `manual`: (links page spec, its callback) — the route taken, in the same QR session, when GameSourceHub
        cannot present the page's challenge: the user then opens the page on the phone and sends the links back."""
        self.client, self.steps, self.build, self.finish, self.sleep = client, list(steps), build, finish, sleep
        self.manual, self.by_hand, self.intro, self.begin = manual, False, intro, begin
        # `fallback()` -> another PhoneChallenge (the page shown from the console's own browser), tried before the plain
        # links page when GameSourceHub cannot present the challenge of this page.
        self.fallback = fallback
        self.index, self.parts, self.frame, self.anchor, self.lock = 0, [], None, None, threading.Lock()
        self.form = {'intro': intro, 'fields': [], 'capture': ['tap.x', 'tap.y', 'mode'], 'actions': self._actions([('begin', begin)])}

    # ------------------------------------------------------------------ page
    def _render(self, note=''):
        total = len(self.steps)
        where = f'Fichier {self.index + 1} sur {total}. ' if total > 1 else ''
        frame = self.frame
        if frame is None:
            self.form.update(intro=where + (note or self.intro), image=None, radios=None, fields=[], actions=self._actions([('begin', self.begin)]))
            return
        mode = 'drag' if self.anchor is not None else frame.get('mode', 'click')
        hint = ('Premier point noté : toucher maintenant l’endroit où déposer.' if self.anchor is not None else
                'Toucher l’image pour répondre. Pour une pièce à faire glisser, choisir « Glisser », puis toucher le départ et l’arrivée.')
        if getattr(self.client, 'filtered', False):  # Measured on a console: advertising scripts turn a first touch into an advertising window.
            hint += ' Les publicités de la page sont bloquées ; si elle ne fonctionne pas, toucher « Sans filtre anti-pub ».'
        types = getattr(self.client, 'types', False)
        secret = self._secret() if types else ''
        if secret:  # What the source publishes beside this link, for any visitor: shown here, written in the page on request.
            hint += f' Mot de passe de ce lien, publié par la source : « {secret} » — toucher le champ sur l’image, puis « Écrire le mot de passe ».'
        self.form.update(intro=where + self._elsewhere() + (note + ' ' if note else '') + hint,
                         fields=[('write', 'Texte à écrire dans la page (mot de passe, code) — toucher d’abord le champ sur l’image', 'text', '')] if types else [],
                         image={'name': 'tap', 'data': frame['imageBase64'], 'media': frame['mediaType'], 'width': frame['width'], 'height': frame['height']},
                         radios=('mode', [('click', 'Toucher'), ('drag', 'Glisser')], mode),
                         actions=self._actions([*([('up', 'Monter'), ('down', 'Descendre')] if getattr(self.client, 'scrolls', False) else []),
                                                *([('password', 'Écrire le mot de passe')] if secret else []),
                                                *([('type', 'Écrire dans la page')] if types else []),
                                                ('refresh', 'Actualiser l’image'), ('restart', 'Recommencer'),
                                                *([('plain', 'Sans filtre anti-pub')] if getattr(self.client, 'filtered', False) else [])]))

    def _secret(self):
        """The password the source publishes for the page being shown, when there is one."""
        context = self.steps[self.index][1] if self.index < len(self.steps) else None
        known = context.get('access') if isinstance(context, dict) else None
        return str(known.get(context.get('url')) or '') if isinstance(known, dict) else ''

    def _elsewhere(self):
        """Said when the page shown is no longer at the site it was opened on. Seen on a console: a container
        link sent the console's browser straight to an advertising page made to look like a news site."""
        context = self.steps[self.index][1] if self.index < len(self.steps) else None
        start = (urllib.parse.urlsplit(str(context.get('url') or '')).hostname or '') if isinstance(context, dict) else ''
        here = str((self.frame or {}).get('host') or '')
        strip = lambda host: host.casefold().removeprefix('www.')
        if not start or not here or strip(here) == strip(start) or strip(here).endswith('.' + strip(start)) or strip(start).endswith('.' + strip(here)):
            return ''
        return (f'Attention : la page affichée est maintenant sur « {here} », plus sur « {start} ». Si ce n’est pas la suite attendue '
                '(publicité, faux site), toucher « Recommencer » ou essayer un autre hébergeur. ')

    def _actions(self, rows):
        """The step's buttons, the same file at another hoster when the method has one, and the way out to the plain links page."""
        pages = self.steps[self.index][1].get('pages') if self.index < len(self.steps) and isinstance(self.steps[self.index][1], dict) else None
        other = [('other', 'Autre hébergeur')] if isinstance(pages, list) and len(pages) > 1 else []
        return [*rows, *other, *([('manual', 'Faire l’étape sur ce téléphone')] if self.manual else [])]

    def _other(self):
        """A dead or closed page is common: go on with the same file at the next hoster of the release."""
        name, context, uri = self.steps[self.index]
        pages = context.get('pages') or []
        if len(pages) < 2:
            return 'Aucun autre hébergeur pour ce fichier.'
        following = pages[(pages.index(context.get('url')) + 1) % len(pages)] if context.get('url') in pages else pages[0]
        self.steps[self.index] = (name, {**context, 'url': following}, uri)
        host = urllib.parse.urlsplit(following).hostname or ''
        return self._begin() or f'Autre hébergeur : {host} ({pages.index(following) + 1} sur {len(pages)}).'

    def _take_over(self):
        """Carry on, in the same QR session, with the page shown from the console's own browser. False when there is none."""
        build, self.fallback = self.fallback, None
        try:
            other = build()
        except Exception:
            other = None
        if other is None:
            return False
        self.client.cancel()
        self.client, self.steps, self.build, self.finish = other.client, other.steps, other.build, other.finish
        self.manual, self.intro, self.begin = other.manual or self.manual, other.intro, other.begin
        self.index, self.parts, self.frame, self.anchor = 0, [], None, None
        return True

    def _by_hand(self, why, message):
        self.by_hand, self.frame, self.anchor = True, None, None
        spec = self.manual[0]
        self.form.clear()
        self.form.update({**spec, 'intro': why + spec['intro']})
        return {'ok': True, 'keep_open': True, 'message': message}

    # ------------------------------------------------------------------ protocol
    def _accept(self, doc):
        """Keep a new picture, or continue the resolution once the provider accepted the answer. Returns a note."""
        state = doc.get('state')
        if state == 'interaction_required' and isinstance(doc.get('imageBase64'), str):
            width, height = doc.get('width'), doc.get('height')
            if (type(width) is not int or type(height) is not int or not 30 <= width <= 1280 or not 20 <= height <= 1000
                    or len(doc['imageBase64']) > MAX_FRAME or doc.get('mediaType') != 'image/png' or not isinstance(doc.get('frameId'), str)):
                raise ValueError('Image du CAPTCHA inattendue')
            mode = (self.frame or {}).get('mode', 'click')
            self.frame = {'frameId': doc['frameId'], 'imageBase64': doc['imageBase64'], 'mediaType': 'image/png', 'width': width, 'height': height, 'mode': mode,
                          'host': str(doc.get('host') or '')[:120]}
            return ''
        if state == 'continuation_available':
            return self._resume()
        if state in ('interaction_required', 'continuation_not_ready'):
            return self._accept(self.client.frame()) if doc.get('requiresNewFrame') else 'Pas encore accepté : continuer.'
        raise ValueError('État inattendu de la session CAPTCHA')

    def _resume(self):
        doc = self.client.resume()
        if doc.get('state') == 'uri_targets_ready':
            name = self.steps[self.index][0]
            parts = self.build(doc, name)
            if not parts:
                raise ValueError('CAPTCHA accepté, mais GameSourceHub n’a pas rendu de fichier prêt pour ce lien.')
            self.parts.extend(parts)
            self.index += 1
            self.frame = self.anchor = None
            return 'done' if self.index >= len(self.steps) else '✓ CAPTCHA accepté. Passer au fichier suivant.'
        if doc.get('requiresNewFrame'):
            self._accept(self.client.frame())
            return 'Réponse pas encore acceptée : continuer sur l’image.'
        self.frame = self.anchor = None
        raise ValueError('CAPTCHA accepté, mais la suite de la résolution n’a rien donné ' + ('(liste de fichiers incomplète).' if doc.get('state') == 'incomplete_listing' else '(aucun fichier prêt).'))

    def _begin(self):
        self.client.cancel()
        self.frame = self.anchor = None
        self.client.start(self.steps[self.index][1])
        return self._accept(self.client.frame())

    def _point(self, values):
        frame = self.frame
        try:
            x, y = int(values.get('tap.x')), int(values.get('tap.y'))
        except (TypeError, ValueError):
            return None
        return [min(1.0, max(0.0, x / max(1, frame['width'] - 1))), min(1.0, max(0.0, y / max(1, frame['height'] - 1)))]

    def _touch(self, values):
        point = self._point(values)
        if point is None:
            return 'Toucher l’image elle-même.'
        mode = 'drag' if values.get('mode') == 'drag' else 'click'
        self.frame['mode'] = mode
        if mode == 'drag' and self.anchor is None:
            self.anchor = point
            return ''
        if mode == 'drag':
            start, self.anchor = self.anchor, None
            steps = 12
            action = {'frameId': self.frame['frameId'], 'action': 'drag',
                      'points': [[start[0] + (point[0] - start[0]) * i / steps, start[1] + (point[1] - start[1]) * i / steps] for i in range(steps + 1)]}
        else:
            self.anchor = None
            action = {'frameId': self.frame['frameId'], 'action': 'click', 'x': point[0], 'y': point[1]}
        note = self._accept(self.client.input(action))
        if note == '' and self.frame is not None:
            self.sleep(SETTLE)
            note = self._accept(self.client.frame())
        return note

    # ------------------------------------------------------------------ pairing callback
    def submit(self, text):
        """One phone request. Always keeps the session open until every file of the method is resolved."""
        from ..providers.gsh_human_challenge import HumanChallengeError
        try:
            values = json.loads(text) if isinstance(text, str) else {}
        except ValueError:
            values = {}
        values = values if isinstance(values, dict) else {}
        action = str(values.get('action') or '')
        with self.lock:
            if self.by_hand:
                return self.manual[1](text)
            if action == 'manual' and self.manual:
                self.client.cancel()
                return self._by_hand('', 'Ouvrir la page ci-dessous sur ce téléphone, puis renvoyer le lien direct.')
            try:
                if action == 'other':
                    note = self._other()
                elif self.frame is None or action in ('begin', 'restart'):
                    note = self._begin()
                elif action == 'refresh':
                    self.anchor = None
                    note = self._accept(self.client.frame())
                elif action in ('up', 'down') and getattr(self.client, 'scrolls', False):
                    self.anchor = None
                    note = self._accept(self.client.input({'frameId': self.frame['frameId'], 'action': 'scroll', 'dy': 1 if action == 'down' else -1}))
                    if note == '' and self.frame is not None:
                        self.sleep(SETTLE)
                        note = self._accept(self.client.frame()) or ('Page descendue.' if action == 'down' else 'Page remontée.')
                elif action == 'password' and getattr(self.client, 'types', False) and self._secret():
                    self.anchor = None
                    note = self._accept(self.client.input({'frameId': self.frame['frameId'], 'action': 'text', 'text': self._secret()})) or 'Mot de passe écrit dans la page.'
                elif action == 'type' and getattr(self.client, 'types', False):
                    self.anchor, written = None, str(values.get('write') or '')
                    if not written:
                        note = 'Écrire d’abord le texte dans le champ sous l’image, puis toucher « Écrire dans la page ».'
                    else:
                        note = self._accept(self.client.input({'frameId': self.frame['frameId'], 'action': 'text', 'text': written})) or 'Texte écrit dans la page.'
                elif action == 'plain' and getattr(self.client, 'filtered', False):
                    self.anchor = None
                    note = self._accept(self.client.input({'frameId': self.frame['frameId'], 'action': 'plain'})) or 'Page rechargée sans filtre : ses publicités sont de retour.'
                else:
                    note = self._touch(values)
            except HumanChallengeError as exc:
                note = str(exc)
                if exc.code in UNPRESENTABLE and self.fallback is not None and self._take_over():
                    try:
                        note = self._begin()
                    except (HumanChallengeError, ValueError) as again:
                        note = str(again)
                        self.frame = self.anchor = None
                    self._render(('GameSourceHub ne sait pas présenter le CAPTCHA de cette page : la voici depuis la console. ' + note).strip())
                    return {'ok': True, 'keep_open': True, 'message': (self._elsewhere() + 'Page affichée depuis la console.') if self.frame else note}
                if exc.code in UNPRESENTABLE and self.manual:
                    # Said plainly, and the same session carries on by hand instead of ending on a refusal.
                    return self._by_hand('GameSourceHub ne sait pas présenter le CAPTCHA de cette page. L’étape est à faire à la main : ',
                                         'CAPTCHA non présentable par GameSourceHub : passer par les pages ci-dessous.')
                if exc.code == 'human_frame_stale':
                    try:
                        self._accept(self.client.frame())
                    except (HumanChallengeError, ValueError):
                        self.frame = None
                elif exc.code not in ('human_action_busy', 'human_pointer_outside_widget'):
                    self.frame = self.anchor = None
            except ValueError as exc:
                note = str(exc)
                self.frame = self.anchor = None
            if note == 'done':
                count = self.finish(self.parts)
                return {'ok': True, 'fill': {'count': count, 'minutes': 15, 'captcha': True}}
            self._render(note)
            # What was written is not shown again: it has been written in the page, or it was not for this page.
            return {'ok': True, 'keep_open': True, 'clear': ['write'], 'message': (self._elsewhere() if self.frame else '') + (note or ('Image à jour.' if self.frame else 'Prêt.'))}

    def close(self):
        self.client.cancel()
