import {
  COLORS, CUTOFF, FIRST_DATE, LAYOUT, T, barObjects, bool, button, categoryColor, chart, color, column, dateRangeFilter, fieldRef,
  filterPanel, header, kpiRow, lit, measure, num, pageTitle, props, ref, str, topNFilter, slicers,
} from '../template.mjs';

const PREFIX = 'eo';
const NAME = '749e2167e3550e77e60d';
const RESET = 'bmResetExecutiveOverview';
const { margin, gap, rowTop, rowBottom, buttons } = LAYOUT;

// ---------- tendencia ----------
const current = measure('Merchandise Value', 'Current period');
const prior = measure('Merchandise Value PY', 'Prior year');
const month = column(T.date, 'year_month', 'Month');
const series = (m) => ({ metadata: ref(m) });
const trendObjects = {
  legend: [props({ show: bool(true), position: str('TopRight'), showTitle: bool(false), fontSize: num(9) })],
  categoryAxis: [props({ axisType: str('Categorical'), showAxisTitle: bool(false), fontSize: num(8), preferredCategoryWidth: num(20), labelColor: color(COLORS.slate) })],
  valueAxis: [props({ showAxisTitle: bool(false), fontSize: num(9), labelColor: color(COLORS.slate), gridlineColor: color(COLORS.line) })],
  dataPoint: [props({ fill: color(COLORS.teal) }, series(current)), props({ fill: color(COLORS.amber) }, series(prior))],
  lineStyles: [
    props({ strokeWidth: lit('2L'), showMarker: bool(true), markerSize: num(4), areaShow: bool(false) }),
    props({ areaShow: bool(true), lineStyle: str('solid') }, series(current)),
    props({ areaShow: bool(false), lineStyle: str('dashed') }, series(prior)),
  ],
};

// ---------- estado del pedido ----------
const status = column(T.order, 'order_status');
const statusColors = [
  props({ fill: color('#A9C4CE') }),
  categoryColor(status, 'delivered', COLORS.teal),
  categoryColor(status, 'canceled', COLORS.amber),
];

// ---------- matriz ----------
const year = column(T.date, 'year', 'Period');
const quarter = column(T.date, 'quarter');
const orders = measure('Total Orders', 'Orders');
const sales = measure('Merchandise Value', 'Sales');
const freight = measure('Freight Value', 'Freight');
const yoy = measure('Merchandise Value YoY %', 'YoY growth');
const review = measure('Average Review Score', 'Avg. review');

const yoyExpr = fieldRef('Measure', yoy.entity, yoy.property);
const is = (ComparisonKind, value) => ({ Comparison: { ComparisonKind, Left: yoyExpr, Right: { Literal: { Value: `${value}D` } } } });
const rules = (cases) => ({
  solid: { color: { expr: { Conditional: { Cases: cases.map(([Condition, hex]) => ({ Condition, Value: { Literal: { Value: `'${hex}'` } } })) } } } },
});
const everyRow = (m) => ({ data: [{ dataViewWildcard: { matchingOption: 0 } }], metadata: ref(m) });
const dataBars = (m, hex) =>
  props(
    { dataBars: { positiveColor: color(hex), negativeColor: color(COLORS.red), axisColor: color(COLORS.white), reverseDirection: bool(false), hideText: bool(false) } },
    { metadata: ref(m) },
  );
const width = (m, value) => props({ value: num(value) }, { metadata: ref(m) });
const level = (field, isCollapsed) => ({ queryRefs: [ref(field)], isCollapsed, identityKeys: [fieldRef('Column', field.entity, field.property)], isPinned: true });

const matrixObjects = {
  columnHeaders: [props({ fontSize: num(10), autoSizeColumnWidth: bool(false), alignment: str('Right') })],
  rowHeaders: [props({ fontSize: num(9), stepped: bool(true), showExpandCollapseButtons: bool(true) })],
  values: [
    props({ fontSize: num(9) }),
    props({ fontColor: rules([[is(2, 0), '#0B6B62'], [is(3, 0), COLORS.red]]) }, everyRow(yoy)),
    props({ backColor: rules([[is(2, 0), COLORS.tint], [is(3, 0), '#F8E5E2']]) }, everyRow(yoy)),
  ],
  grid: [props({ rowPadding: num(0), textSize: num(9) })],
  columnFormatting: [dataBars(orders, '#BFE3DF'), dataBars(sales, '#9FD6D0')],
  columnWidth: [width(year, 104), width(orders, 122), width(sales, 182), width(freight, 164), width(yoy, 150), width(review, 122)],
};

