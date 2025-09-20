# Untrusted Model Deserialization Lab

> The development of machine learning (ML) techniques has led to ample opportunities for developers to develop and
> deploy their own models. Hugging Face serves as an open source platform where developers can share and download other
> models in an effort to make ML development more collaborative. In order for models to be shared, they first need to be
> serialized. Certain Python serialization methods are considered unsafe, as they are vulnerable to object injection.
> This
> paper investigates the pervasiveness of these unsafe serialization methods across Hugging Face, and demonstrates
> through
> an exploitation approach, that models using unsafe serialization methods can be exploited and shared, creating an
> unsafe
> environment for ML developers. We investigate to what extent Hugging Face is able to flag repositories and files using
> unsafe serialization methods, and develop a technique to detect malicious models. Our results show that Hugging Face
> is
> home to a wide range of potentially vulnerable models.
>
>
_[A Large-Scale Exploit Instrumentation Study of AI/ML Supply Chain Attacks in Hugging Face Models](https://arxiv.org/pdf/2410.04490)_

## Quickstart

Requires docker +28.4.0

**ALL DEPLOYMENTS SHOULD BE DONE VIA DOCKER TO PREVENT MALICIOUS CODE FROM EXECUTING ON HOST MACHINE**

For extra security, use a vm

1. Clone project

```bash
git clone git@github.com:ICS-496-Capstone/huggingface-api.git
```

2. Launch compose stack

```bash
docker compose up 
```

The GUI is available at [http://localhost](http://localhost). For CLI usage, see [mald readme](mald/readme.md).

## Airgapped Deployment

While any malicious files or activity are limited to inside the sandbox container, it maintains network connectivity by
default.
This allows for models to be downloaded to the sandbox, however data about the container can be still be extracted over
the network.
An airgapped deployment is available to isolated the sandbox container from the internet, disabling the download service
but
adds an additional layer of security.

```bash
docker compose -f compose.airgap.yaml up
```

This will use a special isolated network setup and disable the model download service in the GUI.

## Development

This section will focus on the technical overview of each service and advice on expanding features.

### Architecture

There are three main services:

- [GUI](gui/readme.md): React webapp
- [backend](backend/readme.md): Flask backend to interface with mald api
- [mald](mald/readme.md): Sandbox tool for loading models and monitoring changes

`mald` has a FastAPI server for its CLI methods which are used in this stack. The `backend` acts a proxy in the event
the `mald` service goes down, the entire system is not comprised.

### Dev Deployment

Each service's readme contains detailed deployment instructions. For developing a single service, there is a dev stack
available.

```bash
docker compose -f compose.dev.yaml up
```

This will expose the services on the localhost outside of the container stack. For example if developing the GUI, the
backend and mald service can be run to mimic a production deployment. If testing a new backend endpoint, exposing the
port allows for testing with tools like insomnia. To launch specific services, run:

```bash
docker compose -f compose.dev.yaml up <service_1> ... <service_n>
```

Services include `gui` (gui), `backend` (backend), and `api` (mald)

## Developer Team

- Derek Garcia
- Seri Nakamura
- David Rickards