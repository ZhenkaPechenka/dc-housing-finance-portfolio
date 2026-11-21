# Cartera de la Agencia de Financiamiento de Vivienda de DC: ¿adónde va el dinero de la vivienda asequible?

[English](README.md) · **Español**

Análisis exploratorio, geográfico y orientado a hallazgos de la cartera multifamiliar de la **DC Housing Finance Agency (DCHFA)**: 211 proyectos de vivienda asequible, unas 28.100 viviendas y **3.180 millones de dólares** en saldo original de préstamos (préstamos cerrados entre 1991 y 2021).

![Mapa estático](reports/figures/13_static_map.png)

## Preguntas que responde

1. ¿En qué distritos (*wards*) se concentra la inversión?
2. ¿Hay desequilibrio entre proyectos **Risk Share** y **Non-Risk Share**?
3. ¿Qué tipos de proyecto predominan?
4. ¿Cómo se distribuye en el espacio la vivienda asequible?
5. ¿Qué parte de la cartera requiere atención próximamente?

## Hallazgos principales

| # | Hallazgo |
|---|---|
| 1 | **El Ward 8 concentra el 40 % de todo el dinero prestado** (1.280 M$), más que los Wards 1, 2, 4 y 5 juntos. Los Wards 7 y 8 suman el 57 % de las viviendas y del monto. |
| 2 | **El Ward 3 no tiene ningún proyecto de la DCHFA.** Los Wards 1–3 (noroeste) reúnen solo el 13 % de las viviendas. |
| 3 | **Risk Share es un producto residual**: 12 % de los proyectos y 10 % del monto. Fue el 46 % de los cierres antes de 2005 y luego entre el 2 % y el 10 %, con la misma distribución de estado de préstamo. |
| 4 | **El producto central es la vivienda familiar al 60 % del AMI** (69 % de los proyectos). Desde 2010 la obra nueva, con ~45 % más deuda por vivienda que la rehabilitación, impulsa el volumen. |
| 5 | **Asequibilidad poco profunda**: solo ~9 % de las viviendas está en proyectos con algún tramo ≤30 % del AMI. |
| 6 | **Compromisos que vencen**: 81 proyectos (~11.100 viviendas) ya cumplieron su periodo de cumplimiento (*compliance period*) y otros 50 (~6.700 viviendas) lo cumplen en los próximos 5 años. |
| 7 | Un modelo con validación cruzada explica **~65 % de la varianza del monto del préstamo**, sobre todo por el número de viviendas, el año de cierre y la antigüedad del edificio. |

La narrativa completa, las recomendaciones y los próximos pasos están al final del [notebook](notebooks/dc_hfa_portfolio_analysis.ipynb) (en inglés).

> **AMI** (*Area Median Income*): ingreso mediano del área. Un proyecto "al 60 % del AMI" está destinado a hogares que ganan hasta el 60 % de ese ingreso.

## Mapas interactivos

