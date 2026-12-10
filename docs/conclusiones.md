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
