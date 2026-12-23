// Uso: node build.mjs
// Genera tema y páginas dentro de CommercialAnalytics.Report. No toca el modelo semántico.
// Nunca regenera una página ni un marcador existente (tienen ajustes hechos en Desktop).
import { access, copyFile, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dataState, pageBookmarks, slicerState } from './bookmarks.mjs';
import { enhance } from './enhancements.mjs';
import { customers } from './pages/customers.mjs';
import { executiveOverview } from './pages/executive-overview.mjs';
import { fulfillmentCx } from './pages/fulfillment-cx.mjs';
import { payments } from './pages/payments.mjs';
import { salesMix } from './pages/sales-mix.mjs';
import { orderDetails, orderLookup } from './pages/order-details.mjs';
import { page } from './template.mjs';

const PAGES = [executiveOverview, salesMix, fulfillmentCx, customers, payments, orderDetails, orderLookup];
const THEME = 'CommercialAnalytics.json';

const toolsDir = dirname(fileURLToPath(import.meta.url));
const report = join(toolsDir, '..', 'CommercialAnalytics.Report');
const definition = join(report, 'definition');

const readJson = async (path) => JSON.parse((await readFile(path, 'utf8')).replace(/^\uFEFF/, ''));
const writeJson = async (path, data) => {
  const current = await readFile(path, 'utf8').then((t) => JSON.stringify(JSON.parse(t.replace(/^\uFEFF/, ''))), () => null);
  if (current === JSON.stringify(data)) return;
  await mkdir(dirname(path), { recursive: true });
  await writeFile(path, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
};
const exists = async (path) => access(path).then(() => true, () => false);

// Solo añade lo que falta en report.json; conserva lo que haya escrito Desktop.
const applyResources = async () => {
  const reportPath = join(definition, 'report.json');
  const json = await readJson(reportPath);
  json.themeCollection.customTheme ??= { name: THEME, reportVersionAtImport: json.themeCollection.baseTheme.reportVersionAtImport, type: 'RegisteredResources' };
  let registered = json.resourcePackages.find((p) => p.name === 'RegisteredResources');
  if (!registered) json.resourcePackages.push((registered = { name: 'RegisteredResources', type: 'RegisteredResources', items: [{ name: THEME, path: THEME, type: 'CustomTheme' }] }));
  const resources = join(report, 'StaticResources', 'RegisteredResources');
  await mkdir(resources, { recursive: true });
  for (const name of (await readdir(join(toolsDir, 'assets'))).filter((f) => f.endsWith('.svg'))) {
    await copyFile(join(toolsDir, 'assets', name), join(resources, name));
    if (!registered.items.some((i) => i.name === name)) registered.items.push({ name, path: name, type: 'Image' });
  }
  await writeJson(reportPath, json);
  await writeJson(join(resources, THEME), await readJson(join(toolsDir, 'theme', THEME)));
};

// Una página existente nunca se regenera (está validada en Desktop): solo recibe los ajustes de enhancements.mjs.
const PANEL = /_(filters_panel|icon_(?!.*kpi)|sep_|slicer_|mode_)/;
const TEMPORAL = /_slicer_purchase_(date|period)$/;

const updatePage = async ({ name, displayName, visuals, interactions }) => {
  const dir = join(definition, 'pages', name, 'visuals');
  let changed = 0;
  // Panel de filtros: crea lo que falte y alinea posiciones; el resto de cada visual se conserva.
  const prefix = visuals[0].name.split('_')[0];
  const read = (visualName) => readJson(join(dir, visualName, 'visual.json'));
  // La migración a modos solo se hace una vez: después se respeta el modo con el que se haya guardado en Desktop.
  const migrate = !(await exists(join(dir, `${prefix}_mode_range_on`, 'visual.json')));
  for (const generated of visuals.filter((v) => PANEL.test(v.name))) {
    const path = join(dir, generated.name, 'visual.json');
    if (!(await exists(path))) {
      await writeJson(path, enhance(structuredClone(generated)));
      changed += 1;
      continue;
    }
    const visual = await readJson(path);
    const before = JSON.stringify(visual);
    const { x, y, width, height } = generated.position;
    Object.assign(visual.position, { x, y, width, height });
    if (TEMPORAL.test(generated.name)) {
      delete visual.visual.syncGroup;
      visual.visual.visualContainerObjects.title = generated.visual.visualContainerObjects.title;
      if (generated.name.endsWith('_period')) {
        // Por encima del panel: Desktop renumera las capas, así que se toma como referencia el slicer de fecha.
        const z = (await read(`${prefix}_slicer_purchase_date`)).position.z + 500;
        Object.assign(visual.position, { z, tabOrder: z });
        if (migrate) visual.isHidden = true;
      }
    }
    if (JSON.stringify(visual) === before) continue;
    await writeJson(path, visual);
    changed += 1;
  }
  // Restaura órdenes y filtros de visual perdidos, y crea los visuales nuevos de datos.
  for (const generated of visuals) {
    const path = join(dir, generated.name, 'visual.json');
    if (!(await exists(path))) {
      await writeJson(path, enhance(structuredClone(generated)));
      changed += 1;
      continue;
    }
    const visual = await readJson(path);
    const before = JSON.stringify(visual);
    const sort = generated.visual.query?.sortDefinition;
    if (sort && !visual.visual.query.sortDefinition) visual.visual.query.sortDefinition = sort;
    for (const filter of generated.filterConfig?.filters ?? []) {
      const list = ((visual.filterConfig ??= { filters: [] }).filters ??= []);
      const at = list.findIndex((f) => f.name === filter.name);
      if (at < 0) list.push(filter);
      else if (!list[at].filter) list[at] = filter;
    }
    // Tarjetas de las páginas de pedido: posición de icono y valor, y tamaño de letra.
    if (/^(od|ol)_kpi_[a-z]+(_icon)?$/.test(generated.name)) {
      const { x, y, width, height } = generated.position;
      Object.assign(visual.position, { x, y, width, height });
      if (generated.visual.visualType === 'multiRowCard') visual.visual.objects.dataLabels = generated.visual.objects.dataLabels;
    }
    if (JSON.stringify(visual) === before) continue;
    await writeJson(path, visual);
    changed += 1;
  }
  if (interactions) {
    const path = join(dir, '..', 'page.json');
    const current = await readJson(path);
    const known = new Set((current.visualInteractions ??= []).map((i) => `${i.source}>${i.target}`));
    current.visualInteractions.push(...interactions.filter((i) => !known.has(`${i.source}>${i.target}`)));
    await writeJson(path, current);
  }
  for (const visualName of await readdir(dir)) {
    const path = join(dir, visualName, 'visual.json');
    if (!(await exists(path))) continue;
    const visual = await readJson(path);
    const before = JSON.stringify(visual);
    if (JSON.stringify(enhance(visual)) === before) continue;
    await writeJson(path, visual);
    changed += 1;
  }
  console.log(`${displayName}: conservada, ${changed} visuales ajustados`);
};

const buildPage = async (definitionOfPage) => {
  const { name, displayName, visuals, filters, interactions, extra } = definitionOfPage;
  const pageDir = join(definition, 'pages', name);
  const visualsDir = join(pageDir, 'visuals');
  if ((await exists(visualsDir)) && (await readdir(visualsDir)).length > 0) {
    await updatePage(definitionOfPage);
    return;
  }
  const schema = 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json';
  await writeJson(join(pageDir, 'page.json'), page({ name, displayName, schema, filters, interactions, extra }));
  for (const visual of visuals) await writeJson(join(visualsDir, visual.name, 'visual.json'), enhance(visual));
  console.log(`${displayName}: creada, ${visuals.length} visuales`);
};

// En marcadores existentes solo se añade lo que falta; lo que guardó Desktop no se reemplaza.
const completeBookmark = async (path) => {
  const current = await readJson(path);
  const before = JSON.stringify(current);
  const page = PAGES.find((p) => p.name === current.explorationState.activeSection);
  const containers = current.explorationState.sections[page.name].visualContainers;
  if (page.reset === current.name) {
    for (const visual of page.visuals) {
      const isSlicer = visual.visual.visualType === 'slicer';
      const state = isSlicer ? slicerState(visual) : dataState(visual);
      const entry = (containers[visual.name] ??= state);
      if (isSlicer) continue;
      if (state.singleVisual.orderBy) entry.singleVisual.orderBy ??= state.singleVisual.orderBy;
      for (const filter of state.filters?.byExpr ?? []) {
        const list = ((entry.filters ??= { byExpr: [] }).byExpr ??= []);
        const at = list.findIndex((f) => f.name === filter.name);
        if (at < 0) list.push(filter);
        else if (!list[at].filter) list[at] = filter;
      }
    }
  }
  for (const view of page.views ?? []) {
    if (view.name !== current.name) continue;
    for (const name of [...view.show, ...view.hide].filter((n) => !containers[n])) {
      const visual = page.visuals.find((v) => v.name === name);
      containers[name] = { singleVisual: { visualType: visual.visual.visualType, objects: {}, ...(view.hide.includes(name) ? { display: { mode: 'hidden' } } : {}) } };
      current.options.targetVisualNames.push(name);
    }
  }
  if (JSON.stringify(current) === before) return console.log(`marcador sin cambios: ${current.name}`);
  await writeJson(path, current);
  console.log(`marcador completado: ${current.name}`);
};

const buildBookmarks = async () => {
  const dir = join(definition, 'bookmarks');
  const indexPath = join(dir, 'bookmarks.json');
  const index = (await exists(indexPath))
    ? await readJson(indexPath)
    : { $schema: 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json', items: [] };
  for (const bookmark of PAGES.flatMap(pageBookmarks)) {
    const path = join(dir, `${bookmark.name}.bookmark.json`);
    if (!index.items.some((i) => i.name === bookmark.name)) index.items.push({ name: bookmark.name });
    if (await exists(path)) await completeBookmark(path);
    else await writeJson(path, bookmark);
  }
  await writeJson(indexPath, index);
};

await applyResources();
for (const definitionOfPage of PAGES) await buildPage(definitionOfPage);
const pagesPath = join(definition, 'pages', 'pages.json');
const pagesMeta = await readJson(pagesPath);
pagesMeta.pageOrder = [...PAGES.map((p) => p.name), ...pagesMeta.pageOrder.filter((n) => !PAGES.some((p) => p.name === n))];
pagesMeta.activePageName ??= PAGES[0].name;
await writeJson(pagesPath, pagesMeta);
await buildBookmarks();
