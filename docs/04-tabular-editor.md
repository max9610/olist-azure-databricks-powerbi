> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.08 — Tabular Editor: documentación final

Fecha: 2026-12-23 · Tabular Editor 2.29.0

## Resultado
| Bloque | Dónde se aplicó | Resultado |
|---|---|---|
| Metadatos de medidas | Proyecto original | 38 cambios en 36 medidas; DAX sin cambios |
| Ajustes BPA seguros | Proyecto original | 41 cambios; BPA de 354 a 313 (23 reglas) |
| Calculation Group `Time Calculation` | Solo `CommercialAnalytics_TestCopy` | Validado y corregido; práctica aislada |

## Decisión sobre el Calculation Group
No se incorpora al proyecto definitivo. Ningún visual lo necesita y convierte las 89 medidas en `variant`. La copia se conserva como práctica; no debe publicarse.

## Scripts (`report-tools`)
Todos traen `apply = false` (vista previa).

| Archivo | Uso |
|---|---|
| `te-metadata.csx` | Description, Display Folder y Format String de medidas |
| `te-bpa-safe.csx` | Ocultar columnas, `SummarizeBy` y descripciones de tablas |
| `te-calculation-group.csx` | Crear o actualizar el grupo (solo en la copia de prueba) |
| `te-calculation-group-validation.dax` | Validación del grupo en DAX Studio |

## Cómo usar un script
1. Desde Power BI Desktop, **Herramientas externas → Tabular Editor**.
2. Ejecuta con `apply = false` y revisa la vista previa.
3. Cambia a `apply = true`, ejecuta y pulsa **Ctrl+S**.
4. En Desktop, mueve una tabla en la vista Modelo y pulsa **Ctrl+S**. Sin ese movimiento, una vez los cambios no llegaron a los archivos TMDL.
5. Comprueba en los TMDL que el cambio quedó escrito.

## Pendiente
- Guardar la copia en Desktop y revisar sus visuales en BRL y USD.
- Evaluar marcar `dim_date` como tabla de fechas, como cambio aparte.
- RLS: no iniciado.

## Documentos relacionados
- `03-best-practices-analyzer.md`: inventario y clasificación de reglas.
- `05-calculation-group-design.md`: diseño, expresiones y script.
- `06-calculation-group-validation.md`: pruebas y resultados.
