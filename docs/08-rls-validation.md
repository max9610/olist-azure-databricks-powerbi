> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.09 — Implementación y validación de RLS

Fecha de cierre: 2026-12-23 · Proyecto: `CommercialAnalytics` original · Diseño: `07-rls-design.md`

**Estado: RLS validado en Power BI Desktop y guardado en TMDL. Actividad cerrada en Desktop. No publicado en Power BI Service.**

## 1. Matriz de pruebas de seguridad

Tipos de evidencia:
- **Manual:** ejecutada y reportada por el usuario con Ver como.
- **Rol real:** consulta automática conectada a la instancia local con `Roles=...`.

### 1.1 Pruebas manuales con `RLS_Dynamic`

Ver como, moneda BRL, Executive Overview. Usuarios del dominio `@example.com`.

| # | Usuario | Estados | Pedidos | Mercancía BRL | Resultado |
|---|---|---|---|---|---|
| M1 | `gerente.usa` | Solo SP | 41.736 | 5.202.810,05 | ✅ Aprobada |
| M2 | `gerente.europa` | Solo RJ y MG | 24.479 | 3.409.400,70 | ✅ Aprobada |
| M3 | `gerente.canada` | Solo PR | 5.045 | 683.083,76 | ✅ Aprobada |
| M4 | `invitado` | Ninguno | KPI en blanco | Gráficos vacíos | ✅ Aprobada: sin datos transaccionales |

### 1.2 Pruebas cruzadas en Order Lookup (manuales)

El usuario confirmó el éxito de las pruebas sobre la matriz propuesta.

| # | Usuario | Pedido | Acceso esperado | Resultado |
|---|---|---|---|---|
| C1 | `gerente.usa` | SP `00018f77f2f0320c557190d7a144bdd3` | Autorizado | ✅ Aparece |
| C2 | `gerente.usa` | RJ `00010242fe8c5a6d1ba2dd792cb16214` | Denegado | ✅ No aparece |
| C3 | `gerente.europa` | RJ `00010242fe8c5a6d1ba2dd792cb16214` | Autorizado | ✅ Aparece |
| C4 | `gerente.europa` | SP `00018f77f2f0320c557190d7a144bdd3` | Denegado | ✅ No aparece |

### 1.3 Pruebas automáticas con rol real

| # | Prueba | Resultado |
|---|---|---|
| A1 | `RLS_Static_SP`: estados visibles | ✅ Solo SP |
| A2 | `RLS_Static_SP` con el filtro de página | ✅ 41.736 pedidos y BRL 5.202.810,05 (igual que M1) |
| A3 | `RLS_Static_SP`: pedido SP / pedido RJ | ✅ Visible / no visible |
| A4 | `RLS_Dynamic`, usuario no listado | ✅ 0 filas en clientes, pedidos y los cuatro hechos |
| A5 | `ALL` y `REMOVEFILTERS` (ambos roles) | ✅ No amplían las filas |
| A6 | Ventas, pagos y reseñas sin cliente o pedido visible | ✅ 0 |
| A7 | 89 medidas, 14 consultas por rol | ✅ 0 errores |
| A8 | `security_user_state` bajo un rol | ✅ 0 filas para identidades no listadas |
| A9 | Ambos roles a la vez | ⚠️ 41.746 pedidos: los permisos **se suman** |

| Filas visibles (A1 y A4) | Sin rol | `RLS_Static_SP` | Usuario no listado |
|---|---|---|---|
| `dim_customer`, `dim_order`, `fact_orders` | 99.441 | 41.746 | 0 |
| `fact_sales` | 112.650 | 47.449 | 0 |
| `fact_payments` | 103.886 | 43.622 | 0 |
| `fact_reviews` | 99.224 | 41.690 | 0 |

### 1.4 Sin evidencia todavía
- `invitado` en Order Lookup y Order Details.
- Prueba cruzada con `gerente.canada`.
- Cifras de las demás páginas bajo cada usuario.
- Cualquier prueba en Power BI Service.

## 2. Conciliación del filtro de página

Executive Overview tiene el filtro `eo_page_cutoff`: `dim_date[date] <= 2018-08-31`. Las cifras esperadas iniciales eran de todo el periodo y no lo incluían.

| Usuario | Métrica | Todo el periodo | Excluido (sep–oct 2018) | Con filtro | Observado |
|---|---|---|---|---|---|
| USA | Pedidos | 41.746 | 10 | 41.736 | 41.736 ✅ |
| USA | Mercancía BRL | 5.202.955,05 | 145,00 | 5.202.810,05 | 5.202.810,05 ✅ |
| Europe | Pedidos | 24.487 | 8 | 24.479 | 24.479 ✅ |
| Europe | Mercancía BRL | 3.409.400,70 | 0,00 | 3.409.400,70 | 3.409.400,70 ✅ |
| Canada | Pedidos | 5.045 | 0 | 5.045 | 5.045 ✅ |
| Canada | Mercancía BRL | 683.083,76 | 0,00 | 683.083,76 | 683.083,76 ✅ |

