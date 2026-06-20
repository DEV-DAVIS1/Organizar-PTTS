# PTT / Manifest Matcher

Herramienta para emparejar automáticamente cada **PTT (Permit to Transfer)** con su
**Cargo Manifest** correspondiente, usando el número de **MAWB** como clave de cruce.
Genera un `.zip` con un PDF por MAWB (PTT + páginas del manifest), listo para archivar.

## Cómo funciona

1. Subes el PDF con todos los PTTs (una página = un PTT).
2. Subes el PDF con todos los Cargo Manifest (uno o varias páginas por MAWB).
3. La app extrae el número de MAWB de cada documento por texto (no requiere OCR si el PDF
   tiene texto seleccionable) y los empareja.
4. Descargas un `.zip` donde cada archivo se llama `XXX-XXXXXXXX.pdf` (el MAWB) y contiene
   el PTT seguido de todas las páginas del manifest de ese mismo MAWB.
5. La pantalla de resultados muestra qué MAWB no tuvieron coincidencia (PTT sin manifest o
   manifest sin PTT) para revisión manual.

## Ejecutar en local

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Desplegar en Streamlit Community Cloud

1. Sube estos dos archivos (`app.py` y `requirements.txt`) a un repositorio de GitHub
   (puede ser privado).
2. Entra a [share.streamlit.io](https://share.streamlit.io) con tu cuenta de GitHub.
3. "New app" → selecciona el repo, la rama, y como "Main file path" pon `app.py`.
4. Deploy. Streamlit Cloud instala `requirements.txt` automáticamente.

No se necesitan claves de API ni configuración adicional — todo el procesamiento ocurre
en memoria con `pypdf`, no se guarda nada en disco ni se envía a servicios externos.

## Notas

- Los PDFs deben tener texto extraíble (no escaneados como imagen). Si tus PTT o manifest
  vienen escaneados, primero pásalos por OCR (por ejemplo con `ocrmypdf`) antes de subirlos.
- El patrón de búsqueda asume el formato de MAWB de 3 dígitos + 8 dígitos (ej. `112-08431500`),
  igual al usado por DB Schenker / DSV. Si cambia el formato de los documentos, ajusta las
  expresiones regulares en `extract_ptt_mawbs` y `extract_cm_pages` dentro de `app.py`.
