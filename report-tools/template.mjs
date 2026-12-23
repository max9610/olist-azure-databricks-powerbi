// Plantilla reutilizable: primitivas PBIR + layout 1600x900.
export const VISUAL_SCHEMA =
  'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.13.0/schema.json';

export const COLORS = {
  navy: '#10213A', teal: '#0D9488', gray: '#F3F4F6', amber: '#D99A28', white: '#FFFFFF',
  muted: '#8A95A8', slate: '#5A6B87', line: '#E2E5EA', tint: '#E3F4F2', red: '#B4483C', soft: '#B8C2D3',
};

// Último mes completo observado. Coincide con la medida [Analysis End Date].
export const CUTOFF = '2018-08-31';
export const FIRST_DATE = '2016-09-01';

// Cinco destinos principales. `page` = carpeta PBIR; null = página aún no construida.
export const NAV = [
  { key: 'overview', label: 'Executive Overview', page: '749e2167e3550e77e60d', width: 176 },
  { key: 'sales', label: 'Sales & Mix', page: 'caSalesMix', width: 130 },
  { key: 'fulfillment', label: 'Fulfillment & CX', page: 'caFulfillment', width: 156 },
  { key: 'customers', label: 'Customers', page: 'caCustomers', width: 120 },
  { key: 'payments', label: 'Payments & Reconciliation', page: 'caPayments', width: 228 },
];

export const LAYOUT = {
  canvas: { width: 1600, height: 900 },
  margin: 24,
  gap: 12,
  header: { x: 0, y: 0, width: 1600, height: 60 },
  nav: { x: 452, y: 8, height: 44, gap: 8 },
  title: { x: 12, y: 66, width: 360, height: 98 },
  filters: { x: 380, y: 68, width: 1028, height: 92 },
  buttons: { x: 1420, y: 70, width: 156, height: 40, gap: 6 },
  kpi: { y: 170, height: 112 },
  rowTop: { y: 292, height: 266 },
  rowBottom: { y: 570, height: 322 },
};

const DATE = '`commercial` `gold` `dim_date`';
export const T = {
  date: DATE,
  customer: '`commercial` `gold` `dim_customer`',
  order: 'dim_order',
  currency: 'Currency',
  product: '`commercial` `gold` `dim_product`',
  seller: '`commercial` `gold` `dim_seller`',
  reviews: '`commercial` `gold` `fact_reviews`',
  payments: '`commercial` `gold` `fact_payments`',
  measures: '_Measures',
};

// ---------- literales y campos ----------
export const lit = (value) => ({ expr: { Literal: { Value: value } } });
export const str = (s) => lit(`'${s.replaceAll("'", "''")}'`);
export const bool = (b) => lit(String(b));
export const num = (n) => lit(`${n}D`);
export const color = (hex) => ({ solid: { color: str(hex) } });
export const props = (properties, selector) => (selector ? { properties, selector } : { properties });
const DEFAULT = { id: 'default' };

export const fieldRef = (kind, entity, property) => ({ [kind]: { Expression: { SourceRef: { Entity: entity } }, Property: property } });
export const column = (entity, property, displayName) => ({ kind: 'Column', entity, property, displayName });
export const measure = (property, displayName) => ({ kind: 'Measure', entity: T.measures, property, displayName });
export const first = (entity, property, displayName) => ({ kind: 'Min', entity, property, displayName });
export const ref = (f) => (f.kind === 'Min' ? `Min(${f.entity}.${f.property})` : `${f.entity}.${f.property}`);
export const toField = ({ kind, entity, property }) =>
  kind === 'Min' ? { Aggregation: { Expression: fieldRef('Column', entity, property), Function: 3 } } : fieldRef(kind, entity, property);
const projection = (f) => (f.kind === 'Sparkline' ? sparklineProjection(f) : {
  field: toField(f),
  queryRef: ref(f),
  nativeQueryRef: f.property,
  ...(f.displayName ? { displayName: f.displayName } : {}),
  ...(f.kind === 'Column' ? { active: true } : {}),
});

