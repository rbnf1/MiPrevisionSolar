# MiPrevisiónSolar para Home Assistant

Previsión de producción solar de tu instalación de [miprevisionsolar.es](https://miprevisionsolar.es) en Home Assistant, sin escribir YAML.

## Qué trae
- Sensores: previsión de hoy, de mañana, lo que queda hoy, próximos 7 días, esta hora, la próxima hora, potencia prevista ahora, pico y hora del pico, mejores horas de hoy y mañana, excedente previsto y, si tienes batería, a qué hora se llena.
- Para cada aparato que tengas en la web (lavadora, lavavajillas…), la mejor hora para ponerlo hoy y mañana, con el porcentaje que saldrá del sol.
- `binary_sensor` **Buena hora para consumir**: encendido dentro de las mejores horas solares de hoy. Sirve para encender el termo, la lavadora o cargar el coche.
- Previsión en el **panel de Energía** (Ajustes → Paneles → Energía → Producción solar → Previsión de producción).
- Opcional: cada noche manda la producción real de tu inversor para que la previsión se ajuste a tu instalación.

## Instalar
**Con HACS:** pulsa este botón y luego «Descargar»:

[![Abrir en HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rbnf1&repository=MiPrevisionSolar&category=integration)

Si no te funciona el botón: HACS → menú ⋮ → Repositorios personalizados → pega `https://github.com/rbnf1/MiPrevisionSolar` y elige «Integración». Busca MiPrevisiónSolar e instálala.

**A mano:** copia la carpeta `custom_components/miprevisionsolar` dentro de la carpeta `config/custom_components/` de Home Assistant.

Reinicia Home Assistant.

## Configurar
1. En la web, entra con tu cuenta → Ajustes → Home Assistant → **Crear clave**.
2. En Home Assistant: Ajustes → Dispositivos y servicios → **Añadir integración** → MiPrevisiónSolar.
3. Pega la clave. Si tienes varias instalaciones, elige cuál. Para añadir otra, repite el paso 2.
4. Opcional: en la integración pulsa **Configurar** y elige el sensor de energía diaria de tu inversor (el que se pone a 0 cada día). Cada noche a las 23:55 se manda lo producido.

Los datos se actualizan cada 30 minutos (el servidor recalcula cada 30 minutos y admite 120 peticiones por hora).
