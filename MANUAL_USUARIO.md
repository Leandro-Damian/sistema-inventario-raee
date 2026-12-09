# Manual de usuario — Electrogreem - Inventario
**Electrogreem S.R.L. · Gestión integral de RAEE · Tucumán, Argentina**

Este manual explica la operatoria diaria del sistema. La aplicación se ejecuta en la red local (LAN), se abre desde un navegador y no requiere conexión a internet.

---

## 1. Acceso
En la computadora servidor con Windows, hacé doble clic en el acceso directo **Electrogreem - Inventario** del escritorio. El lanzador inicia el servidor local en segundo plano (sin mostrar una ventana de consola que pueda cerrarse por error) y abre automáticamente el sistema en el navegador en `http://localhost:8000`.

Si necesitás acceder desde otra computadora o dispositivo conectado a la misma red local (LAN), abrí el navegador e ingresá a la dirección IP local del equipo servidor en el puerto `8000` (por ejemplo, `http://192.168.1.50:8000`). En Linux, podés iniciar el servicio desde terminal con `./iniciar.sh` y abrir `http://localhost:8000` o la IP local correspondiente.

El sistema no solicita usuario ni contraseña: está pensado para uso interno en la red local. Al apagar el equipo servidor desde Windows al final de la jornada, el sistema se cierra de forma ordenada; si necesitás detener el proceso de Python manualmente, podés hacerlo desde el Administrador de tareas.

### Cómo cargar mi primera información
Si es tu primera vez en el sistema, seguí estos cuatro pasos en orden. No necesitás conocimientos técnicos: completá los formularios con los datos que tengas a mano y guardá al final de cada paso.

1. **Paso 1: Crear o seleccionar la entidad (origen/contraparte)**
   Antes de registrar equipos o lotes, definí la entidad: quién entrega los RAEE o a dónde van destinados. Entrá al menú **Entidades** y presioná **+ Nueva entidad** (si ya existe, buscala en la lista y seleccionala). Cargá el nombre o razón social de forma uniforme —siempre el mismo texto, sin variantes ni abreviaturas distintas entre cargas—, el tipo/rol (`Generador`, `Receptor de donaciones`, `Operador / Reciclador` u `Otro`) y los datos disponibles (nombre corto, CUIT, provincia/localidad y contacto). Guardá con **Guardar entidad**. Si falta algún dato opcional, dejalo en blanco y completalo más adelante editando la entidad.
2. **Paso 2: Cargar el primer ingreso o lote de RAEE**
   En el menú **Ingresos**, presioná **+ Nuevo ingreso**. Elegí la entidad del paso anterior como **Generador**, la fecha y hora de retiro y, si lo tenés, el número de **Remito / Manifiesto**. Agregá una fila por cada tipo de equipo o material con **+ Agregar fila de ítem** y completá categoría, cantidad, peso unitario (kg) y observaciones si hacen falta. El sistema asigna el estado inicial `En recepción`.
   Presioná **Registrar ingreso**: el sistema genera el código del ingreso (`ING-AAAA-00001`) y un código `RAEE` por cada unidad.
3. **Paso 3: Registrar movimientos, clasificación o cambios de estado**
   En el menú **Inventario**, buscá el equipo por código, marca o modelo y abrí su ficha. Desde ahí podés usar **Cambiar estado** (por ejemplo, pasar de `En recepción` a `En revisión`, `Recuperado` o `Para donar`), editar su ficha técnica o agregar especificaciones libres adicionales. Si el equipo es irreparable, registrá el desguace / recuperación; si está listo para entregar, incluilo en una donación. Si te equivocaste en una carga, editá y guardá la corrección en la vista correspondiente; cuando un registro ya no deba usarse, dalo de baja o desactivalo (por ejemplo, **Activar / Desactivar** en entidades) para conservar su historial.
4. **Paso 4: Revisar los tableros y cerrar la jornada**
   Volvé al **Panel principal** para ver los ítems registrados, el stock activo, el peso total, las donaciones y el CO2 evitado. En **Impacto ambiental** podés ver el resumen (cifras estimativas). Al terminar, apagá Windows de forma ordenada: el sistema se cierra junto con el equipo.

