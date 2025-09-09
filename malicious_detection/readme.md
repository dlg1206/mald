# mald: **MAL**icous **D**etection

> mald is CLI tool that can analyze model serialization and look for suspicious techniques

> [!WARNING]  
> Deploy using Docker. Unknown and potentially malicious models are actively loaded into memory, Docker creates and
> isolated environment from the host machine to safely load and test models.

## Deployment

1. Build image

```bash
docker build -t mald .
```

> [!WARNING]  
> The MALD image is ~11 GB and may take several minutes to build.

2. Run container

```bash
docker run --rm -it mald <cmd>
```

Replace `<cmd>` with cli args for `mald`

### Commands

- [scan](#scan)
- [indentify](#identify)
- [stack-trace](#stack-trace)
- [strace](#strace)
- [server](#server)

Docker: `docker run --rm -it mald`

```
usage: mald [-h] [-l <log level>] [-s]
            {scan,identify,stack-trace,strace,server} ...

CLI to for malicious detection scripts

positional arguments:
  {scan,identify,stack-trace,strace,server}
    scan                Scan a model for suspicious and exploitable commands
    identify            Identify supported serialization methods for a model
    stack-trace         Record the stack trace of when the model is loaded
    strace              Record the strace dump of when the model is loaded
    server              Launch API server for CLI methods

options:
  -h, --help            show this help message and exit
  -l <log level>, --log-level <log level>
                        Set log level (Default: INFO) (['INFO', 'DEBUG',
                        'ERROR'])
  -s, --silent          Run in silent mode
---
```

#### Scan

Docker: `docker run --rm -it mald scan -h`

```
usage: mald scan [-h] (-u <url> | -f <file-path>) -s <method> -o <file-path>

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
  -o <file-path>, --output <file-path>
                        Path to save csv of suspicious and exploitable
                        commands
```

URL Example: `docker run --rm -it -v "$(pwd)/out:/out" mald scan -u <url> -s <method> -o /out/out.csv`

- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

File
Example:
`docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "$(pwd)/out:/out" mald scan -f /in/<model-file> -s <method> -o /out/out.csv`

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

#### Identify

Docker: `docker run --rm -it mald identify -h`

```
usage: mald identify [-h] (-u <url> | -f <file-path>)

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
```

URL Example: `docker run --rm -it mald identify -u <url> -s <method>`

File Example: `docker run --rm -it -v "<abs-path-to-model-dir>:/in" identify -f /in/<model-file>`

- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

#### Stack-trace

Docker: `docker run --rm -it mald stack-trace -h`

```
usage: mald stack-trace [-h] (-u <url> | -f <file-path>) -s <method> -o
                        <file-path>

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
  -o <file-path>, --output <file-path>
                        Path to save csv of the stack track
```

URL Example: `docker run --rm -it mald stack-trace -u <url> -s <method>`

File Example: `docker run --rm -it -v "<abs-path-to-model-dir>:/in" stack-trace -f /in/<model-file>`

- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

#### Strace

Docker: `docker run --rm mald strace -h`

```
usage: mald strace [-h] (-u <url> | -f <file-path>) -s <method> -o <file-path>
                   <format>

positional arguments:
  <format>              Save the strace output as a raw dump (dump) or convert
                        into a csv using strace2csv (csv)

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
  -o <file-path>, --output <file-path>
                        Path to save dump file
```

URL
Example: `docker run --rm -it -v "$(pwd)/out:/out" mald strace <dump|csv> -u <url> -s <method> -o /out/out.csv`

- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

File
Example:
`docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "$(pwd)/out:/out" mald strace <dump|csv> -f -f /in/<model-file> -s <method> -o /out/out.csv`

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "$(pwd)/out:/out"`: Mount an `out` directory on the host machine to the container to save the output

#### Server

Docker: `docker run --rm mald server -h`

```
usage: mald server [-h] [-H <domain>] [-p <port>] [-d]

options:
  -h, --help            show this help message and exit
  -H <domain>, --host <domain>
                        Host of API server (Default: localhost)
  -p <port>, --port <port>
                        Port of API server (Default: 5000)
  -d, --debug           Enable debug logging (Default: False)
  --cache-size CACHE_SIZE
                        Size of cache to use in GB (Default: 5.0 GB)
```

Usage: `docker run --rm -it -p "5000:5000" mald server -H 0.0.0.0`

- `-p "5000:5000"`: Exposes port 5000 to external API requests to the container
- `-H 0.0.0.0`: Ensure the API server is listening from ALL addresses

For production, use `gunicorn` instead. By default, `gunicorn==23.0.0` is used, but you can change the version by
running:

```bash
docker build --build-arg GUNICORN_VERSION=<version> -t mald .
```

The default `mald` args then can be overridden like so:

```bash
docker run --rm -it --entrypoint gunicorn -p 5000:8000 mald -w 4 -b 0.0.0.0:8000 'cli.server:prod()'
```
