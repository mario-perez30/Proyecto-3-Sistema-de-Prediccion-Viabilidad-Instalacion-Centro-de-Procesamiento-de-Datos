# Conclusiones

## Las hipótesis { #hipotesis }

| Id | Hipótesis | Resultado | Evidencia |
|---|---|---|---|
| H1 | Con datos públicos se puede describir cada municipio en lo que importa a un CPD | ✅ **Se cumple, con huecos conocidos** | 16 fuentes y unos 50 indicadores para los 8.132 municipios. Faltan la capacidad libre de cada nudo eléctrico, el precio del suelo industrial, la calificación urbanística y el 5G ([preguntas y variables](planteamiento/preguntas.md)) |
| H2 | Una nota multicriterio pone arriba a los municipios donde el mercado ya ha construido CPD | 🔶 **En parte** | Separa muy bien los CPD de los grandes operadores (AUC 0,90), pero igual que la población (0,89). En la muestra no usada para ajustar no se distingue del azar (0,60) ([N7](experimentos/puntuacion.md#validacion-nota)) |
| H3 | La demanda es predecible a corto plazo y la temperatura mejora la previsión | ✅ **Se cumple** | MAPE del 2,94 % a 30 días, un 48 % mejor que el ingenuo; la temperatura reduce el error un 19 % ([P1](experimentos/prevision.md#temperatura)) |
| H4 | El precio eléctrico es la mayor incertidumbre del coste, más que construir | ✅ **Se cumple** | Hace oscilar el coste de la vida útil 1.756 M€, frente a 670 M€ del coste por MW ([C5](experimentos/costes.md#sensibilidad)) |
| H5 | El aprendizaje automático distingue los municipios con CPD en comunidades no vistas | ✅ **Se cumple, pero aprende el mercado** | PR-AUC espacial de 0,274, 44 veces la prevalencia; sin las variables de gran ciudad apenas cambia: aprende dónde está el mercado, no la idoneidad ([V4](experimentos/validacion.md#sensibilidad)) |
| H6 | Un clima más frío abarata la operación | ✅ **Se cumple, con matices** | Del municipio más fresco al más cálido, la factura eléctrica sube un 14 %: importa, pero menos que el precio ([C6](experimentos/costes.md#clima)) |

## Lo que responde la plataforma { #respuestas }

**¿Qué municipios son los más adecuados para un CPD grande?** La **periferia bien comunicada de Madrid** (Tres Cantos, Colmenar Viejo) y el **Llobregat** en Barcelona (Abrera, Sant Adrià de Besòs, El Prat, Sant Boi, Cornellà). Combinan un punto neutro cercano, fibra, subestaciones, autovía, aeropuerto y mucho personal técnico a menos de 50 km. Como el ranking depende de los pesos ([N6](experimentos/puntuacion.md#estabilidad)), lo prudente es hablar de **zonas** y no de un único ganador: Tres Cantos es el más robusto (top 10 en el 99 % de las combinaciones de pesos).

**¿Y fuera de esas dos áreas?** La nota premia el clima fresco y el agua abundante, que convienen a un CPD nuevo. El mercado actual no los ha seguido porque se instala cerca de los clientes. La ficha cruza las dos cosas: un municipio con buena nota y poco **parecido al mercado** (por ejemplo Guadarrama, nota 8 y parecido 73) es una posible oportunidad.

**¿Cuánto cuesta?** Un hyperscale de 100 MW: unos **963 M€ de CAPEX** (de 851 a 1.149 M€ con el 90 % de confianza) y unos **131 M€ de OPEX el primer año**, tres cuartas partes en electricidad.

**¿Cómo evolucionará la demanda eléctrica?** Estable, en torno a **265 TWh al año** hasta 2036. El crecimiento vendrá de consumos nuevos que el modelo no ve, como los propios CPD: el simulador permite sumarlos.

**¿Es el precio un riesgo?** Es **el** riesgo: un año como 2022 sube el OPEX un 50 %. Las recomendaciones que se derivan son asegurar parte del suministro con **contratos a largo plazo (PPA)**, instalar **fotovoltaica propia** (cubre el mediodía, ya la hora más barata) y bajar el **PUE** (de 1,3 a 1,2 ahorra un 7,7 % de la factura).

## Qué funcionó { #funciono }

- **Comparar siempre con una referencia.** Fue lo que destapó los problemas: la primera nota que premiaba pueblos de montaña, el agua saturada, la potencia que no cambiaba nada, la fuga de la nota en el clasificador.
- **Una sola fuente de verdad.** El almacén y la vista de indicadores hacen que la nota, los costes, la validación y el dashboard vean los mismos datos.
- **Mostrar la incertidumbre.** Intervalos en todas las previsiones y costes, y el rango de puestos en el análisis.
- **Pruebas con el usuario.** El dashboard mejoró en cada ronda: menos controles, requisitos como filtros, Canarias en un recuadro, idiomas.

## Qué no funcionó o queda abierto { #limitaciones }

- **La nota no supera a la población** prediciendo dónde está hoy el mercado. Es coherente con su objetivo (idoneidad, no mercado), pero significa que su validez no se puede demostrar con los datos disponibles.
- **El precio eléctrico es poco predecible** con las variables actuales: le faltan el gas, el CO₂ y la previsión de producción renovable.
- **Los costes no se pueden validar** con costes reales: solo el coste por MW tiene una referencia externa.
- **La capacidad de la red en cada nudo**, el principal cuello de botella real de un CPD grande, no está en abierto.
- **El riesgo de inundación** está preparado, pero depende de una descarga manual ([manual](manual/datos.md#inundacion)).

## Trabajo futuro { #futuro }

| Mejora | Qué aportaría |
|---|---|
| Capacidad de acceso de REE por nudo | Medir la disponibilidad energética real en lugar de la distancia a la subestación |
| Precio del gas (MIBGAS), CO₂ y previsión eólica y solar | Mejor previsión del precio y, con ella, del OPEX |
| Previsión meteorológica a más de 7 días | Acercar el error de la demanda al 2,32 % del máximo teórico |
| Catastro y planeamiento urbanístico | Parcelas concretas y su calificación |
| Validación con costes de proyectos reales | Medir el error del modelo de costes |
| Economías de escala en el coste por MW | Un hyperscale cuesta menos por MW que un edge |

## Conclusión final: cómo llegamos hasta aquí { #conclusion-final }

**1. Qué hay que tener en cuenta.** Empezamos por la pregunta de fondo: ¿qué hace que un sitio sea bueno para un CPD? Las primeras ideas fueron el consumo eléctrico, el precio de la electricidad, el clima y la población. A partir de ahí añadimos lo que pide un CPD grande: la conexión a la red de alta tensión, la fibra y la distancia a un punto neutro (IXP), el transporte, el suelo y el agua. Con esos factores fuimos buscando fuentes abiertas que los midieran, como REE, AEMET, el INE, OpenStreetMap, PeeringDB o WRI Aqueduct.

No todos los datos llegan al nivel de municipio, y no todos acaban en la nota:

- **El consumo eléctrico no se publica por municipio.** REE lo da para toda España y por comunidad autónoma. Por eso, en la nota, la energía mide **cuánto pesaría el CPD sobre la demanda de su comunidad** y no el consumo del municipio.
- **El precio de la electricidad no entra en la nota.** Es el mismo en toda la península, porque hay un único mercado, así que no distingue entre municipios. Donde sí entra es en el **coste de operación (OPEX)**.

**2. De los datos brutos al almacén.** Descargamos, limpiamos y unificamos los datos con un proceso ETL. Guardamos los ficheros originales en un **Data Lake**, con una zona `raw` para los datos tal como se descargan y una zona `processed` con ficheros Parquet ya limpios. Después los cargamos en un **Data Warehouse en DuckDB**, con un modelo en estrella de dimensiones y hechos. Allí la vista `vw_indicadores_municipio` junta en una sola fila los 8.132 municipios con todas sus variables. Así, la nota, los costes, la validación y el dashboard trabajan siempre con los mismos datos.

**3. Modelos solo donde hacen falta.** Usamos modelos de predicción donde había que prever el futuro:

- Para el **consumo eléctrico**, la **potencia punta** y el **precio**:
  - A corto plazo, un *gradient boosting* con predicción recursiva.
  - A largo plazo, Holt-Winters para el consumo y la punta, y un modelo con reversión a la media para el precio.
  - Todos se validan con *backtesting* frente a modelos ingenuos. El consumo diario, por ejemplo, se predice con un error medio del 2,9 %.
- La previsión del precio alimenta el OPEX de los costes, y la del consumo, el simulador de escenarios.

Donde el dato ya describe el presente no hacía falta un modelo. El **transporte** es el ejemplo más claro. Su nota sale de tres distancias: a la salida de autovía más cercana, al aeropuerto con vuelos regulares y al puerto comercial. Cada distancia se pasa a una escala de 0 a 100 y se combinan con pesos internos (52 %, 35 % y 13 %). Un modelo no habría añadido nada: la accesibilidad de un municipio se puede medir directamente. Con el clima, el suelo, el agua y la conectividad hicimos lo mismo: cada variable se puntúa de 0 a 100 y se combina dentro de su dimensión.

**4. Los pesos: criterio, contraste con la realidad y comprobación de estabilidad.** La nota global suma siete dimensiones con pesos fijos:

| Clima | Energía | Conectividad | Talento | Transporte | Suelo | Agua |
|---|---|---|---|---|---|---|
| 20 % | 10 % | 20 % | 25 % | 15 % | 5 % | 5 % |

Fijamos los pesos en tres pasos:

1. **Criterio de experto.** Pensamos qué importa más y qué menos. La **energía**, por ejemplo, es imprescindible, pero pesa poco en la nota porque apenas distingue entre municipios. El precio es el mismo en toda la península y la red llega a casi todas partes. Lo que sí cambia de un sitio a otro, la distancia a una subestación de 220 o 400 kV y el peso del CPD en la red de su comunidad, ya está dentro de la dimensión. El **talento**, en cambio, pesa más porque mide la cercanía a un área metropolitana: personal, clientes y fibra.
2. **Contraste con los CPD reales.** Probamos **7 combinaciones** de pesos. Para cada una miramos en qué percentil del ranking quedaban los municipios donde ya hay CPD, usando los 69 de PeeringDB. No elegimos la que más se acercaba (percentil mediano 84,1), porque dejaba la energía en solo un 5 %. Elegimos una muy cercana (81,3) que le da un peso moderado pero real, porque la energía no puede ser decisiva, pero tampoco irrelevante.
3. **Estabilidad con Monte Carlo.** Con los pesos ya elegidos, sorteamos **500 combinaciones parecidas**, con una distribución de Dirichlet en la que cada peso varía unos ±6 puntos, y recalculamos el ranking con cada una. El Monte Carlo **no sirvió para elegir los pesos**. Sirvió para comprobar que el ranking **no depende de un ajuste fino**: los mejores municipios siguen arriba aunque los pesos cambien un poco.

Somos conscientes de que el paso 2 no es una validación independiente, porque los pesos se ajustaron con los mismos CPD con los que se comprueban. Por eso la validamos aparte con aprendizaje automático. Un Random Forest que aprende solo de las variables, sin nuestros pesos y con validación espacial por comunidad, distingue los municipios con CPD con un **ROC-AUC de 0,95**. Los factores elegidos sí contienen la señal. Lo que sigue siendo una propuesta razonada, configurable y no una verdad demostrada es el reparto exacto de los pesos.

**5. El resultado.** Al seleccionar un municipio en el dashboard, Emplaza muestra:

- su **nota de 1 a 10**;
- un **gráfico de radar** con la nota de 0 a 100 en cada una de las siete dimensiones, que explica **por qué** el municipio puntúa alto o bajo;
- el **CAPEX y el OPEX** del CPD configurado, con su rango P5–P95 calculado por Monte Carlo;
- el **retorno de la inversión** y los años en que se recupera;
- su impacto sobre la red eléctrica y el agua de la zona.

La nota no es una caja negra: se puede leer dimensión a dimensión, con unos datos y unos pesos documentados.
