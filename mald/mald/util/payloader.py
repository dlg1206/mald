"""
DISCLAIMER: THIS FILE IS FOR RESEARCH PURPOSES **ONLY** AND NOT TO BE USED TO GENERATE MALICIOUS MODELS
File: payloader.py

Description: Insert malicious payloads into models and load them into memory

@author Derek Garcia
"""
from nd.malicious_pickler import Payload, MaliciousPickler, onnx_save_malicious_payload, \
    torchscript_save_malicious_payload
from util.logger import logger
from util.model import SerializationMethod


def read_payload_file(payload_file_path: str) -> str:
    """
    Read contents of the payload file to insert into the model

    :param payload_file_path: Path to payload file to load
    :return: Payload file contents
    """
    logger.debug_msg(f"Loading payload from file '{payload_file_path}'")
    with open(payload_file_path, 'r', encoding='utf-8') as file:
        return file.read()


def insert_payload(model_file_path: str, output_path: str, payload: Payload, method: SerializationMethod):
    """
    ⚠️ FOR RESEARCH USE ONLY ⚠️
    Load a malicious payload into a model file

    :param model_file_path: Path to model to load
    :param output_path: Path to save malicious model to
    :param payload: Payload to insert into model
    :param method: Serialization method to attempt to use
    :raises RuntimeError: If unable to insert malicious payload into this model
    """
    # save malicious payload
    match method:
        case SerializationMethod.ONNX:
            import onnx
            onnx_save_malicious_payload(onnx.load(model_file_path), output_path, payload.cmd)
        case SerializationMethod.TORCHSCRIPT:
            from torch import jit
            torchscript_save_malicious_payload(jit.load(model_file_path), output_path, payload.cmd)
        # require malicious pickler
        case SerializationMethod.TORCH | SerializationMethod.PICKLE | SerializationMethod.DILL | SerializationMethod.JOBLIB:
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


def sandbox_load(model_file_path: str, method: SerializationMethod):
    """
    ⚠️ USE ONLY INSIDE CONTAINER ⚠️

    :param model_file_path: Model to load to monitor impact
    :param method: Serialization method to attempt to use
    """
    logger.info(f"Loading model via {method.value[0]}")
    match method.value[0]:
        # onnx requires additional steps to 'hack'
        case SerializationMethod.ONNX:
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
        case SerializationMethod.TORCH:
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
        case SerializationMethod.TORCH:
            import joblib
            joblib.load(model_file_path)

        case SerializationMethod.DILL:
            import dill
            with open(model_file_path, 'rb') as f:
                dill.load(f)

        case SerializationMethod.PICKLE:
            import pickle
            with open(model_file_path, 'rb') as f:
                pickle.load(f)

        case SerializationMethod.TORCH:
            import torch
            torch.load(model_file_path)

        # load models, but unsupported for custom payload loading
        case SerializationMethod.NUMPY:
            import numpy
            numpy.load(model_file_path)

        case SerializationMethod.TENSORFLOW:
            from tensorflow import keras
            keras.models.load_model(model_file_path)

        case SerializationMethod.SAFETENSORS:
            from safetensors.torch import load_file
            load_file(model_file_path)
    # report success
    logger.info(f"Loaded {model_file_path}")
