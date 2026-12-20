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

## Cargar la batería si mañana hay poco sol
Plantilla de automatización («blueprint») lista para importar. Cada noche, a la hora que elijas (por defecto las 00:00, cuando empieza el valle), mira la previsión del día. Si se esperan menos kWh de los que pongas, pone la batería a cargar de la red y la para al llegar al porcentaje que quieras o al acabar las horas baratas.

[![Importar el blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Frbnf1%2FMiPrevisionSolar%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fmiprevisionsolar%2Fcargar_bateria_poco_sol.yaml)

Si no te funciona el botón: Ajustes → Automatizaciones y escenas → Blueprints → **Importar blueprint** → pega `https://github.com/rbnf1/MiPrevisionSolar/blob/main/blueprints/automation/miprevisionsolar/cargar_bateria_poco_sol.yaml`.

Luego pulsa **Crear automatización** y rellena:
- **Previsión de hoy** y **de mañana**: los sensores de esta integración.
- **Cargar si se esperan menos de**: un buen punto de partida es lo que gasta tu casa en un día.
- **Franja de carga**: tus horas baratas.
- **Carga de la batería** (opcional) y **Cargar hasta**: para no cargar de más.
- **Acción para cargar** y **Acción para parar**: lo que entiende tu inversor. Cada marca tiene la suya; por ejemplo, con la integración [Huawei Solar](https://github.com/wlcrs/huawei_solar/wiki/Force-charge-discharge-battery) son `huawei_solar.forcible_charge_soc` y `huawei_solar.stop_forcible_charge`. En otros inversores suele ser cambiar el modo de trabajo o subir la reserva mínima de la batería, y volver a dejarlo como estaba al parar.

Cada decisión queda apuntada en el registro (Logbook) con los kWh previstos.
