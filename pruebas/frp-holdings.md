# FRP Holdings (FRPH)

Petición de Josemi (2026-10-31): hacer el análisis de la Task 18 del Plan 4 con FRP Holdings y
comparar el resultado con lo que dicen estos dos vídeos.

## Fuentes externas para comparar

- «FRP Holdings - Tesis de inversión», de Emérito Quintana: https://www.youtube.com/live/YerfBzZWNOs
- «Repasando la tesis de inversión en FRP Holdings», de Manuel Fernández Ramírez (Invertir en Bolsa):
  https://youtu.be/ANeGTCmVsr4

Transcripciones conseguidas el 2026-11-03 en la máquina de Josemi. Se guardan fuera del repo (en
`~/.cache/frph/sealed/`) y no se abrieron hasta guardar el análisis a ciegas.

## Resultado (2026-11-04)

- `frp-holdings-analisis.md`: análisis manual a ciegas, fuera del motor, con datos a 30-06-2026
  (commit `9cac46e`, antes de abrir los vídeos). Revisado dos veces.
- `frp-holdings-comparacion.md`: comparación punto por punto con los dos vídeos. El de Quintana es de
  mediados de 2022 (precios antes del desdoblamiento) y el de Fernández, del verano de 2025.

## Datos de la SEC (comprobados el 2026-10-31)

- CIK 844059, «FRP HOLDINGS, INC.», ticker FRPH.
- SIC 6500, «Real Estate»: dentro del bloque 6000-6799 que el motor deja fuera, así que `valor fetch FRPH`
  se para con «fuera de alcance».
- 10-K de 2012 a 2025: catorce informes anuales. El ejercicio cerraba el 30 de septiembre hasta 2016 y
  cierra el 31 de diciembre desde 2017, así que hay un periodo de transición que el motor tendría que
  tratar aparte.

## Por qué no se ha podido hacer todavía

1. **La red de la sesión en la nube** no llegaba a la SEC, Alpha Vantage, el BCE ni YouTube (el proxy
   respondió 403). Hace falta abrir esos dominios en el entorno, o correrlo en la máquina de Josemi,
   que además tiene la clave de Alpha Vantage y la bóveda.
2. **FRP es una inmobiliaria** (naves, terrenos y oficinas en alquiler, regalías de canteras). El motor
   deja fuera todo el bloque SIC 6000-6799, que incluye las inmobiliarias 65xx, hasta que la fase 3
   decida sobre ellas (`src/valor/sec/client.py`, `is_financial_sic`). Su SIC es 6500 (ver arriba).
   La Task 18 además pide una empresa no financiera.

## Qué haría falta

- Para la Task 18 tal como está planeada: otra empresa de EE. UU. no financiera (ver `docs/PENDIENTES.md`).
- Para FRP en concreto: un plan que admita inmobiliarias, con sus propias métricas (valor de los activos
  frente al coste, NAV, ingresos por alquiler, regalías). Es un cambio de alcance, no un arreglo.
- La comparación con los vídeos ya está hecha a mano (ver «Resultado»).