export const executiveOverview = {
  name: NAME,
  displayName: 'Executive Overview',
  // Aprobada en Desktop: build.mjs no la regenera si ya existe (solo activa su navegación).
  approved: true,
  // Periodo analítico por defecto para todos los visuales de la página.
  filters: [dateRangeFilter('eo_page_cutoff', { to: CUTOFF })],
  reset: RESET,
  visuals: [
    ...header({ prefix: PREFIX, activeKey: 'overview' }),
    pageTitle({ prefix: PREFIX, title: 'Executive Overview', subtitle: 'Brazilian historical e-commerce', note: 'Sep 2016 – 31 Aug 2018 · 2016 is a partial year' }),
    ...filterPanel({
      prefix: PREFIX,
      items: [
        {
          key: 'purchase_date', iconName: 'ca_calendar', width: 296, title: 'Date range', field: column(T.date, 'date'), mode: 'Between',
          filters: [dateRangeFilter('eo_slicer_date_range', { from: FIRST_DATE })],
        },
        slicers.period(136),
        { key: 'customer_state', iconName: 'ca_pin', width: 166, title: 'State', field: column(T.customer, 'customer_state'), mode: 'Dropdown' },
        { key: 'order_status', iconName: 'ca_status', width: 204, title: 'Order status', field: status, mode: 'Dropdown' },
        { key: 'currency', iconName: 'ca_currency', width: 174, title: 'Currency', field: column(T.currency, 'Currency'), mode: 'Basic', selection: 'BRL' },
      ],
    }),
    // Página drillthrough aún no construida: botón sin acción.
    button({ name: `${PREFIX}_btn_details`, box: { x: buttons.x, y: buttons.y, width: buttons.width, height: buttons.height }, z: 2200, label: 'Order details', textColor: COLORS.muted, fill: COLORS.white, outline: COLORS.line }),
    button({
      name: `${PREFIX}_btn_reset`, box: { x: buttons.x, y: buttons.y + buttons.height + buttons.gap, width: buttons.width, height: buttons.height }, z: 2201,
      label: 'Reset', textColor: COLORS.navy, fill: COLORS.white, outline: '#C9D0DB', iconShape: 'reset', action: { bookmark: RESET }, tooltip: 'Restore default filters',
    }),
    ...kpiRow({
      prefix: PREFIX,
      items: [
        { key: 'orders', title: 'Orders', field: measure('Total Orders'), context: 'All order statuses', iconName: 'ca_kpi_cart' },
        { key: 'merchandise', title: 'Merchandise Value', field: measure('Merchandise Value'), context: 'Item prices, freight excluded', iconName: 'ca_kpi_box' },
        { key: 'aov', title: 'Average Order Value', field: measure('Average Order Value'), context: 'Items + freight per order with items', iconName: 'ca_kpi_coins' },
        { key: 'review', title: 'Avg. Review Score', field: measure('Average Review Score'), context: 'Scale 1 to 5', iconName: 'ca_kpi_star', accent: COLORS.amber },
      ],
    }),
    chart({
      name: `${PREFIX}_trend_merchandise`, z: 5000, visualType: 'lineChart',
      box: { x: margin, y: rowTop.y, width: 1040, height: rowTop.height },
      title: 'Monthly Sales Trend', subtitle: 'Merchandise value vs. same month of prior year · prior-year line starts in 2018',
      data: { Category: [month], Y: [current, prior] },
      sort: [month, 'Ascending'],
      objects: trendObjects,
    }),
    chart({
      name: `${PREFIX}_bar_state`, z: 5001, visualType: 'clusteredBarChart',
      box: { x: margin + 1040 + gap, y: rowTop.y, width: LAYOUT.canvas.width - 2 * margin - 1040 - gap, height: rowTop.height },
      title: 'Sales by State', subtitle: 'Top 10 customer states by merchandise value (thousands)',
      data: { Category: [column(T.customer, 'customer_state')], Y: [measure('Merchandise Value')] },
      sort: [measure('Merchandise Value'), 'Descending'],
      objects: barObjects({ units: 1000 }),
      filters: [topNFilter('eo_state_top10', { field: column(T.customer, 'customer_state'), by: measure('Merchandise Value'), top: 10 })],
    }),
    chart({
      name: `${PREFIX}_bar_status`, z: 5002, visualType: 'clusteredBarChart',
      box: { x: margin, y: rowBottom.y, width: 640, height: rowBottom.height },
      title: 'Order Status Breakdown', subtitle: 'Number of orders by current status',
      data: { Category: [status], Y: [measure('Total Orders')] },
      sort: [measure('Total Orders'), 'Descending'],
      objects: barObjects({ units: 1, pointColors: statusColors }),
    }),
    chart({
      name: `${PREFIX}_matrix_annual`, z: 5003, visualType: 'pivotTable',
      box: { x: margin + 640 + gap, y: rowBottom.y, width: LAYOUT.canvas.width - 2 * margin - 640 - gap, height: rowBottom.height },
      title: 'Annual Performance', subtitle: 'YoY compares 2018 with the same dates of 2017 · blank = no comparable base',
      data: { Rows: [year, quarter], Values: [orders, sales, freight, yoy, review] },
      objects: matrixObjects,
      visual: { expansionStates: [{ roles: ['Rows'], levels: [level(year, false), level(quarter, true)], root: {} }] },
    }),
  ],
};
