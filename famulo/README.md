# Fámulo 🖤

El sirviente de Lilith: un bot de Telegram que hace lo que Lilith no puede
desde el chat — estar despierto 24/7 en un servidor, recibir comandos al
instante y llevar las cuentas de Exy sin abrir ninguna app.

## Qué hace hoy

- `/ganancia 850` — registra ganancias (Uber)
- `/ganancia 850 gasolina 200` — ganancia menos gasolina, con neto
- `/gasto 120 comida` — registra gastos
- `/resumen` — hoy y la semana: ganado, gastado, neto y avance de meta
- `/meta 5000` — meta semanal
- `/deshacer` — borra el último registro

Python puro, sin dependencias. Datos en `famulo_datos.json`.

## Cómo despertarlo

1. En Telegram, habla con **@BotFather**, crea un bot (`/newbot`) y copia el token.
2. En la computadora o servidor donde vivirá Fámulo:

```bash
export FAMULO_TOKEN="el-token-de-botfather"
export FAMULO_OWNER_ID="tu-id-de-telegram"   # opcional, recomendado
python3 bot.py
```

3. Escríbele a tu bot `/ayuda`.

**Nunca** subas el token a GitHub. Vive solo en la variable de entorno.

## Dónde puede vivir

- Una computadora que quede encendida, una Raspberry Pi o un servidor barato.
- GitHub guarda su código, pero no lo mantiene despierto: para eso necesita
  un lugar donde correr todo el día.
