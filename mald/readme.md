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
- [load-payload](#load-payload)
- [sandbox-load](#sandbox-load)

Docker: `docker run --rm -it mald`

```
usage: mald [-h] [-l <log level>] [-s]
            {scan,identify,stack-trace,strace,server,load-payload} ...

CLI to for malicious detection scripts

positional arguments:
  {scan,identify,stack-trace,strace,server,load-payload}
    scan                Scan a model for suspicious and exploitable commands
    identify            Identify supported serialization methods for a model
    stack-trace         Record the stack trace of when the model is loaded
    strace              Record the strace dump of when the model is loaded
    server              Launch API server for CLI methods
    load-payload        ⚠️ FOR RESEARCH USE ONLY ⚠️ Load a malicious payload
                        into a model
    sandbox-load        ⚠️️ USE ONLY INSIDE CONTAINER ⚠️ Load a potentially
                        malicious model into memory to attempt to exec
                        malicious code

options:
  -h, --help            show this help message and exit
  -l <log level>, --log-level <log level>
                        Set log level (Default: ERROR) (['INFO', 'WARN',
                        'ERROR', 'DEBUG'])
  -s, --silent          Run in silent mode
```

#### Scan

Docker: `docker run --rm -it mald scan -h`

```
usage: mald scan [-h] (-u <url> | -f <file-path>) [-s <method>] -o <file-path>

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
  -o <file-path>, --output <file-path>
                        Path to save csv of suspicious and exploitable commands
```

URL Example

```bash
docker run --rm -it -v "<abs-path-to-output-dir>:/out:rw" mald scan -u <url> -o /out/<output-file>
```

- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "<abs-path-to-output-dir>:/out:rw" mald scan -f /in/<model-file> -o /out/<output-file>
````

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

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

URL Example

```bash
docker run --rm -it mald identify -u <url>
````

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" identify -f /in/<model-file>
```

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use

#### Stacktrace

Docker: `docker run --rm -it mald stack-trace -h`

```
usage: mald stack-trace [-h] (-u <url> | -f <file-path>) [-s <method>] -o <file-path>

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

URL Example

```bash
docker run --rm -it -v "<abs-path-to-output-dir>:/out:rw" mald stack-trace -u <url> -o /out/<output-file>
```

- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "<abs-path-to-output-dir>:/out:rw" stack-trace -f /in/<model-file> -o /out/<output-file>
```

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

#### Strace

Docker: `docker run --rm mald strace -h`

```
usage: mald strace [-h] (-u <url> | -f <file-path>) [-s <method>] -o
                   <file-path>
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

URL Example

```bash
docker run --rm -it -v "<abs-path-to-output-dir>:/out:rw" mald strace <dump|csv> -u <url> -o /out/<output-file>
```

- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "<abs-path-to-output-dir>:/out:rw" mald strace <dump|csv> -f /in/<model-file> -o /out/<output-file>
```

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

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

Usage

```bash
docker run --rm -it -p "5000:5000" mald server -H 0.0.0.0
```

- `-p "5000:5000"`: Exposes port 5000 to external API requests to the container
- `-H 0.0.0.0`: Ensure the API server is listening from ALL addresses

For production, use `uvicorn` instead. The default `mald` args can be overridden like so:

```bash
docker run --rm -it -e MALD_ENV=production --entrypoint uvicorn -p 5000:5000 mald server.api:app --host 0.0.0.0 --port 5000
```

#### Load Payload

Docker: `docker run --rm -it mald load-payload -h`

```
usage: mald load-payload [-h] (-u <url> | -f <file-path>) [-s <method>] -o
                         <file-path> [-c <code> | --payload-file <file-path>]

options:
  -h, --help            show this help message and exit
  -u <url>, --url <url>
                        URL of model to temporarily download and scan
  -f <file-path>, --file <file-path>
                        Path to model locally to scan
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
  -o <file-path>, --output <file-path>
                        Path to save malicious model to
  -c <code>, --cmd <code>
                        Optional code to insert as payload (Default: with
                        open('exploit.txt', 'w') as f: f.write('HACKED'))
  --payload-file <file-path>
                        Optional path to file with payload content
```

URL Example

```bash
docker run --rm -it -v "<abs-path-to-output-dir>:/out:rw" mald load-payload -u <url> -o /out/<output-model>
```

- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" -v "<abs-path-to-output-dir>:/out:rw" mald load-payload -f /in/<model-file> -o /out/<output-model>
```

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use
- `-v "<abs-path-to-output-dir>:/out:rw"`: Mount an `out` directory on the host machine to the container to save the
  output

The `--cmd` and `--payload-file` flags can be used to load custom payloads like so:

- `--cmd "print('hello world')"`

or with a file for more complex payloads:

- `--payload-file payload.py`

```python
# payload.py
print("hello world")
```

The payloads are not limited to python, but those have been the only ones tested

#### Sandbox Load

Docker: `docker run --rm -it --network none mald sandbox-load -h`

```
usage: mald sandbox-load [-h] -f <file-path> [-s <method>]

options:
  -h, --help            show this help message and exit
  -f <file-path>, --file <file-path>
                        Path to model load locally
  -s <method>, --serialization-method <method>
                        Serialization method used when serializing the model
```

File Example

```bash
docker run --rm -it -v "<abs-path-to-model-dir>:/in" mald sandbox-load -f /in/<model-file>
```

- `-v "<abs-path-to-model-dir>:/in"`: Mount an `in` directory on the host machine containing the model file to the
  container to use

This command is designed to be used in tandem with `load-payload`. It is HIGHLY recommended to run via docker using the
`--network none` flag, which air-gaps the container, ESPECIALLY if testing an untrusted model.

To observe changes made on the container, such as monitoring created files, use the following docker flags:

- `--user root`: Run as privileged user
- `-e PYTHONDONTWRITEBYTECODE=1`: Disable python bytecode generation. Impacts performance but makes `docker diff`
  cleaner

The full command:

```bash
docker run -it -v "<abs-path-to-model-dir>:/in" --user root -e PYTHONDONTWRITEBYTECODE=1 --network none mald sandbox-load -f /in/<model-file>
```

`--network none` can be removed if experimenting with a trusted payload

Then run:

```bash
# docker container ps -a to get name
docker diff <container-name>
```

to observe any newly created files.
