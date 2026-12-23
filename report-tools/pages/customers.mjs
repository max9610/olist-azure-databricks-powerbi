import {
  COLORS, LAYOUT, T, bool, chart, color, column, everyCell, filterPanel, header, kpiRow, lit, matrixStyle, measure, measureRules, num,
  pageButtons, pageCutoff, pageTitle, props, series, slicers, str, trendObjects,
} from '../template.mjs';

const PREFIX = 'cu';
const RESET = 'bmResetCustomers';
const { margin, gap } = LAYOUT;

const cohort = column('Cohort Month', 'Cohort Month', 'Cohort');
const offset = column('Month Offset', 'Month Offset', 'Months since first purchase');
const retention = measure('Customer Retention Rate', 'Retention');
const month = column(T.date, 'year_month', 'Month');
const year = column(T.date, 'year', 'Year');
const fresh = measure('New Buyers', 'New');
const returning = measure('Returning Buyers', 'Returning (right axis)');
const fresh100 = measure('New Buyers', 'New');
const returning100 = measure('Returning Buyers', 'Returning');
const state = column(T.customer, 'customer_state', 'State');
const buyers = measure('Delivered Buyers', 'Buyers');
const repeat = measure('Repeat Purchase Rate', 'Repeat rate');
const clv = measure('Average Customer Value', 'Avg. value');
const frequency = measure('Purchase Frequency', 'Frequency');

// Escala de retención: el mes 0 (100%) aparte; el resto vive por debajo del 1%. Vacío = no observado.
const scale = [[2, 1, '#0B6B62'], [2, 0.006, '#4DB6AC'], [2, 0.004, '#80CBC4'], [2, 0.002, '#B2DFDB'], [1, 0, '#DCF0EE'], [0, 0, '#F3F4F6']];
const offsetColumns = Array.from({ length: 1 }, () => [retention, 38]);

export const customers = {
  name: 'caCustomers',
  displayName: 'Customers',
  filters: [pageCutoff(PREFIX)],
  reset: RESET,
  visuals: [
    ...header({ prefix: PREFIX, activeKey: 'customers' }),
    pageTitle({ prefix: PREFIX, title: 'Customers', subtitle: 'Acquisition, repeat purchase and retention', note: 'To 31 Aug 2018 · cohorts ignore date filters' }),
    ...filterPanel({ prefix: PREFIX, items: [slicers.date(390), slicers.period(170), slicers.state(224), slicers.currency(200)] }),
    ...pageButtons({ prefix: PREFIX, reset: RESET }),
    ...kpiRow({
      prefix: PREFIX,
      items: [
        { key: 'buyers', title: 'Unique Buyers', field: measure('Unique Buyers'), context: 'Buyers with any order status', iconName: 'ca_kpi_people' },
        { key: 'repeat', title: 'Repeat Purchase Rate', field: measure('Repeat Purchase Rate'), context: 'Buyers with 2+ delivered orders', iconName: 'ca_kpi_repeat' },
        { key: 'value', title: 'Avg. Customer Value', field: measure('Average Customer Value'), context: 'Delivered value per buyer', iconName: 'ca_kpi_coins' },
        { key: 'frequency', title: 'Purchase Frequency', field: measure('Purchase Frequency'), context: 'Delivered orders per buyer', iconName: 'ca_kpi_cart', accent: COLORS.amber },
      ],
    }),
    chart({
      name: `${PREFIX}_matrix_cohort`, z: 5000, visualType: 'pivotTable',
      box: { x: margin, y: 292, width: 1056, height: 600 },
      title: 'Cohort Retention', subtitle: 'Share of each first-purchase month buying again, by months since first purchase · blank = not yet observed',
      data: { Rows: [cohort], Columns: [offset], Values: [retention] },
      sort: [cohort, 'Ascending'],
      objects: matrixStyle({
        widths: [[cohort, 62], ...offsetColumns], header: 8, font: 8, subtotals: false,
        extra: {
          values: [
            props({ backColor: measureRules(retention, scale) }, everyCell(retention)),
            props({ fontColor: measureRules(retention, [[2, 1, COLORS.white], [2, 0, COLORS.navy]]) }, everyCell(retention)),
          ],
          columnFormatting: [props({ labelPrecision: lit('1L') }, series(retention))],
        },
      }),
    }),
    chart({
      name: `${PREFIX}_line_new_returning`, z: 5001, visualType: 'lineChart',
      box: { x: margin + 1056 + gap, y: 292, width: 484, height: 204 },
      title: 'New vs Returning Buyers', subtitle: 'Monthly · separate scales: new left, returning right',
      data: { Category: [month], Y: [fresh], Y2: [returning] },
      sort: [month, 'Ascending'],
      objects: trendObjects(fresh, returning),
    }),
    chart({
      name: `${PREFIX}_stack_segment`, z: 5002, visualType: 'hundredPercentStackedBarChart',
      box: { x: margin + 1056 + gap, y: 292 + 204 + gap, width: 484, height: 164 },
      title: 'Buyer Mix by Year', subtitle: 'New and Returning are exclusive segments',
      data: { Category: [year], Y: [fresh100, returning100] },
      sort: [year, 'Ascending'],
      objects: {
        legend: [props({ show: bool(true), position: str('Top'), showTitle: bool(false), fontSize: num(9) })],
        categoryAxis: [props({ showAxisTitle: bool(false), fontSize: num(9) })],
        valueAxis: [props({ show: bool(false), gridlineShow: bool(false) })],
        dataPoint: [props({ fill: color(COLORS.teal) }, series(fresh100)), props({ fill: color(COLORS.amber) }, series(returning100))],
      },
    }),
    chart({
      name: `${PREFIX}_matrix_state`, z: 5003, visualType: 'pivotTable',
      box: { x: margin + 1056 + gap, y: 684, width: 484, height: 208 },
      title: 'Customer Performance by State',
      data: { Rows: [state], Values: [buyers, repeat, clv, frequency] },
      sort: [buyers, 'Descending'],
      objects: matrixStyle({ widths: [[state, 56], [buyers, 90], [repeat, 90], [clv, 120], [frequency, 82]], header: 9, font: 8 }),
    }),
  ],
};