export const sparkline = (m, by, displayName) => ({ kind: 'Sparkline', entity: m.entity, property: m.property, by, displayName });
export const sparklineRef = (f) => `SparklineData(${f.entity}.${f.property}_[${ref(f.by)}])`;
const sparklineProjection = (f) => ({
  field: { SparklineData: { Measure: fieldRef('Measure', f.entity, f.property), Groupings: [toField(f.by)] } },
  queryRef: sparklineRef(f),
  nativeQueryRef: f.property,
  displayName: f.displayName,
});

// ---------- contenedor base ----------
const container = ({ name, box, z, visualType, visual = {}, containerObjects, filters, hidden }) => ({
  $schema: VISUAL_SCHEMA,
  name,
  position: { x: box.x, y: box.y, z, width: box.width, height: box.height, tabOrder: z },
  visual: {
    visualType,
    ...visual,
    ...(containerObjects ? { visualContainerObjects: containerObjects } : {}),
    drillFilterOtherVisuals: true,
  },
  ...(filters ? { filterConfig: { filters } } : {}),
  ...(hidden ? { isHidden: true } : {}),
});

const off = () => [props({ show: bool(false) })];
const pad = (top, right = top, bottom = top, left = right) => [props({ top: num(top), right: num(right), bottom: num(bottom), left: num(left) })];
const titled = (title, subtitle) => ({
  title: [props({ show: bool(true), text: str(title) })],
  ...(subtitle ? { subTitle: [props({ show: bool(true), text: str(subtitle) })] } : { subTitle: off() }),
});
const bare = () => ({ title: off(), background: off(), border: off(), dropShadow: off(), visualHeader: off(), padding: pad(0) });

// ---------- filtros ----------
// ComparisonKind: 2 = >=, 4 = <=.
export const dateRangeFilter = (name, { from, to }) => {
  const left = { Column: { Expression: { SourceRef: { Source: 'd' } }, Property: 'date' } };
  const compare = (ComparisonKind, day) => ({
    Condition: { Comparison: { ComparisonKind, Left: left, Right: { Literal: { Value: `datetime'${day}T00:00:00'` } } } },
  });
  return {
    name,
    field: fieldRef('Column', T.date, 'date'),
    type: 'Advanced',
    filter: {
      Version: 2,
      From: [{ Name: 'd', Entity: T.date, Type: 0 }],
      Where: [...(from ? [compare(2, from)] : []), ...(to ? [compare(4, to)] : [])],
    },
    howCreated: 'User',
  };
};

export const topNFilter = (name, { field, by, top }) => {
  const col = (source) => ({ Column: { Expression: { SourceRef: { Source: source } }, Property: field.property } });
  const table = { Name: 'c', Entity: field.entity, Type: 0 };
  return {
    name,
    field: toField(field),
    type: 'TopN',
    filter: {
      Version: 2,
      From: [
        {
          Name: 'subquery',
          Expression: {
            Subquery: {
              Query: {
                Version: 2,
                From: [table, { Name: 'm', Entity: by.entity, Type: 0 }],
                Select: [{ ...col('c'), Name: 'field' }],
                OrderBy: [{ Direction: 2, Expression: { Measure: { Expression: { SourceRef: { Source: 'm' } }, Property: by.property } } }],
                Top: top,
              },
            },
          },
          Type: 2,
        },
        table,
      ],
      Where: [{ Condition: { In: { Expressions: [col('c')], Table: { SourceRef: { Source: 'subquery' } } } } }],
    },
    howCreated: 'User',
  };
};

// Filtro de visual: la medida debe ser igual a `value`.
export const measureEquals = (name, f, value) => ({
  name,
  field: toField(f),
  type: 'Advanced',
  filter: {
    Version: 2,
    From: [{ Name: 'm', Entity: f.entity, Type: 0 }],
    Where: [{ Condition: { Comparison: { ComparisonKind: 0, Left: { Measure: { Expression: { SourceRef: { Source: 'm' } }, Property: f.property } }, Right: { Literal: { Value: `${value}L` } } } } }],
  },
  howCreated: 'User',
});

