"""Purpose-specific phone forms for controller-first pairing.

The generic textarea stays available for legacy purposes. Sensitive values are never
written to GameDeck logs; the form merely turns named inputs into the same one-shot
callback payload used by PairingService.
"""
from __future__ import annotations
import html
import json
import urllib.parse

FORMS={
 'steamgriddb':{
  'intro':'Renseigner la clé API SteamGridDB. Elle peut être testée avant l’enregistrement.',
  'fields':[('key','Clé API','password','Clé SteamGridDB')],
  'actions':[('test','Tester sans sauvegarder'),('test_save','Tester et enregistrer')],
 },
 'igdb':{
  'intro':'Renseigner les deux valeurs de la même application Twitch Developer. GameDeck formate les données lui-même.',
  'fields':[('client_id','Client ID','text','Client ID Twitch'),('client_secret','Client Secret','password','Client Secret Twitch')],
  'actions':[('test','Tester sans sauvegarder'),('test_save','Tester et enregistrer')],
 },
 'qbittorrent':{
  'intro':'Renseigner directement la WebUI. La connexion peut être testée avant de renvoyer les champs à Gaming Mode.',
  'fields':[('url','URL WebUI','url','http://127.0.0.1:8080'),('username','Utilisateur','text','optionnel'),('password','Mot de passe','password','optionnel')],
  'actions':[('test','Tester la connexion'),('save','Utiliser dans GameDeck')],
 },
 'debrid':{
  'intro':'Clé API de votre compte TorBox ou Real-Debrid (sur le site du service : Paramètres › API). Elle reste sur la console, GameDeck ne la montre plus jamais. / The API key of your TorBox or Real-Debrid account; it stays on the console and is never shown again.',
  'fields':[('key','Clé API','password','Clé API du service')],
  'actions':[('test','Tester sans enregistrer'),('test_save','Tester et enregistrer')],
 },
 'source_url':{
  'intro':'Ajouter la source sans JSON manuel. Le type peut rester sur auto.',
  'fields':[('url','URL HTTPS','url','https://…'),('name','Nom','text','optionnel'),('type','Type','text','auto / manifest / hydra / gitea / github')],
  'actions':[('save','Utiliser dans GameDeck')],
 },
}


def pairing_form(purpose):return FORMS.get(str(purpose or ''))


def parse_form_payload(spec,raw):
    q=urllib.parse.parse_qs(raw,keep_blank_values=True)
    values={}
    for name,_,_,_ in spec.get('fields') or []:values[name]=(q.get(name) or [''])[0].strip()
    # Values a page posts without a visible field: the coordinates of an image button, a radio choice.
    for name in spec.get('capture') or []:values[name]=(q.get(name) or [''])[0].strip()[:64]
    action=(q.get('action') or ['save'])[0].strip().casefold()
    allowed={a for a,_ in spec.get('actions') or []}
    if action not in allowed:action='save'
    return json.dumps({'action':action,**values},ensure_ascii=False,separators=(',',':')),values,action


def render_form(spec,label,expires,message='',values=None):
    values=values or {};fields=[]
    for name,title,kind,placeholder in spec.get('fields') or []:
        val=html.escape(str(values.get(name) or ''),quote=True)
        if kind=='textarea':
            # No quote of the string's own kind inside a replacement field: Decky still ships Python 3.11.
            text=html.escape(str(values.get(name) or ""))
            fields.append(f'<label>{html.escape(title)}<textarea name="{html.escape(name)}" placeholder="{html.escape(placeholder)}" autocomplete="off" rows="6">{text}</textarea></label>')
            continue
        fields.append(f'<label>{html.escape(title)}<input name="{html.escape(name)}" type="{html.escape(kind)}" value="{val}" placeholder="{html.escape(placeholder)}" autocomplete="off"></label>')
    # Pages the user opens on the phone itself (hoster pages of a download method): https only, never fetched by GameDeck.
    links=''.join(f'<a class="l" href="{html.escape(url,quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(title)}</a>' for title,url in spec.get('links') or [] if str(url).startswith('https://'))
    # A picture the user answers by touching it: an image button posts the coordinates of the touch, without any script.
    # It is shown at its real size (the viewport is set to it), so those coordinates are the picture's own pixels.
    image=spec.get('image') or None;picture='';viewport='width=device-width,initial-scale=1'
    if image:
        picture=f'<input class="p" type="image" name="{html.escape(str(image["name"]))}" alt="CAPTCHA" width="{int(image["width"])}" height="{int(image["height"])}" src="data:{html.escape(str(image["media"]))};base64,{html.escape(str(image["data"]),quote=True)}">'
        viewport=f'width={max(360,int(image["width"])+32)}'
    radios=''
    if spec.get('radios'):
        group,options,chosen=spec['radios']
        radios='<p class="r">'+''.join(f'<label><input type="radio" name="{html.escape(group)}" value="{html.escape(value)}"{" checked" if value==chosen else ""}> {html.escape(title)}</label>' for value,title in options)+'</p>'
    buttons=''.join(f'<button name="action" value="{html.escape(action)}" type="submit">{html.escape(title)}</button>' for action,title in spec.get('actions') or [('save','Envoyer à GameDeck')])
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="{viewport}"><meta name="referrer" content="no-referrer"><title>GameDeck</title>
<style>body{{font-family:system-ui,sans-serif;background:#0e141b;color:#e8eef5;margin:0;padding:24px;max-width:620px}}h1{{font-size:20px}}label{{display:block;margin:12px 0 4px;font-size:13px}}input,textarea{{display:block;width:100%;box-sizing:border-box;margin-top:5px;padding:12px;border-radius:8px;border:1px solid #536273;background:#17212b;color:#fff;font-size:15px}}textarea{{font:13px monospace}}a.l{{display:block;margin:8px 0;padding:12px;border-radius:8px;background:#22303d;color:#8fd0ff;word-break:break-all}}input.p{{display:block;width:auto;padding:0;margin:12px 0;border:2px solid #1a9fff;border-radius:6px;background:#fff}}p.r label{{display:inline-block;margin-right:18px;font-size:15px}}p.r input{{display:inline;width:auto;margin:0 6px 0 0}}button{{margin-top:12px;width:100%;padding:14px;font-size:16px;border:0;border-radius:8px;background:#1a9fff;color:#fff}}.m{{opacity:.7;font-size:13px;line-height:1.4}}.e{{color:#ff8080}}.ok{{color:#7dff9a}}</style></head><body>
<h1>GameDeck · {html.escape(label)}</h1>{message}<p class="m">{html.escape(str(spec.get('intro') or ''))}</p>{links}<form method="post">{radios}{picture}{''.join(fields)}{buttons}</form><p class="m">Session temporaire, expire à {html.escape(expires)}. Réseau local non chiffré : à utiliser à la maison uniquement.</p></body></html>'''
