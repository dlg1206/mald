import asyncio
import csv
import json
import os
from asyncio import Semaphore
from typing import List, Tuple

import zstandard as zstd
from aiohttp import ClientSession, ClientError
from dotenv import load_dotenv

from repo_scan.logger import logger
from repo_scan.sqlite import SQLiteDatabase, Table

"""
File: scan.py
Description: 

@author Derek Garcia
"""
HF_MODELS_CSV = "repos.csv"
HF_ENDPOINT = "https://huggingface.co"

MAX_CONCURRENT_REQUESTS = 3  # ensure no mass download

SERIALIZATION_METHOD_MAP = {
    "torch.save": "torch",
    "safetensors": "torch",
    "ONNX": "onnx",
    "pickle": "pickle",
    "h5/hdf5": "tensorflow",
    "numpy": "numpy",
    "TorchScript": "torchscript",
    "joblib": "joblib"
}


def _parse_repos_csv(hf_models_csv: str = HF_MODELS_CSV) -> List[Tuple[str, str, str, str]]:
    tasks = []
    with open(hf_models_csv, 'r') as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for r in reader:
            parts = r[2].split('/')
            repo = '/'.join(parts[:-1])
            file = parts[-1]
            sm = SERIALIZATION_METHOD_MAP.get(r[3])
            tasks.append((sm, repo, r[0], file))
    return tasks


async def main():
    load_dotenv()
    # init db
    db = SQLiteDatabase("repo.db", "ddl")
    # build tasks
    tasks = _parse_repos_csv()[:5]
    semaphore = Semaphore(os.getenv('MAX_CONCURRENT_REQUESTS', MAX_CONCURRENT_REQUESTS))
    mald_endpoint = f"http://{os.getenv('MALD_HOST', 'localhost')}:{os.getenv('MALD_PORT', 5000)}/api/v1"
    async with ClientSession() as session:
        # block until space for request
        while tasks:
            task = tasks.pop()
            async with semaphore:
                "https://huggingface.co/ml6team/keyphrase-extraction-kbir-inspec/resolve/75baef776a9c6080987f53c3381cfbbdd9e83576/pytorch_model.bin"
                download_url = f"{HF_ENDPOINT}/{task[1]}/resolve/{task[2]}/{task[3]}"
                inserts = [('download_url', download_url),
                           ('repo', task[1]),
                           ('git_hash', task[2]),
                           ('file', task[3]),
                           ('serialization_method', task[0])]
                async with session.get(f"{mald_endpoint}/scan", params={"sm": task[0]},
                                       json={"url": download_url}) as response:
                    try:
                        response.raise_for_status()
                        zip_file_bytes = await response.read()
                    except ClientError as e:
                        if response.status == 503:
                            logger.warn(f"{download_url} | Server full, adding later")
                            tasks.append(task)
                            continue
                        # else err and continue
                        logger.error_exp(e)
                        inserts += [('error_code', response.status), ('error_msg', json.dumps(await response.json()))]
                        db.insert(Table.REPO, inserts)
                        continue
            # compress and save data
            cctx = zstd.ZstdCompressor()
            compressed_data = cctx.compress(zip_file_bytes)
            inserts.append(('result', compressed_data))
            db.insert(Table.REPO, inserts)
            logger.info(f"Completed {download_url}")


if __name__ == '__main__':
    logger.set_log_level("DEBUG")
    asyncio.run(main())