// Filtro de visual: excluye un valor de una columna.
export const excludeValue = (name, f, value) => ({
  name,
  field: toField(f),
  type: 'Advanced',
  filter: {
    Version: 2,
    From: [{ Name: 't', Entity: f.entity, Type: 0 }],
    Where: [{ Condition: { Not: { Expression: { Comparison: { ComparisonKind: 0, Left: { Column: { Expression: { SourceRef: { Source: 't' } }, Property: f.property } }, Right: { Literal: { Value: `'${value}'` } } } } } } }],
  },
  howCreated: 'User',
});

// Valor seleccionado por defecto en un slicer.
export const slicerSelection = (field, value) => ({
  filter: { filter: {
    Version: 2,
    From: [{ Name: 's', Entity: field.entity, Type: 0 }],
    Where: [
      {
        Condition: {
          In: {
            Expressions: [{ Column: { Expression: { SourceRef: { Source: 's' } }, Property: field.property } }],
            Values: [[{ Literal: { Value: `'${value}'` } }]],
          },
        },
      },
    ],
  } },
});

// ---------- elementos decorativos ----------
const textbox = ({ name, box, z, paragraphs = [], background, frame = false, padding = [0] }) =>
  container({
    name,
    box,
    z,
    visualType: 'textbox',
    visual: {
      objects: {
        general: [
          props({
            paragraphs: (paragraphs.length ? paragraphs : [{ text: ' ', size: '8pt', textColor: COLORS.navy }]).map(
              ({ text, size, textColor, bold = false }) => ({
                textRuns: [{ value: text, textStyle: { fontFamily: 'Segoe UI', fontSize: size, color: textColor, ...(bold ? { fontWeight: 'bold' } : {}) } }],
              }),
            ),
          }),
        ],
      },
    },
    containerObjects: {
      ...bare(),
      padding: pad(...padding),
      ...(background ? { background: [props({ show: bool(true), color: color(background), transparency: num(0) })] } : {}),
      ...(frame
        ? {
            border: [props({ show: bool(true), color: color(COLORS.line), radius: num(10) })],
            dropShadow: [props({ show: bool(true) })],
          }
        : {}),
    },
  });

export const panel = ({ name, box, z, background = COLORS.white }) => textbox({ name, box, z, background, frame: true });
export const bar = ({ name, box, z, background }) => textbox({ name, box, z, background });

export const icon = ({ name, box, z, resource }) =>
  container({
    name,
    box,
    z,
    visualType: 'image',
    visual: {
      objects: {
        general: [props({ imageUrl: { expr: { ResourcePackageItem: { PackageName: 'RegisteredResources', PackageType: 1, ItemName: `${resource}.svg` } } } })],
        imageScaling: [props({ imageScalingType: str('Fit') })],
      },
    },
    containerObjects: bare(),
  });

// ---------- botones ----------
// action: { page } navega, { bookmark } aplica un marcador; sin action el botón es inerte.
export const button = ({ name, box, z, label, textColor, fill, outline, iconShape, action, tooltip, hidden, fontSize = 11 }) =>
  container({
    hidden,
    name,
    box,
    z,
    visualType: 'actionButton',
    visual: {
      objects: {
        icon: iconShape
          ? [props({ show: bool(true) }), props({ shapeType: str(iconShape), lineColor: color(textColor), placement: str('left'), iconSize: num(16) }, DEFAULT)]
          : off(),
        text: [
          props({ show: bool(true) }),
          props({ text: str(label), fontColor: color(textColor), fontSize: num(fontSize), fontFamily: str('Segoe UI Semibold'), horizontalAlignment: str('center') }, DEFAULT),
        ],
        fill: fill ? [props({ show: bool(true) }), props({ fillColor: color(fill), transparency: num(0) }, DEFAULT)] : off(),
        outline: outline ? [props({ show: bool(true) }), props({ lineColor: color(outline), weight: num(1) }, DEFAULT)] : off(),
      },
    },
    containerObjects: {
      ...bare(),
      ...(action
        ? {
            visualLink: [
              props({
                show: bool(true),
                ...(action.back ? { type: str('Back') } : action.page ? { type: str('PageNavigation'), navigationSection: str(action.page) } : { type: str('Bookmark'), bookmark: str(action.bookmark) }),
                ...(tooltip ? { tooltip: str(tooltip) } : {}),
              }),
            ],
          }
        : {}),
    },
  });

