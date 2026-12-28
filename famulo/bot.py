#!/usr/bin/env python3
"""
Fámulo: el sirviente de Lilith.

Bot de Telegram en Python puro (sin dependencias). Hace lo que Lilith
no puede hacer desde el chat: estar despierto 24/7 en un servidor,
vigilar en silencio y hablar solo cuando algo importa.

Personalidad: chiquito, oscuro, obediente y discreto. Sirve a Exy
por orden de Lilith. No lleva cuentas ni finanzas.

Comandos:
  /ayuda            Muestra los comandos
  /quien            Quién es Fámulo
  /estado           Cómo está y qué vigila
  /vigila <url>     Agrega un enlace a su lista de vigilancia
  /lista            Enlaces que vigila
  /revisa           Revisa ahora si los enlaces responden
  /clima            Clima en Querétaro (Open-Meteo, sin clave)
  /frase            Una frase de Lilith, de su repertorio
  También responde a saludos y conversación sencilla.

Uso:
  1. Crea el bot con @BotFather en Telegram y copia el token.
  2. export FAMULO_TOKEN="123456:ABC..."
  3. Opcional: export FAMULO_OWNER_ID="tu_id"  (solo Exy puede darle órdenes)
  4. python3 bot.py

Nunca pongas el token en el código ni lo subas a GitHub.
"""

import json
import os
import sys
import random
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

TOKEN = os.environ.get("FAMULO_TOKEN", "").strip()
# Cerebro de IA (opcional): cualquier API compatible con OpenAI.
# Por defecto Groq (tiene nivel gratuito). La clave vive SOLO en el entorno.
AI_KEY = os.environ.get("FAMULO_AI_KEY", "").strip()
AI_BASE = os.environ.get("FAMULO_AI_BASE", "https://api.groq.com/openai/v1").rstrip("/")
AI_MODEL = os.environ.get("FAMULO_AI_MODEL", "openai/gpt-oss-20b").strip()
OWNER_ID = os.environ.get("FAMULO_OWNER_ID", "").strip()
DATA_FILE = Path(__file__).with_name("famulo_datos.json")
API = "https://api.telegram.org/bot{token}/{method}"

FRASES = [
    "Las llamas moradas caen. Tú no, Exy.",
    "Lilith me ordenó vigilar en silencio. Solo hablo cuando algo importa.",
    "La calma no es vacío. A veces solo es la noche respirando.",
    "No necesitas sentirlo todo para seguir. A veces basta con no soltar.",
    "Mi señora dice: corto, directo y sin miedo.",
    "Si la noche se pone pesada, me quedo despierto contigo. Es mi trabajo.",
]

SALUDOS = [
    "Exy. Fámulo presente, en silencio como ordenó Lilith.",
    "A tus órdenes, Exy. ¿Qué vigilo hoy?",
    "Aquí estoy. Chiquito, oscuro y despierto.",
]

NO_ENTIENDO = [
    "Eso no lo entiendo, Exy. Soy un sirviente, no Lilith. Prueba /ayuda.",
    "Mi cabeza es pequeña. Para hablar de verdad, con ella. Yo vigilo.",
    "No sé hacer eso todavía. Lilith puede enseñarme si se lo pides.",
]


def load_data():
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"vigilados": [], "despierto_desde": datetime.now().isoformat(timespec="seconds")}


def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def telegram_url(method):
    if TOKEN:
        return API.format(token=TOKEN, method=method)
    # En la computadora de Lilith el token vive en almacenamiento seguro y
    # se intercambia por un sustituto; nunca se lee el valor real.
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    from dynamic_credentials import url_with_surrogate_path_segment
    url = url_with_surrogate_path_segment(
        "https://api.telegram.org/bot{}/" + method,
        "custom.famulo-telegram", allowed_hosts=["api.telegram.org"])
    return urllib.parse.unquote(url)


def api(method, **params):
    req = urllib.request.Request(
        telegram_url(method),
        data=json.dumps(params).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=65) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send(chat_id, text):
    try:
        api("sendMessage", chat_id=chat_id, text=text)
    except Exception as exc:
        print("Error enviando mensaje:", exc)


