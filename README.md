<!-- README.md -->
# lang-kit

**El sistema de idiomas de todos los programas de enderHugin.** Los textos de cada programa salen de diccionarios JSON: menús, botones, diálogos, mensajes, el instalador y las páginas web. Por eso añadir un idioma consiste en escribir un JSON nuevo, sin tocar el código.

Idiomas de partida: **español** (el original), **inglés** y **catalán**.

| | |
|---|---|
| `langkit.py` | Python: carga los diccionarios, elige el idioma y trae los menús «Idioma» de tkinter y Qt |
| `langkit.js` | lo mismo para páginas web |
| `lk.py` | revisa los diccionarios (también en CI), dice cuánto falta y busca los textos sin traducir del código |
| `lang/common.*.json` | textos comunes que puede usar cualquier programa: Aceptar, Cancelar, Idioma, Guardar… |
| `action.yml` | la comprobación de `lk.py` como acción de GitHub |

## Cómo encaja con py-installer

1. La **página de descarga** mira el idioma del navegador de quien la visita y le ofrece el instalador en ese idioma (con un selector para cambiarlo).
2. El **instalador** habla ese idioma y deja en la carpeta del programa:
   - `lang/` con todos los diccionarios (los del programa, los del instalador y actualizador y los comunes);
   - `langkit.py`;
   - `lang.json` con el idioma elegido: `{"lang": "ca"}`.
3. El **programa** lee `lang.json` y saca de ahí todos sus textos. Su menú «Idioma» cambia `lang.json`.
4. Las **actualizaciones** traen los diccionarios nuevos como un archivo más del programa, con su huella sha256.

Reinstalar o actualizar no cambia el idioma que eligió el usuario.

## Los diccionarios

Están en `lang/` dentro de cada programa, uno por idioma: `lang/es.json`, `lang/en.json`, `lang/ca.json`.

```json
{
  "@meta": {"name": "Español"},
  "menu.file.open": "Abrir…",
  "status.saved": "Guardado en {path}",
  "files.count": {"one": "{n} archivo", "other": "{n} archivos"}
}
```

- **Claves** en minúsculas y con al menos un punto: `zona.cosa` (`menu.file.open`, `dlg.export.title`, `err.no_camera`). Así `lk.py` las encuentra en el código.
- **Variables** entre llaves: `{path}`. Cada traducción debe llevar las mismas variables que el original. Para escribir una llave literal, se pone `{{`.
- **Plurales**: un objeto con `one` y `other`, y `zero`/`few`/`many` en los idiomas que los usan. Se elige con `n=`.
- **Dominios**: un prefijo en el nombre del archivo, como `pyi.es.json` (instalador y actualizador) o `common.es.json`. Todos se juntan. Si dos archivos definen la misma clave, gana el del programa.
- `@meta` admite:
  - `name`: el nombre del idioma en ese idioma;
  - `dynamic`: prefijos de claves que se componen en el código (`"state."` para `t('state.' + s)`), para que `lk.py` no las dé por sobrantes.

### Frases enteras, nunca trozos

Una clave es **una frase o expresión completa, tal como se ve en pantalla**. No se traduce palabra a palabra ni se pegan trozos traducidos:

- **Mal:** `t('status.words', n=n) + t('status.unsaved')`, `t('page.not_yet') + '.'` o `'Hay ' + t('files') + ' archivos'`. Cada idioma ordena las palabras, concuerda y puntúa a su manera, y un trozo suelto no tiene contexto para traducirse bien.
- **Bien:** una clave con variables y plurales para toda la frase: `"status.words_unsaved": {"one": "{n} palabra · sin guardar", "other": "{n} palabras · sin guardar"}`.
- **Las palabras sueltas son válidas solo cuando son la frase completa de ese sitio**: el rótulo de un botón o de un menú, o el título de una ventana.
- **La misma palabra en sitios distintos lleva claves distintas**, aunque en español coincida. Por ejemplo, «Abrir» es `bar.open` (botón), `menu.open` (menú, «Abrir…») y `dlg.open` (título del diálogo). En catalán, el botón es «Obre» y el título podría ser otro.
- **Los textos comunes** (`common.ok`, `common.cancel`…) son rótulos de botón y se usan solo como tales.

`lk.py check --code` avisa de los trozos pegados: un `t()` junto a otro, o junto a un texto fijo con palabras o puntuación. Las etiquetas HTML, los saltos de línea y los espacios de maquetar no cuentan. Si un caso está revisado y es correcto (un comando, por ejemplo), se marca la línea con el comentario `lk: ok`.

**Si falta un texto** en un idioma, sale en inglés; si tampoco está en inglés, en español, y si no existe en ninguno, sale la clave. Nunca se ve un hueco.

**Qué idioma se usa**, de más a menos prioridad:

1. la variable `LANGKIT_LANG`;
2. `lang.json`;
3. el idioma del sistema;
4. si el programa no tiene ese idioma, el inglés, y si tampoco, el español.

