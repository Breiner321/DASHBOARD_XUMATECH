# Gobierno de TI, Datos e IA - XUMA-TECH

Manual del dashboard estratégico de Gobierno de TI de XUMA-TECH, basado en el marco **COBIT 2019**.

## Para qué sirve

El dashboard convierte los diagnósticos de gobierno de TI en información para decidir:

* **Dónde está la organización**: nivel de capacidad (0 a 5) de los 40 objetivos de COBIT 2019.
* **Qué es urgente**: objetivos muy importantes para el negocio con un nivel o desempeño bajo.
* **Hacia dónde va**: proyección del nivel de capacidad a partir del historial.
* **Qué pasaría si**: el efecto de mejorar un objetivo sobre su dominio y sobre el promedio global, antes de invertir.

## A quién va dirigido

| Perfil | Qué usa | Vista recomendada |
|---|---|---|
| Alta dirección, CIO | Indicadores con semáforo, objetivos urgentes, simulador | Ejecutiva |
| Analista de gobierno de TI, auditoría | Detalle por objetivo, predicción, gobierno de datos, KPIs | Analista |
| Administrador técnico | Instalación, publicación, automatización con n8n y API | Sección Administración |

## Cómo está organizado este manual

* **Primeros pasos**: cómo entrar y cómo cambiar de vista.
* **Guía de uso**: una página por cada pantalla del dashboard.
* **Datos y metodología**: de dónde salen los números y qué supuestos se tomaron.
* **Administración**: instalación, publicación en internet y carga automática de mediciones.
* **Referencia**: glosario y preguntas frecuentes.

{% hint style="info" %}
El dashboard es de **consulta y análisis**. Las mediciones nuevas no se escriben a mano en la web: llegan de forma automática mediante el flujo de n8n (ver [Automatización con n8n](administracion/automatizacion-n8n.md)).
{% endhint %}
