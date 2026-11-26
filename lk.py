#!/usr/bin/env python3
# lk.py
"""lk: herramienta de lang-kit para mantener los diccionarios de un programa.

  python3 lk.py check [carpeta lang ...] [--code src ...] [--require es,en,ca] [--strict]
      Comprueba que todos los idiomas tienen todas las claves del original, que cada traducción
      lleva las mismas {variables}, que los plurales están completos y, con --code, que cada clave
      que usa el código existe (y cuáles sobran). Sale con 1 si hay errores: úsalo en CI.
  python3 lk.py stats [carpeta lang ...]
      Cuánto está traducido cada idioma.
  python3 lk.py find archivo.py|carpeta ... [--json]
      Textos escritos a mano en la interfaz (menús, botones, diálogos...) que aún no pasan por t().
      Con --json propone claves: sirve de punto de partida para el es.json de un programa.
"""
import argparse
import ast
import json
import os
import re
import sys
import unicodedata

FILE = re.compile(r'^(?:(?P<dom>[A-Za-z0-9_-]+)\.)?(?P<code>[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)\.json$')
VAR = re.compile(r'(?<!\{)\{([A-Za-z_][A-Za-z0-9_]*)(?:[:!][^{}]*)?\}(?!\})')
KEY = re.compile(r'^[a-z0-9_]+(?:\.[a-z0-9_-]+)*$')
FORMS = {'zero', 'one', 'two', 'few', 'many', 'other'}
# cómo aparece una clave en el código: t('x'), _t('x'), L.t('x'), tr('x'), data-t="x", data-t-attr="title:x"
USE = [re.compile(r'''(?<![A-Za-z0-9_])(?:[A-Za-z_][A-Za-z0-9_]*\.)?(?:t|_t|tr|_)\(\s*(?:[rRuU])?['"]([a-z0-9_]+(?:\.[a-z0-9_-]+)+)['"]'''),
       re.compile(r'''data-t(?:-html)?=["']([a-z0-9_]+(?:\.[a-z0-9_-]+)+)["']'''),
       re.compile(r'''data-t-attr=["']([^"']+)["']''')]
CODE_EXT = ('.py', '.pyw', '.js', '.mjs', '.html', '.htm', '.ps1', '.cmd', '.sh')


def load_dir(d):
    """{dominio: {código: (ruta, datos)}} de una carpeta de diccionarios."""
    out = {}
    for name in sorted(os.listdir(d)):
        m = FILE.match(name)
        if m:
            out.setdefault(m.group('dom') or '', {})[m.group('code')] = os.path.join(d, name)
    return out


def variables(v):
    vals = v.values() if isinstance(v, dict) else [v]
    return set().union(*(set(VAR.findall(str(x))) for x in vals))


def used_keys(paths):
    keys = {}
    for p in paths:
        files = [p] if os.path.isfile(p) else [os.path.join(r, f) for r, ds, fs in os.walk(p)
                                                 if not any(x in r for x in ('/.git', '/node_modules', '/.venv'))
                                                 for f in fs if f.endswith(CODE_EXT)]
        for f in files:
            try:
                with open(f, encoding='utf-8', errors='replace') as fh:
                    src = fh.read()
            except OSError:
                continue
            for rx in USE:
                for mt in rx.finditer(src):
                    line = src.count('\n', 0, mt.start()) + 1
                    for k in (mt.group(1).split(';') if 'attr' in rx.pattern else [mt.group(1)]):
                        k = k.split(':', 1)[-1].strip()
                        if KEY.match(k):
                            keys.setdefault(k, '%s:%d' % (f, line))
    return keys


