from argparse import ArgumentParser

from model.serialization import SerializationMethod
from nd.malicious_pickler import Payload
from server.api import DEFAULT_PORT, DEFAULT_HOST
from server.cache import DEFAULT_CACHE_SIZE
from util.logger import Level, DEFAULT_LOG_LEVEL

"""
File: parser.py

Description: CLI command parser

@author Derek Garcia
"""


def _add_input_flags(arg_parser: ArgumentParser) -> None:
    """
    Add url and file input flags to the provided arg_parser

    :param arg_parser: Argument parser to add url and file flags to
    """
    # use either url or file
    input_flags = arg_parser.add_mutually_exclusive_group(required=True)
    input_flags.add_argument('-u', '--url',
                             metavar="<url>",
                             type=str,
                             help="URL of model to temporarily download and scan")

    input_flags.add_argument('-f', '--file',
                             metavar="<file-path>",
                             type=str,
                             help="Path to model locally to scan")


def _add_serialization_method(arg_parser: ArgumentParser) -> None:
    """
    Add serialization method to the provided arg_parser

    :param arg_parser: Argument parser to serialization method parser to
    """
    arg_parser.add_argument('-s', '--serialization-method',
                            metavar="<method>",
                            type=str,
                            choices=[m.value[0] for m in SerializationMethod],
                            help="Serialization method used when serializing the model")


def _add_output_path(arg_parser: ArgumentParser, help_msg: str) -> None:
    """
    Add output path to the provided arg_parser

    :param arg_parser: Argument parser to output path method parser to
    :param help_msg: Help message to prent with method
    """
    arg_parser.add_argument('-o', '--output',
                            metavar="<file-path>",
                            type=str,
                            help=help_msg,
                            required=True)


def create_parser() -> ArgumentParser:
    parser = ArgumentParser(
        description="CLI to for malicious detection scripts",
        prog="mald"
    )
    # logging flags
    parser.add_argument("-l", "--log-level",
                        metavar="<log level>",
                        choices=[Level.INFO.name, Level.WARN.name, Level.ERROR.name, Level.DEBUG.name],
                        help=f"Set log level (Default: {DEFAULT_LOG_LEVEL.name}) ({[Level.INFO.name, Level.WARN.name, Level.ERROR.name, Level.DEBUG.name]})",
                        default=DEFAULT_LOG_LEVEL.name)
    parser.add_argument("-s", "--silent",
                        action="store_true",
                        help="Run in silent mode",
                        default=False)

    # Create subparsers for different commands
    commands = parser.add_subparsers(dest='command', required=True)

    # scan command - main toolchain
    scan = commands.add_parser('scan', help="Scan a model for suspicious and exploitable commands")
    _add_input_flags(scan)
    _add_serialization_method(scan)
    _add_output_path(scan, "Path to save csv of suspicious and exploitable commands")

    # identify command
    identify = commands.add_parser('identify', help="Identify supported serialization methods for a model")
    _add_input_flags(identify)

    # stack-trace command
    stack_trace = commands.add_parser('stack-trace', help="Record the stack trace of when the model is loaded")
    _add_input_flags(stack_trace)
    _add_serialization_method(stack_trace)
    _add_output_path(stack_trace, "Path to save csv of the stack track")

    # strace command
    strace = commands.add_parser('strace', help="Record the strace dump of when the model is loaded")
    strace.add_argument('format',
                        metavar="<format>",
                        type=str,
                        choices=['dump', 'csv'],
                        help="Save the strace output as a raw dump (dump) or "
                             "convert into a csv using strace2csv (csv)")

    _add_input_flags(strace)
    _add_serialization_method(strace)
    _add_output_path(strace, "Path to save dump file")

    # server command
    server = commands.add_parser('server', help="Launch API server for CLI methods")
    server.add_argument('-H', '--host',
                        metavar="<domain>",
                        type=str,
                        help="Host of API server (Default: localhost)",
                        default=DEFAULT_HOST)

    server.add_argument('-p', '--port',
                        metavar="<port>",
                        type=int,
                        help="Port of API server (Default: 5000)",
                        default=DEFAULT_PORT)

    server.add_argument('-d', '--debug',
                        action="store_true",
                        help="Enable debug logging (Default: False)",
                        default=False)

    server.add_argument('--cache-size',
                        type=float,
                        help="Size of cache to use in GB (Default: 5.0 GB)",
                        default=DEFAULT_CACHE_SIZE)

    # load-payload command
    sandbox_load = commands.add_parser('load-payload',
                                       help="⚠️ FOR RESEARCH USE ONLY ⚠️    Load a malicious payload into a model")
    _add_input_flags(sandbox_load)
    _add_serialization_method(sandbox_load)
    _add_output_path(sandbox_load, "Path to save malicious model to")
    # use either cmd or file for optional payload
    payload_input_flags = sandbox_load.add_mutually_exclusive_group(required=False)
    payload_input_flags.add_argument('-c', '--cmd',
                                     metavar="<code>",
                                     type=str,
                                     help=f"Optional code to insert as payload (Default: {Payload.DEFAULT_EXPLOIT})")

    payload_input_flags.add_argument('--payload-file',
                                     metavar="<file-path>",
                                     type=str,
                                     help="Optional path to file with payload content")

    # load-payload command
    sandbox_load = commands.add_parser('sandbox-load',
                                       help="⚠️️ USE ONLY INSIDE CONTAINER ⚠️    Load a potentially malicious model into memory to attempt to exec malicious code")
    sandbox_load.add_argument('-f', '--file',
                              metavar="<file-path>",
                              type=str,
                              help="Path to model load locally",
                              required=True)
    _add_serialization_method(sandbox_load)

    return parser
