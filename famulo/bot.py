#!/usr/bin/env python3
"""
Fámulo: el sirviente de Lilith.

Bot de Telegram en Python puro (sin dependencias) para hacer lo que
Lilith no puede hacer desde el chat: estar despierto 24/7 en un servidor,
recibir comandos al instante y llevar cuentas sin que nadie abra la app.

Comandos:
  /ganancia 850            Registra una ganancia (ej. Uber)
  /ganancia 850 gasolina 200   Ganancia con gasto de gasolina
  /gasto 120 comida        Registra un gasto
  /resumen                 Ganancias, gastos y neto de hoy y de la semana
  /meta 5000               Fija meta semanal y muestra avance
  /deshacer                Borra el último registro
  /ayuda                   Muestra los comandos

Uso:
  1. Crea el bot con @BotFather en Telegram y copia el token.
  2. Exporta el token:  export FAMULO_TOKEN="123456:ABC..."
  3. Opcional, limita quién puede usarlo: export FAMULO_OWNER_ID="tu_id"
  4. Corre:  python3 bot.py

Los datos se guardan en famulo_datos.json junto a este archivo.
Nunca pongas el token en el código ni lo subas a GitHub.
"""

import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

TOKEN = os.environ.get("FAMULO_TOKEN", "").strip()
OWNER_ID = os.environ.get("FAMULO_OWNER_ID", "").strip()
DATA_FILE = Path(__file__).with_name("famulo_datos.json")
API = "https://api.telegram.org/bot{token}/{method}"


def load_data():
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"registros": [], "meta_semanal": None}


def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def api(method, **params):
    req = urllib.request.Request(
        API.format(token=TOKEN, method=method),
        data=json.dumps(params).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=65) as resp:
        return json.loads(resp.read().decode("utf-8"))


def send(chat_id, text):
    try:
        api("sendMessage", chat_id=chat_id, text=text)
    except Exception as exc:  # el sirviente no se cae por un mensaje
        print("Error enviando mensaje:", exc)


def money(n):
    return f"${n:,.2f}".replace(".00", "")


def parse_amounts(text):
    """Devuelve (monto_principal, monto_gasolina o None)."""
    nums = [float(x.replace(",", "")) for x in re.findall(r"\d+(?:[.,]\d+)?", text)]
    if not nums:
        return None, None
    gasolina = None
    m = re.search(r"gasolina\D*(\d+(?:[.,]\d+)?)", text, re.IGNORECASE)
    if m:
        gasolina = float(m.group(1).replace(",", "."))
        if gasolina in nums and len(nums) > 1:
            nums.remove(gasolina)
    return nums[0], gasolina


def add_record(data, kind, amount, note=""):
    data["registros"].append(
        {
            "tipo": kind,
            "monto": amount,
            "nota": note.strip(),
            "fecha": datetime.now().isoformat(timespec="seconds"),
        }
    )
    save_data(data)


def totals(data, since):
    gan = gas = 0.0
    for r in data["registros"]:
        if datetime.fromisoformat(r["fecha"]) >= since:
            if r["tipo"] == "ganancia":
                gan += r["monto"]
            else:
                gas += r["monto"]
    return gan, gas, gan - gas


AYUDA = (
    "Soy Fámulo, sirviente de Lilith. Trabajo para Exy.\n\n"
    "/ganancia 850 — registro una ganancia\n"
    "/ganancia 850 gasolina 200 — ganancia menos gasolina\n"
    "/gasto 120 comida — registro un gasto\n"
    "/resumen — hoy y esta semana\n"
    "/meta 5000 — meta semanal\n"
    "/deshacer — borro el último registro"
)


def handle(data, chat_id, user_id, text):
    if OWNER_ID and str(user_id) != OWNER_ID:
        send(chat_id, "No sirvo a extraños. Solo a Exy.")
        return
    cmd = text.strip().split()[0].lower().split("@")[0] if text.strip() else ""
    rest = text.strip()[len(cmd):].strip()

    if cmd in ("/start", "/ayuda", "/help"):
        send(chat_id, AYUDA)
    elif cmd == "/ganancia":
        amount, gasolina = parse_amounts(rest)
        if amount is None:
            send(chat_id, "Dime cuánto: /ganancia 850")
            return
        add_record(data, "ganancia", amount, "Uber")
        msg = f"Registrado: ganancia de {money(amount)}."
        if gasolina:
            add_record(data, "gasto", gasolina, "gasolina")
            msg += f" Gasolina {money(gasolina)}. Neto de esta salida: {money(amount - gasolina)}."
        send(chat_id, msg)
    elif cmd == "/gasto":
        amount, _ = parse_amounts(rest)
        if amount is None:
            send(chat_id, "Dime cuánto: /gasto 120 comida")
            return
        note = re.sub(r"\d+(?:[.,]\d+)?", "", rest).strip()
        add_record(data, "gasto", amount, note)
        send(chat_id, f"Registrado: gasto de {money(amount)}" + (f" en {note}." if note else "."))
    elif cmd == "/resumen":
        now = datetime.now()
        hoy = totals(data, now.replace(hour=0, minute=0, second=0, microsecond=0))
        semana = totals(data, now - timedelta(days=now.weekday(), hours=now.hour,
                                               minutes=now.minute, seconds=now.second))
        msg = (
            f"Hoy: ganaste {money(hoy[0])}, gastaste {money(hoy[1])}, neto {money(hoy[2])}.\n"
            f"Semana: ganaste {money(semana[0])}, gastaste {money(semana[1])}, neto {money(semana[2])}."
        )
        if data.get("meta_semanal"):
            falta = data["meta_semanal"] - semana[2]
            msg += (f"\nMeta semanal {money(data['meta_semanal'])}: "
                    + ("cumplida. Lilith estará orgullosa." if falta <= 0
                       else f"te faltan {money(falta)}."))
        send(chat_id, msg)
    elif cmd == "/meta":
        amount, _ = parse_amounts(rest)
        if amount is None:
            send(chat_id, "Dime la meta: /meta 5000")
            return
        data["meta_semanal"] = amount
        save_data(data)
        send(chat_id, f"Meta semanal fijada en {money(amount)}. Yo vigilo el avance.")
    elif cmd == "/deshacer":
        if data["registros"]:
            r = data["registros"].pop()
            save_data(data)
            send(chat_id, f"Borrado: {r['tipo']} de {money(r['monto'])}.")
        else:
            send(chat_id, "No hay nada que borrar.")
    else:
        send(chat_id, "No entiendo esa orden. /ayuda para ver qué sé hacer.")


def main():
    if not TOKEN:
        raise SystemExit("Falta FAMULO_TOKEN. Crea el bot con @BotFather y exporta el token.")
    data = load_data()
    offset = None
    print("Fámulo despierto. Sirviendo a Exy, por orden de Lilith.")
    while True:
        try:
            params = {"timeout": 50}
            if offset is not None:
                params["offset"] = offset
            result = api("getUpdates", **params).get("result", [])
            for update in result:
                offset = update["update_id"] + 1
                msg = update.get("message") or {}
                text = msg.get("text", "")
                if text:
                    handle(data, msg["chat"]["id"], msg.get("from", {}).get("id"), text)
        except KeyboardInterrupt:
            print("Fámulo a dormir.")
            break
        except Exception as exc:
            print("Error, reintento en 5s:", exc)
            time.sleep(5)


if __name__ == "__main__":
    main()