# trozos traducidos pegados entre si o con texto: t('a') + t('b'), t('a') + '.', 'Hay ' + t('n')...
# Cada frase tiene que ser UNA clave (con {variables}): el orden de las palabras, la puntuacion y la
# concordancia cambian de un idioma a otro, y un trozo suelto no se puede traducir bien.
_CALL = r"""(?<![A-Za-z0-9_])(?:[A-Za-z_][A-Za-z0-9_]*\.)?(?:t|_t|tr)\(\s*['"][a-z0-9_.-]+['"][^()]*(?:\([^()]*\)[^()]*)*\)"""
_STR = r"""(?:'[^'\n]*'|"[^"\n]*")"""
_PLUS = r'\)*\s*\+\s*(?:[A-Za-z_]+\()?\(?\s*'        # admite esc(t(...)) + ... y + (t(...) if x else '')
GLUE = [re.compile(_CALL + _PLUS + _CALL), re.compile(_CALL + _PLUS + '(' + _STR + ')'),
        re.compile('(' + _STR + _PLUS + ')' + _CALL)]


def glued(paths):
    """[(lugar, trozo)] donde un texto traducido se pega a otro o a un texto fijo con letras o puntuacion
    (los saltos de linea y espacios para maquetar no cuentan)."""
    hits = []
    for p in paths:
        files = [p] if os.path.isfile(p) else [os.path.join(r, f) for r, ds, fs in os.walk(p) if '/.' not in r
                                                 for f in fs if f.endswith(CODE_EXT)]
        for f in files:
            try:
                with open(f, encoding='utf-8', errors='replace') as fh:
                    lines = fh.read().splitlines()
            except OSError:
                continue
            for n, line in enumerate(lines, 1):
                if 'lk: ok' in line:               # marca para un caso revisado a mano (p.ej. un comando)
                    continue
                for i, rx in enumerate(GLUE):
                    m = next((m for m in rx.finditer(line) if i == 0 or _wordy(re.search(_STR, m.group(1)).group(0))), None)
                    if m:
                        hits.append(('%s:%d' % (f, n), m.group(0)[:90]))
                        break
    return hits


def _wordy(lit):
    """¿Lleva el texto fijo palabras o puntuacion de frase? (las etiquetas HTML, los saltos y los espacios no)."""
    body = lit[1:-1].replace('\\n', ' ').replace('\\t', ' ')
    body = re.sub(r'<[^<>]*>', ' ', body)
    body = re.sub(r'^[^<]*>', ' ', body) if '>' in body and ('<' not in body or body.index('>') < body.index('<')) else body
    body = re.sub(r'<[^>]*$', ' ', body)
    return bool(re.search(r'[A-Za-zÀ-ÿ]|[.,:;!?¿¡«»“”]', body))


