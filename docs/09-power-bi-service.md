> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.10 — Power BI Service

Fecha: 2026-12-23 · Proyecto: `CommercialAnalytics`

## Tipos de evidencia

- **Local:** observada directamente en los archivos PBIP/TMDL/PBIR o en la instancia de Power BI Desktop.
- **Reportada:** validación manual en Power BI Service comunicada por el responsable del proyecto. No se verificó de forma independiente: no hubo acceso al Service.

## 1. Modelo y reporte

| Elemento | Valor | Evidencia |
|---|---|---|
| Tablas / medidas / relaciones | 15 / 89 / 21 | Local |
| Roles | `RLS_Static_SP`, `RLS_Dynamic`; sin miembros en TMDL | Local |
| Páginas | 7: cinco visibles y dos ocultas | Local |
| Páginas visibles | Executive Overview, Sales & Mix, Fulfillment & CX, Customers, Payments & Reconciliation | Local |
| Páginas ocultas | Order Details, Order Lookup | Local |
| Origen | Databricks, catálogo `commercial`, esquema `gold`, modo Import | Local |

## 2. Publicación

| Elemento | Resultado | Evidencia |
|---|---|---|
| Área de trabajo | Commercial Analytics, licencia PPU | Reportada |
| Reporte y modelo semántico | Publicados | Reportada |
| Conexión a Databricks | `DatabricksMultiCloud`, sin gateway local | Reportada (el conector también consta en local) |

## 3. Seguridad

| Elemento | Resultado | Evidencia |
|---|---|---|
| `RLS_Dynamic` | Cuatro usuarios con permiso de Lector (Viewer) | Reportada |
| Validación en Desktop | Matriz completa en `08-rls-validation.md` | Local y reportada |
| Validación en Service | Exitosa | Reportada; no se registraron cifras ni capturas |

Resultados de Desktop con el filtro de página hasta 2018-08-31:

| Perfil | Estados | Pedidos | Mercancía BRL |
|---|---|---|---|
| USA | SP | 41.736 | 5.202.810,05 |
| Europe | RJ, MG | 24.479 | 3.409.400,70 |
| Canada | PR | 5.045 | 683.083,76 |
| Invitado | Ninguno | Sin datos transaccionales | — |

## 4. Refresh

| Ambiente | Estado | Duración | Evidencia |
|---|---|---|---|
| Production | Completed | 22 s | Reportada |
| Test | Completed | 19 s | Reportada |
| Development | No informado | — | — |

## 5. Power BI App

| Elemento | Resultado | Evidencia |
|---|---|---|
| App Commercial Analytics | Publicada | Reportada |
| Audiencias | Una, con cuatro usuarios | Reportada |
| Páginas | Cinco visibles, dos ocultas | Reportada y local |

## 6. Deployment pipeline

**Commercial Analytics Pipeline**, tres ambientes: Development → Test → Production.

| Paso | Resultado | Evidencia |
|---|---|---|
| Backward deployment Production → Test → Development | Realizado | Reportada |
| Cambio de nombre de una página en Development | Realizado | Reportada |
| Detección de diferencias | Correcta | Reportada |
| Despliegue selectivo Development → Test | Correcto | Reportada |
| Restauración del nombre y sincronización final | Realizada | Reportada |
| Production durante las pruebas | No se sobrescribió | Reportada |

## 7. Pendientes y observaciones

Según la [documentación de deployment pipelines](https://learn.microsoft.com/en-us/fabric/cicd/deployment-pipelines/understand-the-deployment-process), no se copian entre ambientes, entre otros: asignaciones de roles, credenciales del origen, programación de refresh, permisos y contenido de la App.

- [ ] Comprobar los miembros de `RLS_Dynamic` y los permisos en Test y Development.
- [ ] Comprobar que `RLS_Static_SP` no tiene miembros en ningún ambiente.
- [ ] Confirmar si hay refresh programado; solo consta que los refresh terminaron.
- [ ] Guardar capturas de las validaciones del Service como evidencia.
- [ ] Revisar el filtro de página con fecha fija (2018-08-31) antes de cargar datos nuevos.
- [ ] Revisar en el reporte publicado la moneda inicial y la selección guardada en Order Lookup: el archivo local quedó en BRL y con un pedido de RJ.