---

## 2. Panel principal
Es la pantalla de inicio. Muestra en tiempo real:
* Ítems registrados y cuántos están en stock activo.
* Peso total ingresado en kilogramos.
* Equipos donados.
* Materiales valorizados en kilogramos.
* CO2 total evitado.

Además incluye el inventario por estado, las categorías más frecuentes, los últimos ingresos y las últimas donaciones. Desde aquí podés iniciar un nuevo ingreso con el botón **+ Nuevo ingreso**.

---

## 3. Entidades
Menú **Entidades**. Aquí se cargan empresas e instituciones.

* **Alta y edición:** Presioná **+ Nueva entidad**. Completá razón social (obligatoria), nombre corto, CUIT, tipo, provincia y localidad. En el bloque *Contacto de referencia* cargá Nombre y Apellido, Cargo o Función, Email y Teléfono. Guardá con **Guardar entidad**. Para modificar, presioná **Editar** en la fila correspondiente.
* **Tipos de entidad:** `Generador` (quien entrega los RAEE), `Receptor de donaciones` (escuelas, fundaciones, etc.), `Operador / Reciclador` (destino de materiales o salidas) y `Otro`.
* **Búsqueda y activación:** Usá el cuadro de búsqueda por razón social, nombre corto, CUIT o localidad. El botón **Activar / Desactivar** permite dar de baja una entidad sin borrar su historial.

---

## 4. Ingresos
Menú **Ingresos**. Registra cada retiro o recepción.

### Paso 1 — Datos del retiro
Seleccioná el **Generador**, la fecha y hora de retiro, el número de **Remito / Manifiesto**, el peso total declarado y un resumen de lo retirado.

### Paso 2 — Transporte
Completá marca y modelo del camión, patente, empresa de transporte, y del chofer solo Nombre y Apellido y Teléfono. En *Operarios intervinientes* el formulario inicia con dos filas visibles (Nombre y Apellido y Teléfono); podés quitar filas con **Quitar** y agregar más con **+ Agregar operario**. No se solicita ningún documento de identidad.

### Paso 3 — Carga rápida de ítems
Presioná **+ Agregar fila de ítem** por cada tipo de equipo o material:
* **Categoría:** elegila de la lista. Según la categoría, el formulario muestra automáticamente los campos que correspondan (por ejemplo, datos técnicos, tipo de cable o datos de almacenamiento). Si aparece la opción **Otro/Otros**, podés escribir el valor manualmente.
* **Marca y modelo** (si los tenés).
* **Cantidad:** por defecto es `1`. Si cargás, por ejemplo, `26` gabinetes, el sistema genera automáticamente 26 códigos `RAEE`.
* **Peso unitario (kg):** número decimal (por ejemplo, `0.15` = 150 gramos; `1.0` = 1 kilogramo). Se multiplica por la cantidad para calcular el total.
* **Atributos opcionales:** cuando la categoría no tiene ficha fija, podés agregar datos extra con **+ Agregar fila** (clave/valor).

### Paso 4 — Registrar
Presioná **Registrar ingreso**. El sistema genera el código correlativo `ING-AAAA-00001` y te lleva al detalle, donde se listan todos los ítems creados.

---

## 5. Inventario
Menú **Inventario**. Lista todos los ítems unitarios con su código `RAEE-AAAA-000001`.

* **Búsqueda, filtros y exportación:** Podés filtrar por texto (código, marca, modelo o número de serie), por estado y por categoría. El botón **Exportar CSV** descarga el resultado con los filtros aplicados.
* **Estados:** Los estados disponibles son `En recepción`, `En revisión`, `Recuperado`, `Para donar`, `Donado`, `Reciclado` y `Desguazado`. En la ficha de cada ítem podés cambiar el estado con el selector **Cambiar estado**.
* **Edición y especificaciones:** Desde **Editar datos** podés corregir la categoría, peso o ficha técnica del equipo. Además, en la vista de detalle, la sección *Especificaciones técnicas* permite agregar, editar o eliminar pares clave/valor libres en cualquier momento.

