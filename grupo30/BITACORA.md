# Bitácora de Investigación — Laboratorio N° 3c: ISA Skynet (Grupo 30)

## 1. Registro Diario / por Sesión (09/11/2026 – 26/11/2026)

### Sesión 1 — Inicio del proyecto y análisis de la consigna
- **Fecha y hora:** 09/11/2026, 13:07 – 15:12.
- **Objetivo del día:** organizar el inicio del proyecto y leer la consigna del laboratorio.
- **Actividades realizadas:** lectura de la consigna oficial (`Lab3 2026_c.pdf`) y relevamiento de los requisitos principales de la ISA, el ensamblador y el simulador.
- **Observaciones y hallazgos:** el proyecto requiere documentar el proceso y evaluar el uso de la IA generativa.
- **Dificultades u obstáculos:** no hubo problemas técnicos, solo coordinación inicial de horarios.
- **Plan para la siguiente sesión:** crear el repositorio en GitHub y definir los módulos del proyecto.

### Sesión 2 — Repositorio y estructura modular
- **Fecha y hora:** 10/11/2026, 11:00 – 13:28.
- **Objetivo del día:** crear el repositorio y acordar la estructura modular y el formato de memoria.
- **Actividades realizadas:** creación del repositorio privado `Laboratorio_3c`, definición de archivos base y análisis de convenciones de memoria y alineación.
- **Observaciones y hallazgos:** separar la ISA, el ensamblador, el núcleo y la interfaz facilita las pruebas.
- **Dificultades u obstáculos:** se reorganizó la estructura inicial para evitar dependencias cruzadas entre módulos.
- **Plan para la siguiente sesión:** definir cómo utilizar herramientas de IA generativa en el desarrollo.

### Sesión 3 — Estrategia con IA generativa
- **Fecha y hora:** 12/11/2026, 12:23 – 12:29.
- **Objetivo del día:** acordar el flujo de trabajo asistido por IA.
- **Actividades realizadas:** revisión del ejemplo base de LC-3 y definición de un desarrollo por etapas usando ramas y *Pull Requests*.
- **Observaciones y hallazgos:** partir de un núcleo base de LC-3 con Claude reduce errores al migrar a la nueva ISA.
- **Dificultades u obstáculos:** sin bloqueos; se acordó trabajar en ramas separadas.
- **Plan para la siguiente sesión:** terminar y subir la especificación de la nueva ISA.

### Sesión 4 — Especificación de la nueva ISA
- **Fecha y hora:** 15/11/2026, 12:10 – 16:00.
- **Objetivo del día:** subir la especificación completa del conjunto de instrucciones.
- **Actividades realizadas:** carga de la primera versión del informe de la ISA con las instrucciones base y las instrucciones nuevas.
- **Observaciones y hallazgos:** las instrucciones de punto fijo, multiplicación, desplazamientos y pila múltiple reducen trabajo repetitivo frente a LC-3.
- **Dificultades u obstáculos:** el nuevo formato dejó menos espacio para los desplazamientos relativos (`PCoffset8`).
- **Plan para la siguiente sesión:** revisar las tablas de opcodes y subir el núcleo base de LC-3.

### Sesión 5 — Revisión de opcodes y núcleo base LC-3
- **Fecha y hora:** 17/11/2026, 08:03 – 13:14.
- **Objetivo del día:** revisar las tablas de instrucciones y dejar listo el núcleo base de LC-3.
- **Actividades realizadas:** revisión grupal de los opcodes nuevos y carga del núcleo base LC-3 generado con Claude.
- **Observaciones y hallazgos:** el núcleo base sirve como punto de partida estable para la nueva arquitectura.
- **Dificultades u obstáculos:** se corrigieron detalles menores de formato en las tablas del informe.
- **Plan para la siguiente sesión:** adaptar el núcleo a la nueva ISA y armar el ensamblador y la GUI.

