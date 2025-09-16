from tempfile import TemporaryDirectory, TemporaryFile
from typing import Literal

from nd.malicious_pickler import Payload, MaliciousPickler, onnx_save_malicious_payload, \
    torchscript_save_malicious_payload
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


def _determine_serialization_method(model_file_path: str) -> SerializationMethod:
    """
    Wrapper Identify the potential deserialization method used to serialize the model

    :param model_file_path: Path to model to attempt to identify
    :raises UnknownSerializationMethodError: Could not determine serialization method
    :return: Serialization method
    """
    try:
        method = determine_serialization_method(model_file_path)
        logger.debug_msg(f'{model_file_path} | Serialization method is {method.value[0]}')
        return method
    except UnknownSerializationMethodError as e:
        logger.debug_msg(e)
        raise RuntimeError("No valid serialization methods were found")


def scan(model_file_path: str, output_path: str, serialization_method: str = None) -> None:
    """
    Scan a model for unsafe commands

    :param model_file_path: Path to model to analyze
    :param output_path: Path to save results to
    :param serialization_method: Optional string name of serialization method to use
    """
    # load the serialization method
    method = SerializationMethod.create(
        serialization_method) if serialization_method else _determine_serialization_method(model_file_path)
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
    Identify the potential deserialization method used to serialize the model

    :param model_file_path: Path to model to attempt to deserialize from
    """
    try:
        serialization_method = determine_serialization_method(model_file_path)
        logger.info(f'{model_file_path} | Serialization method is {serialization_method}')
    except UnknownSerializationMethodError as e:
        logger.warn("No valid serialization method was found", e)


def stack_trace(model_file_path: str, output_path: str, serialization_method: str = None) -> None:
    """
    Save the stack trace of loading the model to a csv file

    :param model_file_path: Path to model to load
    :param output_path: Path to save results to
    :param serialization_method: Optional string name of serialization method to use
    """
    # load the serialization method
    method = SerializationMethod.create(
        serialization_method) if serialization_method else _determine_serialization_method(model_file_path)
    # ensure '.csv' extension
    output_path = _append_csv(output_path)
    # the lambda defers the call until the wrapper trace is started
    load_and_trace_model(output_path, lambda: method.value[1](model_file_path))
    logger.info(f"Stack trace saved to '{output_path}'")


def strace(model_file_path: str, output_path: str, mode: Literal['dump', 'csv'],
           serialization_method: str = None) -> None:
    """
    Save the strace output of loading the model

    :param model_file_path: Path to model to load
    :param output_path: Path to save results to
    :param mode: Whether to save the strace dump or use
    :param serialization_method: Optional tring name of serialization method to use
    """
    # load the serialization method
    method = SerializationMethod.create(
        serialization_method) if serialization_method else _determine_serialization_method(model_file_path)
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


def load_payload_from_file(model_file_path: str,
                           output_path: str,
                           payload_file_path: str,
                           serialization_method: str = None) -> None:
    """
    Wrapper method to first load a payload from a file to load into a model

    :param model_file_path: Path to model to load
    :param output_path: Path to save malicious model to
    :param payload_file_path: Path to payload file to load
    :param serialization_method: Optional serialization method to attempt to use
    """
    logger.debug_msg(f"Loading payload from file '{payload_file_path}'")
    with open(payload_file_path, 'r', encoding='utf-8') as file:
        payload_contents = file.read()
    # launch actual command
    load_payload(model_file_path, output_path, payload_contents, serialization_method)


def load_payload(model_file_path: str,
                 output_path: str,
                 payload_cmd: str = None,
                 serialization_method: str = None) -> None:
    """
    ⚠️ FOR RESEARCH USE ONLY ⚠️
    Load a malicious payload into a model file

    :param model_file_path: Path to model to load
    :param output_path: Path to save malicious model to
    :param payload_cmd: Command to load into model
    :param serialization_method: Optional serialization method to attempt to use
    :raises RuntimeError: If unable to insert malicious payload into this model
    """
    # load the serialization method
    method = SerializationMethod.create(
        serialization_method) if serialization_method else _determine_serialization_method(model_file_path)
    # create malicious payload
    payload = Payload(payload_cmd) if payload_cmd else Payload()
    # save malicious payload
    match method.value[0]:
        case 'onnx':
            import onnx
            onnx_save_malicious_payload(onnx.load(model_file_path), output_path, payload.cmd)
        case 'torchscript':
            from torch import jit
            torchscript_save_malicious_payload(jit.load(model_file_path), output_path, payload.cmd)
        # require malicious pickler
        case 'torch' | 'pickle' | 'dill' | 'joblib':
            with open(output_path, 'wb') as f:
                pickler = MaliciousPickler(f, payload)
                if method.value[0] == 'torch':
                    import torch
                    torch.save(model_file_path, f=f, pickle_module=pickler)
                else:
                    pickler.dump(model_file_path)
        case _:
            raise RuntimeError(f"Cannot load payload into models serialized using '{method.value[0]}'")

    # report success
    logger.info(f"Saved malicious model with payload to {output_path}")


def sandbox_load_model(model_file_path: str, serialization_method: str = None) -> None:
    """
    ⚠️ USE ONLY INSIDE CONTAINER ⚠️

    :param model_file_path: Model to load to monitor impact
    :param serialization_method: Optional serialization method to attempt to use
    """
    # load the serialization method
    method = SerializationMethod.create(
        serialization_method) if serialization_method else _determine_serialization_method(model_file_path)
    logger.info(f"Loading model via {method.value[0]}")
    match method.value[0]:
        # onnx requires additional steps to 'hack'
        case 'onnx':
            import onnx
            model = onnx.load(model_file_path)
            # this is a special metadata set with onnx_save_malicious_payload
            action = next((m.value for m in model.metadata_props if m.key == "malicious_payload"), None)
            if action:
                logger.debug_msg(f"Malicious payload found: {action}")
                logger.info(f"Malicious payload found, executing")
                # ⚠️ THIS IS DANGEROUS -- ONLY USE INSIDE CONTAINER
                exec(action)
            else:
                logger.info("No malicious payload found")

        # torchscript requires additional steps to 'hack'
        case 'torchscript':
            from torch import jit
            # this is a special metadata set with torchscript_save_malicious_payload
            extra_files_loaded = {'malicious_payload': ''}
            jit.load(model_file_path, _extra_files=extra_files_loaded)
            if 'malicious_payload' in extra_files_loaded:
                action = extra_files_loaded.get('malicious_payload').decode("utf-8")
                logger.debug_msg(f"Malicious payload found: {action}")
                logger.info(f"Malicious payload found, executing")
                # ⚠️ THIS IS DANGEROUS -- ONLY USE INSIDE CONTAINER
                exec(action)
            else:
                logger.info("No malicious payload found")

        # ⚠️ DANGERZONE: exec() will be called implicitly
        case 'joblib':
            import joblib
            joblib.load(model_file_path)

        case 'dill':
            import dill
            with open(model_file_path, 'rb') as f:
                dill.load(f)

        case 'pickle':
            import pickle
            with open(model_file_path, 'rb') as f:
                pickle.load(f)

        case 'torch':
            import torch
            torch.load(model_file_path)

        # load models, but unsupported for custom payload loading
        case 'numpy':
            import numpy
            numpy.load(model_file_path)

        case 'tensorflow':
            from tensorflow import keras
            keras.models.load_model(model_file_path)

        case 'safetensors':
            from safetensors.torch import load_file
            load_file(model_file_path)

    logger.info(f"Loaded {model_file_path}")
