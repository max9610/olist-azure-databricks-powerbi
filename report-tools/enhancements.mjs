// Ajustes visuales idempotentes. Se aplican igual a visuales recién generados y a los guardados por Desktop:
// solo cambian las propiedades indicadas y conservan el resto.
import { bool, lit, num, ref, sparklineRef, str, props, measure, column, sparkline, color, COLORS, LOOKUP_PAGE, T, withStates } from './template.mjs';

const set = (visual, object, values) => {
  const list = ((visual.visual.objects ??= {})[object] ??= []);
  let entry = list.find((e) => !e.selector);
  if (!entry) list.unshift((entry = { properties: {} }));
  Object.assign(entry.properties, values);
};
const setContainer = (visual, object, values) => {
  const list = ((visual.visual.visualContainerObjects ??= {})[object] ??= [{ properties: {} }]);
  Object.assign(list[0].properties, values);
};
const projectionOf = (visual, role, property) =>
  visual.visual.query.queryState[role].projections.find((p) => p.field.Column?.Property === property || p.field.Measure?.Property === property);
const widths = (visual, entries) => {
  visual.visual.objects.columnWidth = entries.map(([metadata, value]) => props({ value: num(value) }, { metadata }));
  set(visual, 'columnHeaders', { autoSizeColumnWidth: bool(false) });
};

const sales = measure('Merchandise Value');
const trend = sparkline(sales, column(T.date, 'year_month'));

const replaceRun = (v, from, to) => {
  for (const paragraph of v.visual.objects.general[0].properties.paragraphs) {
    for (const run of paragraph.textRuns) run.value = run.value.replace(from, to);
  }
};

const subtitle = (text) => (v) => setContainer(v, 'subTitle', { text: str(text) });
const notes = (pairs) => (v) => pairs.forEach(([from, to]) => replaceRun(v, from, to));

const lookupButton = (v) => {
  v.visual.objects.text.find((t) => t.selector?.id === 'default').properties.fontColor = color(COLORS.navy);
  v.visual.objects.outline.find((t) => t.selector?.id === 'default').properties.lineColor = color('#C9D0DB');
  setContainer(v, 'visualLink', { show: bool(true), type: str('PageNavigation'), navigationSection: str(LOOKUP_PAGE), tooltip: str('Look up an order') });
};

