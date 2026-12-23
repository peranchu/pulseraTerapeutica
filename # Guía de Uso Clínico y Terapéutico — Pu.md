# Guía de Uso Clínico y Terapéutico — Pulsera Musicoterapia

---

## 1. ¿Qué es Pulsera Musicoterapia y qué aporta a la sesión?

**Pulsera Musicoterapia** es una herramienta de intervención neuromotora y expresiva que transforma los movimientos de la muñeca o el antebrazo del paciente en **música en tiempo real, estímulos visuales y vibración táctil (háptica)**.

A diferencia de un instrumento convencional que exige fuerza, pinza fina o coordinación compleja, este sistema **adapta el instrumento al rango de movimiento real de cada persona**: incluso un desplazamiento de pocos grados es suficiente para producir melodías armónicas, ritmos precisos o paisajes sonoros expresivos.

### Principales beneficios terapéuticos
* **Rehabilitación motora sin frustración:** El paciente escucha una respuesta musical inmediata y agradable desde el primer movimiento, lo que refuerza la motivación intrínseca y la repetición funcional.
* **Estimulación multisensorial sincronizada:** Combina tres canales simultáneos:
  1. **Auditivo:** Notas MIDI enviadas a cualquier instrumento virtual o sintetizador (piano, arpa, cuerdas, percusión, atmósferas).
  2. **Háptico (vibración en la muñeca):** Pulsos rítmicos y confirmaciones táctiles silenciosas que guían el tempo y el movimiento incluso sin mirar la pantalla.
  3. **Visual:** Puntero en tiempo real, zonas de objetivo, ondas rítmicas y código de colores de alto contraste.
* **Adaptación personalizada por paciente:** Permite guardar perfiles individuales con los límites exactos de movimiento de cada usuario (muñeca izquierda o derecha, amplitud en grados, sensibilidad y filtrado de temblor).
* **Evaluación objetiva de la evolución:** Registra automáticamente el rango articular alcanzado, el tiempo activo y la fluidez del movimiento en cada sesión, exportables a Excel (CSV) o JSON.

---

## 2. Puesta en marcha rápida (Paso a paso)

### Paso 1: Preparación del equipo
1. Enciende la pulsera sensorial y colócala cómodamente en la muñeca del paciente (con el botón/sensor orientado hacia el dorso de la mano).
2. Abre tu programa de sonido o sintetizador habitual (DAW, Kontakt, Pianoteq, GarageBand, Reaper, Ableton, etc.) conectado al puerto MIDI virtual (**loopMIDI**).
3. Ejecuta la aplicación **Pulsera Musicoterapia**.

### Paso 2: Conexión Bluetooth (BLE)
1. En la barra superior de conexión, pulsa **Buscar Pulsera**.
2. Selecciona el dispositivo detectado en el desplegable y pulsa **Conectar**.
3. Comprueba en la esquina superior derecha que el indicador pasa a **Conectado** (en verde) y muestra el porcentaje de batería.

### Paso 3: Postura neutra (Tarar)
1. Pide al paciente que coloque el brazo o la muñeca en una **postura cómoda de reposo**.
2. Pulsa la **barra espaciadora** del teclado (o el botón **Tarar / Centrar Postura** en la pestaña *Calibración*).
3. A partir de ese instante, esa posición pasa a ser el centro `(0°, 0°)` de todos los ejercicios. Si el paciente cambia de postura en la silla o camilla durante la sesión, basta con pulsar de nuevo la **barra espaciadora** en cualquier momento para recalibrar el centro al instante.
---

## 3. Pestaña 1: Calibración y Perfiles de Paciente

Antes de pasar a los ejercicios musicales, esta pantalla permite ajustar el comportamiento de la pulsera a las capacidades físicas concretas de cada persona:

