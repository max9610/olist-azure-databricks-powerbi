import {
  COLORS, LAYOUT, LOOKUP_PAGE, T, bool, button, chart, column, header, icon, kpiRow, measure, measureEquals, num, panel, pageTitle, props, ref, slicer,
} from '../template.mjs';

const { margin } = LAYOUT;

const orderId = column('dim_order', 'order_id', 'Order ID');
const SALES = '`commercial` `gold` `fact_sales`';
const review = (property, name) => column(T.reviews, property, name);
// Las medidas "Order Detail" quedan en blanco salvo que haya exactamente un pedido seleccionado.
const detail = (suffix, name) => measure(`Order Detail ${suffix}`, name);
const contextIsValid = measure('Order Context Is Valid');

const table = ({ name, z, box, title, subtitle, fields, widths, sort, totals = false, filters }) =>
  chart({
    name, z, box, title, subtitle, filters, sort,
    visualType: 'tableEx',
    data: { Values: fields },
    objects: {
      columnHeaders: [props({ fontSize: num(9), autoSizeColumnWidth: bool(false) })],
      values: [props({ fontSize: num(9) })],
      grid: [props({ rowPadding: num(1) })],
      total: [props({ totals: bool(totals) })],
      columnWidth: widths.map((w, i) => props({ value: num(w) }, { metadata: ref(fields[i]) })),
    },
  });

const card = (key, title, property, context, iconName, accent) => ({ key, title, field: detail(property), context, iconName, accent });

// Contenido común. Ambas páginas usan las mismas tablas; solo cambia cómo se elige el pedido.
const content = (PREFIX) => [
    ...kpiRow({
      prefix: PREFIX,
      compact: true,
      items: [
        card('merchandise', 'Merchandise', 'Merchandise BRL', 'BRL', 'ca_kpi_cart'),
        card('freight', 'Freight', 'Freight BRL', 'BRL', 'ca_kpi_truck'),
        card('paid', 'Total Paid', 'Paid BRL', 'BRL', 'ca_kpi_card'),
        card('gap', 'Net Gap', 'Net Gap BRL', 'BRL', 'ca_kpi_scale', COLORS.amber),
        card('days', 'Delivery Days', 'Delivery Days', 'Delivered orders', 'ca_kpi_clock'),
        card('review', 'Review Score', 'Review Score', 'Scale 1 to 5', 'ca_kpi_star', COLORS.amber),
      ],
    }),
    table({
      name: `${PREFIX}_table_overview`, z: 5000, box: { x: margin, y: 292, width: 640, height: 130 },
      title: 'Order',
      fields: [detail('ID', 'Order ID'), detail('Status', 'Order status'), detail('Reconciliation', 'Reconciliation'), detail('Data Status', 'Data status')],
      widths: [235, 90, 140, 155],
    }),
    // El cliente se resuelve a través de fact_orders dentro de cada medida.
    table({
      name: `${PREFIX}_table_customer`, z: 5005, box: { x: margin + 652, y: 292, width: 900, height: 130 },
      title: 'Customer',
      fields: [detail('Customer ID', 'Customer ID'), detail('Customer City', 'City'), detail('Customer State', 'State'), detail('Customer ZIP', 'ZIP prefix')],
      widths: [240, 190, 50, 80],
    }),
    table({
      name: `${PREFIX}_table_lifecycle`, z: 5001, box: { x: margin, y: 430, width: 1552, height: 130 },
      title: 'Order Lifecycle', subtitle: 'Blank = stage not recorded · delay is positive when late, negative when early',
      fields: [detail('Purchased', 'Purchased'), detail('Approved', 'Approved'), detail('Shipped', 'Shipped'), detail('Delivered', 'Delivered'),
        detail('Estimated', 'Estimated'), detail('Delivery Days', 'Days'), detail('Delay Days', 'Delay days')],
      widths: [250, 250, 250, 250, 250, 100, 120],
    }),
    table({
      name: `${PREFIX}_table_items`, z: 5002, box: { x: margin, y: 568, width: 940, height: 324 },
      title: 'Item Detail (BRL)', totals: true,
      fields: [column(SALES, 'order_item_id', 'Item'), column(T.product, 'product_id', 'Product ID'), column(T.product, 'product_category_name_english', 'Category'),
        column(T.seller, 'seller_id', 'Seller ID'), detail('Merchandise BRL', 'Item value'), detail('Freight BRL', 'Freight'), detail('Item Total BRL', 'Total')],
      widths: [40, 220, 130, 220, 90, 75, 90],
    }),
    table({
      name: `${PREFIX}_table_payments`, z: 5003, box: { x: 976, y: 568, width: 600, height: 150 },
      title: 'Payment Records (BRL)', totals: true,
      fields: [column(T.payments, 'payment_sequential', 'Record'), column(T.payments, 'payment_type', 'Payment type'), column(T.payments, 'payment_installments', 'Installments'), detail('Paid BRL', 'Amount')],
      widths: [70, 180, 100, 130],
    }),
    table({
      name: `${PREFIX}_table_reviews`, z: 5004, box: { x: 976, y: 726, width: 600, height: 166 },
      title: 'Customer Review',
      // Solo columnas: necesita el filtro de contexto, no tiene medida que la vacíe.
      filters: [measureEquals('od_valid_reviews', contextIsValid, 1)],
      fields: [review('review_score', 'Score'), review('review_score_group', 'Group'), review('review_creation_date', 'Created'),
        review('review_comment_title', 'Title'), review('review_comment_message', 'Comment')],
      widths: [46, 70, 130, 100, 220],
    }),
];

