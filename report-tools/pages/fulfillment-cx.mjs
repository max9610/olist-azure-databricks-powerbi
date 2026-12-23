import {
  COLORS, LAYOUT, T, barObjects, bool, categoryColor, chart, color, column, everyCell, filterPanel, gradient, header, kpiRow, lit, matrixStyle,
  measure, num, pageButtons, pageCutoff, pageTitle, props, series, slicers, str, trendObjects,
} from '../template.mjs';

const PREFIX = 'fx';
const RESET = 'bmResetFulfillment';
const { margin, gap } = LAYOUT;

const state = column(T.customer, 'customer_state', 'State');
const score = column(T.reviews, 'review_score', 'Review score');
const month = column(T.date, 'year_month', 'Month');
const days = measure('Average Delivery Days', 'Avg. delivery days');
const delivered = measure('Delivered Orders', 'Delivered orders');
const onTime = measure('On-Time Delivery Rate', 'On-time rate');
const late = measure('Late Delivery Rate', 'Late rate');
const review = measure('Average Review Score', 'Avg. review');
const byPurchase = measure('Delivered Orders', 'By purchase month');
const byDelivery = measure('Delivered Orders by Delivery Date', 'By delivery month');
const scoreOnTime = measure('Average Review Score On-Time', 'On time');
const scoreLate = measure('Average Review Score Late', 'Late');

const scoreAt = (value, hex) =>
  props({ fill: color(hex) }, { data: [{ scopeId: { Comparison: { ComparisonKind: 0, Left: { Column: { Expression: { SourceRef: { Entity: score.entity } }, Property: score.property } }, Right: { Literal: { Value: `${value}L` } } } } }] });

