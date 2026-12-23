# Report tools

Genera el tema y las páginas PBIR. No toca el modelo semántico.

```powershell
cd report-tools
npm install
node build.mjs     # regenera (se pierden los ajustes hechos en Desktop)
node make-icons.mjs        # solo si cambian los iconos
npm run validate           # requiere internet (esquemas oficiales)
```

Ejecutar siempre con Power BI Desktop cerrado.

## Qué se conserva
- `build.mjs` solo crea páginas que no existen; en las existentes aplica `enhancements.mjs`.
- Marcadores existentes: nunca se sobrescriben.

## Componentes reutilizables (`template.mjs`)

| Componente | Función |
|---|---|
| Layout 1600x900 y colores | `LAYOUT`, `COLORS` |
| Encabezado y navegación (cinco destinos) | `NAV`, `header` |
| Título de página | `pageTitle` |
| Panel de filtros con iconos | `filterPanel` |
| Tarjetas KPI con acento e icono | `kpiRow` |
| Gráficas y matrices con título y subtítulo | `chart`, `barObjects`, `categoryColor` |
| Botones (navegar, marcador, inerte) | `button` |
| Filtros | `dateRangeFilter`, `topNFilter`, `slicerSelection`, `CUTOFF` |
| Sombras, bordes, tipografía, matriz | `theme/CommercialAnalytics.json` |
| Iconos | `assets/`, `make-icons.mjs` |

## Páginas
Executive Overview, Sales & Mix, Fulfillment & CX, Customers, Payments & Reconciliation (`pages/`).
Order Details y Order Lookup (ocultas) comparten `pages/order-details.mjs`.

## Periodos
- Todas las páginas: filtro `date <= 2018-08-31`. 2016 es parcial.
- Sales & Mix: sin ventanas fijas; la tarjeta usa el YoY del último año comparable y la matriz sigue los slicers.
- Cohortes: ignoran el filtro de fecha (así está definida la medida).

## Validación de esquemas
Los esquemas no publicados por Microsoft se validan con la versión anterior disponible (ver `validate.mjs`).

## Actividad 2.04
- `build.mjs` ya no admite `--force`: las páginas existentes nunca se regeneran; solo reciben los ajustes de `enhancements.mjs` (idempotentes).
- Selector exclusivo `Date Range | Period` por página (marcadores `bmRange*` / `bmPeriod*`, solo visuales temporales); al cambiar se limpian ambas selecciones.
- Los slicers temporales no se sincronizan entre páginas; los demás sí. El Reset limpia ambos y conserva el modo activo.

## Actividad 2.05
- `Order Details` (`pages/order-details.mjs`): página oculta de drillthrough por `dim_order[order_id]`. Origen: tabla `py_table_exceptions` (vista Reconciliation).
- Los marcadores Reset deben guardar `orderBy` y los filtros de cada visual; sin ellos, aplicar el Reset los borra.
- `Order Lookup` (oculta, sin drillthrough): destino de los botones "Order details"; slicer de `order_id` con selección única obligatoria.

## Actividad 2.06
- En `tableEx` las proyecciones no llevan `active`: provoca columnas ocultas y el error `isMeasure` al abrir el menú contextual.
- Todos los botones definen estados `hover` y `selected` (`withStates`).

### DAX aplicado (ver `../docs/01-dax-quality.md`)
- Páginas de detalle: solo medidas `Order Detail …`; la tabla de reseñas usa el filtro `Order Context Is Valid = 1`.
- YoY en blanco si la selección abarca varios años o es anterior a 2018.
- `migrate-206.mjs`: traslado único de estos enlaces a los visuales guardados (idempotente).

## Actividad 2.07
- `Dynamic Sales Rank` vuelve a su definición original. Metodología y resultados: `../docs/02-performance-benchmark.md`.
- `rank-benchmark.ps1 -Port <puerto>`: benchmark alternado con traza temporal; requiere DAX Studio instalado.
- `rank-cache-plan.ps1 -Port <puerto> -PlanFile <ruta>`: caché fría/caliente y planes de consulta.
