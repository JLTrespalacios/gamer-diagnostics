# 🎮 Gamer Support

Aplicación en Flask para registro de hardware, diagnóstico y chat.

## Variables de entorno

Copia `.env.example` a `.env` y rellena los valores.

## Ejecutar en local

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

flask run

# o con gunicorn:
gunicorn --bind 0.0.0.0:8000 app:app
```

## Despliegue

Este repo se puede desplegar como un servicio web (Flask) en Render o Fly.io.

- Render: crea un Web Service desde GitHub y usa `gunicorn --bind 0.0.0.0:8000 app:app` como Start Command.
- Fly.io: despliega un contenedor o un servicio Python y usa el mismo comando de arranque.

## Subir a GitHub

1) Abrir una terminal (Git Bash, PowerShell, etc.).
2) Ir al directorio raíz del proyecto (donde está este repo).
3) Reemplazar `<TU-URL-DE-REPOSITORIO>` por la URL del repo en GitHub (HTTPS o SSH) y ejecutar:

```bash
./setup_repo.sh <TU-URL-DE-REPOSITORIO>
```

Luego abre:
-<img width="1920" height="1020" alt="image" src="https://github.com/user-attachments/assets/e862fd10-fd7c-416e-bfeb-a07215c2bca4" />

