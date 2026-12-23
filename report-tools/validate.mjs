// Uso: node validate.mjs
// 1) Esquemas oficiales  2) campos contra el TMDL (solo lectura)  3) layout y referencias internas.
import { readFile, readdir } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import Ajv from 'ajv';
import addFormats from 'ajv-formats';
import { access } from 'node:fs/promises';
import { checkPages } from './page-checks.mjs';
import { checkFormatting, checkReferences } from './extra-checks.mjs';

const toolsDir = dirname(fileURLToPath(import.meta.url));
const root = join(toolsDir, '..');
const definition = join(root, 'CommercialAnalytics.Report', 'definition');
const HOST = 'https://developer.microsoft.com/json-schemas/';
const DEF = `${HOST}fabric/item/report/definition/`;
const THEME_SCHEMA =
  'https://raw.githubusercontent.com/microsoft/powerbi-desktop-samples/main/Report%20Theme%20JSON%20Schema/reportThemeSchema-2.160.json';
// Versiones que escribe Desktop y que Microsoft aún no publica: se valida con la última publicada.
const UNPUBLISHED = {
  [`${DEF}page/2.2.0/schema.json`]: `${DEF}page/2.1.0/schema.json`,
  [`${DEF}report/3.5.0/schema.json`]: `${DEF}report/3.3.0/schema.json`,
  [`${DEF}visualContainer/2.16.0/schema.json`]: `${DEF}visualContainer/2.13.0/schema.json`,
  [`${DEF}bookmark/2.3.0/schema.json`]: `${DEF}bookmark/2.1.0/schema.json`,
};

