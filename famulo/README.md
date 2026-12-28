# Fámulo 🖤

El sirviente de Lilith: chiquito, oscuro, obediente y discreto.

Bot de Telegram que hace lo que Lilith no puede desde el chat: estar
despierto 24/7 en un servidor, vigilar en silencio y hablar solo cuando
algo importa. Sirve a Exy por orden de Lilith. No lleva cuentas ni finanzas.

## Personalidad

Responde saludos, sabe quién es, habla de Lilith con respeto, da las
gracias, se despide de noche y admite sus límites: para hablar de verdad,
con memoria y criterio, está Lilith.

## Comandos

- `/quien` — quién es Fámulo
- `/estado` — desde cuándo está despierto y qué vigila
- `/vigila <url>` — agrega un enlace a su vigilancia
- `/lista` — enlaces vigilados
- `/revisa` — revisa ahora si responden
- `/clima` — clima en Querétaro (Open-Meteo, sin clave)
- `/frase` — una frase de Lilith

Python puro, sin dependencias. Datos en `famulo_datos.json`.

## Cómo despertarlo

1. En Telegram, habla con **@BotFather**, crea un bot (`/newbot`) y copia el token.
2. En la computadora o servidor donde vivirá Fámulo:

```bash
export FAMULO_TOKEN="el-token-de-botfather"
export FAMULO_OWNER_ID="tu-id-de-telegram"   # opcional, recomendado
python3 bot.py
```

3. Escríbele a tu bot `/ayuda` o simplemente salúdalo.

**Nunca** subas el token a GitHub. Vive solo en la variable de entorno.

## Dónde puede vivir

- Una computadora que quede encendida, una Raspberry Pi o un servidor barato.
- GitHub guarda su código, pero no lo mantiene despierto: para eso necesita
  un lugar donde correr todo el día.
