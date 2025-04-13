import asyncio
from argparse import Namespace, ArgumentParser
from tempfile import TemporaryDirectory

from nd.model_tracer import analyze_model, load_and_trace_model, StraceCommand
from nd.parse_tracer import parse_for_unsafe_commands, run_strace2csv
from util.logger import Level, logger
from util.model import download_model, determine_serialization_methods, SerializationMethod, \
    UnknownSerializationMethodError, test_load_method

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

                logger.debug_msg(f"Using provided serialization_method '{args.serialization_method}'")
                method = SerializationMethod.create(args.serialization_method)
                # verify that method will work
                if not test_load_method(model_file_path, method):
                    logger.fatal(
                        f"The model could not be loaded using provided serialization_method '{args.serialization_method}'")

                # perform scan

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

                try:
                    methods = determine_serialization_methods(model_file_path)
                    logger.info(f"Valid serialization methods are: '{"', '".join([m.value[0] for m in methods])}'")
                except UnknownSerializationMethodError as e:
                    logger.warn("No valid serialization methods were found", e)

        case "stack-trace":
            with TemporaryDirectory() as tmp_root_dir:
                # download or use local model
                if args.url:
                    model_file_path = asyncio.run(download_model(args.url, tmp_root_dir))
                else:
                    logger.debug_msg(f"Using local model {args.file}")
                    model_file_path = args.file

                logger.debug_msg(f"Using provided serialization_method '{args.serialization_method}'")
                method = SerializationMethod.create(args.serialization_method)
                # verify that method will work
                if not test_load_method(model_file_path, method):
                    logger.fatal(
                        f"The model could not be loaded using provided serialization_method '{args.serialization_method}'")
                # the lambda defers the call until the wrapper trace is started
                load_and_trace_model(args.output, lambda: method.value[1](model_file_path))

            logger.info(f"Stack trace saved to '{args.output}{'' if args.output.endswith('.csv') else '.csv'}'")

        case "strace":
            with TemporaryDirectory() as tmp_root_dir:
                # download or use local model
                if args.url:
                    model_file_path = asyncio.run(download_model(args.url, tmp_root_dir))
                else:
                    logger.debug_msg(f"Using local model {args.file}")
                    model_file_path = args.file

                logger.debug_msg(f"Using provided serialization_method '{args.serialization_method}'")
                method = SerializationMethod.create(args.serialization_method)
                # verify that method will work
                if not test_load_method(model_file_path, method):
                    logger.fatal(
                        f"The model could not be loaded using provided serialization_method '{args.serialization_method}'")
                # if saving raw output, write strace dump directly to output
                if args.format == 'dump':
                    strace_dump_path = args.output
                else:
                    strace_dump_path = f"{tmp_root_dir}/strace_dump"

                # exe strace
                strace = StraceCommand(strace_dump_path)
                strace.execute(model_file_path, method.value[2].format(model_file_path=model_file_path))

                # convert to csv if requested
                if args.format == 'csv':
                    run_strace2csv(strace_dump_path, args.output)
            logger.info(f"strace {args.format} saved to '{args.output}{'.csv' if args.format == 'csv' and not args.output.endswith('.csv') else ''}'")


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
                      help="Serialization method used when serializing the model",
                      required=True)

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

    # stack-trace command
    stack_trace = commands.add_parser('stack-trace',
                                      help="Record the stack trace of when the model is loaded")
    # use either url or file
    stack_trace_input = stack_trace.add_mutually_exclusive_group(required=True)
    stack_trace_input.add_argument('-u', '--url',
                                   metavar="<url>",
                                   type=str,
                                   help="URL of model to temporarily download and scan")

    stack_trace_input.add_argument('-f', '--file',
                                   metavar="<file-path>",
                                   type=str,
                                   help="Path to model locally to scan")
    stack_trace.add_argument('-s', '--serialization-method',
                             metavar="<method>",
                             type=str,
                             choices=[m.value[0] for m in SerializationMethod],
                             help="Serialization method used when serializing the model",
                             required=True)

    stack_trace.add_argument('-o', '--output',
                             metavar="<file-path>",
                             type=str,
                             help="Path to save csv of the stack track",
                             required=True)

    # strace command
    strace = commands.add_parser('strace',
                                 help="Record the strace dump of when the model is loaded")
    strace.add_argument('format',
                        metavar="<format>",
                        type=str,
                        choices=['dump', 'csv'],
                        help="Save the strace output as a raw dump (dump) or convert into a csv using strace2csv (csv)")

    # use either url or file
    strace_input = strace.add_mutually_exclusive_group(required=True)
    strace_input.add_argument('-u', '--url',
                              metavar="<url>",
                              type=str,
                              help="URL of model to temporarily download and scan")

    strace_input.add_argument('-f', '--file',
                              metavar="<file-path>",
                              type=str,
                              help="Path to model locally to scan")
    strace.add_argument('-s', '--serialization-method',
                        metavar="<method>",
                        type=str,
                        choices=[m.value[0] for m in SerializationMethod],
                        help="Serialization method used when serializing the model",
                        required=True)

    strace.add_argument('-o', '--output',
                        metavar="<file-path>",
                        type=str,
                        help="Path to save dump file",
                        required=True)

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
