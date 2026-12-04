# BITÁCORA DEL PROYECTO – SISTEMA DE GESTIÓN DE PARTICIPANTES

## 12 de noviembre de 2026
- Se inició la elaboración del **Diagrama de Flujo de Datos (DFD)** del sistema.
- Se definieron las estructuras generales del proyecto.
- Se realizó el análisis preliminar de los requisitos y el funcionamiento esperado.
- En la asignatura de programación se creó el repositorio grupal del proyecto.
- Se comenzó el diseño de las primeras propuestas visuales mediante mockups.

## 13 de noviembre de 2026
- Se desarrolló una prueba inicial de la página de inicio de sesión utilizando Python.
- Se verificó la estructura básica de la interfaz y su flujo de autenticación.

## 15 de noviembre de 2026
- Se normalizaron las tablas de la base de datos MySQL.
- Se seleccionó el prototipo funcional que permitirá la integración y el almacenamiento de datos en la base de datos.
- Se incorporó la librería `hashlib` para cifrar las contraseñas de los usuarios.
- Se rediseñaron los mockups para mejorar la distribución y presentación de los elementos.
- Se realizó la conexión inicial entre la base de datos y el sistema.

## 19 de noviembre de 2026
- Se completó la creación de todas las tablas correspondientes a la base de datos.
- Se inició el desarrollo del módulo de registro de participantes.
- Se actualizó el archivo `README.md` del repositorio con información relevante del proyecto.
- Se agregó al informe la sección sobre **validación e integridad de datos**.
- Se modificó el tipo de dato `VARCHAR` en la columna `CI` de las tablas **Cuidadora** y **Participante**, reduciendo su longitud de 20 a 10 caracteres para ajustarse al formato del carnet boliviano, incluyendo posibles extensiones.
- Se eliminó la columna `Zona` de la tabla **Cuidadora**.
- Se establecieron restricciones `NOT NULL` en campos que requieren obligatoriamente información.
- Se diseñó y agregó la pantalla de registro.
- Se insertaron datos de prueba en la base de datos.
- Se integró la conexión a MySQL con las interfaces gráficas.
- Se implementó una estructura modular para organizar el código:
  - **`main.py`**: coordina la ejecución del programa y establece las conexiones entre los diferentes módulos.
  - **`login.py`**: verifica si el usuario o los permisos ingresados se encuentran registrados en la base de datos.
  - **`registro.py`**: gestiona el registro y almacenamiento de los datos de los participantes.

## 24 de noviembre de 2026
- Se organizaron los archivos del proyecto mediante la creación de carpetas para:
  - Los archivos relacionados con la base de datos.
  - Los mockups y diseños gráficos.

## 25 de noviembre de 2026
- Se modificaron los mockups para incorporar los botones faltantes.
- Se cambió la disposición de los elementos gráficos en la interfaz de inicio de sesión.
- Se implementaron validaciones para los formularios de inicio de sesión y registro de participantes.

## 26 de noviembre de 2026
- Se amplió el modelo de datos mediante la creación de nuevas tablas:
  - Departamento.
  - Ciudad.
  - Zona.
  - Calle.
  - Número de puerta.
- Se agregaron registros predeterminados a las nuevas tablas mediante el archivo `DATOS_POR_DEFECTO.sql`.
- Se eliminaron campos redundantes o innecesarios en las tablas correspondientes:
  - Campo `Residencia actual` de la tabla **Seguimiento**.
  - Campo `Dirección` de la tabla **Cuidadora**.
  - Campos `Dirección` y `Zona` de la tabla **Hogar**.
- Se diseñaron cinco pantallas adicionales.
- Se estableció la conexión de las nuevas interfaces con la base de datos.

## 27 de noviembre de 2026
- Se agregó la funcionalidad de cierre de sesión al sistema.
- Se modificó la configuración de la conexión con la base de datos.
- Se mejoró la interfaz gráfica de la aplicación.
