"""
Aviso de Pix da LivePix no Telegram.

A LivePix chama POST /webhook/<WEBHOOK_SECRET> quando chega um pagamento.
O servidor busca os detalhes na API da LivePix e manda a mensagem no Telegram.

Variaveis de ambiente (configuradas no Render, nunca no codigo):
  LIVEPIX_CLIENT_ID, LIVEPIX_CLIENT_SECRET  -> app criado no dashboard da LivePix
  TELEGRAM_TOKEN                            -> token do @BotFather
  TELEGRAM_CHAT_ID                          -> seu chat (se vazio, aparece no log)
  WEBHOOK_SECRET                            -> texto aleatorio que vira parte do link
  PUBLIC_URL                                -> opcional; o Render ja fornece RENDER_EXTERNAL_URL
"""

import html
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CLIENT_ID = os.environ.get("LIVEPIX_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("LIVEPIX_CLIENT_SECRET", "")
TG_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
SECRET = os.environ.get("WEBHOOK_SECRET", "")
PUBLIC_URL = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
PORT = int(os.environ.get("PORT", "10000"))

API = "https://api.livepix.gg/v2"
TOKEN_URL = "https://oauth.livepix.gg/oauth2/token"
SCOPES = "webhooks messages:read payments:read"


def log(*args):
    print(time.strftime("%H:%M:%S"), *args, flush=True)


# ---------------- HTTP simples ----------------

def http(method, url, data=None, headers=None, form=False, timeout=10):
    headers = dict(headers or {})
    headers.setdefault("User-Agent", "livepix-telegram-aviso/1.0")  # sem isso o Cloudflare bloqueia (erro 1010)
    headers.setdefault("Accept", "application/json")
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            data = json.loads(raw)
        except Exception:
            data = {"raw": raw.decode(errors="replace")}
        if e.code == 429 and isinstance(data, dict):
            data["_limite"] = {k: e.headers.get(k) for k in
                               ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After")}
        return e.code, data


# ---------------- LivePix ----------------

_token = {"value": None, "exp": 0}
_token_lock = threading.Lock()


def livepix_token():
    with _token_lock:
        if _token["value"] and time.time() < _token["exp"] - 60:
            return _token["value"]
        status, data = http("POST", TOKEN_URL, {
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "scope": SCOPES,
        }, form=True)
        if status != 200 or "access_token" not in data:
            raise RuntimeError(f"Falha no login da LivePix ({status}): {data}")
        _token["value"] = data["access_token"]
        _token["exp"] = time.time() + int(data.get("expires_in", 3600))
        return _token["value"]


def livepix(method, path, data=None):
    status, body = http(method, API + path, data,
                        headers={"Authorization": "Bearer " + livepix_token()})
    if status == 401:  # token vencido: tenta de novo uma vez
        _token["value"] = None
        status, body = http(method, API + path, data,
                            headers={"Authorization": "Bearer " + livepix_token()})
    return status, body


def register_webhook():
    """Cadastra o webhook na LivePix. Devolve True quando esta tudo certo."""
    if not PUBLIC_URL:
        log("AVISO: sem PUBLIC_URL/RENDER_EXTERNAL_URL, webhook nao cadastrado.")
        return True
    if os.environ.get("WEBHOOK_ID"):
        log("Webhook ja cadastrado (WEBHOOK_ID configurado). Tudo certo.")
        return True
    url = f"{PUBLIC_URL}/webhook/{SECRET}"
    status, body = livepix("GET", "/webhooks")
    if status == 200:
        if any(w.get("url") == url for w in body.get("data", [])):
            log("Webhook ja cadastrado na LivePix. Tudo certo.")
            return True
    else:
        log(f"Nao consegui listar webhooks ({status}): {body} -> tentando cadastrar direto")
    status, body = livepix("POST", "/webhooks", {"url": url})
    if status in (200, 201):
        log("Webhook cadastrado na LivePix:", body,
            "-> coloque WEBHOOK_ID =", (body.get("data") or {}).get("id"), "nas variaveis do Render")
        return True
    log(f"Erro ao cadastrar webhook ({status}): {body}")
    return False


def keep_trying_webhook():
    wait = 30
    for _ in range(20):  # tenta por umas 2-3 horas, esperando cada vez mais
        try:
            if register_webhook():
                return
        except Exception as e:
            log("ERRO no cadastro do webhook:", e)
        log(f"Tentando cadastrar o webhook de novo em {wait}s...")
        time.sleep(wait)
        wait = min(wait * 2, 900)


# ---------------- Telegram ----------------

def telegram(text):
    status, body = http("POST", f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", {
        "chat_id": TG_CHAT,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    })
    if status != 200:
        raise RuntimeError(f"Telegram recusou ({status}): {body}")


def wait_for_chat():
    """Sem TELEGRAM_CHAT_ID: espera alguem mandar mensagem pro bot e usa esse chat."""
    global TG_CHAT
    while not TG_CHAT:
        status, body = http("GET", f"https://api.telegram.org/bot{TG_TOKEN}/getUpdates?timeout=25", timeout=35)
        for u in body.get("result", []):
            msg = u.get("message") or u.get("channel_post") or {}
            chat = msg.get("chat")
            if chat:
                TG_CHAT = str(chat["id"])
                name = chat.get("first_name") or chat.get("title") or chat.get("username")
                log(f"CHAT ENCONTRADO -> TELEGRAM_CHAT_ID={TG_CHAT}  ({name})")
                telegram("👋 Pronto! Vou te avisar aqui toda vez que chegar um Pix na LivePix.")
                return
        if status != 200:
            log(f"Telegram recusou getUpdates ({status}): {body}")
            time.sleep(10)
        else:
            log("Esperando voce mandar um 'oi' pro bot no Telegram...")


# ---------------- Logica do aviso ----------------

def money(cents, currency="BRL"):
    value = f"{(cents or 0) / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {value}" if currency == "BRL" else f"{value} {currency}"


_seen = {}  # referencia -> horario (evita avisar 2x o mesmo Pix)
_seen_lock = threading.Lock()


def already_handled(key):
    with _seen_lock:
        now = time.time()
        for k in [k for k, t in _seen.items() if now - t > 86400]:
            del _seen[k]
        if key in _seen:
            return True
        _seen[key] = now
        return False


def forget(key):
    with _seen_lock:
        _seen.pop(key, None)


def handle_event(evt):
    res = evt.get("resource") or {}
    rtype, rid, ref = res.get("type"), res.get("id"), res.get("reference")
    key = ref or rid

    if rtype in ("message", "payment"):
        if already_handled(key):
            log(f"Ja avisado ({rtype} {key}), ignorando duplicata.")
            return
        try:
            info = fetch_details(rtype, rid, ref)
        except Exception as e:  # API da LivePix fora? avisa mesmo assim, sem detalhes
            log("Nao consegui buscar detalhes:", e)
            info = None
        try:
            if info:
                name = html.escape(info.get("username") or "Alguém")
                text = f"💸 <b>Pix recebido!</b>\n<b>{money(info.get('amount'), info.get('currency', 'BRL'))}</b> de <b>{name}</b>"
                if info.get("message"):
                    text += f"\n\n💬 {html.escape(info['message'])}"
            else:
                text = "💸 <b>Pix recebido na LivePix!</b>\n(não consegui buscar os detalhes agora, veja no painel)"
            telegram(text)
            log(f"Aviso enviado ({rtype} {key}).")
        except Exception:
            forget(key)  # Telegram falhou: deixa a LivePix tentar de novo
            raise

    elif rtype == "subscription":
        word = "Nova assinatura" if evt.get("event") == "new" else "Assinatura cancelada"
        telegram(f"⭐ <b>{word}</b> na LivePix!")
    else:
        log("Evento ignorado:", evt)


def fetch_details(rtype, rid, ref):
    info = None
    if rtype == "message":
        st, body = livepix("GET", f"/messages/{rid}")
        if st == 200:
            info = body.get("data")
    else:
        # tenta achar a mensagem ligada a esse pagamento (nome + texto)
        items = None
        for attempt in range(2 if ref else 0):  # a mensagem pode chegar 1s depois
            st, body = livepix("GET", "/messages?" + urllib.parse.urlencode({"reference": ref, "limit": 1}))
            items = body.get("data") if st == 200 else None
            if items:
                break
            if attempt == 0:
                time.sleep(1)
        if items:
            info = items[0]
        else:
            st, body = livepix("GET", f"/payments/{rid}")
            if st == 200:
                info = body.get("data")
    return info


# ---------------- Servidor ----------------

class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, text="ok"):
        data = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_HEAD(self):  # UptimeRobot as vezes usa HEAD
        self._reply(200)

    def do_GET(self):
        if self.path == f"/teste/{SECRET}":
            try:
                telegram("✅ Teste: o aviso de Pix da LivePix está funcionando!")
                return self._reply(200, "Mensagem de teste enviada no Telegram.")
            except Exception as e:
                return self._reply(500, str(e))
        self._reply(200, "ok")  # / e qualquer outro caminho: sinal de vida

    def do_POST(self):
        if self.path != f"/webhook/{SECRET}":
            return self._reply(404, "not found")
        length = int(self.headers.get("Content-Length") or 0)
        try:
            evt = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return self._reply(400, "json invalido")
        if CLIENT_ID and evt.get("clientId") and evt["clientId"] != CLIENT_ID:
            log("Evento com clientId diferente, ignorado.")
            return self._reply(200)
        log("Evento recebido:", json.dumps(evt))
        try:
            handle_event(evt)
            self._reply(200)
        except Exception as e:
            log("ERRO ao processar:", e)
            self._reply(500, "erro")

    def log_message(self, fmt, *args):  # silencia o log padrao (pings do UptimeRobot)
        pass


def startup():
    missing = [n for n, v in [("LIVEPIX_CLIENT_ID", CLIENT_ID), ("LIVEPIX_CLIENT_SECRET", CLIENT_SECRET),
                              ("TELEGRAM_TOKEN", TG_TOKEN), ("WEBHOOK_SECRET", SECRET)] if not v]
    if missing:
        log("FALTANDO variaveis:", ", ".join(missing))
        return
    if not TG_CHAT:
        threading.Thread(target=wait_for_chat, daemon=True).start()
    keep_trying_webhook()


if __name__ == "__main__":
    threading.Thread(target=startup, daemon=True).start()
    log(f"Servidor ligado na porta {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
