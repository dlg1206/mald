import json
import os
import struct
from enum import Enum
from tempfile import TemporaryDirectory
from typing import BinaryIO
from zipfile import ZipFile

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
NUMPY_MAGIC = b'\x93NUMPY'
H5_MAGIC = b'\x89HDF'
ZIP_MAGIC = b'PK\x03\x04'  # pytorch same as zip
PICKLE_MAGIC = b'\x80'
DILL_SIG = b'dill._dill\x94\x8c'
JOBLIB_SIG = "joblib"


class UnknownSerializationMethodError(ValueError):
    """
    Attempt to serialize a model that is not recognized
    """

    def __init__(self, model_file_path: str):
        super().__init__(f"'{model_file_path}' uses an unsupported model serialization method")


class SerializationMethod(Enum):
    """
    Supported model serialization methods
    serialization method name, load method, load method as fstring
    """
    TENSORFLOW = "tensorflow", 'from tensorflow import keras; keras.models.load_model("{model_file_path}")'
    NUMPY = "numpy", 'import numpy; numpy.load("{model_file_path}")'
    ONNX = "onnx", 'import onnx; onnx.load("{model_file_path}")'
    TORCHSCRIPT = "torchscript", 'from torch import jit; jit.load("{model_file_path}")'
    JOBLIB = "joblib", 'import joblib; joblib.load("{model_file_path}")'
    DILL = "dill", 'import dill; f=open("{model_file_path}", "rb"); dill.load(f); f.close();'
    PICKLE = "pickle", 'import pickle; f=open("{model_file_path}", "rb"); pickle.load(f); f.close();'
    TORCH = "torch", 'import torch; torch.load("{model_file_path}", map_location=torch.device("cpu"))'
    SAFETENSORS = "safetensors", 'from safetensors.torch import load_file; load_file("{model_file_path}")'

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


def _peek_bytes(file: BinaryIO, n_bytes: int) -> bytes:
    """
    Peek the N bytes from a point in a given file

    :param file: File to peek
    :param n_bytes: Number of bytes to peek
    :return: Peeked bytes
    """
    pos = file.tell()
    peek_bytes = file.read(n_bytes)
    file.seek(pos)
    return peek_bytes


def _file_contains_sequence(file: BinaryIO, sequence: bytes) -> bool:
    """
    Check if file contains byte sequence

    :param file: File to search for sequence in
    :param sequence: Sequence to search for
    :return: True if present, false otherwise
    """
    chunk_size = 4096  # read in chunks to handle large files
    seq_len = len(sequence)
    pos = file.tell()
    buffer = b''
    while True:
        chunk = file.read(chunk_size)
        if not chunk:
            break
        buffer += chunk
        if sequence in buffer:
            file.seek(pos)
            return True
        # keep only last (seq_len-1) bytes in buffer in case sequence spans chunks
        buffer = buffer[-(seq_len - 1):]
    file.seek(pos)
    return False


def _test_safe_tensors(file: BinaryIO) -> bool:
    """
    Attempt to validate safe tensors

    :param file: File to attempt to load
    :return: true if success, false otherwise
    """
    pos = file.tell()
    try:
        # Read the first 8 bytes
        header = file.read(8)
        if len(header) != 8:
            return False

        # Unpack the 64-bit unsigned integer
        (n,) = struct.unpack('<Q', header)

        # Read the next `n` bytes
        json_bytes = file.read(n)
        if len(json_bytes) != n:
            return False

        # Try to parse the JSON
        json.loads(json_bytes.decode('utf-8'))
        return True

    except Exception as e:
        return False
    finally:
        # reset
        file.seek(pos)


def _test_is_torchscript(model_dir: str) -> bool:
    """
    Check if this model is torchscript

    :param model_dir: Directory with model files
    :return: True if torchscript, false otherwise
    """

    # Check if "code/__torch__" exists
    for root, _, files in os.walk(model_dir):
        for fname in files:
            file_path = os.path.join(root, fname)
            # check if 'constants.pkl' exists
            if os.path.isfile(file_path) and fname == "constants.pkl":
                return True
            # Check if __torch__ dir exists inside this directory
            if fname == "__torch__":
                return True

    return False


def _test_is_pytorch_numpy(model_dir: str) -> bool:
    """
    Check if this model is torchscript numpy

    :param model_dir: Directory with model files
    :return: True if find numpy file, false otherwise
    """
    magic_len = len(NUMPY_MAGIC)
    for root, _, files in os.walk(model_dir):
        for fname in files:
            file_path = os.path.join(root, fname)
            try:
                # test file
                with open(file_path, 'rb') as f:
                    header = f.read(magic_len)
                    if header == NUMPY_MAGIC:
                        return True
            except Exception:
                # Ignore unreadable files
                pass
    # no hits
    return False


def _test_zip_header(model_file_path: str) -> SerializationMethod:
    """
    Extract model zip and test for serialization methods

    :param model_file_path: Original model file path
    :return: serialization method
    """
    with TemporaryDirectory() as temp_dir:
        with ZipFile(model_file_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)

        # test for torchscript
        if _test_is_torchscript(temp_dir):
            return SerializationMethod.TORCHSCRIPT

        # test for numpy
        if _test_is_pytorch_numpy(temp_dir):
            return SerializationMethod.NUMPY

    # default is torch
    return SerializationMethod.TORCH


def _test_load_onnx(model_file_path: str) -> bool:
    """
    Load an onnx file

    :param model_file_path: Path to model to attempt to load
    :param True if success, false otherwise
    """
    try:
        import onnx
        onnx.load(model_file_path)
        return True
    except Exception as e:
        return False


def determine_serialization_method(model_file_path: str) -> SerializationMethod:
    """
    Determine the serialization methods of the given file

    :param model_file_path: Path to model to attempt to determine the serialization model of
    :raises FileNotFoundError: If model file doesn't exist
    :raises UnknownSerializationMethodError: If unable to determine serialization of file
    :return: List of Serialization Methods of file
    """
    # ensure file exists
    if not os.path.exists(model_file_path):
        raise FileNotFoundError(model_file_path)

    # check magic bytes as described by the 'A Large-Scale Exploit Instrumentation Study of
    # AI/ML Supply Chain Attacks in Hugging Face Models' paper
    with open(model_file_path, 'rb') as f:
        # check if numpy
        if _peek_bytes(f, 6).startswith(NUMPY_MAGIC):
            return SerializationMethod.NUMPY

        # check if H5/HDF
        start_bytes = _peek_bytes(f, 4)
        if start_bytes.startswith(H5_MAGIC):
            return SerializationMethod.TENSORFLOW

        # check if torchscript or numpy
        if start_bytes.startswith(ZIP_MAGIC):
            return _test_zip_header(model_file_path)

        # check if safe tensors
        if _test_safe_tensors(f):
            return SerializationMethod.SAFETENSORS

        # check if pickle
        if _peek_bytes(f, 1).startswith(PICKLE_MAGIC):
            # check if dill
            if _file_contains_sequence(f, DILL_SIG):
                return SerializationMethod.DILL
            # check if joblib
            if _file_contains_sequence(f, JOBLIB_SIG.encode('utf-8')):
                return SerializationMethod.JOBLIB
            # else default to pickle
            return SerializationMethod.PICKLE

    # check if onnx - not in paper
    if _test_load_onnx(model_file_path):
        return SerializationMethod.ONNX

    # unable to ID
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