def check(dirs, source='es', code=(), require=(), strict=False, out=print):
    errs, warns = [], []
    src_keys, dynamic = {}, []
    for d in dirs:
        if not os.path.isdir(d):
            errs.append('%s: no existe' % d)
            continue
        for dom, files in load_dir(d).items():
            label = os.path.join(d, (dom + '.' if dom else '') + '*.json')
            data = {}
            for c, p in files.items():
                try:
                    with open(p, encoding='utf-8') as f:
                        data[c] = json.load(f)
                    if not isinstance(data[c], dict):
                        raise ValueError('tiene que ser un objeto {clave: texto}')
                except (OSError, ValueError) as e:
                    errs.append('%s: JSON no válido: %s' % (p, e))
            if source not in data:
                errs.append('%s: falta el idioma original (%s)' % (label, source))
                continue
            for c in require:
                if c not in data:
                    errs.append('%s: falta el idioma %s' % (label, c))
            base = {k: v for k, v in data[source].items() if not k.startswith('@')}
            meta = data[source].get('@meta') or {}
            dynamic += list(meta.get('dynamic', []))
            for k, v in base.items():
                src_keys.setdefault(k, files[source])
                if not KEY.match(k):
                    warns.append('%s: clave "%s": mejor solo minúsculas, dígitos, _ y puntos' % (files[source], k))
            for c, dic in data.items():
                p = files[c]
                for k, v in dic.items():
                    if k.startswith('@'):
                        continue
                    if isinstance(v, dict):
                        bad = set(v) - FORMS
                        if bad or 'other' not in v or not all(isinstance(x, str) for x in v.values()):
                            errs.append('%s: "%s": un plural es {"one": ..., "other": ...} (formas: %s)' % (p, k, ', '.join(sorted(FORMS))))
                            continue
                    elif not isinstance(v, str):
                        errs.append('%s: "%s": el valor tiene que ser un texto o un plural' % (p, k))
                        continue
                    if c == source:
                        continue
                    if k not in base:
                        (errs if strict else warns).append('%s: "%s" sobra (no está en el original)' % (p, k))
                        continue
                    if (isinstance(v, str) and not v.strip()) or (isinstance(v, dict) and not all(x.strip() for x in v.values())):
                        errs.append('%s: "%s" está vacío (sin traducir)' % (p, k))
                    a, b = variables(base[k]), variables(v)
                    if a != b:
                        errs.append('%s: "%s": variables distintas del original (%s / %s)'
                                    % (p, k, ', '.join(sorted(a)) or '-', ', '.join(sorted(b)) or '-'))
                missing = [k for k in base if k not in dic]
                if missing:
                    errs.append('%s: faltan %d claves: %s' % (p, len(missing), ', '.join(missing[:12]) + (' …' if len(missing) > 12 else '')))
    if code:
        used = used_keys(code)
        for k, where in sorted(used.items()):
            if k not in src_keys:
                errs.append('%s: usa la clave "%s", que no está en ningún diccionario' % (where, k))
        for k, p in sorted(src_keys.items()):
            if k not in used and not k.startswith('common.') and not any(k.startswith(x) for x in dynamic):
                (errs if strict else warns).append('%s: "%s" no se usa en el código' % (p, k))
        for where, frag in glued(code):
            (errs if strict else warns).append('%s: trozos traducidos pegados (%s): usa una sola clave para la frase entera, '
                                               'con {variables}' % (where, frag))
    for w in warns:
        out('aviso: ' + w)
    for e in errs:
        out('ERROR: ' + e)
    out('lk check: %d claves, %d errores, %d avisos' % (len(src_keys), len(errs), len(warns)))
    return not errs


def stats(dirs, source='es', out=print):
    for d in dirs:
        for dom, files in load_dir(d).items():
            data = {c: json.load(open(p, encoding='utf-8')) for c, p in files.items()}
            base = [k for k in data.get(source, {}) if not k.startswith('@')]
            for c in sorted(data, key=lambda x: (x != source, x)):
                have = sum(1 for k in base if k in data[c] and data[c][k])
                pct = 100 * have // len(base) if base else 100
                out('%-28s %-6s %4d/%-4d %3d%%' % (os.path.join(d, (dom + '.' if dom else '') + c + '.json'), c, have, len(base), pct))


# ---- find: textos de la interfaz que aún no pasan por t() --------------------------------------
UI_CALLS = {'setText', 'setWindowTitle', 'setToolTip', 'setStatusTip', 'setPlaceholderText', 'setTitle', 'addAction',
            'addMenu', 'addTab', 'insertTab', 'setTabText', 'setItemText', 'addItem', 'addItems', 'QLabel', 'QPushButton',
            'QAction', 'QCheckBox', 'QRadioButton', 'QGroupBox', 'QMenu', 'QToolButton', 'setHeaderLabels',
            'showinfo', 'showwarning', 'showerror', 'askyesno', 'askokcancel', 'askyesnocancel', 'askretrycancel',
            'askquestion', 'askstring', 'askinteger', 'askopenfilename', 'asksaveasfilename', 'askdirectory',
            'information', 'warning', 'critical', 'question', 'title', 'add_command', 'add_cascade',
            'add_checkbutton', 'add_radiobutton', 'insert_command', 'entryconfigure', 'Label', 'Button', 'Checkbutton',
            'Radiobutton', 'LabelFrame', 'Message', 'heading', 'notify', 'setWhatsThis', 'showMessage', 'status'}
UI_KW = {'text', 'label', 'title', 'message', 'detail', 'tooltip', 'placeholder', 'header', 'prompt', 'initialvalue'}