| Parámetro | ¿Para qué sirve en consulta? | Recomendación clínica |
| :--- | :--- | :--- |
| **Muñeca (Derecha / Izquierda)** | Adapta automáticamente los ejes de movimiento para que izquierda y derecha en pantalla coincidan con la anatomía real del paciente. | Seleccionar siempre la extremidad donde está colocada la pulsera antes de tarar. |
| **Topes Angulares (Arriba, Abajo, Izq., Der.)** | Define cuántos grados reales debe mover la muñeca el paciente para llegar al extremo musical (de `5°` a `60°`). | **Movilidad muy reducida:** usar topes bajos (`8° – 15°`).<br>**Rehabilitación progresiva:** ampliar gradualmente a `25° – 45°`. |
| **Modo de Ejes (2D / Solo Vertical / Solo Horizontal)** | Permite trabajar ambos planos a la vez o aislar un único movimiento (por ejemplo, solo flexo-extensión o solo pronosupinación). | Usar **1D (Vertical u Horizontal)** en fases iniciales o si el paciente tiende a compensar con movimientos no deseados. |
| **Zona Muerta** | Margen central alrededor del reposo donde no se dispara sonido. | Aumentar ligeramente en pacientes con **temblor esencial, espasticidad o movimientos involuntarios** para evitar disparos accidentales. |
| **Suavizado** | Filtra micro-vibraciones y hace que el cursor se desplace de forma fluida. | Valores medios-altos ayudan a que personas con temblor obtengan melodías limpias y agradables. |
| **Efecto Háptico** | Selecciona el tipo de vibración del motor interno de la pulsera al recibir estímulos. | Elegir el patrón que resulte más perceptible y agradable para el paciente. |

### Gestión de perfiles individuales
* **Guardar perfil:** Escribe el nombre o código del paciente y pulsa **Guardar Perfil**. Toda su calibración queda almacenada.
* **Cargar perfil:** En futuras sesiones, selecciona al paciente en el desplegable superior **Paciente activo**; sus ángulos, muñeca y filtros se cargarán automáticamente y sus nuevas sesiones se asociarán a su historial clínico.

---

## 4. Pestaña 2: Las 4 Actividades Musicales Terapéuticas

El sistema incluye cuatro entornos musicales diseñados para distintos objetivos motores, cognitivos y expresivos:

### 1. Metrónomo Háptico (Sincronización rítmica y regulación motora)
* **¿Cómo funciona?** La pulsera emite un pulso rítmico mediante vibración en la muñeca, destello luminoso y referencia sonora configurable en **BPM** (pulsaciones por minuto) y **compás** (2/4, 3/4, 4/4, etc.).
* **Objetivos terapéuticos:**
  * Estimulación auditivo-motora rítmica (*Rhythmic Auditory Stimulation - RAS*).
  * Regulación de la velocidad del movimiento (frenar impulsividad o activar movimientos bradicinéticos).
  * Trabajo de atención sostenida y anticipación temporal sin sobrecarga visual.

### 2. Eco Rítmico (Memoria secuencial, escucha activa y turno de respuesta)
* **¿Cómo funciona?** El sistema propone un patrón rítmico breve (*pregunta*) y el paciente debe reproducirlo moviendo la muñeca (*respuesta*), recibiendo retroalimentación inmediata sobre su precisión temporal.
* **Objetivos terapéuticos:**
  * Atención auditiva, memoria de trabajo y planificación motora.
  * Control del inicio y detención voluntaria del movimiento (*inhibición motora*).
  * Dinámica dialógica de «llamada y respuesta» (*call & response*) muy familiar en musicoterapia clínica.

### 3. Escala Espacial (Exploración del rango articular e improvisación melódica)
* **¿Cómo funciona?** Divide el espacio de movimiento calibrado en grados de una escala musical (mayor, menor, pentatónica, etc.). Al mover la muñeca hacia arriba/abajo o izquierda/derecha, el paciente recorre las notas y controla la expresividad musical.
* **Objetivos terapéuticos:**
  * Ampliación progresiva del **rango de movimiento articular (ROM)** mediante refuerzo sonoro inmediato.
  * Expresión emocional libre sin posibilidad de «tocar notas desafinadas» (al usar escalas pentatónicas o modales).
  * Coordinación visomotora y control fino de trayectoria.