- USA: 9 pedidos cancelados sin ítems y 1 enviado con un ítem de BRL 145,00.
- Europe: 8 pedidos cancelados sin ítems.
- La diferencia **no** viene de `analysis_cutoff`: `Total Orders` y `Merchandise Value` no la usan.
- El filtro tiene la fecha escrita a mano (también en Sales & Mix, Fulfillment & CX, Customers y Payments). No avanzará al llegar datos nuevos; `analysis_cutoff` sí.

## 3. Inventario final del modelo

| Objeto | Antes | Final |
|---|---|---|
| Tablas | 13 | 15 |
| Medidas | 89 | 89 (solo cambió `Analysis End Date`) |
| Relaciones | 21 | 21 (14 activas, 7 inactivas) |
| Roles | 0 | 2, sin miembros |
| Filtros de seguridad | 0 | 6 |
| Calculation groups | 0 | 0 |

| Rol | Permiso | Tablas filtradas |
|---|---|---|
| `RLS_Static_SP` | Lectura | `dim_customer`, `dim_order`, `security_user_state` |
| `RLS_Dynamic` | Lectura | `dim_customer`, `dim_order`, `security_user_state` |

| Tabla nueva (oculta, sin relaciones) | Contenido |
|---|---|
| `security_user_state` | `gerente.usa` → SP; `gerente.europa` → RJ, MG; `gerente.canada` → PR (4 filas) |
| `analysis_cutoff` | 2018-08-31 (1 fila) |

- `invitado` no tiene filas de permiso.
- No hay columnas calculadas. Las tablas calculadas sin filtro (`analysis_cutoff`, `Cohort Month`, `Month Offset`, `Currency`, `_Measures`) solo contienen fechas, meses y etiquetas.
- `dim_date`, `dim_product` y `dim_seller` se ven completas, según el diseño.
- Regresión sin seguridad al implementar: 137.060 valores, 0 diferencias.

## 4. Persistencia en TMDL

Confirmada el 2026-12-23 (último guardado del modelo: 10:04).

- Existen `definition/roles/RLS_Static_SP.tmdl`, `definition/roles/RLS_Dynamic.tmdl`, `definition/tables/analysis_cutoff.tmdl` y `definition/tables/security_user_state.tmdl`.
- Disco frente al modelo abierto: 140 objetos, 0 diferencias.
- Disco frente a la versión implementada (`model_con_rls.bim`): 0 diferencias.

### Estado del reporte guardado al probar

El guardado de las 10:04 modificó 7 archivos del reporte respecto del respaldo previo a RLS. **No se han revertido.**

| Cambio | Efecto |
|---|---|
| Moneda de USD a BRL en 5 segmentadores | BRL queda como moneda inicial |
| Order Lookup: pedido seleccionado pasa al de RJ `00010242…` | Quien no tenga RJ verá otra selección |
| Segmentador de rango de fechas de Executive Overview: se quitó la condición `date >= 2016-09-01` | Puede mostrar fechas anteriores sin datos |
| `eo_title`: código de color en minúsculas | Ninguno visible |

## 5. Checklist para Power BI Service

No ejecutar sin aprobación: publicar y asignar usuarios son aprobaciones separadas.

**Antes de publicar**
- [ ] Decidir si se conservan o restauran los cambios de estado del reporte (sección 4).
- [ ] Decidir si el filtro de página con fecha fija se mantiene.
- [ ] Generar un respaldo actualizado.
- [ ] Confirmar área de trabajo y licencias de los consumidores (Pro, PPU o capacidad).
- [ ] Confirmar que el inicio de sesión de cada cuenta coincide exactamente con `security_user_state`.

**Publicación**
- [ ] Publicar solo el proyecto original, no `CommercialAnalytics_TestCopy`.
- [ ] Configurar las credenciales de Databricks en el modelo semántico (las introduce el propietario).
- [ ] Refrescar y comprobar que `analysis_cutoff` y `security_user_state` tienen datos.

**Seguridad**
- [ ] Asignar los cuatro usuarios solo a `RLS_Dynamic`.
- [ ] Dejar `RLS_Static_SP` sin miembros.
- [ ] Dar acceso de Lector, nunca Administrador, Miembro o Colaborador: esos roles no están restringidos por RLS.
- [ ] Dar solo permiso de lectura sobre el modelo.
- [ ] No usar «Publicar en la web».

**Validación en el servicio**
- [ ] «Probar como rol» con cada usuario y comparar con la sección 1.1.
- [ ] Iniciar sesión con cada cuenta.
- [ ] Repetir las pruebas cruzadas e incluir `gerente.canada`.
- [ ] Probar `invitado` en Executive Overview, Order Lookup y Order Details.

## 6. Script y respaldo
- `report-tools/te-rls.csx`: crea o corrige tablas, medida y roles; `apply = false` por defecto. Si se aplica desde Tabular Editor, hay que recalcular las tablas nuevas.
- La implementación se hizo por TOM con las definiciones generadas por ese script.
- Respaldo en una carpeta local no publicada: `model.bim` y carpetas del proyecto **antes** de RLS; `model_con_rls.bim` después.