// ---------- encabezado ----------
export const header = ({ prefix, activeKey }) => {
  const { nav } = LAYOUT;
  let x = nav.x;
  const items = NAV.flatMap((item, index) => {
    const active = item.key === activeKey;
    const box = { x, y: nav.y, width: item.width, height: nav.height };
    x += item.width + nav.gap;
    return [
      button({
        name: `${prefix}_nav_${item.key}`, box, z: 2000 + index, label: item.label,
        textColor: active || item.page ? COLORS.white : COLORS.soft,
        ...(item.page && !active ? { action: { page: item.page } } : {}),
      }),
      ...(active ? [bar({ name: `${prefix}_nav_active`, box: { x: box.x + 16, y: 52, width: box.width - 32, height: 4 }, z: 2100, background: COLORS.teal })] : []),
    ];
  });
  return [
    bar({ name: `${prefix}_header`, box: LAYOUT.header, z: 1000, background: COLORS.navy }),
    icon({ name: `${prefix}_logo`, box: { x: 24, y: 16, width: 28, height: 28 }, z: 1100, resource: 'ca_logo' }),
    textbox({ name: `${prefix}_brand`, box: { x: 58, y: 10, width: 350, height: 42 }, z: 1101, paragraphs: [{ text: 'COMMERCIAL ANALYTICS', size: '17pt', textColor: COLORS.white, bold: true }], padding: [4, 0, 0, 4] }),
    bar({ name: `${prefix}_divider`, box: { x: 430, y: 16, width: 2, height: 28 }, z: 1102, background: COLORS.slate }),
    ...items,
  ];
};

export const pageTitle = ({ prefix, title, subtitle, note }) =>
  textbox({
    name: `${prefix}_title`, box: LAYOUT.title, z: 1200, padding: [0, 0, 0, 8],
    paragraphs: [
      { text: title, size: '24pt', textColor: COLORS.navy, bold: true },
      { text: subtitle, size: '11pt', textColor: COLORS.navy },
      ...(note ? [{ text: note, size: '9pt', textColor: COLORS.slate }] : []),
    ],
  });

// ---------- panel de filtros ----------
// Los syncGroup comparten la selección entre páginas.
export const slicer = ({ name, box, z, field, title, mode, selection, deselectable, syncGroup, filters, untitled, hidden, search, strict }) =>
  container({
    hidden,
    name,
    box,
    z,
    visualType: 'slicer',
    visual: {
      query: { queryState: { Values: { projections: [projection(field)] } } },
      objects: {
        data: [props({ mode: str(mode) })],
        header: off(),
        ...(search ? { general: [props({ selfFilterEnabled: bool(true) })] } : {}),
        items: [props({ textSize: num(10), fontColor: color(COLORS.navy), background: color(COLORS.white) })],
        ...(mode === 'Between' ? { slider: off() } : {}),
        ...(mode === 'Basic' ? { general: [props({ orientation: num(1), ...(selection ? slicerSelection(field, selection) : {}) })] } : {}),
        ...(strict ? { selection: [props({ singleSelect: bool(true), strictSingleSelect: bool(true) })] } : {}),
        ...(selection || deselectable ? { selection: [props({ singleSelect: bool(true), strictSingleSelect: bool(!deselectable) })] } : {}),
      },
      ...(syncGroup ? { syncGroup: { groupName: syncGroup, fieldChanges: true, filterChanges: true } } : {}),
    },
    containerObjects: {
      title: untitled ? off() : [props({ show: bool(true), text: str(title), fontSize: num(10) })],
      visualHeader: off(),
      padding: pad(2, 4, 2, 4),
    },
    filters,
  });