GitHub no muestra mapas interactivos. Descargue los archivos HTML y ábralos en un navegador, o vea el notebook en [nbviewer](https://nbviewer.org/).

| Archivo | Contenido |
|---|---|
| [`reports/maps/01_projects_by_status.html`](reports/maps/01_projects_by_status.html) | Todos los proyectos. **Color** = estado del préstamo, **tamaño** = viviendas, **popup** = ficha del proyecto. Las capas por estado se pueden activar y desactivar. |
| [`reports/maps/02_projects_clustered_risk_share.html`](reports/maps/02_projects_clustered_risk_share.html) | Mapa con agrupación (MarkerCluster) coloreado por Risk Share, más un mapa de calor opcional de densidad de viviendas |
| [`reports/maps/03_ward_choropleth.html`](reports/maps/03_ward_choropleth.html) | Coropletas del volumen de préstamos por ward (límites de 2022), con información emergente por ward |
| [`reports/interactive/projects_by_population_map.html`](reports/interactive/projects_by_population_map.html) | Mapa Plotly: población objetivo, tamaño según el préstamo |
| [`reports/interactive/loan_volume_by_year.html`](reports/interactive/loan_volume_by_year.html) · [`loan_treemap.html`](reports/interactive/loan_treemap.html) | Serie temporal interactiva y treemap ward → estrategia → proyecto |

## Gráficos destacados

| | |
|---|---|
| ![Resumen por ward](reports/figures/01_ward_overview.png) | ![Serie temporal](reports/figures/09_closings_timeline.png) |
| ![Préstamo vs viviendas](reports/figures/05_loan_vs_units.png) | ![Vencimiento de compromisos](reports/figures/12_compliance_expiry.png) |

Las 14 figuras están en [`reports/figures/`](reports/figures/).

## Contenido del análisis

1. **Carga y perfilado**: dimensiones, tipos de datos, valores faltantes, duplicados, estadísticas descriptivas.
2. **Limpieza**: normalización de etiquetas inconsistentes (`UC` → *Under Construction*, `NR` → *Non-Risk Share*, `MR5` → *Mid Rise, 5 pisos*). Lectura de fechas, incluidos rangos y una fecha centinela de `1914`. Recuperación de 17 coordenadas faltantes a partir de x/y proyectadas mediante un ajuste afín (error en la validación ≈ 1 m). Eliminación de registros duplicados de relleno. **Reparto de préstamos de sitios dispersos** (*scattered sites*) que la fuente repite en cada edificio, lo que elimina 162 M$ de doble conteo.
3. **Ingeniería de variables**: `loan_per_unit`, `building_age`, `years_since_closing`, `years_to_compliance_end`, `is_risk_share`, grupos de ocupación simplificados (Familias / Mayores / Personas sin hogar / Mixto / Otro), **tramos de AMI extraídos de texto libre**, década de construcción, categorías de altura (baja / media / alta), indicadores de subsidio.
4. **EDA**: composición por ward, estado, Risk Share, tipo de obra y de edificio; distribuciones de préstamos y viviendas; correlaciones de Spearman; tendencias temporales.
5. **Geografía**: mapas con folium y plotly, MarkerCluster, coropletas, mapa de calor, índice de concentración (HHI).
6. **Modelado**: Ridge frente a Random Forest para predecir log(préstamo), con validación cruzada de 5 particiones, modelos de referencia e importancia por permutación.
7. **Hallazgos, conclusiones y recomendaciones.**

## Recomendaciones (resumen)

1. **Fijar metas geográficas para los wards de alta oportunidad (1, 2, 3, 4)** y combinar los bonos de la DCHFA con subsidios de suelo y adquisición.
2. **Crear una cartera de preservación** para las ~6.700 viviendas cuyo periodo de cumplimiento termina antes de 2031, antes de que pasen a precio de mercado.
3. **Profundizar la asequibilidad**: reservar parte de las nuevas asignaciones para viviendas ≤30 % del AMI, con vales LRSP/PSH.
4. **Reevaluar Risk Share**: los datos no muestran peores resultados, así que conviene evaluar si su uso abarataría la financiación.
5. **Mejorar la calidad del dato en origen**: vocabularios controlados, una fila por financiación con tabla de sitios y sin fechas de relleno.

## Estructura del proyecto

```
dc-housing-finance-portfolio/
├── notebooks/
│   └── dc_hfa_portfolio_analysis.ipynb   # análisis principal (ejecutado, con resultados)
├── src/
│   └── hfa_portfolio.py                  # descarga, limpieza e ingeniería de variables
├── tests/
│   └── test_cleaning.py                  # pruebas unitarias de las reglas de limpieza
├── data/
│   ├── raw/                              # se descarga automáticamente (ignorado por git)
│   └── processed/hfa_portfolio_clean.csv # tabla lista para el análisis
├── reports/
│   ├── figures/                          # gráficos estáticos PNG
│   ├── maps/                             # mapas HTML de folium
│   └── interactive/                      # gráficos HTML de plotly
├── requirements.txt
├── README.md
└── README.es.md
```

## Cómo ejecutarlo

```bash
git clone <este-repositorio>
cd dc-housing-finance-portfolio
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Ejecutar el notebook de principio a fin (los datos se descargan en la primera ejecución)
jupyter nbconvert --to notebook --execute --inplace notebooks/dc_hfa_portfolio_analysis.ipynb
# ...o abrirlo de forma interactiva
jupyter lab notebooks/dc_hfa_portfolio_analysis.ipynb

# Pruebas
pytest -q
```

Los datos provienen de fuentes públicas y se descargan automáticamente:
- CSV de la cartera: `https://opendata.dc.gov/api/download/v1/items/f429a8a90a80483cac5896b73142a130/csv?layers=0`
- Límites de los wards (2022): DC GIS `Administrative_Other_Boundaries_WebMercator/MapServer/53`

## Notas sobre los datos y supuestos

- **Privacidad**: el archivo original incluye nombres, teléfonos y correos de contacto de administradores y promotores. Esas columnas se eliminan al cargar los datos, nunca se muestran y nunca se publican (`data/raw/` está en `.gitignore`).
- **Fecha de referencia**: las antigüedades y los plazos hasta el vencimiento usan una fecha fija (`AS_OF_DATE = 2026-11-16` en `src/hfa_portfolio.py`), por lo que los resultados son reproducibles.
- **Sitios dispersos**: las filas con el mismo monto de préstamo y el mismo promotor cuentan como una sola financiación. El préstamo se reparte a partes iguales entre ellas, y las viviendas también cuando todas las filas repiten el mismo total.
- **El estado del préstamo** refleja la última actualización del publicador (2024). Algunos proyectos *Under Construction* cerrados entre 2018 y 2021 probablemente ya estén terminados.
- `Original Loan Balance` es el monto del bono o préstamo al cierre. No es el costo total de desarrollo ni el saldo pendiente.

## Tecnologías

Python · pandas · numpy · matplotlib · seaborn · plotly · folium · scikit-learn · pytest
