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
OUT_DIR = "out"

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
    tasks = set()
    with open(hf_models_csv, 'r') as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for r in reader:
            parts = r[2].split('/')
            repo = '/'.join(parts[:-1])
            file = parts[-1]
            sm = SERIALIZATION_METHOD_MAP.get(r[3])
            tasks.add((sm, repo, r[0], file))
    return list(tasks)


async def main():
    load_dotenv()
    # init db
    db = SQLiteDatabase("repo.db", "ddl")
    # build tasks
    tasks = _parse_repos_csv()
    semaphore = Semaphore(os.getenv('MAX_CONCURRENT_REQUESTS', MAX_CONCURRENT_REQUESTS))
    mald_endpoint = f"http://{os.getenv('MALD_HOST', 'localhost')}:{os.getenv('MALD_PORT', 5000)}/api/v1"
    async with ClientSession() as session:
        # block until space for request
        # todo - is sequential
        while tasks:
            task = tasks.pop()
            async with semaphore:
                download_url = f"{HF_ENDPOINT}/{task[1]}/resolve/{task[2]}/{task[3]}"
                inserts = [('download_url', download_url),
                           ('repo', task[1]),
                           ('git_hash', task[2]),
                           ('file', task[3]),
                           ('serialization_method', task[0])]
                # download model
                async with session.post(f"{mald_endpoint}/download", json={"url": download_url}) as response:
                    try:
                        response.raise_for_status()
                        data = await response.json()
                        muid = data.get('model_uid', None)
                        # error if muid is not
                        if not muid:
                            logger.error_msg(f"{download_url} | Failed to get muid")
                            inserts += [('error_code', response.status),
                                        ('error_msg', json.dumps(data))]
                            db.insert(Table.REPO, inserts)
                            continue
                    except ClientError as e:
                        # else err and continue
                        logger.error_exp(e)
                        inserts += [('error_code', response.status), ('error_msg', json.dumps(await response.json()))]
                        db.insert(Table.REPO, inserts)
                        continue

                    # scan model
                    async with session.get(f"{mald_endpoint}/scan", params={"sm": task[0], "muid": muid}) as response:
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


def download_zips(out_dir: str = OUT_DIR) -> None:
    db = SQLiteDatabase("repo.db", "ddl")
    zips = db.select(Table.REPO, ['repo_id', 'download_url', 'result'])
    dctx = zstd.ZstdDecompressor()
    for z in logger.get_data_queue(zips, "Saving zip", "zip"):
        # skip null result
        if not z[2]:
            continue
        decompressed_data = dctx.decompress(z[2])
        with open(f"{out_dir}{os.sep}{z[0]}.zip", "wb") as f:
            f.write(decompressed_data)


if __name__ == '__main__':
    logger.set_log_level("DEBUG")
    asyncio.run(main())
    # download_zips()
