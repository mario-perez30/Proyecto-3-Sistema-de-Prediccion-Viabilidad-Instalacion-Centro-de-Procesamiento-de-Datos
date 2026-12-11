---
hide:
  - toc
---

# Vídeo

El vídeo muestra **Emplaza funcionando** con varios casos de prueba, como pide el enunciado.

<div class="video">
  <video controls preload="metadata" poster="../capturas/01-portada.jpg">
    <source src="../videos/emplaza.mp4" type="video/mp4">
    Tu navegador no puede reproducir el vídeo: <a href="../videos/emplaza.mp4">descárgalo aquí</a>.
  </video>
</div>

Duración: 3 min. Si no se reproduce, puedes [descargar el vídeo](videos/emplaza.mp4) (MP4, 13 MB). Para ver la plataforma paso a paso con capturas, consulta el [manual del dashboard](manual/dashboard.md).

## Qué se ve en el vídeo { #contenido }

El vídeo tiene dos partes: una **introducción corta en vertical (9:16)**, pensada para redes, y una **demostración en horizontal (16:9)** con el dashboard real.

| Parte | Qué se ve | Qué demuestra |
|---|---|---|
| **Introducción** | El problema (calor, agua y red eléctrica), la escala de un CPD grande y la propuesta de Emplaza | Por qué es difícil elegir dónde poner un CPD |
| **Datos** | Las fuentes abiertas (REE, AEMET, INE, OpenStreetMap, PeeringDB, WRI Aqueduct…) y qué calcula Emplaza a partir de ellas | Qué datos son originales y cuáles son calculados |
| **Caso 1 · Configurar el CPD** | La barra lateral: tamaño, potencia de TI y refrigeración | El CPD lo define el usuario |
| **Mapa** | El mapa de España en semáforo, con Canarias en su recuadro y los CPD reales | La nota de 8.132 municipios de un vistazo |
| **Ficha del municipio** | Abrera: nota de 1 a 10, punto fuerte y débil, y el **gráfico de radar** explicado eje por eje | Por qué un municipio puntúa alto o bajo |
| **Costes** | CAPEX por partidas, OPEX a lo largo de la vida útil con su banda y el retorno de la inversión | Cuánto costaría construirlo y operarlo |
| **Los mejores municipios** | El ranking y la validación con los CPD reales | Que los sitios donde ya hay CPD salen arriba |
| **Caso 2 · Elegir una zona** | Solo Andalucía: el mapa y el ranking se recalculan y el mejor sitio pasa a ser Marbella | La búsqueda por zona |
| **Caso 3 · Simulador** | Consumo anual, coste de la energía, huella de carbono, comparación de municipios y peso del CPD en la demanda eléctrica | El impacto del CPD en el sistema eléctrico |
| **Escenario de crisis** | El coste de la energía si se repite un año como 2022 | El precio eléctrico como principal riesgo |
| **Exportar y cierre** | La descarga del ranking en CSV y la pantalla final | Que los resultados se pueden llevar a otra herramienta |

La locución es una voz sintética (Microsoft Edge, voz neuronal) y el montaje se hizo con scripts de Python a partir de grabaciones del dashboard real.