### 4. Radar Sonoro (Exploración espacial, propiocepción y búsqueda guiada)
* **¿Cómo funciona?** Oculta objetivos sonoros en el espacio 2D alrededor de la postura neutra. A medida que el paciente acerca la muñeca a un objetivo oculto, la pulsera intensifica las pistas auditivas y hápticas hasta descubrirlo y desbloquear su sonido.
* **Objetivos terapéuticos:**
  * Trabajo de **propiocepción y esquema corporal** (especialmente útil si se reduce el apoyo visual para guiar al paciente solo por oído y tacto).
  * Exploración completa de los cuatro cuadrantes del espacio articular, evitando que el paciente se limite siempre a su zona de confort.
  * Motivación lúdica y tolerancia al esfuerzo sostenido.
---

## 5. Pestaña 3: Historial Clínico y Seguimiento de Evolución

Mientras el paciente realiza cualquier actividad con la pulsera conectada, la aplicación mide y guarda automáticamente (al cambiar de actividad o finalizar) un resumen objetivo de su desempeño.

### Indicadores clave que mide el sistema
* **Sesiones y Tiempo Acumulado:** Número total de ejercicios realizados y minutos efectivos de terapia.
* **Amplitud Articular Real (`V + H` en grados):** Mide el recorrido máximo real alcanzado hacia arriba, abajo, izquierda y derecha durante el ejercicio (independientemente de los topes configurados). Permite comprobar si el paciente gana grados de movilidad semana tras semana.
* **Fluidez / Control Motor (`0 % – 100 %`):** Evalúa la suavidad y continuidad de la trayectoria del movimiento. Un aumento progresivo en este porcentaje refleja menor temblor, menos sacudidas bruscas y mejor coordinación neuromuscular.
* **Movimiento Activo (`%`):** Porcentaje del tiempo total de la sesión en el que el paciente estuvo moviéndose activamente fuera de la zona de reposo.

### Funciones disponibles para el profesional
* **Comparativa automática:** Las tarjetas superiores comparan cada sesión con la anterior mostrando en verde las mejoras (`+grados`, `+% fluidez`, `+% actividad`).
* **Notas clínicas por sesión:** Pulsando el icono de edición junto a cada registro, el terapeuta puede anotar observaciones cualitativas (estado de ánimo, fatiga, postura, instrumento virtual utilizado, incidencias).
* **Exportación a Excel (CSV) o JSON:** Con un clic en **Exportar CSV**, se genera una tabla lista para abrir en Microsoft Excel o LibreOffice Calc e incorporarla a informes clínicos, historias médicas o estudios de investigación.

---

## 6. Sugerencias prácticas para la sesión

1. **Empieza siempre con escalas pentatónicas en *Escala Espacial*:** Garantizan que cualquier movimiento del paciente suene musical y armónico desde el primer segundo, generando seguridad y disfrute.
2. **Usa la barra espaciadora como herramienta postural:** Si notas que el paciente se fatiga y su brazo cae ligeramente, pulsa la **barra espaciadora** sin interrumpir el ejercicio para reajustar su centro sin que pierda el control musical.
3. **Combina timbre y objetivo clínico:**
   * Para **relajación y movimientos amplios y lentos**: utiliza sonidos sostenidos (cuerdas, pads suaves, arpa o piano con reverberación) y suavizado alto.
   * Para **activación rítmica y precisión**: utiliza sonidos percusivos o de ataque claro (marimba, vibráfono, pizzicato, percusión suave).
4. **Revisa el Historial junto al paciente cuando sea adecuado:** Mostrarle objetivamente que hoy ha alcanzado `12°` más de amplitud o un `15 %` más de fluidez refuerza su autoeficacia y adherencia al tratamiento.
