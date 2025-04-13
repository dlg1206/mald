import asyncio
from argparse import Namespace, ArgumentParser
from tempfile import TemporaryDirectory

from nd.model_tracer import analyze_model
from nd.parse_tracer import parse_for_unsafe_commands
from util.logger import Level, logger
from util.model import download_model, determine_serialization_methods, SerializationMethod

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
    match args.command:
        case "scan":
            with TemporaryDirectory() as tmp_root_dir:
                # download or use local model
                if args.url:
                    model_file_path = asyncio.run(download_model(args.url, tmp_root_dir))
                else:
                    logger.debug_msg(f"Using local model {args.file}")
                    model_file_path = args.file
                # use provided serialization method or determine method dynamically
                if args.serialization_method:
                    logger.debug_msg(f"Using provided serialization_method '{args.serialization_method}'")
                    methods = [SerializationMethod.create(args.serialization_method)]
                    # verify that method will work
                    if not methods[0].value[1](model_file_path):
                        logger.fatal(
                            f"The model could not be loaded using provided serialization_method '{args.serialization_method}'")
                else:
                    methods = determine_serialization_methods(model_file_path)
                # perform scan
                for method in methods:
                    with TemporaryDirectory() as tmp_work_dir:
                        # todo we can save these file outputs
                        strace_dump_path = f"{tmp_work_dir}/strace_dump"
                        analyze_model(model_file_path, method, f"{tmp_work_dir}/trace_out.csv", strace_dump_path)
                        unsafe_commands_df = parse_for_unsafe_commands(strace_dump_path,
                                                                       f"{tmp_work_dir}/strace_dump.csv")
                        unsafe_commands_df.to_csv(args.output, index=False)
            logger.info(f"Unsafe commands saved to '{args.output}'")

        case "identify":
            with TemporaryDirectory() as tmp_root_dir:
                # download or use local model
                if args.url:
                    model_file_path = asyncio.run(download_model(args.url, tmp_root_dir))
                else:
                    logger.debug_msg(f"Using local model {args.file}")
                    model_file_path = args.file
                methods = determine_serialization_methods(model_file_path)
            logger.info(f"Valid serialization methods are: '{', '.join([m.value[0] for m in methods])}'")


def _create_parser() -> ArgumentParser:
    """
       Create the Arg parser

       :return: Arg parser
       """
    parser = ArgumentParser(
        description="CLI to for malicious detection scripts",
        prog="mald"
    )
    # logging flags
    parser.add_argument("-l", "--log-level",
                        metavar="<log level>",
                        choices=[Level.INFO.name, Level.DEBUG.name, Level.ERROR.name],
                        help=f"Set log level (Default: INFO) ({[Level.INFO.name, Level.DEBUG.name, Level.ERROR.name]})",
                        default=Level.INFO.name)
    parser.add_argument("-s", "--silent",
                        action="store_true",
                        help="Run in silent mode",
                        default=False)

    # Create subparsers for different commands
    commands = parser.add_subparsers(dest='command', required=True)

    # todo
    # - save file output paths? (load_stack_trace, load_strace_dump, load_strace_csv, strace_unsafe_commands)
    # - Parallel processing?: download and scan models in parallel
    # - model caching arg?

    # scan command - main toolchain
    scan = commands.add_parser('scan',
                               help="Scan a model for suspicious and exploitable commands")
    # use either url or file
    scan_input = scan.add_mutually_exclusive_group(required=True)
    scan_input.add_argument('-u', '--url',
                            metavar="<url>",
                            type=str,
                            help="URL of model to temporarily download and scan")

    scan_input.add_argument('-f', '--file',
                            metavar="<file-path>",
                            type=str,
                            help="Path to model locally to scan")
    scan.add_argument('-o', '--output',
                      metavar="<file-path>",
                      type=str,
                      help="Path to save csv of suspicious and exploitable commands",
                      required=True)
    scan.add_argument('-s', '--serialization-method',
                      metavar="<method>",
                      type=str,
                      choices=[m.value[0] for m in SerializationMethod],
                      help="Model serialization to use instead of determining the method dynamically")

    # identify command
    identify = commands.add_parser('identify',
                                   help="Identify supported serialization methods for a model")
    # use either url or file
    identify_input = identify.add_mutually_exclusive_group(required=True)
    identify_input.add_argument('-u', '--url',
                                metavar="<url>",
                                type=str,
                                help="URL of model to temporarily download and scan")

    identify_input.add_argument('-f', '--file',
                                metavar="<file-path>",
                                type=str,
                                help="Path to model locally to scan")

    return parser


def main() -> None:
    """
    Parse initial arguments and execute commands
    """
    args = _create_parser().parse_args()
    # set logging level
    if args.silent:
        # silent override all
        logger.set_log_level(Level.SILENT)
    elif args.log_level is not None:
        # else update if option
        logger.set_log_level(args.log_level)

    _execute(args)


if __name__ == "__main__":
    main()