---

## 6. Desguace y recuperación de componentes
Desde la ficha de un equipo irreparable, presioná **Registrar desguace / recuperación**.
1. Cargá cada componente extraído (categoría, marca, modelo, cantidad y peso unitario).
2. Elegí el estado final del chasis restante: `Desguazado` o `Reciclado`.
3. Guardá con **Registrar desguace**.

Los componentes se dan de alta en inventario como `Recuperado`, reciben su propio código `RAEE` y quedan vinculados al equipo origen, listándose dentro de su ficha.

---

## 7. Borrado seguro y destrucción de datos
Está disponible dentro de la ficha de una **Unidad de Almacenamiento**, mediante el botón **Borrado seguro / Destrucción**.

Completá los datos del procedimiento:
* Entidad de origen (si aplica).
* Tipo, capacidad, interfaz y estado SMART de la unidad.
* **Número de serie verificado** (obligatorio).
* **Modalidad:** `Destrucción física` (prensa, taladro, trituración, etc.) o `Borrado por software`.
* **Software o herramienta física:** elegí de la lista desplegable o seleccioná `Otro` para especificarlo manualmente.
* **Método / técnica utilizada:** seleccioná el método aplicado o `Otro` para describirlo.
* **Fecha y hora** del procedimiento.
* **Estándar compatible:** seleccioná de la lista (`NIST SP 800-88`, `IEEE 2883`, `DoD 5220.22-M`, `Físico`, etc., u `Otro`).
* **Adjunto del comprobante** (opcional, como capturas o logs del software).

Al guardar se genera una constancia imprimible desde **Ver certificado** con numeración correlativa (`CERTIFICADO N° BS-...`) y membrete institucional de **Electrogreem S.R.L.** *(Nota: registrar el borrado seguro documenta la sanitización del medio, pero no modifica automáticamente el estado general del ítem en el inventario; actualizalo manualmente a `Recuperado`, `Para donar` o `Reciclado` según corresponda).*

---

## 8. Materiales recuperados
Menú **Materiales recuperados**.

* **Crear tipos de materiales:** Además de los materiales base (cobre, aluminio, hierro, plástico, placas electrónicas y cables sin pelar), podés crear nuevos tipos como plata, oro, bronce o vidrio, indicando su factor de CO2 evitado por kilogramo (`kg CO2 / kg`).
* **Altas y salidas:**
  * **Alta de pesaje:** suma kilogramos al stock. Indicá material, kg, fecha, referencia y observación.
  * **Salida por entrega / venta:** descuenta kilogramos y permite indicar el reciclador destino.
  La tabla **Stock por material** muestra entradas, salidas, stock actual y factor. El detalle de movimientos conserva todo el historial de pesajes y entregas.

---

## 9. Donaciones
Menú **Donaciones**.
1. Presioná **+ Nueva donación**.
2. Elegí la entidad receptora (debe estar activa y ser del tipo `Receptor de donaciones`) y la fecha.
3. Marcá los equipos disponibles, que son los que están en estado `Para donar` o `Recuperado`.
4. Guardá con **Registrar donación**.

Los equipos pasan automáticamente a estado `Donado` y se genera el acta. Desde el detalle de la donación podés **Ver / imprimir acta**, que incluye el listado de equipos, pesos y espacios para firmas.

---

## 10. Impacto ambiental
Menú **Impacto ambiental**. Contabiliza el CO2 evitado con dos enfoques separados para evitar doble conteo:
* **Reutilización y donación:** equipos en estado `Recuperado` o `Donado`, multiplicados por el factor asignado a su categoría.
* **Reciclaje y valorización:** kilogramos de materiales recuperados multiplicados por el factor por kg de cada material.