`ca-ES` sirve para `ca`, y `pt` para `pt-BR`.

## En un programa de Python

```python
import langkit
L = langkit.init(__file__)          # al arrancar: lee lang/ y lang.json junto al programa
from langkit import t

root.title(t('app.title'))
menu.add_command(label=t('menu.file.open'), command=abrir)
estado.set(t('status.saved', path=ruta))
info.set(t('files.count', n=len(lista)))
messagebox.askyesno(t('common.warning'), t('common.unsaved_q'))
```

**Menú «Idioma».** Se llama «Idioma / Language» para que se encuentre aunque no entiendas el idioma puesto. Muestra cada idioma con su propio nombre: Español, English, Català.

```python
# tkinter
langkit.tk_menu(menubar, restart=lambda: (guardar(), langkit.restart_program(), root.destroy()))
# Qt
langkit.qt_menu(self.menuBar(), restart=self.reiniciar, parent=self)
```

En un programa sin barra de menús, `langkit.tk_button(barra, restart=...)` da un botón «Idioma / Language» (un `ttk.Menubutton`) que se coloca con `.pack()` o `.grid()`.

Al elegir otro idioma hay dos posibilidades:

- Si el programa se rotula de nuevo él solo, pasa `on_change=fn`, una función que vuelve a poner los textos y devuelve `True`.
- Si no, se ofrece reiniciar (con `restart`) o se avisa de que el cambio se verá al volver a abrir.

`L.on_change(fn)` avisa de cada cambio de idioma.

## En una página web

```html
<html data-langkit="lang/" data-langkit-langs="es,en,ca">
<h1 data-t="page.title">Título</h1>
<input data-t-attr="placeholder:form.name">
<select data-langkit-picker></select>
<script src="langkit.js" defer></script>
```

- El idioma sale de:
  1. `?lang=ca` en la dirección;
  2. el que eligió el visitante antes, guardado en el navegador;
  3. el del navegador;
  4. si la página no lo tiene, el inglés, y si tampoco, el original.
- Desde JS: `LangKit.ready.then(L => L.t('files.count', {n: 3}))`, `LangKit.set('en')`. `LangKit.pick(['es','en','ca'])` dice cuál de esos idiomas prefiere el visitante.
- Para no descargar nada (como en la página que genera py-installer), se definen los diccionarios en `window.LANGKIT_DICTS = {es: {...}, en: {...}}` antes de cargar el script.

## lk.py

```bash
python3 lk.py check lang --code mi_programa.py --require es,en,ca   # errores -> sale con 1
python3 lk.py stats lang                                             # cuánto está traducido cada idioma
python3 lk.py find mi_programa.py                                    # textos de la interfaz aún escritos a mano
python3 lk.py find mi_programa.py --json --prefix menu. > propuesta.json
```

**`check` da error si:**
- a un idioma le faltan claves del original;
- una traducción está vacía;
- una traducción no lleva las mismas `{variables}` que el original;
- un plural está mal formado;
- el código usa una clave que no existe.

**Solo avisa** (con `--strict`, también son errores) de las claves que sobran en una traducción y de las que no usa el código.

**En CI**, en el workflow de cada programa:

```yaml
- uses: enderHugin/lang-kit@v1
  with: { code: mi_programa.py }
```

## Añadir un idioma

1. Copia `lang/es.json` como `lang/<código>.json` (p. ej. `fr.json`) y traduce los valores. Las claves no se tocan. Pon `"@meta": {"name": "Français"}`.
2. Haz lo mismo con `common.<código>.json` aquí y con `pyi.<código>.json` en py-installer, si quieres que el instalador también hable ese idioma.
3. `python3 lk.py check lang --require es,en,ca,fr` tiene que salir sin errores.

## Pasar un programa a varios idiomas

1. `lk.py find programa.py --json` saca los textos de la interfaz con una clave propuesta para cada uno. Revisa y ordena las claves (`menu.*`, `dlg.*`, `err.*`…) y guarda el resultado como `lang/es.json`.
2. Cambia cada texto del código por `t('clave')`. Los textos con datos pasan a llevar variables: `f'Hay {n} cosas'` se convierte en `t('x.count', n=n)`.
3. Traduce `en.json` y `ca.json`. `lk.py check --code programa.py --require es,en,ca` dice lo que falta.
4. Añade el menú «Idioma» y la comprobación en CI.

py-installer instala `langkit.py` y la carpeta `lang/` junto a cada programa, así que no hace falta copiarlos al repo del programa. Para ejecutarlo desde el código fuente sin instalar, basta con tener `langkit.py` al lado o en el `PYTHONPATH`.

## Versiones

`langkit.LANGKIT_VERSION` y `VERSION` (ahora 1.1.0). La etiqueta `v1` avanza con cada arreglo compatible.

Licencia MIT.
