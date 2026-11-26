# test_langkit.py
"""Pruebas de langkit.py y lk.py (sin pantalla: los menús de tk y Qt se prueban si hay)."""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import langkit  # noqa: E402
import lk  # noqa: E402


def write(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.env = {k: os.environ.pop(k) for k in ('LANGKIT_LANG', 'LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG') if k in os.environ}
        os.environ['LANG'] = 'C'
        self._sys = langkit.system_languages
        self.system = []                       # idioma del sistema simulado (Windows y macOS no miran LANG)
        langkit.system_languages = lambda: list(self.system)
        write(os.path.join(self.d, 'lang', 'es.json'), {
            '@meta': {'name': 'Español'}, 'menu.open': 'Abrir…', 'hi': 'Hola, {name}', 'only.es': 'Solo en español',
            'files': {'one': '{n} archivo', 'other': '{n} archivos'}, 'braces': 'Usa {{llaves}} y {x}'})
        write(os.path.join(self.d, 'lang', 'en.json'), {
            'menu.open': 'Open…', 'hi': 'Hello, {name}', 'files': {'one': '{n} file', 'other': '{n} files'},
            'braces': 'Use {{braces}} and {x}', 'only.en': 'English only'})
        write(os.path.join(self.d, 'lang', 'ca.json'), {'@meta': {'name': 'Català'}, 'menu.open': 'Obre…', 'hi': 'Hola, {name}'})
        write(os.path.join(self.d, 'lang', 'pyi.ca.json'), {'menu.open': 'NO', 'pyi.x': 'del instalador'})
        open(os.path.join(self.d, 'app.py'), 'w').close()

    def tearDown(self):
        langkit.system_languages = self._sys
        shutil.rmtree(self.d, ignore_errors=True)
        for k in ('LANGKIT_LANG', 'LANG'):
            os.environ.pop(k, None)
        os.environ.update(self.env)


class TestLang(Base):
    def test_source_by_default(self):
        L = langkit.Lang(os.path.join(self.d, 'app.py'), fallback=())
        self.assertEqual(L.code, 'es')
        self.assertEqual(L.t('menu.open'), 'Abrir…')

    def test_choice_order(self):
        self.system = ['en-GB']
        self.assertEqual(langkit.Lang(self.d).code, 'en')                     # el del sistema
        write(os.path.join(self.d, 'lang.json'), {'lang': 'ca'})
        self.assertEqual(langkit.Lang(self.d).code, 'ca')                     # lang.json manda sobre el sistema
        os.environ['LANGKIT_LANG'] = 'es'
        self.assertEqual(langkit.Lang(self.d).code, 'es')                     # la variable manda sobre lang.json
        self.assertEqual(langkit.Lang(self.d, lang='en').code, 'en')          # y el argumento sobre todo

    def test_region_and_unknown(self):
        self.assertEqual(langkit.Lang(self.d, lang='ca-ES').code, 'ca')
        self.assertEqual(langkit.Lang(self.d, lang='en_US.UTF-8').code, 'en')
        self.assertEqual(langkit.Lang(self.d, lang='ja').code, 'en')          # sin japonés: el de reserva (inglés)
        self.assertEqual(langkit.Lang(self.d, lang='ja', fallback=()).code, 'es')   # sin reserva: el original

    def test_fallback_chain(self):
        L = langkit.Lang(self.d, lang='ca')
        self.assertEqual(L.t('menu.open'), 'Obre…')                           # el propio manda sobre pyi.ca.json
        self.assertEqual(L.t('pyi.x'), 'del instalador')                      # los de dominio se juntan
        self.assertEqual(L.t('files', n=2), '2 files')                        # falta en catalán: inglés
        self.assertEqual(L.t('only.es'), 'Solo en español')                   # ni en inglés: original
        self.assertEqual(L.t('no.existe'), 'no.existe')
        self.assertIn('no.existe', L.missing)
        self.assertEqual(L.t('no.existe', _default='por defecto'), 'por defecto')

    def test_vars_and_plurals(self):
        L = langkit.Lang(self.d, lang='es')
        self.assertEqual(L.t('hi', name='Ana'), 'Hola, Ana')
        self.assertEqual(L.t('hi'), 'Hola, {name}')                           # variable sin dar: tal cual
        self.assertEqual(L.t('files', n=1), '1 archivo')
        self.assertEqual(L.t('files', n=0), '0 archivos')
        self.assertEqual(L.t('files', count=5, n=5), '5 archivos')
        self.assertEqual(L.t('braces', x=1), 'Usa {llaves} y 1')
        self.assertEqual(L.t('hi', name='x', key='k', _default='d'), 'Hola, x')        # 'key' no choca con el parametro
        self.assertEqual(L.t('braces'), 'Usa {llaves} y {x}')
        self.assertEqual(langkit.plural_form('fr', 0), 'one')
        self.assertEqual(langkit.plural_form('ru', 3), 'few')
        self.assertEqual(langkit.plural_form('pl', 5), 'many')

    def test_set_saves_and_notifies(self):
        L = langkit.Lang(self.d, lang='es')
        seen = []
        L.on_change(seen.append)
        self.assertEqual(L.set('ca-ES'), 'ca')
        self.assertEqual(seen, ['ca'])
        self.assertEqual(json.load(open(os.path.join(self.d, 'lang.json')))['lang'], 'ca')
        L.set('ca')
        self.assertEqual(seen, ['ca'])                                        # sin cambio, sin aviso
        write(os.path.join(self.d, 'lang.json'), {'lang': 'ca', 'otro': 1})
        L.set('en')
        self.assertEqual(json.load(open(os.path.join(self.d, 'lang.json'))), {'lang': 'en', 'otro': 1})

    def test_available_and_names(self):
        L = langkit.Lang(self.d, dirs=[os.path.join(self.d, 'lang')], lang='es')
        codes = [c for c, n in L.available()]
        self.assertEqual(codes[0], 'es')
        self.assertIn(('ca', 'Català'), L.available())
        self.assertIn(('en', 'English'), L.available())                      # sin @meta: tabla propia
        self.assertEqual(L.menu_label(), 'Idioma / Language')
        self.assertEqual(langkit.Lang(self.d, lang='en').menu_label(), 'Language')

    def test_common_dictionaries(self):
        L = langkit.Lang(self.d, lang='ca')                                   # la carpeta lang/ de lang-kit se añade sola
        self.assertEqual(L.t('common.cancel'), 'Cancel·la')
        self.assertEqual(langkit.Lang(self.d, lang='en').t('common.about_app', app='X'), 'About X')

    def test_system_languages_from_env(self):
        langkit.system_languages = self._sys
        os.environ['LANGUAGE'] = 'ca_ES:es'
        try:
            self.assertEqual(langkit.system_languages()[:2], ['ca-ES', 'es'])
        finally:
            del os.environ['LANGUAGE']

    def test_broken_file_is_reported(self):
        open(os.path.join(self.d, 'lang', 'fr.json'), 'w').write('{roto')
        L = langkit.Lang(self.d, lang='es')
        self.assertTrue(any('fr.json' in e for e in L.errors))
        self.assertEqual(L.t('menu.open'), 'Abrir…')

    def test_module_level(self):
        langkit.init(self.d, lang='en')
        self.assertEqual(langkit.t('hi', name='Bo'), 'Hello, Bo')


class TestLk(Base):
    def run_check(self, *a, **kw):
        buf = io.StringIO()
        with redirect_stdout(buf):
            ok = lk.check(*a, **kw)
        return ok, buf.getvalue()

    def test_reports_problems(self):
        ok, out = self.run_check([os.path.join(self.d, 'lang')])
        self.assertFalse(ok)
        self.assertIn('ca.json: faltan', out)
        self.assertIn('"only.en" sobra', out)
        self.assertIn('pyi.*.json: falta el idioma original', out)

    def test_variables_and_code(self):
        root = os.path.join(self.d, 'ok', 'lang')
        write(os.path.join(root, 'es.json'), {'a.b': 'Hola {name}', 'a.c': 'x', 'n.dyn_1': 'd', '@meta': {'dynamic': ['n.dyn_']}})
        write(os.path.join(root, 'en.json'), {'a.b': 'Hi {nombre}', 'a.c': '', 'n.dyn_1': 'd'})
        src = os.path.join(self.d, 'ok', 'app.py')
        open(src, 'w').write("t('a.b', name=1)\nL.t(\"a.zz\")\n")
        ok, out = self.run_check([root], code=[src])
        self.assertFalse(ok)
        self.assertIn('variables distintas', out)
        self.assertIn('"a.c" está vacío', out)
        self.assertIn('usa la clave "a.zz"', out)
        self.assertIn('"a.c" no se usa', out)
        self.assertNotIn('n.dyn_1" no se usa', out)

    def test_glued_fragments(self):
        src = os.path.join(self.d, 'g.py')
        open(src, 'w', encoding='utf-8').write(
            "a = t('x.a') + t('x.b')\nb = t('x.a') + '.'\nc = 'Hay ' + t('x.n', n=3)\n"
            "ok1 = t('x.a') + '\\n\\n'\nok2 = '  ' + t('x.a')\nok3 = t('x.c', n=len(v)) + '\\n'\n"
            "d = t('x.w', n=3) + (t('x.u') if dirty else '')\ne = esc(t('x.y', {os: o})) + '.</p>'\n")
        hits = [h[0].rsplit(':', 1)[1] for h in lk.glued([src])]
        self.assertEqual(hits, ['1', '2', '3', '7', '8'])

    def test_clean_passes(self):
        root = os.path.join(self.d, 'ok', 'lang')
        write(os.path.join(root, 'es.json'), {'a.b': '{n} cosa', 'p.l': {'one': '{n} cosa', 'other': '{n} cosas'}})
        write(os.path.join(root, 'en.json'), {'a.b': '{n} thing', 'p.l': {'one': '{n} thing', 'other': '{n} things'}})
        ok, out = self.run_check([root], require=['es', 'en'])
        self.assertTrue(ok, out)
        ok, out = self.run_check([root], require=['es', 'en', 'ca'])
        self.assertFalse(ok)

    def test_own_dictionaries_are_complete(self):
        ok, out = self.run_check([os.path.join(os.path.dirname(os.path.abspath(langkit.__file__)), 'lang')],
                                 require=['es', 'en', 'ca'], strict=True)
        self.assertTrue(ok, out)

    def test_find(self):
        src = os.path.join(self.d, 'ui.py')
        open(src, 'w', encoding='utf-8').write(
            "menu.add_command(label='Abrir archivo', command=f)\nb = QPushButton('Guardar')\nx = foo('no_es_ui')\n"
            "messagebox.showinfo('Título', f'Hay {n} cosas')\nlabel = t('ya.traducido')\n")
        hits = [h[3] for h in lk.find([src])]
        self.assertEqual(hits, ['Abrir archivo', 'Guardar', 'Título', 'Hay {n} cosas'])


class TestMenus(Base):
    def test_tk_menu(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as e:  # noqa: BLE001
            self.skipTest('sin pantalla: %s' % e)
        try:
            L = langkit.Lang(self.d, lang='es')
            bar = tk.Menu(root)
            got = []
            sub = langkit.tk_menu(bar, L, on_change=lambda c: got.append(c) or True)
            self.assertEqual(bar.entrycget('end', 'label'), 'Idioma / Language')   # 'end': en Tk 8.6 el 0 es la linea de corte
            labels = [sub.entrycget(i, 'label') for i in range(sub.index('end') + 1)]
            self.assertEqual(labels[0], 'Español')
            sub.invoke(labels.index('Català'))
            self.assertEqual((L.code, got), ('ca', ['ca']))
        finally:
            root.destroy()

    def test_tk_button(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as e:  # noqa: BLE001
            self.skipTest('sin pantalla: %s' % e)
        try:
            L = langkit.Lang(self.d, lang='en')
            got = []
            b = langkit.tk_button(root, L, on_change=lambda c: got.append(c) or True)
            self.assertEqual(b.cget('text'), 'Language')
            m = root.nametowidget(b['menu'])
            names = [m.entrycget(i, 'label') for i in range(m.index('end') + 1)]
            m.invoke(names.index('Català'))
            self.assertEqual((L.code, got), ('ca', ['ca']))
        finally:
            root.destroy()

    def test_qt_menu(self):
        try:
            os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
            from PySide6 import QtWidgets
        except Exception as e:  # noqa: BLE001
            self.skipTest('sin PySide6: %s' % e)
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        L = langkit.Lang(self.d, lang='en')
        bar = QtWidgets.QMenuBar()
        got = []
        sub = langkit.qt_menu(bar, L, on_change=lambda c: got.append(c) or True)
        self.assertEqual(sub.title(), 'Language')
        acts = {a.text(): a for a in sub.actions()}
        self.assertTrue(acts['English'].isChecked())
        acts['Català'].trigger()
        self.assertEqual((L.code, got), ('ca', ['ca']))
        self.assertTrue(acts['Català'].isChecked() and not acts['English'].isChecked())
        del app


if __name__ == '__main__':
    unittest.main(verbosity=2)