Usá los campos **Desde** y **Hasta** para filtrar por rango de fechas y presioná **Aplicar filtro**. Se muestran equivalencias comprensibles (árboles por año y kilómetros evitados en auto) y un desglose por categoría y por material. El botón **Vista imprimible para gerencia** abre un informe limpio listo para imprimir.

> **Nota sobre estimaciones:** Todas las cifras mostradas son estimativas. Son valores orientativos calculados según los factores cargados en el sistema y los pesos y cantidades registrados; no constituyen una medición exacta ni una certificación ambiental oficial.

### Cómo leer e interpretar los números
* **Cantidades e ítems según estado:** cada equipo tiene su propio código `RAEE-AAAA-000001` y un estado. En *Impacto ambiental* solo se cuentan los ítems `Recuperado` y `Donado` (reutilizados); la columna *Cant.* indica la cantidad de equipos de esa categoría incluidos en el cálculo.
* **Kilogramos y fracciones:** el peso se expresa siempre en `kg` con decimales (por ejemplo, `0.15 kg` son 150 g). Conviene distinguir el peso confirmado en balanza del peso estimado de remito, aclarándolo en observaciones cuando sea estimado.
* **Indicadores de CO2 evitado:** resultan de multiplicar cada equipo reutilizado por el factor de su categoría y cada kg de material recuperado por el factor de ese material. Las equivalencias en árboles por año o kilómetros en auto son solo comparaciones ilustrativas.

---

## 11. Preguntas frecuentes

* **¿Qué hago si no arranca el sistema?**
  Verificá que Python 3.10 o superior esté instalado y volvé a ejecutar el lanzador del sistema (`Electrogreem - Inventario` / `iniciar.bat`). El script crea el entorno virtual, instala dependencias y genera la base automáticamente.
* **¿Solo yo puedo utilizar el sistema?**
  No, cualquier dispositivo en la misma red local (LAN) puede acceder ingresando a `http://<IP-DEL-SERVIDOR>:8000`, y en el equipo servidor también con `http://localhost:8000`.
* **¿Qué pasa si cargo determinada información y otro usuario quiere hacer lo mismo?**
  Todos trabajan sobre la misma base de datos central (`data/raee.db`) del servidor; cada cambio guardado se refleja para todos. Recomendamos coordinar las cargas simultáneas sobre un mismo lote para no duplicar entradas.
* **Me equivoqué de datos: ¿puedo editar, agregar, actualizar o eliminar información?**
  Sí, desde las vistas del sistema se pueden agregar nuevos registros, editar o actualizar datos existentes (incluyendo fichas técnicas y especificaciones) y eliminar o dar de baja registros cuando corresponda.
* **¿Qué sucede si en pleno uso del sistema se apaga la PC?**
  El servidor local se detiene y los navegadores pierden conexión hasta volver a encender la PC e iniciar el sistema. Los registros ya confirmados antes del corte quedan guardados en SQLite, mientras que una operación sin guardar al instante del apagón no queda asentada.
* **¿Qué pasa si ingresa un RAEE o un conector/componente que no está en la lista?**
  Seleccioná la categoría más cercana (por ejemplo, `Otros RAEE`, `Placas verde` o `Placas marrones`). Si aparece la opción **Otro/Otros**, escribí el valor manualmente; y si hace falta, agregá detalles en observaciones o en *Especificaciones técnicas*.
* **¿Qué pasa si no cuento con alguna información a llenar de una entidad?**
  Cargá la entidad con los datos mínimos obligatorios disponibles (como la razón social y su tipo/rol) y dejá en blanco los datos opcionales que aún no tengas (teléfono, correo, CUIT o localidad); más adelante podés editar la entidad para completarlos sin afectar los movimientos ya registrados.
* **¿Se puede usar desde el celular o una tablet?**
  Sí. La interfaz se adapta a cualquier resolución: en pantallas chicas el menú se abre con el botón `☰`.
* **¿Dónde se guardan los comprobantes adjuntos?**
  En la carpeta `data/adjuntos/`, dentro de la carpeta del proyecto. Realizá copias de seguridad periódicas de la carpeta `data/` completa.