### Sesión 6 — Primera versión del simulador, ensamblador y GUI
- **Fecha y hora:** 18/11/2026, 13:26 – 18:30.
- **Objetivo del día:** integrar el simulador funcional, el ensamblador independiente y la interfaz gráfica.
- **Actividades realizadas:** implementación de los módulos principales, comparación de prototipos de GUI, pruebas con programas simples y actualización del informe de ISA.
- **Observaciones y hallazgos:** las pruebas confirmaron el funcionamiento de las instrucciones nuevas; se descartó la GUI probada con Qwen por menor claridad.
- **Dificultades u obstáculos:** fue necesario ajustar algunas máscaras de bits para que coincidieran con el informe.
- **Plan para la siguiente sesión:** sumar soporte multi-archivo `.EXTERNAL` y publicar los informes en PDF.

### Sesión 7 — Soporte `.EXTERNAL` e informes PDF
- **Fecha y hora:** 19/11/2026, 14:33 – 20:14.
- **Objetivo del día:** agregar soporte multi-archivo al ensamblador y subir los informes en PDF.
- **Actividades realizadas:** implementación de `.EXTERNAL`, agregado de `cordic_division.asm`, análisis de saltos largos y publicación de los informes PDF y `README.md`.
- **Observaciones y hallazgos:** la migración del benchmark debe aprovechar la nueva ISA sin cambiar la esencia de cada algoritmo.
- **Dificultades u obstáculos:** algunos saltos entre archivos superaban el rango permitido y hubo que resolverlos con saltos intermedios en el ensamblador.
- **Plan para la siguiente sesión:** completar el acceso al repositorio y preparar la migración del benchmark.

### Sesión 8 — Preparación del benchmark
- **Fecha y hora:** 20/11/2026, 09:44 – 10:28.
- **Objetivo del día:** completar los permisos de seguimiento y organizar el trabajo del benchmark.
- **Actividades realizadas:** configuración de accesos en el repositorio privado y planificación de una versión base y una versión optimizada del benchmark.
- **Observaciones y hallazgos:** el simulador y la documentación quedaron listos para iniciar las pruebas del benchmark completo.
- **Dificultades u obstáculos:** sin dificultades técnicas.
- **Plan para la siguiente sesión:** migrar el benchmark completo en versión base y optimizada.

### Sesión 9 — Migración base y optimización inicial del benchmark
- **Fecha y hora:** 23/11/2026, 10:13 – 14:35.
- **Objetivo del día:** migrar y optimizar el benchmark completo manteniendo una salida idéntica.
- **Actividades realizadas:** creación de `benchmark_base/` y `benchmark_opt/`, soporte para archivos `.hex`/`.bin` y pantalla de bienvenida en la GUI, y armado del informe comparativo.
- **Observaciones y hallazgos:** la versión optimizada redujo fuertemente las instrucciones ejecutadas y mantuvo la salida idéntica carácter por carácter.
- **Dificultades u obstáculos:** hubo que depurar varias subrutinas para igualar exactamente el formato de salida de referencia.
- **Plan para la siguiente sesión:** agregar la contabilización de instrucciones del sistema operativo.

### Sesión 10 — Contabilización del sistema operativo (`os_rutinas.asm`)
- **Fecha y hora:** 23/11/2026, 14:50 – 18:15.
- **Objetivo del día:** implementar las rutinas del sistema operativo en ensamblador para incluirlas en el conteo.
- **Actividades realizadas:** creación de `os_rutinas.asm`, agregado de la opción `contar_os` en CLI y GUI, ajustes en `OS_TRAP_PUTI` y `OS_TRAP_HALT`, y ampliación de las pruebas unitarias.
- **Observaciones y hallazgos:** al contar el sistema operativo, gran parte del costo pasó a concentrarse en la rutina `OS_TRAP_PUTS`.
- **Dificultades u obstáculos:** se corrigió un bucle infinito en memoria vacía en la GUI y casos borde de signos en `OS_TRAP_PUTI`.
- **Plan para la siguiente sesión:** mejorar la depuración multi-archivo y la vista de memoria en la GUI.