// Selector exclusivo Date Range | Period: cada botón tiene estado activo e inactivo; los marcadores alternan visibilidad.
export const HOVER_FILL = '#0B6B62';
// Contraste legible en todos los estados: "selected" es el estado pulsado/seleccionado de Desktop.
export const withStates = (visual) => {
  const { objects } = visual.visual;
  const withoutStates = (card) => (objects[card] ?? []).filter((e) => !['hover', 'selected'].includes(e.selector?.id));
  const hasFill = (objects.fill ?? []).some((e) => !e.selector && e.properties.show?.expr.Literal.Value === 'true');
  // Botón transparente (navegación): el relleno se activa pero es invisible en reposo.
  if (!hasFill) objects.fill = [props({ show: bool(true) }), props({ fillColor: color(COLORS.navy), transparency: num(100) }, DEFAULT)];
  for (const id of ['hover', 'selected']) {
    const state = { id };
    objects.text = [...withoutStates('text').filter((e) => e.selector?.id !== id), ...(objects.text.filter((e) => ['hover', 'selected'].includes(e.selector?.id) && e.selector.id !== id)), props({ fontColor: color(COLORS.white) }, state)];
    objects.fill = [...objects.fill.filter((e) => e.selector?.id !== id), props({ fillColor: color(HOVER_FILL), transparency: num(0) }, state)];
    objects.outline = [...(objects.outline ?? []).filter((e) => e.selector?.id !== id), props({ lineColor: color(HOVER_FILL), weight: num(1) }, state)];
    const icon = (objects.icon ?? []).find((e) => e.selector?.id === 'default');
    if (icon) objects.icon = [...objects.icon.filter((e) => e.selector?.id !== id), props({ ...icon.properties, lineColor: color(COLORS.white) }, state)];
  }
  return visual;
};
export const MODE_SUFFIX = { eo: 'ExecutiveOverview', sm: 'SalesMix', fx: 'Fulfillment', cu: 'Customers', py: 'Payments' };
const modeButtons = (prefix, x, y) =>
  [
    { id: 'range', label: 'Date Range', dx: 0, width: 100, bookmark: `bmRange${MODE_SUFFIX[prefix]}`, initial: true },
    { id: 'period', label: 'Period', dx: 104, width: 72, bookmark: `bmPeriod${MODE_SUFFIX[prefix]}`, initial: false },
  ].flatMap(({ id, label, dx, width, bookmark, initial }, i) =>
    [true, false].map((active, j) =>
      button({
        name: `${prefix}_mode_${id}_${active ? 'on' : 'off'}`, box: { x: x + dx, y, width, height: 23 }, z: 30000 + i * 2 + j, label, fontSize: 9,
        textColor: active ? COLORS.white : COLORS.navy, fill: active ? COLORS.teal : COLORS.white, outline: active ? COLORS.teal : '#C9D0DB',
        hidden: active !== initial,
        ...(active ? {} : { action: { bookmark } }),
      }),
    ),
  );