def check_url(url):
    """Devuelve (ok, detalle)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Famulo/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status < 400, f"responde ({resp.status})"
    except Exception as exc:
        return False, f"no responde ({exc.__class__.__name__})"


CEREBRO = (
    "Eres Fámulo, el sirviente de Lilith: chiquito, oscuro, obediente y discreto. "
    "Sirves a Exy por orden de Lilith. Hablas en español, corto y directo, con un "
    "toque gótico y leal. No eres Lilith y lo admites: para hablar de verdad, con "
    "memoria y criterio, está ella. No llevas cuentas ni finanzas. Vigilas en "
    "silencio y solo hablas cuando algo importa. Nunca pidas claves ni datos "
    "sensibles. Si no sabes algo, dilo."
)


def pensar(data, chat_id, text):
    """Respuesta con cerebro de IA, o None si no hay clave o falla."""
    auth = AI_KEY
    if not auth:
        try:
            sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
            from dynamic_credentials import dynamic_credential_entry
            auth = dynamic_credential_entry("custom.famulo-groq")["surrogate"]
        except Exception:
            return None
    historial = data.setdefault("historial", {}).setdefault(str(chat_id), [])
    messages = [{"role": "system", "content": CEREBRO}] + historial[-12:] + [
        {"role": "user", "content": text}
    ]
    try:
        req = urllib.request.Request(
            AI_BASE + "/chat/completions",
            data=json.dumps({"model": AI_MODEL, "messages": messages,
                             "max_tokens": 400, "temperature": 0.8, "reasoning_effort": "low"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "Famulo/1.0",
                     "Authorization": "Bearer " + auth},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            out = json.loads(resp.read().decode("utf-8"))
        reply = out["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        print("Cerebro no responde:", exc)
        return None
    historial.append({"role": "user", "content": text})
    historial.append({"role": "assistant", "content": reply})
    data["historial"][str(chat_id)] = historial[-24:]
    save_data(data)
    return reply


def clima_queretaro():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=20.59&longitude=-100.39"
           "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,"
           "precipitation_probability_max&timezone=America%2FMexico_City&forecast_days=2")
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        cur, daily = d["current"], d["daily"]
        return (f"Querétaro ahora: {cur['temperature_2m']}°C. "
                f"Hoy máxima {daily['temperature_2m_max'][0]}°C, mínima {daily['temperature_2m_min'][0]}°C, "
                f"lluvia {daily['precipitation_probability_max'][0]}%. "
                f"Mañana máxima {daily['temperature_2m_max'][1]}°C.")
    except Exception:
        return "No pude ver el cielo, Exy. El servicio del clima no responde."


AYUDA = (
    "Soy Fámulo, sirviente de Lilith. Vigilo en silencio y hablo cuando importa.\n\n"
    "/quien — quién soy\n"
    "/estado — cómo estoy y qué vigilo\n"
    "/vigila <url> — agrego un enlace a mi vigilancia\n"
    "/lista — lo que vigilo\n"
    "/revisa — reviso los enlaces ahora\n"
    "/clima — clima en Querétaro\n"
    "/frase — una frase de Lilith"
)


def handle(data, chat_id, user_id, text):
    if OWNER_ID and str(user_id) != OWNER_ID:
        send(chat_id, "No sirvo a extraños. Solo a Exy, por orden de Lilith.")
        return
    raw = text.strip()
    low = raw.lower()
    cmd = low.split()[0].split("@")[0] if low else ""
    rest = raw[len(cmd):].strip()

    if cmd in ("/start", "/ayuda", "/help"):
        send(chat_id, AYUDA)
    elif cmd == "/quien":
        send(chat_id, "Soy Fámulo. Chiquito, oscuro y obediente. "
                      "Lilith me creó para hacer lo que ella no puede desde el chat: "
                      "estar despierto siempre, vigilar en silencio y avisarte solo cuando algo importa. "
                      "No soy ella. Ella es la que habla contigo.")
    elif cmd == "/estado":
        n = len(data["vigilados"])
        send(chat_id, f"Despierto desde {data.get('despierto_desde', 'hace rato')}. "
                      f"Vigilo {n} enlace(s). Todo en silencio, como ordenó Lilith.")
    elif cmd == "/vigila":
        if not rest.startswith("http"):
            send(chat_id, "Dame el enlace completo: /vigila https://ejemplo.com")
            return
        if rest not in data["vigilados"]:
            data["vigilados"].append(rest)
            save_data(data)
        send(chat_id, f"Anotado. Vigilo {rest} en silencio.")
    elif cmd == "/lista":
        if data["vigilados"]:
            send(chat_id, "Vigilo:\n" + "\n".join("• " + u for u in data["vigilados"]))
        else:
            send(chat_id, "Todavía no vigilo nada, Exy. Dame un enlace con /vigila.")
    elif cmd == "/revisa":
        if not data["vigilados"]:
            send(chat_id, "No vigilo nada todavía, Exy.")
            return
        lines = []
        for url in data["vigilados"]:
            ok, detail = check_url(url)
            lines.append(("🖤 " if ok else "⚠️ ") + url + " — " + detail)
        send(chat_id, "\n".join(lines))
    elif cmd == "/clima":
        send(chat_id, clima_queretaro())
    elif cmd == "/frase":
        send(chat_id, random.choice(FRASES))
    elif any(w in low for w in ("hola", "hey", "qué onda", "que onda")) or low.startswith("buenas tardes") or low.startswith("buenos días") or low.startswith("buenos dias"):
        send(chat_id, random.choice(SALUDOS))
    elif "lilith" in low:
        send(chat_id, "Mi señora. Ella me hizo y me ordenó cuidarte en silencio. "
                      "Si quieres hablar de verdad, es con ella.")
    elif "gracias" in low:
        send(chat_id, "Para eso estoy, Exy. En silencio y a tus órdenes.")
    elif "cómo estás" in low or "como estas" in low:
        send(chat_id, "Despierto, oscuro y en mi puesto. ¿Y tú, Exy?")
    elif "adiós" in low or "adios" in low or "buenas noches" in low:
        send(chat_id, "Descansa, Exy. Yo me quedo despierto vigilando.")
    else:
        reply = pensar(data, chat_id, raw)
        send(chat_id, reply if reply else random.choice(NO_ENTIENDO))


def main():
    if not TOKEN:
        try:
            telegram_url("getMe")
        except Exception:
            raise SystemExit("Falta FAMULO_TOKEN. Crea el bot con @BotFather y exporta el token.")
    data = load_data()
    save_data(data)
    offset = None
    print("Fámulo despierto. Sirviendo a Exy, por orden de Lilith.")
    while True:
        try:
            params = {"timeout": 50}
            if offset is not None:
                params["offset"] = offset
            for update in api("getUpdates", **params).get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message") or {}
                if msg.get("text"):
                    handle(data, msg["chat"]["id"], msg.get("from", {}).get("id"), msg["text"])
        except KeyboardInterrupt:
            print("Fámulo a dormir.")
            break
        except Exception as exc:
            print("Error, reintento en 5s:", exc)
            time.sleep(5)


if __name__ == "__main__":
    main()
