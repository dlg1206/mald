import asyncio
from argparse import Namespace
from tempfile import TemporaryDirectory

from cli.command import scan, identify, strace, server, stack_trace, load_payload, load_payload_from_file, \
    sandbox_load_model
from cli.parser import create_parser
from model.download import download_model
from util.logger import Level, logger

"""
File: __main__.py
Description: Main entrypoint to using malicious detection scripts

@author Derek Garcia
"""


def _execute(args: Namespace) -> None:
    """
    Execute command

    :param args: args to get command details from
    """
    # Launch server
    if args.command == 'server':
        server(args.host, args.port, args.cache_size, args.debug)
        return
    # else use CLI
    with TemporaryDirectory() as tmp_root_dir:
        model_file_path = asyncio.run(
            download_model(args.url, tmp_root_dir)) if 'url' in args and args.url else args.file
        match args.command:
            case 'scan':
                scan(model_file_path, args.output, args.serialization_method)
            case 'identify':
                identify(model_file_path)
            case 'stack-trace':
                stack_trace(model_file_path, args.output, args.serialization_method)
            case 'strace':
                strace(model_file_path, args.output, args.format, args.serialization_method)
            case 'load-payload':
                if args.cmd:
                    load_payload(model_file_path, args.output, args.cmd, args.serialization_method)
                elif args.payload_file:
                    load_payload_from_file(model_file_path, args.output, args.payload_file, args.serialization_method)
                # use default config
                else:
                    load_payload(model_file_path, args.output, serialization_method=args.serialization_method)
            case 'sandbox-load':
                sandbox_load_model(model_file_path, args.serialization_method)


def main() -> None:
    """
    Parse initial arguments and execute commands
    """
    args = create_parser().parse_args()
    # set logging level
    if args.silent:
        # silent override all
        logger.set_log_level(Level.SILENT)
    elif args.log_level is not None:
        # else update if option
        logger.set_log_level(args.log_level)
    try:
        _execute(args)
    except Exception as e:
        logger.fatal(e)


if __name__ == "__main__":
    main()