### Sesión 11 — Mejoras de depuración y memoria en la GUI
- **Fecha y hora:** 23/11/2026, 19:18 – 22:11.
- **Objetivo del día:** habilitar el ensamblado `.EXTERNAL` desde la GUI, navegar toda la memoria y mostrar el uso de memoria de usuario.
- **Actividades realizadas:** resolución automática de `.EXTERNAL` en la GUI, mapa de memoria navegable con etiquetas en `.hex`, *breakpoints* por subrutina y métricas de memoria de usuario sin OS.
- **Observaciones y hallazgos:** guardar las etiquetas en el `.hex` permite depurar binarios viendo el nombre de cada subrutina.
- **Dificultades u obstáculos:** el panel de métricas se recortaba en pantallas portátiles y se corrigió reordenando el diseño en Tkinter.
- **Plan para la siguiente sesión:** revisar los informes y evaluar la optimización del sistema operativo.

### Sesión 12 — Revisión de informes y análisis del sistema operativo
- **Fecha y hora:** 24/11/2026, 09:15 – 20:54.
- **Objetivo del día:** verificar el simulador en uso, revisar los informes y evaluar la optimización del OS.
- **Actividades realizadas:** pruebas en vivo de *breakpoints* y conteo de OS, revisión estructural de informes y análisis del compromiso espacio-tiempo en `OS_TRAP_PUTS`.
- **Observaciones y hallazgos:** optimizar el OS representa un buen compromiso entre memoria de ROM y cantidad de instrucciones. También se definió organizar la exposición en tres bloques.
- **Dificultades u obstáculos:** los informes tenían exceso de texto y requerían mayor síntesis y conclusiones claras.
- **Plan para la siguiente sesión:** sintetizar los informes y planificar las optimizaciones finales.

### Sesión 13 — Síntesis de informes y planificación final
- **Fecha y hora:** 25/11/2026, 18:07 – 20:13.
- **Objetivo del día:** mejorar la claridad de los informes y elegir las optimizaciones finales.
- **Actividades realizadas:** síntesis de informes con conclusiones en las tablas y selección de los dos cuellos de botella restantes: `OS_TRAP_PUTS` y `g27_todec.asm`.
- **Observaciones y hallazgos:** ambos componentes concentraban la mayor parte de las instrucciones restantes sin alterar los algoritmos matemáticos.
- **Plan para la siguiente sesión:** aplicar y validar ambas optimizaciones finales.

### Sesión 14 — Optimizaciones finales, validación y cierre
- **Fecha y hora:** 26/11/2026, 08:15 – 14:30.
- **Objetivo del día:** aplicar las optimizaciones finales, validar todo el proyecto y cerrar la documentación.
- **Actividades realizadas:** optimización de `OS_TRAP_PUTS` con *polling* directo y de `g27_todec.asm` con multiplicación por hardware; ejecución de todas las pruebas unitarias, CLI y GUI; actualización del `README.md`, el informe PDF y la bitácora.
- **Observaciones y hallazgos:** se logró superar a la referencia LC-3 en instrucciones de usuario, instrucciones del OS y espacio de memoria de usuario, con salida idéntica.
- **Dificultades u obstáculos:** la primera fórmula probada para `g27_todec.asm` tuvo diferencias mínimas por truncamiento y se reemplazó por una versión exacta validada para todos los casos.
- **Plan para la siguiente sesión:** revisión final grupal y ensayo de la exposición oral.

---

## 2. Balance sobre el Uso de IA Generativa

- **Herramientas empleadas:** Claude para el núcleo base de LC-3, Gemini y programación agéntica para la migración, optimización, GUI y pruebas, y Qwen evaluada para la GUI y luego descartada.
- **Alcances y limitaciones:** la IA aceleró la programación y las pruebas, pero exigió revisión humana para corregir errores de casos borde en el OS, la interfaz gráfica y la precisión decimal.
- **Referencia documental:** las tablas comparativas y las métricas completas del proyecto se encuentran en los informes técnicos del repositorio.