export const fulfillmentCx = {
  name: 'caFulfillment',
  displayName: 'Fulfillment & CX',
  filters: [pageCutoff(PREFIX)],
  reset: RESET,
  visuals: [
    ...header({ prefix: PREFIX, activeKey: 'fulfillment' }),
    pageTitle({ prefix: PREFIX, title: 'Fulfillment & CX', subtitle: 'Logistics and customer experience', note: 'By purchase date unless stated · to 31 Aug 2018' }),
    ...filterPanel({ prefix: PREFIX, items: [slicers.date(340), slicers.period(160), slicers.state(220), slicers.status(264)] }),
    ...pageButtons({ prefix: PREFIX, reset: RESET }),
    ...kpiRow({
      prefix: PREFIX,
      items: [
        { key: 'days', title: 'Avg. Delivery Days', field: measure('Average Delivery Days'), context: 'Purchase to customer, delivered orders', iconName: 'ca_kpi_truck' },
        { key: 'late', title: 'Late Delivery Rate', field: measure('Late Delivery Rate'), context: 'Delivered after estimated date', iconName: 'ca_kpi_clock' },
        { key: 'review', title: 'Avg. Review Score', field: measure('Average Review Score'), context: 'Scale 1 to 5', iconName: 'ca_kpi_star', accent: COLORS.amber },
        { key: 'positive', title: 'Positive Review Rate', field: measure('Positive Review Rate'), context: 'Reviews scored 4 or 5', iconName: 'ca_kpi_thumb' },
      ],
    }),
    chart({
      name: `${PREFIX}_col_days_state`, z: 5000, visualType: 'clusteredColumnChart',
      box: { x: margin, y: 292, width: 1040, height: 266 },
      title: 'Delivery Time by State', subtitle: 'Average days from purchase to delivery, by customer state',
      data: { Category: [state], Y: [days] },
      sort: [days, 'Descending'],
      objects: {
        labels: [props({ show: bool(true), labelDisplayUnits: num(1), labelPrecision: lit('0L'), fontSize: num(8) })],
        valueAxis: [props({ show: bool(false), gridlineShow: bool(false) })],
        categoryAxis: [props({ showAxisTitle: bool(false), fontSize: num(9), preferredCategoryWidth: num(20), innerPadding: lit('24L') })],
      },
    }),
    chart({
      name: `${PREFIX}_col_review_dist`, z: 5001, visualType: 'clusteredColumnChart',
      box: { x: margin + 1040 + gap, y: 292, width: 500, height: 266 },
      title: 'Review Score Distribution', subtitle: 'Number of reviews by score (1 worst, 5 best)',
      data: { Category: [score], Y: [measure('Total Reviews', 'Reviews')] },
      sort: [score, 'Ascending'],
      objects: {
        labels: [props({ show: bool(true), labelDisplayUnits: num(1), labelPrecision: lit('0L'), fontSize: num(9) })],
        valueAxis: [props({ show: bool(false), gridlineShow: bool(false) })],
        categoryAxis: [props({ axisType: str('Categorical'), showAxisTitle: bool(false), fontSize: num(10) })],
        dataPoint: [scoreAt(1, COLORS.amber), scoreAt(2, '#E8C27A'), scoreAt(3, '#A9C4CE'), scoreAt(4, '#5EB8AF'), scoreAt(5, COLORS.teal)],
      },
    }),
    chart({
      name: `${PREFIX}_matrix_state`, z: 5002, visualType: 'pivotTable',
      box: { x: margin, y: 570, width: 640, height: 322 },
      title: 'State Performance', subtitle: 'Delivery and reviews by customer state · rates use orders with actual and estimated dates',
      data: { Rows: [state], Values: [delivered, onTime, late, days, review] },
      sort: [delivered, 'Descending'],
      objects: matrixStyle({
        widths: [[state, 80], [delivered, 130], [onTime, 100], [late, 90], [days, 110], [review, 90]],
        extra: { values: [props({ backColor: gradient(late, '#FFFFFF', '#F2C46D') }, everyCell(late))] },
      }),
    }),
    chart({
      name: `${PREFIX}_line_delivery_basis`, z: 5003, visualType: 'lineChart',
      box: { x: margin + 640 + gap, y: 570, width: 520, height: 322 },
      title: 'Purchase vs Delivery Month', subtitle: 'Delivered orders on two date bases · date slicer applies to each basis',
      data: { Category: [month], Y: [byPurchase, byDelivery] },
      sort: [month, 'Ascending'],
      objects: trendObjects(byPurchase, byDelivery),
    }),
    chart({
      name: `${PREFIX}_col_review_delivery`, z: 5004, visualType: 'clusteredColumnChart',
      box: { x: margin + 640 + gap + 520 + gap, y: 570, width: 368, height: 222 },
      title: 'Review by Delivery Status', subtitle: 'Average score · association, not causation',
      data: { Y: [scoreOnTime, scoreLate] },
      objects: {
        legend: [props({ show: bool(true), position: str('Top'), showTitle: bool(false), fontSize: num(9) })],
        labels: [props({ show: bool(true), labelPrecision: lit('2L'), fontSize: num(10) })],
        valueAxis: [props({ show: bool(false), gridlineShow: bool(false), start: num(0), end: num(5) })],
        dataPoint: [props({ fill: color(COLORS.teal) }, series(scoreOnTime)), props({ fill: color(COLORS.amber) }, series(scoreLate))],
      },
    }),
    chart({
      name: `${PREFIX}_card_impact`, z: 5005, visualType: 'multiRowCard',
      box: { x: margin + 640 + gap + 520 + gap, y: 804, width: 368, height: 88 },
      title: 'Review Score Impact',
      data: { Values: [measure('Review Score Impact', 'Late minus on-time average score')] },
      objects: {
        dataLabels: [props({ fontSize: num(18), color: color(COLORS.navy) })],
        categoryLabels: [props({ show: bool(true), color: color(COLORS.slate), fontSize: num(8) })],
        card: [props({ barShow: bool(false), outlineWeight: num(0), cardPadding: num(0) })],
      },
    }),
  ],
};
// La tarjeta de impacto es multiRowCard: el tema le quita fondo y borde, aquí se restauran.
const impact = fulfillmentCx.visuals.at(-1);
impact.visual.visualContainerObjects.background = [props({ show: bool(true), color: color(COLORS.white), transparency: num(0) })];
impact.visual.visualContainerObjects.border = [props({ show: bool(true), color: color(COLORS.line), radius: num(10) })];
impact.visual.visualContainerObjects.dropShadow = [props({ show: bool(true) })];
