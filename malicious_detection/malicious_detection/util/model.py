import os
import pickle
from concurrent.futures import ThreadPoolExecutor
from enum import Enum

import aiohttp
import dill
import joblib
import numpy as np
import onnx
import tensorflow as tf
import torch

"""
File: model.py
Description: Util methods for working with model binaries

@author Derek Garcia
"""

CHUNK_SIZE = 1024  # 1 KB chunk


class UnknownSerializationMethodError(ValueError):
    """
    Attempt to serialize a model that is not recognized
    """

    def __init__(self, file_path: str):
        super().__init__(f"'{file_path}' uses an unsupported model serialization method")


#
# TESTING METHODS
#
"""
Testing methods rely on attempting to load the model, which could be a problem if the model is malcious
Be sure to use this in an ISOLATED environment ie container or vm to be safe
"""


def _is_tensorflow(file_path: str) -> bool:
    """
    Determine the file is serialized using tensorflow

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        tf.saved_model.load(file_path)
        return True
    except Exception:
        return False


def _is_numpy(file_path: str) -> bool:
    """
    Determine the file is serialized using numpy

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        np.load(file_path, allow_pickle=True)
        return True
    except Exception:
        return False


def _is_onnx(file_path: str) -> bool:
    """
    Determine the file is serialized using onnix

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        onnx.load(file_path)
        return True
    except Exception:
        return False


def _is_torchscript(file_path: str) -> bool:
    """
    Determine the file is serialized using torchscript

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        torch.jit.load(file_path)
        return True
    except Exception:
        return False


def _is_joblib(file_path: str) -> bool:
    """
    Determine the file is serialized using joblib

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        joblib.load(file_path)
        return True
    except Exception:
        return False


def _is_dill(file_path: str) -> bool:
    """
    Determine the file is serialized using dill

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        dill.load(file_path)
        return True
    except Exception:
        return False


def _is_pickle(file_path: str) -> bool:
    """
    Determine the file is serialized using pickle

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        with open(file_path, 'rb') as f:
            pickle.load(f)
    except Exception:
        return False


def _is_torch(file_path: str) -> bool:
    """
    Determine the file is serialized using torch

    :param file_path: Path to model to attempt to determine the serialization model of
    :return: True if serialized, false otherwise
    """
    try:
        torch.load(file_path)
        return True
    except Exception:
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


def determine_serialization_method(file_path: str) -> SerializationMethod:
    """
    Determine the serialization method of the given file

    :param file_path: Path to model to attempt to determine the serialization model of
    :raises UnknownSerializationMethodError: If unable to determine serialization of file
    :return: Serialization Method of file
    """
    with ThreadPoolExecutor(max_workers=os.cpu_count()) as exe:
        # test each serialization with the given file
        # futures is dict that maps future to input method enum
        print("Testing methods")
        futures = {exe.submit(method.value[1], file_path): method for method in SerializationMethod}

        # immediate return if find hit
        for future in futures:
            if future.result():
                return futures[future]

    # no matching serialization methods
    raise UnknownSerializationMethodError(file_path)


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
    async with aiohttp.ClientSession() as session:
        async with session.get(model_url) as response:
            response.raise_for_status()
            # write to file
            with open(download_path, 'wb') as fd:
                async for chunk in response.content.iter_chunked(CHUNK_SIZE):
                    fd.write(chunk)
    return download_path
