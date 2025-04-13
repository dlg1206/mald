import asyncio
from argparse import Namespace, ArgumentParser
from tempfile import TemporaryDirectory

from cli.parser import create_parser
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

    _execute(args)


if __name__ == "__main__":
    main()
