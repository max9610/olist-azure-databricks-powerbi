// Propiedades de formato (contra el esquema de tema), marcadores, botones e imágenes.
export const checkFormatting = (themeSchema, visuals) => {
  const deref = (node) => {
    while (node?.$ref) node = node.$ref.slice(2).split('/').reduce((acc, key) => acc[key], themeSchema);
    return node;
  };
  const merge = (node, out = {}) => {
    const n = deref(node);
    if (!n) return out;
    Object.assign(out, n.properties ?? {});
    for (const part of n.allOf ?? []) merge(part, out);
    return out;
  };
  const byType = merge(themeSchema.properties.visualStyles);
  const errors = [];
  let count = 0;
  for (const { file, data } of visuals) {
    const { visualType, objects = {}, visualContainerObjects = {} } = data.visual;
    const cards = merge(merge(byType[visualType])['*']);
    for (const [card, entries] of Object.entries({ ...objects, ...visualContainerObjects })) {
      const known = merge(deref(cards[card])?.items);
      for (const { properties } of entries) {
        for (const [name, value] of Object.entries(properties)) {
          // `filter` (selección de slicer) y `paragraphs` (textbox) son datos, no formato: el esquema de tema no los describe.
          if (name === 'filter' || name === 'paragraphs') continue;
          if (name === 'selfFilter') continue; // texto de búsqueda del slicer, lo guarda Desktop
          if (name === 'rowSubtotalsPositionV2') continue; // la escribe Desktop y el esquema de tema no la lista
          count += 1;
          if (!known[name]) errors.push(`${file}: propiedad desconocida ${visualType}.${card}.${name}`);
        }
      }
    }
  }
  return { errors, count };
};

export const checkReferences = ({ visuals, bookmarks, bookmarkItems, pageOrder, resources }) => {
  const errors = [];
  const names = new Set(visuals.map((v) => v.data.name));
  const bookmarkNames = new Set(bookmarks.map((b) => b.name));
  let count = 0;
  for (const { file, data } of visuals) {
    const link = data.visual.visualContainerObjects?.visualLink?.[0].properties;
    for (const [key, set] of [['navigationSection', new Set(pageOrder)], ['bookmark', bookmarkNames]]) {
      if (!link?.[key]) continue;
      count += 1;
      const target = link[key].expr.Literal.Value.slice(1, -1);
      if (!set.has(target)) errors.push(`${file}: ${key} inexistente "${target}"`);
    }
    const item = data.visual.objects?.general?.[0].properties.imageUrl?.expr.ResourcePackageItem.ItemName;
    if (item) {
      count += 1;
      if (!resources.has(item)) errors.push(`${file}: imagen no registrada ${item}`);
    }
  }
  for (const { name, options, explorationState } of bookmarks) {
    if (!bookmarkItems.includes(name)) errors.push(`marcador ${name}: falta en bookmarks.json`);
    if (!pageOrder.includes(explorationState.activeSection)) errors.push(`marcador ${name}: página inexistente`);
    const containers = Object.values(explorationState.sections).flatMap((s) => Object.keys(s.visualContainers));
    for (const visual of [...(options.targetVisualNames ?? []), ...containers]) {
      count += 1;
      if (!names.has(visual)) errors.push(`marcador ${name}: visual inexistente ${visual}`);
    }
  }
  return { errors, count };
};
