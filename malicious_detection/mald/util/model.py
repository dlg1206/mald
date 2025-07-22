import os
from concurrent.futures import ThreadPoolExecutor
from enum import Enum
from typing import List

import aiohttp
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
Testing methods rely on attempting to load the model, which could be a problem if the model is malicious
Be sure to use this in an ISOLATED environment ie container or vm to be safe
"""


def test_load_method(model_file_path: str, serialization_method: "SerializationMethod") -> bool:
    """
    Determine the file is serialized using the given serialization method

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :param serialization_method: Serialization method to attempt to use
    :return: True if serialized, false otherwise
    """
    timer = Timer()
    try:
        logger.debug_msg(f"Testing {serialization_method.value[0]} | {model_file_path}")
        serialization_method.value[1](model_file_path)
        logger.debug_msg(f"{serialization_method.value[0]} successful in {timer.format_time()} | {model_file_path}")
        return True
    except Exception as e:
        logger.debug_msg(f"{serialization_method.value[0]} failed in {timer.format_time()} | {e}")
        return False


"""
ADDING ADDITIONAL SERIALIZATION METHODS
=====
1. Create a new enum in the `SerializationMethod` class with its simple name
2. Add the method's serialization method
    - If additional loading steps are required, create a separate loading method like above
3. Add the method's serialization method as a one-liner string with the model file as 'model_file_path'
    - actual path will be provided when used
"""


def _load_tensorflow(model_file_path: str) -> None:
    """
    Load a tensorflow file

    :param model_file_path: Path to model to attempt to load
    """
    import tensorflow as tf
    tf.keras.models.load_model(model_file_path)


def _load_numpy(model_file_path: str) -> None:
    """
    Load a numpy file

    :param model_file_path: Path to model to attempt to load
    """
    import numpy as np
    np.load(model_file_path)


def _load_onnx(model_file_path: str) -> None:
    """
    Load an onnx file

    :param model_file_path: Path to model to attempt to load
    """
    import onnx
    onnx.load(model_file_path)


def _load_torchscript(model_file_path: str) -> None:
    """
    Load a torch script file

    :param model_file_path: Path to model to attempt to load
    """
    import torch
    torch.jit.load(model_file_path)


def _load_joblib(model_file_path: str) -> None:
    """
    Load a joblib file

    :param model_file_path: Path to model to attempt to load
    """
    import joblib
    joblib.load(model_file_path)


def _load_dill(model_file_path: str) -> None:
    """
    Load a dill file

    :param model_file_path: Path to model to attempt to load
    """
    import dill
    dill.load(model_file_path)


def _load_pickle(model_file_path: str) -> None:
    """
    Load a pickle file

    :param model_file_path: Path to model to attempt to load
    """
    import pickle
    with open(model_file_path, 'rb') as f:
        pickle.load(f)


def _load_torch(model_file_path: str) -> None:
    """
    Load a torch file

    :param model_file_path: Path to model to attempt to load
    """
    import torch
    torch.load(model_file_path, map_location=torch.device('cpu'))


class SerializationMethod(Enum):
    """
    Supported model serialization methods
    serialization method name, load method, load method as fstring
    """
    TENSORFLOW = "tensorflow", _load_tensorflow, 'import tensorflow; tensorflow.keras.models.load_model("{model_file_path}")'
    NUMPY = "numpy", _load_numpy, 'import numpy; numpy.load("{model_file_path}")'
    ONNX = "onnx", _load_onnx, 'import onnx; onnx.load("{model_file_path}")'
    TORCHSCRIPT = "torchscript", _load_torchscript, 'import torch; torch.jit.load("{model_file_path}")'
    JOBLIB = "joblib", _load_joblib, 'import joblib; joblib.load("{model_file_path}")'
    DILL = "dill", _load_dill, 'import dill; dill.load("{model_file_path}")'
    PICKLE = "pickle", _load_pickle, 'import pickle; f=open("{model_file_path}, "rb"); pickle.load(f); f.close();'
    TORCH = "torch", _load_torch, 'import torch; torch.load("{model_file_path}", map_location=torch.device("cpu"))'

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
        futures = {exe.submit(test_load_method, model_file_path, method): method for method in SerializationMethod}
        # add if hit
        for future in futures:
            if future.result():
                valid_methods.append(futures[future])
    logger.debug_msg(
        f"Tested {len(list(SerializationMethod))} different serialization methods in {timer.format_time()}")
    if valid_methods:
        return valid_methods
    # no matching serialization methods
    raise UnknownSerializationMethodError(model_file_path)


#
# MISC UTIL METHODS
#


async def download_model(model_url: str, download_directory: str, file_name: str = None) -> str:
    """
    Download a model from a url

    :param model_url: URL of model to download
    :param download_directory: Path to directory to download model to
    :param file_name: Optional name to rename file
    :raises ClientResponseError: Failed to download model
    :returns: Path to where model was downloaded
    """
    if file_name:
        download_path = f"{download_directory}/{file_name}"
    else:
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
                desc=f"Downloading {model_url}",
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
