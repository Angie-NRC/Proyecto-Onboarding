# Despliegue en AWS: RDS PostgreSQL + S3

Esta guía describe cómo pasar la plataforma de onboarding de un entorno local a producción en AWS, usando **Amazon RDS (PostgreSQL)** para la base de datos y **Amazon S3** para los archivos subidos (portadas, documentos, videos).

---

## 1. Requisitos previos

- Cuenta de AWS con permisos para crear RDS, S3 e IAM.
- Aplicación registrada en **Microsoft Entra ID** (ver sección 5).
- Código con las dependencias de `requirements.txt` instaladas.

---

## 2. Base de datos en Amazon RDS (PostgreSQL)

1. En la consola de RDS, crear una instancia **PostgreSQL 17** (la misma versión usada en local).
2. Configurar:
   - Nombre de la base de datos: `onboarding` (o el que definas).
   - Usuario maestro y contraseña fuertes (guardarlos en un gestor de secretos).
   - Acceso público **desactivado**; la instancia debe quedar en la misma VPC que la aplicación.
   - Security Group que permita el puerto `5432` solo desde el Security Group de la aplicación.
   - Cifrado en reposo activado y backups automáticos habilitados.
3. Anotar el **endpoint** de la instancia; será el valor de `POSTGRES_HOST`.
4. Aplicar migraciones desde el servidor de la aplicación:

   ```bash
   python manage.py migrate
   ```

---

## 3. Bucket en Amazon S3

1. Crear un bucket privado (bloqueo de acceso público **activado**) en la región elegida, por ejemplo `us-east-1`.
2. Crear un usuario o rol IAM con una política de mínimo privilegio sobre ese bucket:

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Action": ["s3:ListBucket"],
         "Resource": "arn:aws:s3:::NOMBRE_DEL_BUCKET"
       },
       {
         "Effect": "Allow",
         "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
         "Resource": "arn:aws:s3:::NOMBRE_DEL_BUCKET/*"
       }
     ]
   }
   ```

3. Generar una clave de acceso para ese usuario o, preferiblemente, usar un rol asociado a la instancia donde corre la aplicación.

La configuración de almacenamiento se activa con `USE_S3=True` (ver `WebDjango/settings.py`). Con esa bandera, `STORAGES["default"]` usa `storages.backends.s3.S3Storage` y los archivos se guardan con `file_overwrite=False`.

---

## 4. Variables de entorno de producción

Crear el archivo `.env` (o definir las variables en el servicio que ejecute la aplicación). **No subir este archivo a git.**

| Variable | Ejemplo | Descripción |
| :--- | :--- | :--- |
| `DEBUG` | `False` | Debe estar en `False` en producción. |
| `SECRET_KEY` | *(cadena aleatoria larga)* | Clave secreta de Django. Obligatoria. |
| `ALLOWED_HOSTS` | `onboarding.empresa.com` | Dominios separados por coma. |
| `CSRF_TRUSTED_ORIGINS` | `https://onboarding.empresa.com` | Orígenes HTTPS confiables, separados por coma. |
| `USE_X_FORWARDED_PROTO` | `True` | Activar si la app está detrás de un balanceador HTTPS. |
| `POSTGRES_DB` | `onboarding` | Nombre de la base de datos. |
| `POSTGRES_USER` | `onboarding_app` | Usuario de la base de datos. |
| `POSTGRES_PASSWORD` | *(secreto)* | Contraseña del usuario. |
| `POSTGRES_HOST` | `xxxx.rds.amazonaws.com` | Endpoint de RDS. |
| `POSTGRES_PORT` | `5432` | Puerto de PostgreSQL. |
| `USE_S3` | `True` | Guarda archivos en S3. |
| `AWS_STORAGE_BUCKET_NAME` | `onboarding-archivos` | Nombre del bucket. |
| `AWS_S3_REGION_NAME` | `us-east-1` | Región del bucket. |
| `AWS_ACCESS_KEY_ID` | *(si no usas rol IAM)* | Clave de acceso. |
| `AWS_SECRET_ACCESS_KEY` | *(si no usas rol IAM)* | Clave secreta. |
| `AZURE_CLIENT_ID` | *(de Entra ID)* | ID de la aplicación registrada. |
| `AZURE_CLIENT_SECRET` | *(secreto)* | Secreto de cliente de Entra ID. |
| `AZURE_TENANT_ID` | *(de Entra ID)* | ID del tenant de la empresa. |
| `AZURE_REDIRECT_URI` | `https://onboarding.empresa.com/auth/microsoft/callback/` | Debe coincidir con el registro en Entra ID. |
| `AZURE_MOCK_LOGIN` | `False` | Debe estar en `False` en producción. |
| `AZURE_SYNC_SUPERVISOR` | `False` | En `True` trae el jefe desde Microsoft. Activar solo después de que el administrador del tenant apruebe el permiso delegado `User.Read.All`. |

Las banderas de seguridad HTTPS (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`) se activan por defecto cuando `DEBUG=False`. Se pueden ajustar con sus variables homónimas si hiciera falta.

---

## 5. Registro de la aplicación en Microsoft Entra ID

1. En el portal de Azure, ir a **Microsoft Entra ID → Registros de aplicaciones → Nuevo registro**.
2. Tipo de cuenta: solo usuarios de la organización (un solo tenant).
3. En **URI de redirección**, tipo *Web*, agregar `https://onboarding.empresa.com/auth/microsoft/callback/`.
4. En **Certificados y secretos**, crear un secreto de cliente y guardar su valor en `AZURE_CLIENT_SECRET`.
5. En **Permisos de API**, agregar Microsoft Graph delegado `User.Read` y conceder consentimiento de administrador.
6. Copiar el **Id. de aplicación (cliente)** a `AZURE_CLIENT_ID` y el **Id. de directorio (tenant)** a `AZURE_TENANT_ID`.

---

## 6. Verificación antes de abrir al público

Con las variables de producción cargadas, ejecutar:

```bash
python manage.py check --deploy
python manage.py test
```

Resultado esperado: `check --deploy` sin advertencias y la suite de pruebas en verde.

Después del primer despliegue, comprobar:

- Login con Microsoft Entra ID funciona y redirige al dashboard.
- Un empleado no puede entrar a `/panel/`; recibe `403`.
- Subir una portada o documento crea el objeto en el bucket S3.
- La navegación por HTTPS no genera errores de contenido mixto.

---

## 7. Operación

- **Respaldos**: confiar en los backups automáticos de RDS y activar *snapshots* antes de cada migración grande.
- **Migraciones**: ejecutar `python manage.py migrate` en cada despliegue, después de respaldar.
- **Rotación de secretos**: rotar `SECRET_KEY`, `AZURE_CLIENT_SECRET` y claves AWS periódicamente. Rotar `SECRET_KEY` invalida las sesiones activas.
