import {
  COLORS, LAYOUT, T, barObjects, bool, button, chart, color, column, everyCell, filterPanel, gradient, header, kpiRow, lit, matrixStyle,
  measure, num, excludeValue, ref, pageButtons, pageCutoff, pageTitle, props, slicers, trendObjects,
} from '../template.mjs';

const PREFIX = 'py';
const RESET = 'bmResetPayments';
const VIEW_PAY = 'bmViewPayments';
const VIEW_REC = 'bmViewReconciliation';
const { margin, gap } = LAYOUT;

const type = column(T.payments, 'payment_type', 'Payment type');
const installments = column(T.payments, 'payment_installments', 'Installments');
const status = column(T.order, 'reconciliation_status', 'Status');
const month = column(T.date, 'year_month', 'Month');
const paid = measure('Total Paid', 'Total paid');
const records = measure('Total Payment Records', 'Payment records');
const expected = measure('Expected Amount Comparable BRL', 'Expected (BRL)');
const paidComparable = measure('Paid Amount Comparable BRL', 'Paid (BRL)');
const orders = measure('Total Orders', 'Orders');
const net = measure('Net Reconciliation Gap BRL', 'Net gap (BRL)');
const absolute = measure('Absolute Reconciliation Gap BRL', 'Absolute gap (BRL)');

const half = 770;
const orderId = column('dim_order', 'order_id', 'Order ID');
// La medida Orders hace que aparezcan también los pedidos sin importes comparables (y respeta las fechas).
const exceptionOrders = measure('Total Orders', 'Orders');
const paidBrl = measure('Total Paid BRL', 'Total paid (BRL)');
const PAY_VIEW = [`${PREFIX}_bar_type`, `${PREFIX}_col_installments`, `${PREFIX}_tab_pay_on`, `${PREFIX}_tab_rec_off`];
const REC_VIEW = [`${PREFIX}_line_expected_paid`, `${PREFIX}_matrix_recon`, `${PREFIX}_table_exceptions`, `${PREFIX}_tab_pay_off`, `${PREFIX}_tab_rec_on`];

const tab = ({ name, x, label, active, view, hidden }) =>
  button({
    name, box: { x, y: 122, width: 160, height: 38 }, z: 2300, label, hidden,
    textColor: active ? COLORS.white : COLORS.navy, fill: active ? COLORS.teal : COLORS.white, outline: active ? COLORS.teal : '#C9D0DB',
    ...(view ? { action: { bookmark: view } } : {}),
  });

// El tipo de pago solo existe en fact_payments: no debe tocar la conciliación (grano distinto).
const reconciliationTargets = [`${PREFIX}_kpi_match`, `${PREFIX}_kpi_gap`, `${PREFIX}_line_expected_paid`, `${PREFIX}_matrix_recon`, `${PREFIX}_table_exceptions`];
const paymentSources = [`${PREFIX}_slicer_payment_type`, `${PREFIX}_bar_type`, `${PREFIX}_col_installments`];

