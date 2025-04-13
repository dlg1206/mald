import os
import pickle
from concurrent.futures import ThreadPoolExecutor
from enum import Enum
from typing import List

import aiohttp
import dill
import joblib
import numpy as np
import onnx
import tensorflow as tf
import torch
from tqdm import tqdm

from util.logger import logger
from util.timer import Timer

"""
File: model.py
Description: Util methods for working with model binaries

@author Derek Garcia
"""

CHUNK_SIZE = 1024 * 1024  # 1 MB chunk


class UnknownSerializationMethodError(ValueError):
    """
    Attempt to serialize a model that is not recognized
    """

    def __init__(self, model_file_path: str):
        super().__init__(f"'{model_file_path}' uses an unsupported model serialization method")


#
# TESTING METHODS
#
"""
Testing methods rely on attempting to load the model, which could be a problem if the model is malcious
Be sure to use this in an ISOLATED environment ie container or vm to be safe
"""


def _is_tensorflow(model_file_path: str) -> bool:
    """
    Determine the file is serialized using tensorflow

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing tensorflow | {model_file_path}")
        tf.keras.models.load_model(model_file_path)
        logger.debug_msg(f"tensorflow successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"tensorflow failed in {timer.format_time()} | {e}")
        return False


def _is_numpy(model_file_path: str) -> bool:
    """
    Determine the file is serialized using numpy

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing numpy | {model_file_path}")
        np.load(model_file_path, allow_pickle=True)
        logger.debug_msg(f"numpy successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"numpy failed in {timer.format_time()} | {e}")
        return False


def _is_onnx(model_file_path: str) -> bool:
    """
    Determine the file is serialized using onnix

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing onnx | {model_file_path}")
        onnx.load(model_file_path)
        logger.debug_msg(f"onnx successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"onnx failed in {timer.format_time()} | {e}")
        return False


def _is_torchscript(model_file_path: str) -> bool:
    """
    Determine the file is serialized using torchscript

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing torchscript | {model_file_path}")
        torch.jit.load(model_file_path)
        logger.debug_msg(f"torchscript successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"torchscript failed in {timer.format_time()} | {e}")
        return False


def _is_joblib(model_file_path: str) -> bool:
    """
    Determine the file is serialized using joblib

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing joblib | {model_file_path}")
        joblib.load(model_file_path)
        logger.debug_msg(f"joblib successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"joblib failed in {timer.format_time()} | {e}")
        return False


def _is_dill(model_file_path: str) -> bool:
    """
    Determine the file is serialized using dill

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing dill | {model_file_path}")
        dill.load(model_file_path)
        logger.debug_msg(f"dill successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"dill failed in {timer.format_time()} | {e}")
        return False


def _is_pickle(model_file_path: str) -> bool:
    """
    Determine the file is serialized using pickle

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing pickle | {model_file_path}")
        with open(model_file_path, 'rb') as f:
            pickle.load(f)
        logger.debug_msg(f"pickle successful in {timer.format_time()} | {model_file_path}")
    except Exception as e:
        logger.debug_msg(f"pickle failed in {timer.format_time()} | {e}")
        return False


def _is_torch(model_file_path: str) -> bool:
    """
    Determine the file is serialized using torch

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing torch | {model_file_path}")
        torch.load(model_file_path)
        logger.debug_msg(f"torch successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"torch failed in {timer.format_time()} | {e}")
        return False


"""
ADDING ADDITIONAL SERIALIZATION METHODS
=====
1. Create test method similar to the methods above that take the file path as input
2. Create a new enum in the `SerializationMethod` class with BOTH a string name and testing method
    - String is need so tester can include
"""


class SerializationMethod(Enum):
    """
    Supported model serialization methods
    """
    TENSORFLOW = "tensorflow", _is_tensorflow
    NUMPY = "numpy", _is_numpy
    ONNX = "onnx", _is_onnx
    TORCHSCRIPT = "torchscript", _is_torchscript
    JOBLIB = "joblib", _is_joblib
    DILL = "dill", _is_dill
    PICKLE = "pickle", _is_pickle
    TORCH = "torch", _is_torch

    @classmethod
    def create(cls, serialization_method: str):
        """
        Create a SerializationMethod instance from a string

        :param serialization_method: Serialization method to attempt to create
        """
        sm = serialization_method.lower()
        for item in cls:
            if item.value[0].lower() == sm:
                return item
        raise ValueError(
            f"Invalid SerializationMethod: '{serialization_method}'. Valid options are: {', '.join(e.value[0] for e in cls)}")


def determine_serialization_methods(model_file_path: str) -> List[SerializationMethod]:
    """
    Determine the serialization methods of the given file
    todo - false positive serialization methods?

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :raises FileNotFoundError: If model file doesn't exist
    :raises UnknownSerializationMethodError: If unable to determine serialization of file
    :return: List of Serialization Methods of file
    """
    # ensure file exists
    if not os.path.exists(model_file_path):
        raise FileNotFoundError(model_file_path)
    timer = Timer()
    logger.info(f"Determining serialization method")
    logger.debug_msg(f"Testing {len(list(SerializationMethod))} different serialization methods")
    valid_methods = []
    with ThreadPoolExecutor(max_workers=os.cpu_count()) as exe:
        # test each serialization with the given file
        # futures is dict that maps future to input method enum
        futures = {exe.submit(method.value[1], model_file_path): method for method in SerializationMethod}
        # add if hit
        for future in futures:
            if future.result():
                valid_methods.append(futures[future])
    logger.debug_msg(
        f"Tested {len(list(SerializationMethod))} different serialization methods in {timer.format_time()}")
    if valid_methods:
        return valid_methods[:1]  # todo - just return one for now
    # no matching serialization methods
    raise UnknownSerializationMethodError(model_file_path)


#
# MISC UTIL METHODS
#


async def download_model(model_url: str, download_directory: str) -> str:
    """
    Download a model from a url

    :param model_url: URL of model to download
    :param download_directory: Path to directory to download model to
    :raises ClientResponseError: Failed to download model
    :returns: Path to where model was downloaded
    """
    download_path = f"{download_directory}/{model_url.split('/')[-1]}"
    logger.debug_msg(f"Downloading {model_url}")
    timer = Timer()
    async with aiohttp.ClientSession() as session:
        async with session.get(model_url) as response:
            response.raise_for_status()
            progress = tqdm(
                total=int(response.headers.get('Content-Length', 0)),
                unit_scale=True,
                unit_divisor=CHUNK_SIZE,
                desc="Downloading model",
                dynamic_ncols=True
            )
            # write to file
            with open(download_path, 'wb') as fd:
                async for chunk in response.content.iter_chunked(CHUNK_SIZE):
                    fd.write(chunk)
                    progress.update(len(chunk))
            progress.close()
    logger.debug_msg(f"Download {model_url} in {timer.format_time()}")
    return download_path
