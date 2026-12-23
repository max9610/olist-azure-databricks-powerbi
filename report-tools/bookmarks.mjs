// Marcadores con el mismo formato que guarda Desktop con "All visuals".
import { MODE_SUFFIX } from './template.mjs';

const SCHEMA = 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/2.1.0/schema.json';

const byExpr = (filters = [], howCreated) =>
  filters.map((f) => ({
    name: f.name,
    type: f.type,
    ...(f.filter ? { filter: f.filter } : {}),
    expression: f.field,
    howCreated,
  }));

// Restaura el estado por defecto: slicers sin selección y Currency en BRL. No toca la vista activa.
export const slicerState = (visual) => {
  const { objects, query } = visual.visual;
  const field = query.queryState.Values.projections[0].field;
  const general = objects.general?.[0].properties.filter;
  const merge = {
    data: objects.data,
    ...(general ? { general: [{ properties: { filter: general } }], selection: [{ properties: { strictSingleSelect: objects.selection[0].properties.strictSingleSelect } }] } : {}),
  };
  return {
    filters: {
      byExpr: [
        ...byExpr(visual.filterConfig?.filters, 1),
        // Los desplegables declaran además su campo, para limpiar la selección.
        ...(!visual.filterConfig || objects.data[0].properties.mode.expr.Literal.Value === "'Dropdown'"
          ? [{ name: `${visual.name}_value`, type: 'Categorical', expression: field, howCreated: 0 }]
          : []),
      ],
    },
    singleVisual: { visualType: 'slicer', objects: { merge }, activeProjections: { Values: [field] } },
  };
};

// Un Reset sin orderBy ni filtros borra el orden y los filtros de cada visual: se guardan explícitamente.
export const dataState = (visual) => {
  const sort = visual.visual.query?.sortDefinition?.sort;
  const filters = visual.filterConfig?.filters;
  return {
    ...(filters ? { filters: { byExpr: byExpr(filters, 1) } } : {}),
    singleVisual: {
      visualType: visual.visual.visualType,
      objects: {},
      ...(sort ? { orderBy: sort.map((s) => ({ Direction: s.direction === 'Ascending' ? 1 : 2, Expression: s.field })) } : {}),
    },
  };
};

const bookmark = ({ page, name, displayName, options, containers, filters }) => ({
  $schema: SCHEMA,
  name,
  displayName,
  options,
  explorationState: {
    version: '1.3',
    activeSection: page.name,
    sections: { [page.name]: { ...(filters ? { filters: { byExpr: filters } } : {}), visualContainers: containers } },
  },
});

export const pageBookmarks = (page) => {
  if (!page.reset) return [];
  const containers = (fn) => Object.fromEntries(page.visuals.map((v) => [v.name, fn(v)]));
  const plain = (v) => ({ singleVisual: { visualType: v.visual.visualType, objects: {} } });
  const reset = bookmark({
    page,
    name: page.reset,
    displayName: `Reset filters - ${page.displayName}`,
    options: { suppressActiveSection: true, suppressDisplay: true },
    containers: containers((v) => (v.visual.visualType === 'slicer' ? slicerState(v) : dataState(v))),
    filters: byExpr(page.filters, 1),
  });
  // Vistas: solo visibilidad (suppressData), así conservan los filtros analíticos.
  const views = (page.views ?? []).map(({ name, displayName, show, hide }) => {
    const targets = [...show, ...hide];
    return bookmark({
      page,
      name,
      displayName,
      options: { targetVisualNames: targets, applyOnlyToTargetVisuals: true, suppressData: true, suppressActiveSection: true },
      containers: Object.fromEntries(
        page.visuals
          .filter((v) => targets.includes(v.name))
          .map((v) => {
            const state = plain(v);
            if (hide.includes(v.name)) state.singleVisual.display = { mode: 'hidden' };
            return [v.name, state];
          }),
      ),
    });
  });
  // Modo de fecha: solo afecta a los dos slicers temporales y sus botones; limpia ambas selecciones y cambia visibilidad.
  const modeVisuals = page.visuals.filter((v) => /_(mode_|slicer_purchase_)/.test(v.name));
  const modes = modeVisuals.length === 0 ? [] : ['range', 'period'].map((mode) => {
    const visible = (name) => (name.includes('_slicer_') ? name.endsWith(mode === 'range' ? '_date' : '_period') : name.endsWith(name.includes(`_mode_${mode}_`) ? '_on' : '_off'));
    const prefix = modeVisuals[0].name.split('_')[0];
    return bookmark({
      page,
      name: `bm${mode === 'range' ? 'Range' : 'Period'}${MODE_SUFFIX[prefix]}`,
      displayName: `Date mode ${mode === 'range' ? 'Date Range' : 'Period'} - ${page.displayName}`,
      options: { targetVisualNames: modeVisuals.map((v) => v.name), applyOnlyToTargetVisuals: true, suppressActiveSection: true },
      containers: Object.fromEntries(
        modeVisuals.map((v) => {
          const state = v.visual.visualType === 'slicer' ? slicerState(v) : plain(v);
          if (!visible(v.name)) state.singleVisual.display = { mode: 'hidden' };
          return [v.name, state];
        }),
      ),
    });
  });
  return [reset, ...views, ...modes];
};
