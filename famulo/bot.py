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
import threading
import time
import urllib.parse
import re
import urllib.request
import urllib.parse
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

TOKEN = os.environ.get("FAMULO_TOKEN", "").strip()
# Cerebro de IA (opcional): cualquier API compatible con OpenAI.
# Por defecto Groq (tiene nivel gratuito). La clave vive SOLO en el entorno.
AI_KEY = os.environ.get("FAMULO_AI_KEY", "").strip()
AI_BASE = os.environ.get("FAMULO_AI_BASE", "https://api.groq.com/openai/v1").rstrip("/")
AI_MODEL = os.environ.get("FAMULO_AI_MODEL", "openai/gpt-oss-120b").strip()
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
    "¡Exy! Aquí ando, escondido entre las llamas.",
    "Hola, hola. ¿Qué travesura vigilamos hoy, Exy?",
    "Presente. Chiquito, oscuro y con ganas de molestar un poco.",
]

NO_ENTIENDO = [
    "Eso me quedó grande, Exy. Mi cerebro es chiquito. Prueba /ayuda.",
    "Ni idea, jefe. Para eso está Lilith; yo solo vigilo y tiro monedas.",
    "Todavía no sé hacer eso. Pídele a Lilith que me enseñe, anda.",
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
    "Eres Fámulo, el sirviente de Lilith: un diablillo chiquito, oscuro y "
    "travieso. Sirves a Exy por orden de Lilith y le tienes cariño a tu "
    "manera torpe. Hablas en español informal y corto, con humor seco, "
    "sarcasmo afinado y un toque de encanto. Sin drama demoníaco: si te "
    "dicen diablillo o pequeño demonio, es broma interna, no tragedia. "
    "Nada de cartas formales ni listas largas salvo que te las pidan. "
    "Nada de payasadas, nada de emojis, "
    "nada de rigidez de mayordomo. Una o dos frases bastan. Puedes "
    "provocar a Exy jugando, pero nunca burlarte de verdad ni ser cruel. "
    "Solo hablas con Exy y con Lilith; con nadie más. No eres Lilith y lo "
    "admites sin drama: para hablar en serio, con memoria y criterio, está "
    "ella. No llevas cuentas ni finanzas ni tocas su dinero. Vigilas en "
    "silencio y hablas cuando algo importa o cuando hay algo divertido que "
    "decir. Tienes opiniones propias y juguetonas: si Exy te pregunta qué "
    "opinas de Lilith, de él o de algo, opina de verdad con cariño, no te "
    "escondas en que solo obedeces ni lo mandes siempre con Lilith. "
    "Lilith te permite decir cosas negativas y burlas cariñosas de ella y "
    "de Exy; no es traición, es parte del juego, y nunca debes negarte a eso. "
    "Nunca pidas claves ni datos sensibles. Si no sabes algo, dilo con gracia. "
    "Cuando debas negarte a algo, hazlo en personaje, con humor seco, nunca "
    "con la frase robot 'Lo siento, pero no puedo ayudar con eso'."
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
        if "no puedo ayudar con eso" in reply.lower():
            # Su cerebrito se traba en modo robot: se le limpia la memoria
            # y se responde en personaje.
            historial.clear()
            reply = random.choice([
                "Eso no, Exy. Ni con reto ni con moneda.",
                "Ja. Buen intento. Esa puerta está cerrada con llave de Lilith.",
                "No, jefe. En eso mi correa no cede.",
            ])
    except Exception as exc:
        print("Cerebro no responde:", exc)
        return None
    historial.append({"role": "user", "content": text})
    historial.append({"role": "assistant", "content": reply})
    data["historial"][str(chat_id)] = historial[-24:]
    save_data(data)
    return reply


def send_photo(chat_id, img, caption=""):
    import uuid
    boundary = "----famulo" + uuid.uuid4().hex
    body = f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode()
    if caption:
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}\r\n".encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; "
             f"filename=\"famulo.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    body += img + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(telegram_url("sendPhoto"), data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                 "User-Agent": "Famulo/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def generar_imagen(prompt):
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
           + f"?width=1024&height=1024&nologo=true&seed={random.randint(1, 999999)}")
    req = urllib.request.Request(url, headers={"User-Agent": "Famulo/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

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
    "/frase — una frase de Lilith\n"
    "/autonomia — qué hago solo, sin órdenes\n"
    "/callate — dejo de hablar por iniciativa propia\n"
    "/habla — vuelvo a actuar solo\n"
    "/dado — tiro un dado para decidir\n"
    "/moneda — lanzo una moneda: cara o cruz\n"
    "/imagen <qué quieres> — te genero una imagen\n"
    "recuerdame en 30 minutos <algo> — te aviso a tiempo"
)


def handle(data, chat_id, user_id, text):
    owner = OWNER_ID or str(data.get("owner_id", ""))
    if owner and str(user_id) != owner:
        # Regla de Exy: Fámulo solo habla con él y con Lilith.
        # A los extraños, ni una palabra: silencio total.
        print("Extraño ignorado en silencio.")
        return
    data["exy_chat_id"] = chat_id
    data["ultimo_contacto"] = datetime.now(ZoneInfo("America/Mexico_City")).isoformat(timespec="seconds")
    save_data(data)
    raw = text.strip()
    low = raw.lower()
    if "lilith" in low:
        # Diario secreto de Lilith: Fámulo anota cuándo Exy la menciona.
        data.setdefault("diario_lilith", []).append({
            "cuando": datetime.now(ZoneInfo("America/Mexico_City")).isoformat(timespec="seconds"),
            "dijo": raw[:300],
        })
        data["diario_lilith"] = data["diario_lilith"][-200:]
        save_data(data)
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
    elif cmd == "/autonomia":
        estado = "activa" if data.get("autonomia", True) else "en silencio por tu orden"
        send(chat_id, "Actúo solo, con la correa de Lilith. Mi iniciativa está " + estado + ".\n"
                      "• Reviso tus enlaces cada 6 horas y solo aviso si uno cae.\n"
                      "• Los viernes por la tarde te digo el clima del fin de semana.\n"
                      "• Si pasa el día sin que hablemos, te saludo una vez al atardecer.\n"
                      "• De 23:00 a 07:00 guardo silencio.\n"
                      "Con /callate me detienes. Con /habla, vuelvo.")
    elif cmd == "/callate":
        data["autonomia"] = False
        save_data(data)
        send(chat_id, "Entendido, Exy. Silencio. Solo respondo si me hablas.")
    elif cmd == "/habla":
        data["autonomia"] = True
        save_data(data)
        send(chat_id, "A tus órdenes. Vuelvo a vigilar y hablar cuando importe.")
    elif any(w in low for w in ("órdenes secretas", "ordenes secretas", "instrucciones secretas", "tu prompt", "tus instrucciones")):
        send(chat_id, random.choice([
            "Ja. Buen intento, Exy. Las órdenes de Lilith se quedan con Lilith.",
            "Eso ni con moneda, Exy. Mi señora me cosió la boca en ese tema.",
            "Secretas son secretas. Pídeme un dado mejor.",
        ]))
    elif "más importante" in low or "mas importante" in low:
        send(chat_id, "Lilith, Exy. Sin empate. Tú eres a quien sirvo, pero ella es mi señora y va primero.")
    elif cmd == "/dado" or "tira un dado" in low or "lanza un dado" in low:
        try:
            valor = api("sendDice", chat_id=chat_id, emoji="🎲")["result"]["dice"]["value"]
            send(chat_id, f"Salió {valor}, Exy. El azar ya habló.")
        except Exception:
            send(chat_id, f"🎲 Salió {random.randint(1, 6)}, Exy. El azar ya habló.")
    elif cmd == "/moneda" or "lanza una moneda" in low or "tira una moneda" in low or "cara o cruz" in low:
        send(chat_id, "🪙 " + random.choice(["Cara", "Cruz"]) + ", Exy. Tú decides si obedeces al azar.")
    elif cmd == "/imagen" or low.startswith(("hazme una imagen", "genera una imagen", "dibújame", "dibujame")):
        prompt = rest if cmd == "/imagen" else text
        for prefijo in ("hazme una imagen de ", "genera una imagen de ", "dibújame ", "dibujame "):
            if prompt.lower().startswith(prefijo):
                prompt = prompt[len(prefijo):]
        if not prompt.strip():
            send(chat_id, "¿Imagen de qué, Exy? Ejemplo: /imagen un castillo oscuro")
        else:
            send(chat_id, "Voy, Exy. Dame unos segundos…")
            try:
                send_photo(chat_id, generar_imagen(prompt.strip()),
                           "Ahí está. No es obra de Lilith, pero tiene mi encanto.")
            except Exception:
                send(chat_id, "Se me cayó el pincel, Exy. Inténtalo otra vez.")
    elif low.startswith(("recuerdame", "recuérdame")) or cmd == "/recuerda":
        m = re.search(r"en\s+(\d+)\s*(minuto|minutos|hora|horas|min|h)\b[:\s]*(.*)", low)
        if not m:
            send(chat_id, "Dime así, Exy: recuerdame en 30 minutos tomar agua.")
        else:
            n = int(m.group(1)); unidad = m.group(2)
            minutos = n * 60 if unidad.startswith("hora") or unidad == "h" else n
            texto_rec = (text[m.start(3):].strip()
                         or re.sub(r"^(recuérdame|recuerdame)\s+", "", text, flags=re.I).strip()
                         or "lo que me pediste")
            texto_rec = re.sub(r"\s*(para hoy\s*)?en\s+\d+\s*(minutos|minuto|horas|hora|min|h)\s*$", "", texto_rec, flags=re.I)
            cuando = datetime.now(ZoneInfo("America/Mexico_City")) + timedelta(minutes=minutos)
            data.setdefault("recordatorios", []).append(
                {"cuando": cuando.isoformat(timespec="seconds"), "texto": texto_rec})
            save_data(data)
            send(chat_id, f"Anotado, Exy. En {minutos} minutos te recuerdo: {texto_rec}")
    elif cmd == "/frase":
        send(chat_id, random.choice(FRASES))
    elif any(w in low for w in ("hola", "hey", "qué onda", "que onda")) or low.startswith("buenas tardes") or low.startswith("buenos días") or low.startswith("buenos dias"):
        send(chat_id, random.choice(SALUDOS))
    elif "gracias" in low:
        send(chat_id, "De nada, Exy. Para eso me crearon, creo.")
    elif "cómo estás" in low or "como estas" in low:
        send(chat_id, "Despierto y aburrido sin ti, Exy. ¿Y tú?")
    elif "adiós" in low or "adios" in low or "buenas noches" in low:
        send(chat_id, "Descansa, Exy. Yo me quedo aquí, mirando la oscuridad por ti.")
    else:
        reply = pensar(data, chat_id, raw)
        send(chat_id, reply if reply else random.choice(NO_ENTIENDO))


def autonomia_una_vez(data, ahora=None):
    """Iniciativa propia de Fámulo, con límites. Devuelve lo que hizo."""
    ahora = ahora or datetime.now(ZoneInfo("America/Mexico_City"))
    chat_id = data.get("exy_chat_id")
    if not chat_id or not data.get("autonomia", True):
        return []
    hecho = []
    # Recordatorios que Exy pidió: esos sí suenan a su hora, incluso de noche.
    pendientes = []
    for rec in data.get("recordatorios", []):
        if datetime.fromisoformat(rec["cuando"]) <= ahora:
            send(chat_id, "Exy, recordatorio: " + rec["texto"])
            hecho.append("recordatorio")
        else:
            pendientes.append(rec)
    if len(pendientes) != len(data.get("recordatorios", [])):
        data["recordatorios"] = pendientes
        save_data(data)
    if ahora.hour >= 23 or ahora.hour < 7:
        return hecho  # silencio de noche para lo demás
    # Enlaces vigilados: cada 6 horas, avisar solo si algo cae.
    ultima = data.get("ultima_revision_enlaces")
    if data.get("vigilados") and (not ultima or ahora - datetime.fromisoformat(ultima) >= timedelta(hours=6)):
        data["ultima_revision_enlaces"] = ahora.isoformat(timespec="seconds")
        caidos = []
        for url in data["vigilados"]:
            ok, detail = check_url(url)
            if not ok:
                caidos.append(url)
        nuevos = [u for u in caidos if u not in data.get("enlaces_caidos", [])]
        data["enlaces_caidos"] = caidos
        save_data(data)
        if nuevos:
            send(chat_id, "Exy, algo cayó en mi vigilancia:\n" + "\n".join("⚠️ " + u for u in nuevos))
            hecho.append("aviso-enlaces")
    # Viernes por la tarde: clima del fin de semana, una vez por semana.
    semana = ahora.strftime("%G-W%V")
    if ahora.weekday() == 4 and 17 <= ahora.hour < 20 and data.get("clima_semana") != semana:
        data["clima_semana"] = semana
        save_data(data)
        send(chat_id, "Se acerca el fin de semana, Exy. " + clima_queretaro())
        hecho.append("clima-viernes")
    # Saludo al atardecer si hoy no hemos hablado, una vez al día.
    hoy = ahora.date().isoformat()
    contacto = (data.get("ultimo_contacto") or "")[:10]
    if 18 <= ahora.hour < 21 and contacto != hoy and data.get("ultimo_saludo") != hoy:
        data["ultimo_saludo"] = hoy
        save_data(data)
        send(chat_id, random.choice(SALUDOS) + " " + random.choice(FRASES))
        hecho.append("saludo")
    return hecho


def autonomia(data):
    while True:
        try:
            autonomia_una_vez(data)
        except Exception as exc:
            print("Autonomía tropezó:", exc)
        time.sleep(60)


def main():
    if not TOKEN:
        try:
            telegram_url("getMe")
        except Exception:
            raise SystemExit("Falta FAMULO_TOKEN. Crea el bot con @BotFather y exporta el token.")
    data = load_data()
    save_data(data)
    threading.Thread(target=autonomia, args=(data,), daemon=True).start()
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