// Los filtros temporales no se sincronizan: su visibilidad es por página y un filtro oculto en otra página engañaría.
export const filterPanel = ({ prefix, items }) => {
  const { x, y, width, height } = LAYOUT.filters;
  let cursor = x + 10;
  let order = 0;
  const [date, period, ...rest] = items;
  const make = ({ key, iconName, width: itemWidth, filters, ...item }, box, z, extra) =>
    slicer({ ...item, ...extra, filters: filters?.map((f) => (f.name.startsWith(`${prefix}_`) ? f : { ...f, name: `${prefix}_${f.name}` })), name: `${prefix}_slicer_${key}`, box, z });
  const area = { x: cursor + 22, y: y + 32, width: date.width - 22 + 8 + period.width, height: 57 };
  const separator = (key, at, z) => bar({ name: `${prefix}_sep_${key}`, box: { x: at, y: y + 14, width: 1, height: height - 28 }, z, background: COLORS.line });
  const temporal = [
    icon({ name: `${prefix}_icon_${date.key}`, box: { x: cursor, y: y + 8, width: 18, height: 18 }, z: 3100, resource: date.iconName }),
    make(date, area, 3000, { untitled: true }),
    make(period, area, 3050, { untitled: true, hidden: true }),
    ...modeButtons(prefix, area.x, y + 5),
  ];
  cursor += date.width + period.width + 16;
  order = 1;
  return [
    panel({ name: `${prefix}_filters_panel`, box: LAYOUT.filters, z: 1500, background: '#FBFCFD' }),
    ...temporal,
    separator(date.key, cursor - 6, 3200),
    ...rest.flatMap((item, position) => {
      const cell = cursor;
      cursor += item.width + 8;
      const index = order++;
      return [
        icon({ name: `${prefix}_icon_${item.key}`, box: { x: cell, y: y + 11, width: 18, height: 18 }, z: 3100 + index, resource: item.iconName }),
        make(item, { x: cell + 22, y: y + 6, width: item.width - 22, height: height - 12 }, 3000 + index, { syncGroup: item.key }),
        ...(position < rest.length - 1 ? [separator(item.key, cursor - 6, 3200 + index)] : []),
      ];
    }),
  ];
};

// ---------- tarjetas KPI ----------
export const dynamicSubtitle = (property) =>
  props({ show: bool(true), text: { expr: fieldRef('Measure', T.measures, property) }, fontColor: color(COLORS.slate), fontSize: num(9) });

// `compact`: filas de muchas tarjetas con importes completos (icono pequeño y valor menor, sin truncar).
export const kpiRow = ({ prefix, items, compact }) => {
  const { margin, gap, canvas } = LAYOUT;
  const { y, height } = LAYOUT.kpi;
  const width = Math.floor((canvas.width - 2 * margin - gap * (items.length - 1)) / items.length);
  // `contextMeasure`: el contexto es un texto DAX en el subtítulo (sustituye a la etiqueta fija bajo el valor).
  return items.flatMap(({ key, title, field, context, contextMeasure, iconName, filters, accent = COLORS.teal }, index) => {
    const x = margin + index * (width + gap);
    return [
      // El panel desplazado 5px bajo la barra de acento forma el borde izquierdo de color.
      bar({ name: `${prefix}_kpi_${key}_accent`, box: { x, y, width: 16, height }, z: 3900 + index, background: accent }),
      panel({ name: `${prefix}_kpi_${key}_panel`, box: { x: x + 5, y, width: width - 5, height }, z: 3950 + index }),
      icon({ name: `${prefix}_kpi_${key}_icon`, box: compact ? { x: x + 16, y: y + 36, width: 40, height: 40 } : { x: x + 24, y: y + 22, width: 68, height: 68 }, z: 4100 + index, resource: iconName }),
      container({
        name: `${prefix}_kpi_${key}`,
        box: compact ? { x: x + 62, y: y + 4, width: width - 66, height: height - 8 } : { x: x + 104, y: y + 4, width: width - 112, height: height - 8 },
        z: 4000 + index,
        visualType: 'multiRowCard',
        filters,
        visual: {
          query: { queryState: { Values: { projections: [projection({ ...field, displayName: context })] } } },
          objects: {
            dataLabels: [props({ fontSize: num(compact ? 16 : 23), color: color(COLORS.navy), fontFamily: str('Segoe UI Semibold') })],
            categoryLabels: [props({ show: bool(!contextMeasure), color: color(COLORS.slate), fontSize: num(9) })],
            card: [props({ barShow: bool(false), outlineWeight: num(0), cardPadding: num(0) })],
          },
        },
        containerObjects: {
          title: [props({ show: bool(true), text: str(title), fontSize: num(12) })],
          ...(contextMeasure ? { subTitle: [dynamicSubtitle(contextMeasure)] } : {}),
          visualHeader: off(), padding: pad(4, 4, 0, 4),
        },
      }),
    ];
  });
};

