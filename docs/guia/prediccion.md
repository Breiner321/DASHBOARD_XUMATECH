# Predicción de tendencias

*Disponible en la vista analista.*

Proyecta el nivel de capacidad hacia los próximos trimestres a partir del historial.

## Método

* **Regresión lineal simple** sobre el historial trimestral (una recta ajustada a los puntos).
* Proyección de **1 a 4 trimestres**.
* Resultado **acotado entre 0 y 5**.

## Transparencia del historial

{% hint style="warning" %}
Hoy existe **una sola medición real** por objetivo (2026-Q4). Los tres trimestres anteriores (2026-Q1 a 2026-Q3) son una **línea base sintética**: valores generados para que la regresión tenga con qué trabajar, que terminan en el valor real. No son mediciones.
{% endhint %}

En los gráficos, la parte sintética se dibuja en **gris discontinuo** con puntos huecos; las mediciones reales, en azul continuo. La tabla bajo el gráfico indica el origen de cada punto. A medida que la automatización registre mediciones reales, la proyección dependerá cada vez menos de la línea base.

## Uso

1. En **Serie**, elija el promedio global, un dominio o un objetivo.
2. En **Horizonte**, elija de 1 a 4 periodos.
3. Pulse **Actualizar**.

## Tabla de proyección por objetivo

| Columna | Significado |
|---|---|
| Pendiente | Cambio esperado de nivel por trimestre (negativo = deterioro) |
| Próximo periodo | Nivel esperado el siguiente trimestre |
| Al final del horizonte | Nivel esperado al final; muestra "Alcanza meta" si llega a la meta |
| Puntos sintéticos | Cuántos puntos del historial son sintéticos |