def _looks_text(s):
    s = s.strip()
    return (len(s) >= 2 and re.search(r'[A-Za-zÀ-ÿ]{2}', s) and not re.fullmatch(r'[\w.\-/\\:#%<>=*]+', s) or
            (len(s) > 1 and s[:1].isupper() and re.fullmatch(r'[A-Za-zÀ-ÿ]+', s))) and not s.startswith(('http', '<', '#', '.', '*.')) and not re.fullmatch(r'[a-z_]+(\.[a-z_]+)+', s)


def _slug(s, n=4):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    w = re.findall(r'[a-z0-9]+', s)
    return '_'.join(w[:n]) or 'txt'


def find(paths):
    hits = []
    for p in paths:
        files = [p] if os.path.isfile(p) else [os.path.join(r, f) for r, ds, fs in os.walk(p) if '/.' not in r for f in fs if f.endswith('.py')]
        for f in files:
            try:
                with open(f, encoding='utf-8') as fh:
                    tree = ast.parse(fh.read(), f)
            except (OSError, SyntaxError) as e:
                print('aviso: %s: %s' % (f, e), file=sys.stderr)
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
                cands = []
                if fn in UI_CALLS:
                    cands += [a for a in node.args if isinstance(a, (ast.Constant, ast.JoinedStr, ast.BinOp))]
                cands += [k.value for k in node.keywords if k.arg in UI_KW]
                for c in cands:
                    txt = None
                    if isinstance(c, ast.Constant) and isinstance(c.value, str):
                        txt = c.value
                    elif isinstance(c, ast.JoinedStr):
                        txt = ''.join(v.value if isinstance(v, ast.Constant) else '{%s}' % (ast.unparse(v.value) if hasattr(ast, 'unparse') else 'x') for v in c.values)
                    elif isinstance(c, ast.BinOp) and isinstance(c.left, ast.Constant) and isinstance(c.left.value, str):
                        txt = c.left.value
                    if txt and _looks_text(txt):
                        hits.append((f, c.lineno, fn, txt))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(prog='lk.py', description='lang-kit: diccionarios de idiomas')
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check', help='comprueba los diccionarios (y su uso en el código)')
    c.add_argument('dirs', nargs='*', default=['lang'])
    c.add_argument('--source', default='es', help='idioma original (es)')
    c.add_argument('--code', nargs='*', default=[], help='archivos o carpetas de código donde buscar las claves')
    c.add_argument('--require', default='', help='idiomas obligatorios, separados por comas (es,en,ca)')
    c.add_argument('--strict', action='store_true', help='las claves que sobran o no se usan también son errores')
    s = sub.add_parser('stats', help='cuánto está traducido cada idioma')
    s.add_argument('dirs', nargs='*', default=['lang'])
    s.add_argument('--source', default='es')
    f = sub.add_parser('find', help='textos de la interfaz que aún no pasan por t()')
    f.add_argument('paths', nargs='+')
    f.add_argument('--json', action='store_true', help='propone un diccionario {clave: texto}')
    f.add_argument('--prefix', default='', help='prefijo de las claves propuestas (p.ej. "menu.")')
    a = ap.parse_args(argv)
    if a.cmd == 'check':
        ok = check(a.dirs, a.source, a.code, [x for x in a.require.split(',') if x], a.strict)
        return 0 if ok else 1
    if a.cmd == 'stats':
        stats(a.dirs, a.source)
        return 0
    hits = find(a.paths)
    if a.json:
        d, seen = {}, {}
        for f_, line, fn, txt in hits:
            if txt in seen:
                continue
            k = a.prefix + _slug(txt)
            n, kk = 2, k
            while kk in d:
                kk, n = '%s_%d' % (k, n), n + 1
            d[kk] = seen[txt] = txt
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        for f_, line, fn, txt in hits:
            print('%s:%d: %s(%r)' % (f_, line, fn, txt))
        print('%d textos' % len(hits), file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
