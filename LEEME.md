# Página automática · Disponibilidad SITR Codelco El Teniente

GitHub lee cada hora el tablero «Disponibilidad OnLine de SITR» del Coordinador
y actualiza una página web con las señales de El Teniente (COTEN, COTE y MINERO),
Codelco completo y el sistema. Si lo configuras, también te manda un correo
diario después de las 12:00.

No depende de tu PC ni de tu Chrome, y nadie tiene que aprobar nada: corre en
servidores de GitHub, gratis.

## Qué hay en esta carpeta

| Archivo | Para qué |
|---|---|
| `scripts/leer_sitr.py` | Lee el tablero del Coordinador y guarda los datos en `docs/data/` |
| `scripts/correo.py` | Envía el resumen diario por correo (opcional) |
| `.github/workflows/sitr.yml` | Le indica a GitHub que corra la lectura cada hora |
| `docs/index.html` | La página con los gráficos |

## Puesta en marcha (unos 10 minutos)

1. **Cuenta.** Entra a https://github.com e inicia sesión. Si no tienes cuenta, crea una; es gratis.

2. **Repositorio.** Arriba a la derecha, pulsa **+ → New repository**.
   - Nombre: `sitr-el-teniente`
   - Visibilidad: **Public**. En la cuenta gratuita, la página web solo se publica con repositorios públicos, y los datos ya son públicos en el sitio del Coordinador.
   - No marques nada más. Pulsa **Create repository**.

3. **Subir los archivos.** En el repositorio vacío, pulsa el enlace **uploading an existing file**.
   - Descomprime el zip y arrastra **el contenido** de la carpeta `sitr-github` (las carpetas `.github`, `docs` y `scripts`, más este `LEEME.md`).
   - Abajo pulsa **Commit changes**.
   - Revisa que haya quedado la carpeta `.github/workflows/sitr.yml`. Algunos computadores esconden las carpetas que empiezan con punto y no las suben. Si falta:
     1. Pulsa **Add file → Create new file**.
     2. Escribe como nombre `.github/workflows/sitr.yml`.
     3. Pega el contenido del archivo `sitr.yml` y pulsa **Commit changes**.

4. **Publicar la página.** Ve a **Settings → Pages**.
   - En *Build and deployment*, Source: **Deploy from a branch**.
   - Branch: **main** y carpeta **/docs**. Pulsa **Save**.

5. **Permisos.** Ve a **Settings → Actions → General**. Al final, en *Workflow permissions*, elige **Read and write permissions** y pulsa **Save**.

6. **Primera lectura.** Ve a la pestaña **Actions**.
   - Si aparece un botón para habilitar los workflows, púlsalo.
   - Elige **Lectura SITR El Teniente → Run workflow → Run workflow**.
   - Tarda unos 2 minutos. Cuando termina sale un ✓ verde.

7. **Abrir la página:** `https://TU-USUARIO.github.io/sitr-el-teniente/`
   (reemplaza TU-USUARIO por tu nombre de usuario de GitHub). Guárdala en favoritos; funciona en el teléfono.

Desde ahí, la lectura corre sola cada hora. La página se refresca sola cada 5 minutos mientras está abierta.

## Correo diario (opcional)

Ve a **Settings → Secrets and variables → Actions → New repository secret** y crea estos secretos:

| Nombre | Ejemplo con Gmail |
|---|---|
| `SMTP_SERVIDOR` | `smtp.gmail.com` |
| `SMTP_PUERTO` | `587` |
| `SMTP_USUARIO` | `tucorreo@gmail.com` |
| `SMTP_CLAVE` | una *contraseña de aplicación* de Google (no tu clave normal) |
| `CORREO_PARA` | el correo donde quieres recibirlo |

La contraseña de aplicación se crea en https://myaccount.google.com/apppasswords. Para eso tu cuenta de Google necesita tener activada la verificación en dos pasos.

Los correos corporativos (Outlook 365) muchas veces bloquean este tipo de envío. Lo más simple es enviar desde una cuenta Gmail hacia tu correo de trabajo.

Para probar sin esperar: **Actions → Lectura SITR El Teniente → Run workflow**, escribe `si` en «Enviar el correo de resumen ahora» y pulsa Run.

Después llega un correo al día, con la primera lectura posterior a las 12:00 de Chile.

## Bueno saber

- **Retrasos.** GitHub a veces atrasa las ejecuciones programadas algunos minutos, sobre todo en horas punta.
- **Desactivación.** GitHub desactiva las tareas programadas de un repositorio público si pasan 60 días sin actividad. Las lecturas guardan datos cada hora, así que no debería pasar. Si algún día la página muestra «Sin lecturas hace…», entra a **Actions** y vuelve a habilitar el workflow.
- **Errores.** Si una lectura falla (por ejemplo, porque el tablero del Coordinador no carga), la página lo muestra arriba y conserva los últimos datos buenos.
- **Historial descargable.** `docs/data/historial.csv` guarda una lectura por hora de los últimos 120 días, y se puede abrir en Excel. También se descarga desde el pie de la página.
- **Cambiar la frecuencia.** Se edita la línea `cron` en `.github/workflows/sitr.yml`. Por ejemplo, `7 */3 * * *` es cada 3 horas.
