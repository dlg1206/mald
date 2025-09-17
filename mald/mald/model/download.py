import aiohttp
from tqdm import tqdm

from util.logger import logger
from util.timer import Timer

"""
File: download.py

Description: Download models locally

@author Derek Garcia
"""

CHUNK_SIZE = 1024 * 1024  # 1 MB chunk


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
                dynamic_ncols=True,
                flush=True
            )
            # write to file
            with open(download_path, 'wb') as fd:
                async for chunk in response.content.iter_chunked(CHUNK_SIZE):
                    fd.write(chunk)
                    progress.update(len(chunk))
            progress.close()
    logger.debug_msg(f"Download {model_url} in {timer.format_time()}")
    return download_path
