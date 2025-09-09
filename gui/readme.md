# MALD GUI

> React webapp for interacting with mald

## Requirements

- Node v22.14.0
- npm v10.2.4

## Quickstart

1. Install dependencies

```bash
npm install
```

2. Launch the dev server

```bash
npm run dev
```

You can now preview the GUI in the browser at http://localhost:5173

## Production Deployment
For production deployments, use docker

1. Build image
```bash
docker build -t mald-gui .
```

2. Launch container
```bash
docker run --rm -it -p 80:80 mald-gui
```

You can now access GUI in the browser at http://localhost


