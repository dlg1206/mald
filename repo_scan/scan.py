import asyncio
import csv
import io
import json
import os
from asyncio import Semaphore
from dataclasses import dataclass
from typing import List, Tuple

import zstandard as zstd
from aiohttp import ClientSession, ClientResponseError, ClientTimeout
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

load_dotenv()
MALD_ENDPOINT = f"http://{os.getenv('MALD_HOST', 'localhost')}:{os.getenv('MALD_PORT', 5000)}/api/v1"


@dataclass(frozen=True)
class ModelTask:
    serialization_method: str
    repo: str
    commit: str
    directory: str | None
    file: str

    def build_file_path(self) -> str:
        file_path = f"{HF_ENDPOINT}/{self.repo}/resolve/{self.commit}"
        # append dir if needed
        if self.directory:
            file_path += f"/{self.directory}"
        return f"{file_path}/{self.file}"

    def to_inserts(self) -> List[Tuple[str, str]]:
        return [('download_url', self.build_file_path()),
                ('repo', self.repo),
                ('git_commit', self.commit),
                ('directory', self.directory),
                ('file', self.file),
                ('serialization_method', self.serialization_method)]


class ModelDownloadError(Exception):
    def __init__(self, status: int, message: str, task: ModelTask) -> None:
        self.status = status
        self.message = message
        self.task = task


class ModelScanError(Exception):
    def __init__(self, status: int, message: str, task: ModelTask) -> None:
        self.status = status
        self.message = message
        self.task = task


def _parse_repos_csv(hf_models_csv: str = HF_MODELS_CSV) -> List[ModelTask]:
    tasks = set()
    with open(hf_models_csv, 'r') as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        # parse each model file
        for r in reader:
            parts = r[2].split('/')
            repo = '/'.join(parts[:2])
            file = parts[-1]
            if len(parts) > 3:
                directory = '/'.join(parts[2:-1])
            else:
                directory = None
            sm = SERIALIZATION_METHOD_MAP.get(r[3])
            tasks.add(ModelTask(sm, repo, r[0], directory, file))
    return list(tasks)


async def _process_model(session: ClientSession, semaphore: Semaphore, task: ModelTask) -> Tuple[
    ModelTask, bytes | None]:
    # block until enough space
    async with semaphore:
        # download model
        download_url = task.build_file_path()
        logger.info(f"Processing {download_url}")
        async with session.post(f"{MALD_ENDPOINT}/download", json={"url": download_url}) as response:
            try:
                response.raise_for_status()
                data = await response.json()
                muid = data.get('model_uid', None)
                # error if muid is none
                if not muid:
                    raise ModelDownloadError(response.status, data, task)
            except ClientResponseError:
                # Hold onto the semaphore if cache is full
                if response.status == 503:
                    logger.warn(f"Server full, adding later | {download_url}")
                    await asyncio.sleep(30)
                raise ModelDownloadError(response.status, await response.json(), task)
    # scan model
    async with session.get(f"{MALD_ENDPOINT}/scan", params={"sm": task.serialization_method, "muid": muid}) as response:
        try:
            response.raise_for_status()
            csv_byte_stream = await response.read()
        except ClientResponseError:
            raise ModelScanError(response.status, await response.json(), task)

    # If no data in csv return None
    text_stream = io.StringIO(csv_byte_stream.decode("utf-8"))
    if len(list(csv.reader(text_stream))) <= 1:
        return task, None

    # else compress data and return
    return task, zstd.ZstdCompressor().compress(csv_byte_stream)


async def _process_model_tasks(db: SQLiteDatabase, semaphore: Semaphore, model_tasks: List[ModelTask]) -> List[
    ModelTask]:
    retry_tasks = []
    # todo - no timeout is not ideal, but needs to be here how the api is set up
    async with ClientSession(timeout=ClientTimeout(total=None)) as session:
        # pack tasks
        futures = [_process_model(session, semaphore, t) for t in model_tasks]
        for future in asyncio.as_completed(futures):
            try:
                # get results
                task, scan_results = await future
                download_url = task.build_file_path()
                inserts = task.to_inserts()
                # add results if any
                if scan_results:
                    inserts += [('result', scan_results)]
                    logger.info(f"Completed | {download_url}")
                else:
                    logger.warn(f"Completed with no results | {download_url}")
                # insert into db
                db.insert(Table.REPO, inserts)

            except ModelDownloadError as e:
                # if server busy, re add to queue to try again later
                if e.status == 503:
                    retry_tasks.append(e.task)
                    continue
                # else save error
                logger.error_msg(f"Failed to download {e.task.build_file_path()}", e)
                inserts = e.task.to_inserts() + [('error_code', e.status), ('error_msg', json.dumps(e.message))]
                db.insert(Table.REPO, inserts)
            except ModelScanError as e:
                # save error
                logger.error_msg(f"Failed to scan {e.task.build_file_path()}", e)
                inserts = e.task.to_inserts() + [('error_code', e.status), ('error_msg', json.dumps(e.message))]
                db.insert(Table.REPO, inserts)
        return retry_tasks


async def main():
    load_dotenv()
    # init db
    db = SQLiteDatabase("repo.db", "ddl")
    semaphore = Semaphore(int(os.getenv('MAX_CONCURRENT_REQUESTS', MAX_CONCURRENT_REQUESTS)))
    model_tasks = _parse_repos_csv()
    while model_tasks:
        logger.info(f"Processing {len(model_tasks)} tasks")
        model_tasks = await _process_model_tasks(db, semaphore, model_tasks)
        if model_tasks:
            logger.info(f"Retrying {len(model_tasks)} tasks after short delay...")
            await asyncio.sleep(5)  # basic fixed delay; can be exponential


def download_csvs(out_dir: str = OUT_DIR) -> None:
    db = SQLiteDatabase("repo.db", "ddl")
    zips = db.select(Table.REPO, ['repo_id', 'repo', 'file', 'result'])
    dctx = zstd.ZstdDecompressor()
    for row in logger.get_data_queue(zips, "Saving csv", "zip"):
        # skip null result
        if not row[3]:
            continue
        decompressed_csv = dctx.decompress(row[3])
        safe_repo = row[1].replace('/', '-')
        csv_name = f"{row[0]}__{safe_repo}__{row[2]}.csv"
        with open(f"{out_dir}{os.sep}{csv_name}", "wb") as f:
            f.write(decompressed_csv)
            logger.info(f"Saved '{csv_name}'")


if __name__ == '__main__':
    logger.set_log_level("DEBUG")
    asyncio.run(main())
    # download_csvs()
