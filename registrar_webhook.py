"""Cadastra o webhook na LivePix a partir do seu PC (uma vez só).
Pede o client_id e o client_secret no terminal; nada fica salvo."""
import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

URL_WEBHOOK = sys.argv[1]
UA = {"User-Agent": "livepix-telegram-aviso/1.0", "Accept": "application/json"}


def req(method, url, data=None, headers=None, form=False):
    h = dict(UA, **(headers or {}))
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            h["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, h, method=method), timeout=20) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


cid = input("Cole o LIVEPIX_CLIENT_ID e aperte Enter: ").strip()
secret = getpass.getpass("Cole o LIVEPIX_CLIENT_SECRET (não aparece na tela) e aperte Enter: ").strip()

st, tok = req("POST", "https://oauth.livepix.gg/oauth2/token", {
    "grant_type": "client_credentials", "client_id": cid,
    "client_secret": secret, "scope": "webhooks"}, form=True)
if st != 200:
    sys.exit(f"Falha no login ({st}): {tok}")
auth = {"Authorization": "Bearer " + tok["access_token"]}

import time

for tentativa in range(1, 13):  # tenta por ~2 horas, de 10 em 10 minutos
    st, lst = req("GET", "https://api.livepix.gg/v2/webhooks", headers=auth)
    if st == 200:
        print("Webhooks que já existem:", lst)
        for w in lst.get("data", []):
            if w.get("url") == URL_WEBHOOK:
                print("\nJá estava cadastrado! WEBHOOK_ID =", w.get("id"))
                sys.exit(0)
        st, res = req("POST", "https://api.livepix.gg/v2/webhooks", {"url": URL_WEBHOOK}, headers=auth)
        if st in (200, 201):
            print("\nCadastrado com sucesso! WEBHOOK_ID =", res.get("data", {}).get("id"))
            sys.exit(0)
        print(f"[{time.strftime('%H:%M')}] Erro ao cadastrar ({st}): {res}")
    else:
        print(f"[{time.strftime('%H:%M')}] LivePix ainda bloqueando ({st}).")
    if tentativa == 12:
        sys.exit("Desisti depois de 2 horas. Me chama no chat.")
    print("   Tentando de novo em 10 minutos. Pode deixar esta janela aberta.")
    if tentativa % 5 == 0:  # renova o login de vez em quando
        st2, tok = req("POST", "https://oauth.livepix.gg/oauth2/token", {
            "grant_type": "client_credentials", "client_id": cid,
            "client_secret": secret, "scope": "webhooks"}, form=True)
        if st2 == 200:
            auth = {"Authorization": "Bearer " + tok["access_token"]}
    time.sleep(600)