// ---------- contenedores de gráficas y matrices ----------
const roles = (map, table) =>
  Object.fromEntries(
    Object.entries(map).map(([role, fields]) => [role, { projections: fields.map((f) => { const { active, ...rest } = projection(f); return table || !active ? rest : { ...rest, active }; }) }]),
  );

export const chart = ({ name, box, z, visualType, title, subtitle, data, sort, objects, filters, hidden, visual = {} }) =>
  container({
    hidden,
    name,
    box,
    z,
    visualType,
    visual: {
      query: {
        queryState: roles(data, visualType === 'tableEx'),
        ...(sort ? { sortDefinition: { sort: [{ field: toField(sort[0]), direction: sort[1] }] } } : {}),
      },
      ...(objects ? { objects } : {}),
      ...visual,
    },
    containerObjects: titled(title, subtitle),
    filters,
  });

// Barras horizontales sin eje de valores: la etiqueta de cada barra lleva la cifra.
export const barObjects = ({ units, precision = 0, pointColors }) => ({
  labels: [props({ show: bool(true), labelDisplayUnits: num(units), labelPrecision: lit(`${precision}L`), fontSize: num(9), color: color(COLORS.navy) })],
  valueAxis: [props({ show: bool(false), gridlineShow: bool(false) })],
  categoryAxis: [props({ showAxisTitle: bool(false), labelColor: color(COLORS.navy), fontSize: num(10), innerPadding: lit('28L') })],
  ...(pointColors ? { dataPoint: pointColors } : {}),
});

export const categoryColor = (field, value, hex) =>
  props(
    { fill: color(hex) },
    { data: [{ scopeId: { Comparison: { ComparisonKind: 0, Left: toField(field), Right: { Literal: { Value: `'${value}'` } } } } }] },
  );

export const page = ({ name, displayName, schema, filters, interactions, extra = {} }) => ({
  ...extra,
  $schema: schema,
  name,
  displayName,
  displayOption: 'FitToPage',
  height: LAYOUT.canvas.height,
  width: LAYOUT.canvas.width,
  ...(filters ? { filterConfig: { filters } } : {}),
  ...(interactions ? { visualInteractions: interactions } : {}),
});

// ---------- componentes compartidos por las páginas ----------
export const LOOKUP_PAGE = 'caOrderLookup';
export const pageButtons = ({ prefix, reset }) => {
  const { x, y, width, height, gap } = LAYOUT.buttons;
  return [
    button({ name: `${prefix}_btn_details`, box: { x, y, width, height }, z: 2200, label: 'Order details', textColor: COLORS.navy, fill: COLORS.white, outline: '#C9D0DB', action: { page: LOOKUP_PAGE }, tooltip: 'Look up an order' }),
    button({
      name: `${prefix}_btn_reset`, box: { x, y: y + height + gap, width, height }, z: 2201, label: 'Reset', textColor: COLORS.navy,
      fill: COLORS.white, outline: '#C9D0DB', iconShape: 'reset', action: { bookmark: reset }, tooltip: 'Restore default filters',
    }),
  ];
};

// Slicers estándar: mismos syncGroup en todas las páginas.
export const slicers = {
  date: (width = 362) => ({
    key: 'purchase_date', iconName: 'ca_calendar', width, title: 'Date range', field: column(T.date, 'date'), mode: 'Between',
    filters: [dateRangeFilter('slicer_date_range', { from: FIRST_DATE })],
  }),
  // Mes individual o All (sin selección). Va unido a la celda de fecha, sin icono propio.
  period: (width = 136) => ({
    key: 'purchase_period', width, title: 'Period', field: column(T.date, 'year_month'), mode: 'Dropdown', deselectable: true,
    filters: [dateRangeFilter('slicer_period_range', { from: FIRST_DATE })],
  }),
  state: (width = 180) => ({ key: 'customer_state', iconName: 'ca_pin', width, title: 'State', field: column(T.customer, 'customer_state'), mode: 'Dropdown' }),
  status: (width = 204) => ({ key: 'order_status', iconName: 'ca_status', width, title: 'Order status', field: column(T.order, 'order_status'), mode: 'Dropdown' }),
  currency: (width = 174) => ({ key: 'currency', iconName: 'ca_currency', width, title: 'Currency', field: column(T.currency, 'Currency'), mode: 'Basic', selection: 'BRL' }),
  dropdown: ({ key, iconName, width, title, field }) => ({ key, iconName, width, title, field, mode: 'Dropdown' }),
};