const readJson = async (path) => JSON.parse((await readFile(path, 'utf8')).replace(/^\uFEFF/, ''));
const fetchJson = async (url) => {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} al descargar ${url}`);
  return response.json();
};
const walk = async (dir) => {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(entries.map((e) => (e.isDirectory() ? walk(join(dir, e.name)) : join(dir, e.name))));
  return nested.flat();
};

const ajv = new Ajv({ strict: false, allErrors: true, loadSchema: fetchJson });
addFormats(ajv);

const errors = [];
const warnings = [];
const check = async (file, url, data) => {
  const published = UNPUBLISHED[url] ?? url;
  let validate = ajv.getSchema(published);
  if (!validate) validate = await ajv.compileAsync(await fetchJson(published));
  const payload = published === url ? data : { ...data, $schema: published };
  if (!validate(payload)) {
    // Con esquema sustituto, una propiedad extra es de la versión más nueva: aviso, no error.
    for (const e of validate.errors.slice(0, 8)) (published !== url && e.keyword === 'additionalProperties' ? warnings : errors).push(`${file}: ${e.instancePath || '/'} ${e.message} ${JSON.stringify(e.params)}`);
  }
  return published === url ? 'exacto' : `proxy ${published.split('/').at(-2)}`;
};

// --- 1. esquemas ---
const files = (await walk(definition)).filter((f) => f.endsWith('.json'));
files.push(join(root, 'CommercialAnalytics.Report', 'definition.pbir'));
const visuals = [];
const summary = {};
for (const file of files) {
  const data = await readJson(file);
  const short = file.slice(root.length + 1);
  const mode = await check(short, data.$schema, data);
  const key = `${data.$schema.split('/').slice(-3, -1).join('/')} (${mode})`;
  summary[key] = (summary[key] ?? 0) + 1;
  if (file.endsWith('visual.json')) visuals.push({ file: short, pageDir: dirname(dirname(dirname(file))), data });
}

const themePath = join(root, 'CommercialAnalytics.Report', 'StaticResources', 'RegisteredResources', 'CommercialAnalytics.json');
const themeSchema = await fetchJson(THEME_SCHEMA);
const themeValidate = new Ajv({ strict: false, allErrors: true, validateSchema: false, validateFormats: false }).compile(themeSchema);
if (!themeValidate(await readJson(themePath))) {
  for (const e of themeValidate.errors.slice(0, 8)) errors.push(`theme: ${e.instancePath} ${e.message} ${JSON.stringify(e.params)}`);
}
summary['reportTheme 2.160'] = 1;

// --- 2. campos contra el TMDL ---
const model = new Map();
const tablesDir = join(root, 'CommercialAnalytics.SemanticModel', 'definition', 'tables');
const unquote = (s) => s.trim().replace(/^'(.*)'$/, '$1').replaceAll("''", "'");
for (const file of await readdir(tablesDir)) {
  let table;
  for (const line of (await readFile(join(tablesDir, file), 'utf8')).split(/\r?\n/)) {
    const t = line.match(/^table (.+)$/);
    if (t) model.set((table = unquote(t[1])), new Set());
    const m = line.match(/^\t(column|measure) ('(?:[^']|'')+'|[^\s=]+)/);
    if (m) model.get(table).add(`${m[1] === 'column' ? 'Column' : 'Measure'}:${unquote(m[2])}`);
  }
}
let fieldCount = 0;
const checkFields = (node, file, aliases = {}) => {
  if (!node || typeof node !== 'object') return;
  if (node.From) aliases = Object.fromEntries(node.From.map((f) => [f.Name, f.Entity]));
  for (const kind of ['Column', 'Measure']) {
    const ref = node[kind]?.Expression?.SourceRef;
    if (!ref) continue;
    const entity = ref.Entity ?? aliases[ref.Source];
    fieldCount += 1;
    if (!model.get(entity)?.has(`${kind}:${node[kind].Property}`)) errors.push(`${file}: no existe ${kind} ${entity}[${node[kind].Property}]`);
  }
  for (const child of Object.values(node)) checkFields(child, file, aliases);
};
for (const { file, data } of visuals) checkFields(data, file);
for (const file of files.filter((f) => /page\.json$|bookmark\.json$/.test(f))) checkFields(await readJson(file), file.slice(root.length + 1));

// --- 3. layout y referencias ---
const pages = await readJson(join(definition, 'pages', 'pages.json'));
const names = new Set();
for (const { file, pageDir, data } of visuals) {
  const size = await readJson(join(pageDir, 'page.json'));
  const { x, y, width, height } = data.position;
  if (x < 0 || y < 0 || x + width > size.width || y + height > size.height) errors.push(`${file}: fuera del lienzo`);
  if (names.has(`${pageDir}/${data.name}`)) errors.push(`${file}: nombre duplicado`);
  names.add(`${pageDir}/${data.name}`);
}
const { errors: pageErrors, report: pageReport } = await checkPages({ definition, pages, visuals, files, readJson });
errors.push(...pageErrors);

const formatting = checkFormatting(themeSchema, visuals);
const report = await readJson(join(definition, 'report.json'));
const registered = report.resourcePackages.find((p) => p.name === 'RegisteredResources').items;
for (const { path } of registered) await access(join(definition, '..', 'StaticResources', 'RegisteredResources', path)).catch(() => errors.push(`recurso sin archivo: ${path}`));
const bookmarkDir = join(definition, 'bookmarks');
const references = checkReferences({
  visuals,
  bookmarks: await Promise.all(files.filter((f) => f.endsWith('.bookmark.json')).map(readJson)),
  bookmarkItems: (await readJson(join(bookmarkDir, 'bookmarks.json'))).items.map((i) => i.name),
  pageOrder: pages.pageOrder,
  resources: new Set(registered.map((r) => r.name)),
});
errors.push(...formatting.errors, ...references.errors);
console.table(summary);
console.table(pageReport.map((p) => ({ ...p, errores: errors.filter((e) => e.includes(p.id)).length })), ['pagina', 'visuales', 'datos', 'vistas', 'interacciones', 'marcadores', 'errores']);
console.log(`Propiedades de formato verificadas: ${formatting.count} | referencias (botones, imágenes, marcadores): ${references.count}`);
console.log(`Visuales: ${visuals.length} | referencias a campos verificadas: ${fieldCount} | errores: ${errors.length}`);
for (const e of errors) console.log(` - ${e}`);
for (const w of warnings) console.log(` aviso: ${w}`);
process.exitCode = errors.length ? 1 : 0;
