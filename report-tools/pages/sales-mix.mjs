import {
  COLORS, FIRST_DATE, LAYOUT, T, barObjects, bool, chart, color, column, dataBars, everyCell, filterPanel, header, kpiRow,
  lit, matrixStyle, measure, measureRules, num, pageButtons, pageCutoff, pageTitle, props, series, slicers, sparkline, sparklineRef, str, topNFilter,
} from '../template.mjs';

const PREFIX = 'sm';
const RESET = 'bmResetSalesMix';
const { margin, gap } = LAYOUT;

const category = column(T.product, 'product_category_name_english', 'Category / Product');
const product = column(T.product, 'product_id', 'Product ID');
const seller = column(T.seller, 'seller_id', 'Seller ID');
const month = column(T.date, 'year_month');

const sales = measure('Merchandise Value', 'Sales');
const yoy = measure('Merchandise Value YoY %', 'YoY growth');
const share = measure('Dynamic Sales Share %', 'Share');
const rank = measure('Dynamic Sales Rank', 'Rank');
const rolling = measure('Rolling 3M Merchandise Value', 'Rolling 3M');
const trend = sparkline(measure('Merchandise Value'), month, 'Monthly trend');
const cumulative = measure('Category Cumulative Sales Share %', 'Cumulative share');
const value = measure('Merchandise Value');

export const salesMix = {
  name: 'caSalesMix',
  displayName: 'Sales & Mix',
  filters: [pageCutoff(PREFIX)],
  reset: RESET,
  visuals: [
    ...header({ prefix: PREFIX, activeKey: 'sales' }),
    pageTitle({ prefix: PREFIX, title: 'Sales & Mix', subtitle: 'Product and seller performance', note: 'Sep 2016 – 31 Aug 2018 · 2016 is a partial year' }),
    ...filterPanel({
      prefix: PREFIX,
      items: [
        slicers.date(296), slicers.period(136), slicers.state(150),
        slicers.dropdown({ key: 'product_category', iconName: 'ca_tag', width: 220, title: 'Product category', field: column(T.product, 'product_category_name_english') }),
        slicers.currency(),
      ],
    }),
    ...pageButtons({ prefix: PREFIX, reset: RESET }),
    ...kpiRow({
      prefix: PREFIX,
      items: [
        { key: 'merchandise', title: 'Merchandise Value', field: value, context: 'Item prices, freight excluded', iconName: 'ca_kpi_cart' },
        { key: 'freight', title: 'Freight Value', field: measure('Freight Value'), context: 'Freight charged on items', iconName: 'ca_kpi_truck' },
        { key: 'yoy', title: 'YoY Growth', field: measure('Merchandise Value YoY % Latest Comparable', 'YoY growth'), contextMeasure: 'Comparable Period Label', iconName: 'ca_kpi_trend' },
        { key: 'rolling', title: 'Rolling 3M Sales', field: measure('Rolling 3M Merchandise Value'), context: '3 months to the selected end date', iconName: 'ca_kpi_layers', accent: COLORS.amber },
      ],
    }),
    chart({
      name: `${PREFIX}_matrix_product`, z: 5000, visualType: 'pivotTable',
      box: { x: margin, y: 292, width: 980, height: 600 },
      title: 'Category & Product Performance', subtitle: 'YoY needs a single year from 2018 · expand a category for products · rank: categories overall, products within category',
      data: { Rows: [category, product], Values: [sales, yoy, share, rank, rolling, trend] },
      sort: [sales, 'Descending'],
      objects: matrixStyle({
        widths: [[category, 250], [sales, 136], [yoy, 100], [share, 80], [rank, 56], [rolling, 136], [trend, 150]],
        extra: {
          values: [
            props({ fontColor: measureRules(yoy, [[3, 0, COLORS.red], [2, 0, '#0B6B62']]) }, everyCell(yoy)),
            props({ backColor: measureRules(yoy, [[3, 0, '#F8E5E2'], [2, 0, COLORS.tint]]) }, everyCell(yoy)),
          ],
          columnFormatting: [dataBars(sales, '#9FD6D0')],
          sparklines: [props({ chartType: str('line'), strokeWidth: lit('2L'), dataColor: color(COLORS.teal) }, { metadata: sparklineRef(trend) })],
        },
      }),
    }),
    chart({
      name: `${PREFIX}_pareto_category`, z: 5001, visualType: 'lineClusteredColumnComboChart',
      box: { x: margin + 980 + gap, y: 292, width: 560, height: 318 },
      title: 'Category Pareto', subtitle: 'Sales (columns) and cumulative share (line) · scroll for all categories',
      data: { Category: [column(T.product, 'product_category_name_english')], Y: [sales], Y2: [cumulative] },
      sort: [value, 'Descending'],
      objects: {
        legend: [props({ show: bool(true), position: str('Top'), showTitle: bool(false), fontSize: num(9) })],
        categoryAxis: [props({ showAxisTitle: bool(false), fontSize: num(8), preferredCategoryWidth: num(20), labelColor: color(COLORS.slate) })],
        valueAxis: [props({ showAxisTitle: bool(false), fontSize: num(8), gridlineColor: color(COLORS.line) })],
        dataPoint: [props({ fill: color(COLORS.teal) }, series(sales)), props({ fill: color(COLORS.amber) }, series(cumulative))],
      },
    }),
    chart({
      name: `${PREFIX}_bar_sellers`, z: 5002, visualType: 'clusteredBarChart',
      box: { x: margin + 980 + gap, y: 292 + 318 + gap, width: 560, height: 270 },
      title: 'Top 10 Sellers', subtitle: 'Merchandise value by seller ID (thousands)',
      data: { Category: [seller], Y: [value] },
      sort: [value, 'Descending'],
      objects: barObjects({ units: 1000, precision: 1 }),
      filters: [topNFilter('sm_top_sellers', { field: seller, by: value, top: 10 })],
    }),
  ],
};
