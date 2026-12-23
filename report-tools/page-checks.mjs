// Comprobaciones por página: solapes en cada vista, identificadores e interacciones.
import { join } from 'node:path';

const DECORATIVE = ['textbox', 'actionButton', 'image'];
const overlap = (p, q) => p.x < q.x + q.width && q.x < p.x + p.width && p.y < q.y + q.height && q.y < p.y + p.height;

export const checkPages = async ({ definition, pages, visuals, files, readJson }) => {
  const errors = [];
  const report = [];
  const bookmarks = await Promise.all(files.filter((f) => f.endsWith('.bookmark.json')).map(readJson));
  for (const id of pages.pageOrder) {
    const page = await readJson(join(definition, 'pages', id, 'page.json'));
    if (page.name !== id) errors.push(`${id}: page.name no coincide con la carpeta`);
    const own = visuals.filter((v) => v.pageDir.endsWith(id)).map((v) => v.data);
    for (const v of own) if (own.filter((o) => o.name === v.name).length > 1) errors.push(`${id}: visual duplicado ${v.name}`);
    const byName = new Map(own.map((v) => [v.name, v]));
    const interactions = page.visualInteractions ?? [];
    for (const { source, target } of interactions) {
      if (!byName.has(source) || !byName.has(target)) errors.push(`${id}: interacción con visual inexistente ${source} -> ${target}`);
    }
    // Capas: todo lo que va dentro de un fondo (textbox) debe quedar por encima de él.
    const inside = (a, b) => a.x >= b.x && a.y >= b.y && a.x + a.width <= b.x + b.width && a.y + a.height <= b.y + b.height;
    for (const back of own.filter((v) => /_(filters_panel|header)$|_kpi_.*_panel$/.test(v.name))) {
      for (const v of own.filter((o) => o !== back && inside(o.position, back.position))) {
        if (v.position.z <= back.position.z) errors.push(`${id}: ${v.name} queda detrás de ${back.name}`);
      }
    }
    const mine = bookmarks.filter((b) => b.explorationState.activeSection === id);
    const views = mine.filter((b) => b.options?.applyOnlyToTargetVisuals);
    const states = [
      { name: 'inicial', visible: (v) => !v.isHidden },
      ...views.map((b) => ({
        name: b.name,
        visible: (v) => {
          const state = b.explorationState.sections[id].visualContainers[v.name];
          return state ? state.singleVisual?.display?.mode !== 'hidden' : !v.isHidden;
        },
      })),
    ];
    for (const { name, visible } of states) {
      const solid = own.filter((v) => !DECORATIVE.includes(v.visual.visualType) && visible(v));
      solid.forEach((a, i) =>
        solid.slice(i + 1).forEach((b) => {
          if (overlap(a.position, b.position)) errors.push(`${id} (vista ${name}): solape ${a.name} / ${b.name}`);
        }),
      );
    }
    report.push({
      id, pagina: page.displayName, visuales: own.length, datos: own.filter((v) => !DECORATIVE.includes(v.visual.visualType)).length,
      vistas: states.length, interacciones: interactions.length, marcadores: mine.length,
    });
  }
  return { errors, report };
};