const ENHANCEMENTS = {
  ...Object.fromEntries(['eo', 'sm', 'fx', 'cu', 'py'].map((p) => [`${p}_btn_details`, lookupButton])),
  // ---------- filtros de fecha y período ----------
  ...Object.fromEntries(['eo', 'sm', 'fx', 'cu'].flatMap((p) => [
    [`${p}_title`, (v) => {
      v.position.width = 360;
      // Sin rangos fijos en los textos: los filtros pueden cambiar el periodo mostrado.
      notes([
        ['Sep 2016 – 31 Aug 2018 · 2016 is a partial year', 'Data through 31 Aug 2018'],
        ['To 31 Aug 2018 · cohorts', 'Data through 31 Aug 2018 · cohorts'],
        [' · to 31 Aug 2018', ''],
      ])(v);
    }],
  ])),
  // ---------- Executive Overview ----------
  eo_trend_merchandise: (v) => {
    set(v, 'categoryAxis', { fontSize: num(9), maxMarginFactor: lit('30L') });
    subtitle('Merchandise value vs. same month of prior year · prior-year line starts in 2018')(v);
  },
  eo_matrix_annual: subtitle('YoY compares 2018 with the same dates of 2017 · blank = no comparable base'),
  eo_bar_state: (v) => {
    set(v, 'categoryAxis', { innerPadding: lit('16L') });
    set(v, 'labels', { fontSize: num(10) });
  },
  eo_bar_status: (v) => set(v, 'labels', { fontSize: num(10) }),

  // ---------- Sales & Mix ----------
  sm_matrix_product: (v) => {
    v.visual.query.queryState.Values.projections.find((p) => p.field.SparklineData).displayName = 'Trend';
    set(v, 'subTotals', { rowSubtotalsPositionV2: str('Top') });
    subtitle('YoY needs a single year from 2018 · expand a category for products · rank: categories overall, products within category')(v);
    widths(v, [
      [ref(column(T.product, 'product_category_name_english')), 260], [ref(sales), 135], [ref(measure('Merchandise Value YoY %')), 105],
      [ref(measure('Dynamic Sales Share %')), 80], [ref(measure('Dynamic Sales Rank')), 60],
      [ref(measure('Rolling 3M Merchandise Value')), 135], [sparklineRef(trend), 160],
    ]);
  },
  sm_pareto_category: (v) => set(v, 'categoryAxis', { fontSize: num(9), maxMarginFactor: lit('45L') }),
  sm_bar_sellers: (v) => set(v, 'categoryAxis', { fontSize: num(9), maxMarginFactor: lit('45L'), innerPadding: lit('20L') }),

  // ---------- Fulfillment & CX ----------
  fx_col_days_state: (v) => set(v, 'labels', { labelPrecision: lit('1L') }),
  fx_line_delivery_basis: (v) => set(v, 'categoryAxis', { fontSize: num(9), maxMarginFactor: lit('30L') }),
  fx_col_review_delivery: (v) => { v.position.height = 208; },
  fx_card_impact: (v) => {
    Object.assign(v.position, { y: 790, height: 102 });
    set(v, 'dataLabels', { fontSize: num(16) });
    setContainer(v, 'padding', { top: num(2), bottom: num(0), left: num(8), right: num(8) });
    setContainer(v, 'title', { fontSize: num(11) });
  },

  // ---------- Customers ----------
  cu_matrix_cohort: (v) => {
    widths(v, [[ref(column('Cohort Month', 'Cohort Month')), 60], [ref(measure('Customer Retention Rate')), 40]]);
    set(v, 'values', { wordWrap: bool(false) });
    set(v, 'grid', { rowPadding: num(2) });
    setContainer(v, 'subTitle', { text: str('First-purchase cohorts by months since purchase · ignores Date range and Period · blank = not yet observed') });
  },
  cu_matrix_state: (v) => {
    projectionOf(v, 'Values', 'Delivered Buyers').displayName = 'Delivered buyers';
    setContainer(v, 'subTitle', { show: bool(true), text: str('Delivered orders only; Unique Buyers card counts any status') });
    widths(v, [
      [ref(column(T.customer, 'customer_state')), 56], [ref(measure('Delivered Buyers')), 104], [ref(measure('Repeat Purchase Rate')), 86],
      [ref(measure('Average Customer Value')), 100], [ref(measure('Purchase Frequency')), 82],
    ]);
  },

  // ---------- Payments & Reconciliation ----------
  py_title: (v) => {
    replaceRun(v, ' · to 31 Aug 2018', '');
    Object.assign(v.position, { width: 360, height: 60 });
    const [title, subtitle] = v.visual.objects.general[0].properties.paragraphs;
    title.textRuns[0].textStyle.fontSize = '20pt';
    subtitle.textRuns[0].textStyle.fontSize = '10pt';
  },
  ...Object.fromEntries(['py_tab_pay_on', 'py_tab_pay_off', 'py_tab_rec_off', 'py_tab_rec_on'].map((name) => [name, (v) => Object.assign(v.position, { y: 128, height: 34 })])),
  py_bar_type: (v) => set(v, 'categoryAxis', { fontSize: num(11) }),
  py_kpi_paid: (v) => { projectionOf(v, 'Values', 'Total Paid').displayName = 'Selected currency · follows payment type'; },
  py_kpi_records: (v) => { projectionOf(v, 'Values', 'Total Payment Records').displayName = 'Payment rows · follows payment type'; },
  py_line_expected_paid: (v) => setContainer(v, 'subTitle', { text: str('Comparable orders · ignores payment type · net gap in tooltip') }),
  py_matrix_recon: (v) => setContainer(v, 'subTitle', { text: str('Ignores payment type · orders missing items or payments have no comparable amounts') }),
};

// Reglas por tipo de visual, para todas las páginas.
const normalize = (visual) => {
  const { visualType } = visual.visual;
  if (visualType === 'actionButton') withStates(visual);
  if (visualType === 'tableEx') {
    for (const projection of visual.visual.query.queryState.Values.projections) delete projection.active;
    set(visual, 'columnHeaders', { wordWrap: bool(false) });
    set(visual, 'values', { wordWrap: bool(visual.name.endsWith('_table_reviews')) });
  }
};

export const enhance = (visual) => {
  ENHANCEMENTS[visual.name]?.(visual);
  normalize(visual);
  return visual;
};
export const enhancedNames = Object.keys(ENHANCEMENTS);