const shell = (PREFIX, subtitle) => [
  ...header({ prefix: PREFIX, activeKey: 'none' }),
  pageTitle({ prefix: PREFIX, title: PREFIX === 'ol' ? 'Order Lookup' : 'Order Details', subtitle }),
  button({ name: `${PREFIX}_btn_back`, box: { x: margin, y: 128, width: 160, height: 34 }, z: 2200, label: 'Back to report', textColor: COLORS.navy, fill: COLORS.white, outline: '#C9D0DB', action: { back: true }, tooltip: 'Return to the previous page' }),
];

export const orderDetails = {
  name: 'caOrderDetails',
  displayName: 'Order Details',
  extra: {
    visibility: 'HiddenInViewMode',
    type: 'Drillthrough',
    pageBinding: {
      name: 'caOrderDrill',
      type: 'Drillthrough',
      acceptsFilterContext: 'None',
      parameters: [{ name: 'caOrderId', boundFilter: 'od_drill_order', fieldExpr: { Column: { Expression: { SourceRef: { Entity: 'dim_order' } }, Property: 'order_id' } } }],
    },
  },
  filters: [{ name: 'od_drill_order', field: { Column: { Expression: { SourceRef: { Entity: 'dim_order' } }, Property: 'order_id' } }, type: 'Categorical', howCreated: 'Drillthrough' }],
  visuals: [...shell('od', 'Opened by drillthrough'), ...content('od')],
};

// Búsqueda manual, sin drillthrough: la selección única y obligatoria impide ver varios pedidos.
export const orderLookup = {
  name: LOOKUP_PAGE,
  displayName: 'Order Lookup',
  extra: { visibility: 'HiddenInViewMode' },
  visuals: [
    ...shell('ol', 'Search one order by ID'),
    panel({ name: 'ol_filters_panel', box: { x: 380, y: 68, width: 1028, height: 92 }, z: 1500, background: '#FBFCFD' }),
    icon({ name: 'ol_icon_order', box: { x: 390, y: 79, width: 18, height: 18 }, z: 3100, resource: 'ca_tag' }),
    slicer({ name: 'ol_slicer_order_id', box: { x: 412, y: 74, width: 640, height: 80 }, z: 3000, field: orderId, title: 'Order ID (type to search)', mode: 'Dropdown', strict: true, search: true }),
    ...content('ol'),
  ],
};