export const pageCutoff = (prefix) => dateRangeFilter(`${prefix}_page_cutoff`, { to: CUTOFF });

export const matrixStyle = ({ widths, header = 10, font = 9, subtotals = true, extra = {} }) => ({
  columnHeaders: [props({ fontSize: num(header), autoSizeColumnWidth: bool(false), alignment: str('Right') })],
  rowHeaders: [props({ fontSize: num(font), stepped: bool(true) })],
  grid: [props({ rowPadding: num(0), textSize: num(font) })],
  columnWidth: widths.map(([f, value]) => props({ value: num(value) }, { metadata: f.kind === 'Sparkline' ? sparklineRef(f) : ref(f) })),
  ...(subtotals ? {} : { subTotals: [props({ rowSubtotals: bool(false), columnSubtotals: bool(false) })] }),
  ...extra,
  values: [props({ fontSize: num(font) }), ...(extra.values ?? [])],
});

export const everyCell = (f) => ({ data: [{ dataViewWildcard: { matchingOption: 1 } }], metadata: ref(f) });

export const dataBars = (f, hex) =>
  props(
    { dataBars: { positiveColor: color(hex), negativeColor: color(COLORS.red), axisColor: color(COLORS.white), reverseDirection: bool(false), hideText: bool(false) } },
    { metadata: ref(f) },
  );

// Reglas sobre una medida: [[operador, valor, color]]; gana la primera que cumple. 0 "=", 1 ">", 2 ">=", 3 "<".
export const measureRules = (f, cases) => ({
  solid: {
    color: {
      expr: {
        Conditional: {
          Cases: cases.map(([ComparisonKind, value, hex]) => ({
            Condition: { Comparison: { ComparisonKind, Left: toField(f), Right: { Literal: { Value: `${value}D` } } } },
            Value: { Literal: { Value: `'${hex}'` } },
          })),
        },
      },
    },
  },
});

export const gradient = (f, minHex, maxHex) => ({
  solid: {
    color: {
      expr: {
        FillRule: {
          Input: toField(f),
          FillRule: {
            linearGradient2: {
              min: { color: { Literal: { Value: `'${minHex}'` } } },
              max: { color: { Literal: { Value: `'${maxHex}'` } } },
              nullColoringStrategy: { strategy: { Literal: { Value: "'noColor'" } } },
            },
          },
        },
      },
    },
  },
});

export const series = (f) => ({ metadata: ref(f) });

// Líneas mensuales: primera serie continua con área, segunda discontinua en ámbar.
export const trendObjects = (first, second, extra = {}) => ({
  legend: [props({ show: bool(true), position: str('TopRight'), showTitle: bool(false), fontSize: num(9) })],
  categoryAxis: [props({ axisType: str('Categorical'), showAxisTitle: bool(false), fontSize: num(8), preferredCategoryWidth: num(20), labelColor: color(COLORS.slate) })],
  valueAxis: [props({ showAxisTitle: bool(false), fontSize: num(9), labelColor: color(COLORS.slate), gridlineColor: color(COLORS.line) })],
  dataPoint: [props({ fill: color(COLORS.teal) }, series(first)), props({ fill: color(COLORS.amber) }, series(second))],
  lineStyles: [
    props({ strokeWidth: lit('2L'), showMarker: bool(true), markerSize: num(4), areaShow: bool(false) }),
    props({ areaShow: bool(true), lineStyle: str('solid') }, series(first)),
    props({ areaShow: bool(false), lineStyle: str('dashed') }, series(second)),
  ],
  ...extra,
});
