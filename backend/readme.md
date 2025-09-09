# MALD Backend

> Backend server for handling GUI requests to mald cli

## Requirements

- Python 3.12+

## Quickstart

1. Create and start virtual environment

```bash
python3 -m venv venv && . venv/bin/activate
```

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Launch the dev server

```bash
python3 app.py
```

You can now send requests to the backend at http://localhost:4000

## Production Deployment

For production deployments, use docker

1. Build image

```bash
docker build -t mald-backend .
```

By default, `gunicorn==23.0.0` is used, but you can change the version by running:

```bash
docker build --build-arg GUNICORN_VERSION=<version> -t mald-backend .
```

2. Launch container

```bash
docker run --rm -it -p 4000:8000 mald-backend
```

You can now send requests to the backend at http://localhost:4000

You can provide different arguments besides the defaults like so:

```bash
docker run --rm -it mald-backend [OPTIONS] app:app
```

Remember to map the port corrects with the `-p` flag if you change it

To list all available options, run:

```bash
docker run --rm -it mald-backend -h
```