export const payments = {
  name: 'caPayments',
  displayName: 'Payments & Reconciliation',
  filters: [pageCutoff(PREFIX)],
  interactions: paymentSources.flatMap((source) => reconciliationTargets.map((target) => ({ source, target, type: 'NoFilter' }))),
  reset: RESET,
  views: [
    { name: VIEW_PAY, displayName: 'View - Payments', show: PAY_VIEW, hide: REC_VIEW },
    { name: VIEW_REC, displayName: 'View - Reconciliation', show: REC_VIEW, hide: PAY_VIEW },
  ],
  visuals: [
    ...header({ prefix: PREFIX, activeKey: 'payments' }),
    pageTitle({ prefix: PREFIX, title: 'Payments', subtitle: 'Payment behaviour and reconciliation · to 31 Aug 2018' }),
    tab({ name: `${PREFIX}_tab_pay_on`, x: margin, label: 'Payments', active: true }),
    tab({ name: `${PREFIX}_tab_pay_off`, x: margin, label: 'Payments', view: VIEW_PAY, hidden: true }),
    tab({ name: `${PREFIX}_tab_rec_off`, x: margin + 166, label: 'Reconciliation', view: VIEW_REC }),
    tab({ name: `${PREFIX}_tab_rec_on`, x: margin + 166, label: 'Reconciliation', active: true, hidden: true }),
    ...filterPanel({
      prefix: PREFIX,
      items: [
        slicers.date(270),
        slicers.period(128),
        slicers.dropdown({ key: 'payment_type', iconName: 'ca_card', width: 190, title: 'Payment type', field: column(T.payments, 'payment_type') }),
        slicers.dropdown({ key: 'reconciliation_status', iconName: 'ca_layers', width: 214, title: 'Reconciliation status', field: column(T.order, 'reconciliation_status') }),
        slicers.currency(174),
      ],
    }),
    ...pageButtons({ prefix: PREFIX, reset: RESET }),
    ...kpiRow({
      prefix: PREFIX,
      items: [
        { key: 'paid', title: 'Total Paid', field: measure('Total Paid'), context: 'All payment records, selected currency', iconName: 'ca_kpi_card' },
        { key: 'records', title: 'Payment Records', field: measure('Total Payment Records'), context: 'Rows in payments', iconName: 'ca_kpi_layers' },
        { key: 'match', title: 'Exact Match Rate', field: measure('Exact Match Rate'), context: 'Comparable orders · ignores payment type', iconName: 'ca_kpi_check' },
        { key: 'gap', title: 'Absolute Gap (BRL)', field: measure('Absolute Reconciliation Gap BRL'), context: 'Always BRL · ignores payment type', iconName: 'ca_kpi_scale', accent: COLORS.amber },
      ],
    }),
    // ---------- vista Payments ----------
    chart({
      name: `${PREFIX}_bar_type`, z: 5000, visualType: 'clusteredBarChart',
      box: { x: margin, y: 292, width: half, height: 600 },
      title: 'Payment Mix', subtitle: 'Total paid by payment type, selected currency (thousands)',
      data: { Category: [type], Y: [paid] },
      sort: [paid, 'Descending'],
      objects: barObjects({ units: 1000 }),
    }),
    chart({
      name: `${PREFIX}_col_installments`, z: 5001, visualType: 'clusteredBarChart',
      box: { x: margin + half + gap, y: 292, width: LAYOUT.canvas.width - 2 * margin - half - gap, height: 600 },
      title: 'Installment Distribution', subtitle: 'Payment records by number of installments',
      data: { Category: [installments], Y: [records] },
      sort: [installments, 'Ascending'],
      objects: {
        ...barObjects({ units: 1 }),
        categoryAxis: [props({ axisType: { expr: { Literal: { Value: "'Categorical'" } } }, showAxisTitle: bool(false), fontSize: num(8), preferredCategoryWidth: num(20), innerPadding: lit('20L') })],
      },
    }),
    // ---------- vista Reconciliation ----------
    chart({
      name: `${PREFIX}_line_expected_paid`, z: 5002, visualType: 'lineChart', hidden: true,
      box: { x: margin, y: 292, width: 900, height: 330 },
      title: 'Comparable Expected vs Paid (BRL, not converted)', subtitle: 'Orders with both items and payments · lines nearly overlap; net gap in tooltip',
      data: { Category: [month], Y: [expected, paidComparable], Tooltips: [net] },
      sort: [month, 'Ascending'],
      objects: trendObjects(expected, paidComparable),
    }),
    chart({
      name: `${PREFIX}_table_exceptions`, z: 5004, visualType: 'tableEx', hidden: true,
      box: { x: margin + 900 + gap, y: 292, width: 640, height: 330 },
      title: 'Order Exceptions', subtitle: 'Not matched orders · right-click an order > Drill through > Order Details',
      data: { Values: [orderId, column('dim_order', 'reconciliation_status', 'Status'), measure('Absolute Reconciliation Gap BRL', 'Abs. gap (BRL)'), paidBrl, exceptionOrders] },
      sort: [measure('Absolute Reconciliation Gap BRL'), 'Descending'],
      filters: [excludeValue('py_not_matched', column('dim_order', 'reconciliation_status'), 'matched')],
      objects: {
        columnHeaders: [props({ fontSize: num(9), autoSizeColumnWidth: bool(false) })],
        values: [props({ fontSize: num(9) })],
        total: [props({ totals: bool(false) })],
        columnWidth: [[orderId, 225], [column('dim_order', 'reconciliation_status'), 130], [measure('Absolute Reconciliation Gap BRL'), 95], [paidBrl, 95], [exceptionOrders, 50]]
          .map(([f, w]) => props({ value: num(w) }, { metadata: ref(f) })),
      },
    }),
    chart({
      name: `${PREFIX}_matrix_recon`, z: 5003, visualType: 'pivotTable', hidden: true,
      box: { x: margin, y: 634, width: LAYOUT.canvas.width - 2 * margin, height: 258 },
      title: 'Reconciliation by Status (BRL, not converted)', subtitle: 'Missing items or payments have no comparable amounts, so they stay blank',
      data: { Rows: [status], Values: [orders, expected, paidComparable, net, absolute] },
      sort: [orders, 'Descending'],
      objects: matrixStyle({
        widths: [[status, 300], [orders, 180], [expected, 270], [paidComparable, 270], [net, 230], [absolute, 250]], header: 11, font: 10,
        extra: { values: [props({ backColor: gradient(absolute, '#FFFFFF', '#F2C46D') }, everyCell(absolute))] },
      }),
    }),
  ],
};
