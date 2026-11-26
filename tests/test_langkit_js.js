// test_langkit_js.js
// Pruebas de langkit.js con node (sin navegador): mismas reglas que langkit.py.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const LK = require('../langkit.js');
const dir = path.join(__dirname, '..', 'lang');
const common = {};
for (const c of ['es', 'en', 'ca']) common[c] = JSON.parse(fs.readFileSync(path.join(dir, `common.${c}.json`), 'utf8'));

const dicts = {
  es: Object.assign({ 'hi': 'Hola, {name}', 'only.es': 'solo es', files: { one: '{n} archivo', other: '{n} archivos' }, b: 'Usa {{x}} y {y}' }, common.es),
  en: Object.assign({ 'hi': 'Hello, {name}', files: { one: '{n} file', other: '{n} files' } }, common.en),
  ca: Object.assign({ 'hi': 'Hola, {name}' }, common.ca),
};
const nav = langs => Object.defineProperty(globalThis, 'navigator', { value: { languages: langs }, configurable: true, writable: true });
nav([]);   // node 21+ trae navigator (en-US): que no influya
let n = 0; const ok = (c, m) => { assert.ok(c, m); n++; };

let L = new LK.Lang(dicts, { lang: 'ca-ES' });
ok(L.code === 'ca', 'ca-ES -> ca');
ok(L.t('hi', { name: 'Pau' }) === 'Hola, Pau', 'variables');
ok(L.t('files', { n: 2 }) === '2 files', 'falta en ca: inglés');
ok(L.t('only.es') === 'solo es', 'ni en inglés: original');
ok(L.t('nada') === 'nada' && L.missing.nada, 'clave que no existe');
ok(L.t('common.cancel') === 'Cancel·la', 'comunes');
L = new LK.Lang(dicts, { lang: 'es' });
ok(L.t('files', { n: 1 }) === '1 archivo' && L.t('files', { n: 0 }) === '0 archivos', 'plural');
ok(L.t('b', { y: 1 }) === 'Usa {x} y 1' && L.t('b') === 'Usa {x} y {y}', 'llaves');
ok(new LK.Lang(dicts, { lang: 'ja' }).code === 'en', 'idioma que no hay: inglés');
ok(new LK.Lang(dicts, { lang: 'ja', fallback: [] }).code === 'es', 'sin reserva: original');
ok(LK.match('pt', ['es', 'pt-BR']) === 'pt-BR' && LK.match('en-US', ['es', 'en']) === 'en', 'match');
ok(LK.pluralForm('fr', 0) === 'one' && LK.pluralForm('ru', 3) === 'few', 'reglas de plural');
const av = L.available().map(a => a[0]);
ok(av[0] === 'es' && L.name('ca') === 'Català', 'disponibles y nombres');
let seen = null; L.onChange(c => { seen = c; });
ok(L.set('en', false) === 'en' && seen === 'en' && L.t('hi', { name: 'A' }) === 'Hello, A', 'cambiar');
nav(['ca-ES', 'es']);
ok(LK.pick(['es', 'en', 'ca']) === 'ca', 'pick: el del navegador');
nav(['de-DE']);
ok(LK.pick(['es', 'en', 'ca'], 'es') === 'en', 'pick: sin el del navegador, inglés');
ok(LK.pick(['es', 'ca'], 'es') === 'es', 'pick: sin inglés, el original');
console.log(`langkit.js: ${n} pruebas OK`);
