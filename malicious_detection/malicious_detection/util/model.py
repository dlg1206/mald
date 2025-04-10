from enum import Enum

import aiohttp
from aiohttp import ClientResponseError

"""
File: download.py
Description: Download methods

@author Derek Garcia
"""

CHUNK_SIZE = 1024  # 1 KB chunk


class SerializationMethod(Enum):
    """
    Supported model serialization methods
    """
    TENSORFLOW = "tensorflow"
    NUMPY = "numpy"
    ONNIX = "onnx"
    TORCHSCRIPT = "TorchScript"
    JOBLIB = "joblib"
    DILL = "dill"
    PICKLE = "pickle"
    TORCH = "torch"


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
