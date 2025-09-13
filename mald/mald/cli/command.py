from tempfile import TemporaryDirectory, TemporaryFile
from typing import Literal

from nd.model_tracer import analyze_model, load_and_trace_model, StraceCommand
from nd.parse_tracer import parse_for_unsafe_commands, run_strace2csv
from server.api import MaldAPIServer
from server.cache import CacheManager
from util.logger import logger
from util.model import SerializationMethod, determine_serialization_method, UnknownSerializationMethodError

"""
File: command.py

Description: Functions for CLI commands

@author Derek Garcia
"""


def _append_csv(file_path: str) -> str:
    """
    Utility function to append '.csv' extension to the file path if it doesn't end with it

    :param file_path: File path to append '.csv' to
    :return: File path with '.csv' extension
    """
    return file_path if file_path.endswith(".csv") else file_path + ".csv"


def scan(model_file_path: str, serialization_method: str, output_path: str) -> None:
    """
    Scan a model for unsafe commands

    :param model_file_path: Path to model to analyze
    :param serialization_method: String name of serialization method to use
    :param output_path: Path to save results to
    """
    # load the serialization method
    method = SerializationMethod.create(serialization_method)
    # ensure '.csv' extension
    output_path = _append_csv(output_path)
    # perform scan using a tmp dir
    with TemporaryDirectory() as tmp_work_dir:
        strace_dump_path = f"{tmp_work_dir}/strace_dump"
        analyze_model(model_file_path, method, f"{tmp_work_dir}/trace_out.csv", strace_dump_path)
        unsafe_commands_df = parse_for_unsafe_commands(strace_dump_path, f"{tmp_work_dir}/strace_dump.csv")
        unsafe_commands_df.to_csv(output_path, index=False)

    logger.info(f"Unsafe commands saved to '{output_path}'")


def identify(model_file_path: str) -> None:
    """
    Identify the potential deserialization methods used to serialize the model

    :param model_file_path: Path to model to attempt to deserialize from
    """
    try:
        serialization_method = determine_serialization_method(model_file_path)
        logger.info(f'{model_file_path} | Serialization methods is {serialization_method}')
    except UnknownSerializationMethodError as e:
        logger.warn("No valid serialization methods were found", e)


def stack_trace(model_file_path: str, serialization_method: str, output_path: str) -> None:
    """
    Save the stack trace of loading the model to a csv file

    :param model_file_path: Path to model to load
    :param serialization_method: String name of serialization method to use
    :param output_path: Path to save results to
    """
    # load the serialization method
    method = SerializationMethod.create(serialization_method)
    # ensure '.csv' extension
    output_path = _append_csv(output_path)
    # the lambda defers the call until the wrapper trace is started
    load_and_trace_model(output_path, lambda: method.value[1](model_file_path))
    logger.info(f"Stack trace saved to '{output_path}'")


def strace(model_file_path: str, serialization_method: str, output_path: str, mode: Literal['dump', 'csv']) -> None:
    """
    Save the strace output of loading the model

    :param model_file_path: Path to model to load
    :param serialization_method: String name of serialization method to use
    :param output_path: Path to save results to
    :param mode: Whether to save the strace dump or use
    """
    # load the serialization method
    method = SerializationMethod.create(serialization_method)
    string_loader = method.value[2].format(model_file_path=model_file_path)
    # run strace
    if mode == 'csv':
        # create temporary strace and convert to csv
        with TemporaryFile() as temp_file:
            StraceCommand(temp_file.path).execute(model_file_path, string_loader)
            run_strace2csv(temp_file.path, _append_csv(output_path))
    else:
        # save raw strace dump
        StraceCommand(output_path).execute(model_file_path, string_loader)

    logger.info(f"strace {mode} saved to '{output_path}'")


def server(host: str, port: int, cache_size: float, debug: bool) -> None:
    """
    Launch mald API server

    :param host: Host of API server
    :param port: Port of API server
    :param cache_size: size of cache allowed in gb
    :param debug: Enable debug logging
    """
    with CacheManager(cache_size) as cm:
        MaldAPIServer(cm, host=host, port=port, debug=debug).run()
