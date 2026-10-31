# Revisión Task 5 (esef/package.py)

## 1. Veredicto: APROBADA

Código y pruebas son idénticos, byte a byte (tras strip), a los bloques del plan (Task 5, pasos 1 y 3). Compuerta de la tarea verde. 0 bloqueantes, 0 importantes, 4 menores (no exigen cambios; el plan se aplica tal cual).

## 2. Hallazgos

1. MENOR - src/valor/esef/package.py:~104 (`ids` por `basename(name)#id`). Dos esquemas con el mismo nombre base en carpetas distintas colisionan y el último gana. Improbable en un paquete ESEF real. Arreglo: clave con la ruta resuelta contra el href. No tocar en esta tarea.
2. MENOR - package.py (`min(found)[1]`). Con varias etiquetas inglesas para un concepto gana la menor alfabéticamente, no la primera del fichero; además `startswith("en")` acepta "enx". Arreglo: rank por `== "en"` o `startswith("en-")`, y orden estable por posición.
3. MENOR - package.py (anclas). Un mismo arco repetido en dos linkbases duplica la entrada en `anchors`. Arreglo: deduplicar antes del sort.
4. MENOR - package.py `_files`. Cualquier `.xml` malformado del zip (aunque sea ajeno a la taxonomía) rechaza el paquete entero. Es lo que exige la prueba del plan (`broken_lab.xml`); se anota solo como decisión.

Verificado sin hallazgo:
- Zip con o sin carpeta raíz: `reports` usa `"/reports/" in "/"+filename`, cubre ambos.
- Zip-slip: los nombres solo son claves de diccionario, nunca se escriben a disco; los hrefs se reducen a `basename`.
- XXE: `XMLParser(resolve_entities=False, no_network=True, load_dtd=False)`; `huge_tree` por defecto apagado. La entidad no se expande (prueba y mutación lo cubren).
- Límites: se comprueban entradas (5000), suma declarada (300 MB) y por fichero (50 MB) antes de leer nada; la lectura se acota a MAX_FILE+1 y se exige `len == file_size`, así que una cabecera mentirosa se rechaza. Rechazo entero, nunca parcial.
- Anclas en ambos sentidos (narrower_than / wider_than), solo contra `ifrs-full_`; otros arcroles no anclan; esquemas de otro namespace no nombran extensiones.
- Etiquetas: rol label por idioma (inglés primero) y documentation como definición, con espacios plegados.
- Pruebas: cada una falla con una implementación errónea; las 5 filas p5-5 son significativas (arcrole, relación, idioma, entidades, límite) y cada una mata por aserción.

## 3. Cifras de la compuerta (vistas por mí)

- `pytest tests/test_esef_package.py`: 6 passed.
- ruff: sin salida (OK).
- `mutate.py --task p5-5`: 5 KILLED (todas por aserción), 0 por error, 0 unknown.
- Comprobación once-check de `tools/mutations.toml`: 1935 filas, 0 con `old` distinto de 1 aparición.
- `git status` limpio tras todo; temp root /home/user/tmp-rv5 borrado. Suite completa omitida por encargo.
