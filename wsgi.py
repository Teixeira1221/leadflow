from leadflow.app import create_app

# gunicorn entry point: gunicorn wsgi:app
app = create_app()
