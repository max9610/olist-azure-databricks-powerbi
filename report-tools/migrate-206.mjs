// Migración única de la Activity 2.06: traslada a los visuales ya guardados solo los cambios de enlace,
// filtros y reglas de la plantilla. No toca posiciones ni el resto del formato. Es idempotente.
import { readFile, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { executiveOverview } from './pages/executive-overview.mjs';
import { salesMix } from './pages/sales-mix.mjs';
import { orderDetails, orderLookup } from './pages/order-details.mjs';

const definition = join(dirname(fileURLToPath(import.meta.url)), '..', 'CommercialAnalytics.Report', 'definition');
const readJson = async (path) => JSON.parse((await readFile(path, 'utf8')).replace(/^\uFEFF/, ''));

const update = async (path, change) => {
  const json = await readJson(path);
  const before = JSON.stringify(json);
  change(json);
  if (JSON.stringify(json) === before) return;
  await writeFile(path, `${JSON.stringify(json, null, 2)}\n`, 'utf8');
  console.log(`actualizado: ${path.slice(definition.length + 1)}`);
};
const visualPath = (page, name) => join(definition, 'pages', page.name, 'visuals', name, 'visual.json');
const generatedOf = (page, name) => page.visuals.find((v) => v.name === name);
const setFilters = (visual, generated) => {
  if (generated.filterConfig) visual.filterConfig = generated.filterConfig;
  else delete visual.filterConfig;
};

// Order Details / Order Lookup: medidas "Order Detail", sin filtros od_one_*.
for (const page of [orderDetails, orderLookup]) {
  for (const generated of page.visuals.filter((v) => /_(kpi_[a-z]+|table_[a-z]+)$/.test(v.name) && v.visual.query)) {
    await update(visualPath(page, generated.name), (visual) => {
      const old = visual.visual.query.queryState.Values.projections;
      const next = generated.visual.query.queryState.Values.projections;
      const same = JSON.stringify(old.map((p) => p.queryRef)) === JSON.stringify(next.map((p) => p.queryRef));
      if (!same && visual.visual.visualType === 'tableEx') {
        // Conserva el ancho guardado de cada columna equivalente (misma etiqueta).
        const saved = new Map(old.map((p) => [p.displayName, visual.visual.objects.columnWidth.find((w) => w.selector.metadata === p.queryRef)?.properties]));
        const overview = generated.name.endsWith('_overview');
        visual.visual.objects.columnWidth = generated.visual.objects.columnWidth.map((width, i) => ({
          ...width,
          properties: (!overview && saved.get(next[i].displayName)) || width.properties,
        }));
      }
      if (!same) visual.visual.query.queryState.Values.projections = structuredClone(next);
      setFilters(visual, generated);
    });
  }
}

// Sales & Mix: tarjeta YoY del último año comparable y sin ventanas fijas.
await update(visualPath(salesMix, 'sm_kpi_yoy'), (visual) => {
  const generated = generatedOf(salesMix, 'sm_kpi_yoy');
  visual.visual.query = generated.visual.query;
  visual.visual.objects.categoryLabels = generated.visual.objects.categoryLabels;
  visual.visual.visualContainerObjects.subTitle = generated.visual.visualContainerObjects.subTitle;
  setFilters(visual, generated);
});
await update(visualPath(salesMix, 'sm_matrix_product'), (visual) => setFilters(visual, generatedOf(salesMix, 'sm_matrix_product')));
await update(join(definition, 'bookmarks', `${salesMix.reset}.bookmark.json`), (bookmark) => {
  const containers = bookmark.explorationState.sections[salesMix.name].visualContainers;
  delete containers.sm_kpi_yoy.filters;
  delete containers.sm_matrix_product.filters;
});

// Executive Overview: reglas de color del YoY sin el gris por porcentaje extremo.
await update(visualPath(executiveOverview, 'eo_matrix_annual'), (visual) => {
  const rules = generatedOf(executiveOverview, 'eo_matrix_annual').visual.objects.values;
  for (const key of ['fontColor', 'backColor']) {
    visual.visual.objects.values.find((e) => e.properties[key]).properties[key] = rules.find((e) => e.properties[key]).properties[key];
  }
});
