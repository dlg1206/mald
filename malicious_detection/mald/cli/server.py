import asyncio
import hashlib
import os
import shutil
import tempfile
from datetime import datetime
from io import BytesIO
from typing import Literal
from zipfile import ZipFile

import requests
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS

from nd.model_tracer import StraceCommand
from nd.parse_tracer import parse_for_unsafe_commands
from util.logger import logger
from util.model import download_model, determine_serialization_methods, SerializationMethod

"""
File: server.py

Description: Flask API server for hosting the malicious detection as a service

@author Derek Garcia
"""

API_VERSION = "/api/v1"
DEFAULT_FLASK_HOST = os.getenv('HOST', "localhost")
DEFAULT_FLASK_PORT = os.getenv('PORT', 5000)

DEFAULT_CACHE_SIZE = os.getenv('CACHE_SIZE', 5)


class ExceedsCacheLimitError(MemoryError):
    """
    Attempt to save item that exceeds alloted space
    """

    def __init__(self, exceeds_by: float):
        super().__init__(f"Data exceeds allocated cache by {exceeds_by:.2f} GB")
        self.exceeds_by = exceeds_by


class ReservedCacheFullError(MemoryError):
    """
    All space is reserved but not available to delete, cannot download anymore to cache
    """

    def __init__(self):
        super().__init__("Reserved cache is full, try again later")


class CacheManager:
    def __init__(self, max_size: float = DEFAULT_CACHE_SIZE):
        """
        Initialize the cache manager

        :param max_size: Max size of cache in GB (Default: 5)
        """
        self._root_cache_dir = None
        self._index = dict()
        self._cache_buffer_size = 0
        self._current_size = 0
        self._max_size = max_size

    def _init_model_cache(self, model_uid: str, size: float) -> None:
        """
        Reserve space for a new model

        :param model_uid: Model UID to save space for
        :param size: Size in GB to reserve space for
        """
        logger.debug_msg(f"Adding new model '{model_uid}' to index")
        self._cache_buffer_size += size
        self._index[model_uid] = {
            'cache_dir': tempfile.TemporaryDirectory(prefix=f"{model_uid}-", dir=self._root_cache_dir),
            'last_accessed': None,  # model has never been accessed
            'in_use': False,  # model is not in use yet
            'on_device': False  # model is not on device yet
        }
        logger.debug_msg(
            f"{model_uid} | Reserved {size:.2f} GB in buffer, buffer is {(self._cache_buffer_size / self._max_size) * 100:.2f}% full")

    def _free_reserved_model_cache(self, model_uid: str, size: float, is_success: bool = True) -> None:
        """
        Free space reserved in the buffer

        :param model_uid: Model UID to save space for
        :param size: Size in GB to reserve space for
        :param is_success: Successfully installed on device (default: True)
        """
        self._index[model_uid]['on_device'] = is_success  # indicate successful
        self._cache_buffer_size -= size
        logger.debug_msg(
            f"Freed {size:.2f} GB in buffer, buffer is {(self._cache_buffer_size / self._max_size) * 100:.2f}% full")

    def _get_model_cache_dir(self, model_uid: str) -> str:
        """
        Get the directory this model and all related files are stored in

        :param model_uid: Model UID to update the time of
        :return: Path to model working dir
        """
        self._index[model_uid]['last_accessed'] = datetime.now()
        return self._index[model_uid]['cache_dir'].name

    def _get_cache_size(self) -> float:
        """
        Calculate space in cache in GB

        :returns: Current size of cache in GB
        """
        total = 0
        for dirpath, _, filenames in os.walk(self._root_cache_dir):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if os.path.isfile(fp):
                    total += os.path.getsize(fp)
        return total / (1024 ** 3)  # Convert bytes to GB

    def _cache_has_space(self, block_size: float) -> bool:
        """
        Check if space in the cache to save data

        :param block_size: Size of data in GB to save
        :raises ExceedsCacheLimitError: If attempt to save file greater than the allocated cache space
        :returns: True if space, false otherwise
        """
        # item exceeds empty cache
        if block_size > self._max_size:
            raise ExceedsCacheLimitError(block_size - self._max_size)
        # ensure space in device and in buffer
        return self._get_cache_size() + self._cache_buffer_size + block_size < self._max_size

    def _ensure_cache_space(self, block_size: float) -> None:
        """
        Ensure space in cache to for data

        :param block_size: Size of data in GB to save
        """
        # constantly evict until enough space
        while not self._cache_has_space(block_size):
            self.evict()

    def evict(self, model_uid: str = None) -> None:
        """
        Remove the least recently used model and related files from the cache

        :param model_uid: Optional Model UID to delete, default LRU
        """
        if model_uid:
            muid = model_uid
        else:
            # there are no models on device that can be evicted
            if not any(entry.get('on_device') for entry in self._index.values()):
                raise ReservedCacheFullError()
            # else get models on device, not in use, and have been used at least once
            evict_candidates = [m for m in self._index.keys() if
                                self._index[m]['on_device'] and
                                not self._index[m]['in_use'] and
                                self._index[m]['last_accessed']]
            # all models busy
            if not evict_candidates:
                raise ReservedCacheFullError()
            # else get lru muid
            muid = min(evict_candidates, key=lambda k: self._index[k]['last_accessed'])
        # evict model
        before_size = self._get_cache_size()
        self._index[muid]['cache_dir'].cleanup()
        self._current_size = self._get_cache_size()  # update the new size
        self._index.pop(muid, None)  # remove from index
        logger.debug_msg(f"Removed model '{muid}' from cache, freed {before_size - self._current_size:.2f} GB of space")
        logger.debug_msg(f"Cache is {(self._current_size / self._max_size) * 100:.2f}% full")

    def cache_download_model(self, model_url: str) -> str:
        """
        Cache a model from a url

        :param model_url: URL to download model from
        :return: UID of model
        """
        logger.debug_msg(f"Caching model from '{model_url}'")
        # ensure space in cache
        response = requests.head(model_url, allow_redirects=True)
        content_length = int(response.headers.get('content-length', 0))
        if not content_length:
            logger.warn(f"No content length | {model_url}")
        # convert to gb
        size_bytes_gb = content_length / (1024 ** 3)
        self._ensure_cache_space(size_bytes_gb)  # convert to gb
        self._current_size += size_bytes_gb  # reserve space
        # save model
        model_uid = _generate_uid(model_url)
        self._init_model_cache(model_uid, size_bytes_gb)
        try:
            model_cache_path = asyncio.run(download_model(model_url, self._get_model_cache_dir(model_uid), model_uid))
            self._free_reserved_model_cache(model_uid, size_bytes_gb)
        except Exception as e:
            # evict on failure
            logger.warn("Failed to download model")
            self._free_reserved_model_cache(model_uid, size_bytes_gb, False)
            self.evict(model_uid)
            raise e
        logger.debug_msg(f"Model cached to '{model_cache_path}'")
        logger.debug_msg(f"Cache is {(self._get_cache_size() / self._max_size) * 100:.2f}% full")
        return model_uid

    def cache_upload_model(self, model_file_data: bytes) -> str:
        """
        Cache a model from a file upload

        :param model_file_data: Raw bytestream data of model
        :return: UID of model
        """
        logger.debug_msg(f"Caching model via file upload")
        # ensure space in cache
        size_bytes_gb = len(model_file_data) / (1024 ** 3)  # convert to gb
        self._ensure_cache_space(size_bytes_gb)
        self._current_size += size_bytes_gb  # reserve space
        # save model
        model_uid = _generate_uid(model_file_data)
        self._init_model_cache(model_uid, size_bytes_gb)
        model_cache_path = self.get_model_file_path(model_uid)
        try:
            # save file
            with open(model_cache_path, 'wb') as f:
                f.write(model_file_data)
            self._free_reserved_model_cache(model_uid, size_bytes_gb)
        except Exception as e:
            # evict on failure
            logger.warn("Failed to download model")
            self._free_reserved_model_cache(model_uid, size_bytes_gb, False)
            self.evict(model_uid)
            raise e
        logger.debug_msg(f"Model cached to '{model_cache_path}'")
        logger.debug_msg(f"Cache is {(self._get_cache_size() / self._max_size) * 100:.2f}% full")
        return model_uid

    def cache_scan(self, model_uid: str, serialization_method: str, use_cache: bool = True) -> str:
        """
        Cache a model scan for suspicious commands

        :param model_uid: UID of model to scan
        :param serialization_method: Serialization method to load model with
        :param use_cache: Use cached values if available (Default: True)
        :returns: Path to scan results csv
        """
        # mock 'with' block
        try:
            self._index[model_uid]['in_use'] = True
            # If using cache and file is saved, return path
            scan_result_path = self.get_model_result_file_path(model_uid, serialization_method, 'scan')
            if use_cache and os.path.exists(scan_result_path):
                logger.debug_msg(f"Using cached scan result '{scan_result_path}'")
                return scan_result_path

            # If not using cache or no cache available, generate strace dump
            strace_dump_path = self.get_model_result_file_path(model_uid, serialization_method, 'strace-dump')
            if not (use_cache and os.path.exists(strace_dump_path)):
                method = SerializationMethod.create(serialization_method)
                string_loader = method.value[2].format(model_file_path=self.get_model_file_path(model_uid))
                StraceCommand(strace_dump_path).execute(self.get_model_file_path(model_uid), string_loader)
            else:
                logger.debug_msg(f"Using cached strace dump '{strace_dump_path}'")

            # parse strace dump for suspicious commands
            strace_dump_csv_path = self.get_model_result_file_path(model_uid, serialization_method, 'strace-csv')
            unsafe_commands_df = parse_for_unsafe_commands(strace_dump_path, strace_dump_csv_path)
            unsafe_commands_df.to_csv(scan_result_path, index=False)
            return scan_result_path
        finally:
            self._index[model_uid]['in_use'] = False

    def get_model_file_path(self, model_uid: str) -> str:
        """
        Get model file path from model uid

        :param model_uid: UID of model to get
        :return: Path to model file
        """
        return f"{self._get_model_cache_dir(model_uid)}/{model_uid}"

    def get_model_result_file_path(self, model_uid: str, serialization_method: str,
                                   result: Literal['scan', 'strace-dump', 'strace-csv']) -> str:
        """
        Get the path to a resulting file of an operation

        :param model_uid: UID of model to get
        :param serialization_method: Serialization method used during the operation
        :param result: Result file to get (scan, strace-dump, strace)
        :return: Path to model file result
        """
        file_id = f"{model_uid}-{serialization_method}"
        model_cache_dir = self._get_model_cache_dir(model_uid)
        match result:
            case 'strace-dump':
                return f"{model_cache_dir}/{file_id}.dump"
            case 'strace-csv':
                return f"{model_cache_dir}/{file_id}.csv"
        # default scan
        return f"{model_cache_dir}/{file_id}.csv"

    @property
    def index(self):
        return self._index

    def __enter__(self):
        """
        Create a new root temporary directory to cache data
        """
        self._root_cache_dir = tempfile.mkdtemp(prefix='mald-')
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """
        Delete the cache directory
        """
        if self._root_cache_dir:
            shutil.rmtree(self._root_cache_dir)


class MaldAPIServer:
    def __init__(self, cache_manager: CacheManager,
                 host: str = DEFAULT_FLASK_HOST, port: int = DEFAULT_FLASK_PORT,
                 debug: bool = False):
        """
        Create a new Flask API Server for mald cli

        :param cache_manager: Cache manager instance to cache model data
        :param host: Host of flask server (Default: localhost)
        :param port: Port of flask server (Default: 5000)
        :param debug: Enable debug mode (Default: False)
        """
        self._cache_manager = cache_manager
        # flask setup
        self._app = Flask(__name__)
        CORS(self._app)
        # flask config
        self._host = host
        self._port = port
        self._debug = debug
        self._setup_routes()  # create endpoints

    def _setup_routes(self):
        """
        Setup all API endpoints
        """

        @self._app.route(f"{API_VERSION}/download", methods=['POST'])
        def download():
            """
            Download model from a URL
            todo - return status?

            Body Params
                application/json
                url: URL to download model from
            Return codes
                201: Success, return UID of model
                400: URL missing from body
                500: Failed to download model
            """
            logger.debug_msg(f"{request.remote_addr} | {API_VERSION}/download | {request.get_json()}")
            data = request.get_json(silent=True)
            # ensure url is there
            if not data or 'url' not in data:
                return jsonify({'error_msg': "'url' not found in request body"}), 400
            # attempt to download model
            try:
                model_uid = self._cache_manager.cache_download_model(data['url'])
            except ReservedCacheFullError as e:
                logger.warn(f"{data['url']} | {str(e)}", e)
                return jsonify({'error_msg': str(e)}), 503
            except ExceedsCacheLimitError as e:
                logger.warn(f"{data['url']} | {str(e)}", e)
                return jsonify({'error_msg': str(e)}), 507
            except Exception as e:
                logger.error_exp(e)
                return jsonify({'error_msg': str(e)}), 500
            # successfully downloaded model
            return jsonify({'model_uid': model_uid}), 201

        @self._app.route(f"{API_VERSION}/upload", methods=['POST'])
        def upload():
            """
            Save an uploaded file to cache
            todo - return status?

            Body Params
                application/octet-stream
                file body with model file
            Return codes
                201: Success, return UID of model
                400: File missing from body
                500: Failed to download model
            """
            logger.debug_msg(f"{request.remote_addr} | {API_VERSION}/upload")
            # attempt to cache model
            try:
                model_uid = self._cache_manager.cache_upload_model(request.data)
            except ReservedCacheFullError as e:
                logger.warn(e)
                return jsonify({'error_msg': str(e)}), 503
            except ExceedsCacheLimitError as e:
                logger.warn(e)
                return jsonify({'error_msg': str(e)}), 507
            except Exception as e:
                logger.error_exp(e)
                return jsonify({'error_msg': str(e)}), 500
            # successfully downloaded model
            return jsonify({'model_uid': model_uid}), 201

        @self._app.route(f"{API_VERSION}/identify", methods=['GET'])
        def identify():
            """
            Identify the types of valid serialization types for a given model
            todo - return status?
            Request Params
                muid: UID of cached model to use
            Return codes
                200: Success, return list of valid serialization methods
                400: Missing muid param
                404: muid is not found
            """
            logger.debug_msg(f"{request.remote_addr} | {API_VERSION}/identify")
            muid = request.args.get('muid')
            # ensure muid present
            if not muid:
                return jsonify({'error_msg': "Missing 'muid' argument"}), 400
            # check muid available
            if muid not in self._cache_manager.index:
                return jsonify({'error_msg': f"muid '{muid}' not found"}), 404
            try:
                method_names = [m.value[0] for m
                                in determine_serialization_methods(self._cache_manager.get_model_file_path(muid))]
                return jsonify({"serialized_methods": method_names})
            except Exception as e:
                return jsonify({'error_msg': str(e)}), 500

        @self._app.route(f"{API_VERSION}/scan", methods=['GET'])
        def scan():
            """
            Identify the types of valid serialization types for a given model
            todo - return status?
            URL Params
                sm: Serialization Method - optional
            Body Params
                application/octet-stream
                file body with model file
                OR
                application/json
                url: URL to download model from
            Return codes
                200: Success, return zip file of all resulting scans
                400: Unsupported header or missing required data
                404: muid is not found
            """
            # ensure model is available to use
            logger.debug_msg(f"{request.remote_addr} | {API_VERSION}/scan")
            # get model muid if provided
            if request.args.get('muid'):
                muid = request.args.get('muid')
            else:
                match request.headers.get('Content-Type'):
                    case 'application/json':
                        data = request.get_json(silent=True)
                        if not data or 'url' not in data:
                            return jsonify({'error_msg': "'url' not found in request body"}), 400
                        muid = _generate_uid(data['url'])

                        # Cache miss: download model
                        if muid not in self._cache_manager.index:
                            r = requests.post(
                                f"http://{self._host}:{self._port}/{API_VERSION}/download",
                                json=data
                            )
                            if r.status_code == 201:
                                muid = r.json().get('model_uid')
                            else:
                                return jsonify({'error_msg': 'Failed to fetch model'}), 500

                    case 'application/octet-stream':
                        raw_data = request.data
                        if not raw_data:
                            return jsonify({'error_msg': 'Empty binary body'}), 400

                        muid = _generate_uid(raw_data)

                        # Cache miss: upload model
                        if muid not in self._cache_manager.index:
                            r = requests.post(
                                f"http://{self._host}:{self._port}/{API_VERSION}/upload",
                                headers={'Content-Type': 'application/octet-stream'},
                                data=raw_data
                            )
                            if r.status_code == 201:
                                muid = r.json().get('model_uid')
                            else:
                                return jsonify({'error_msg': 'Failed to upload model'}), 500

                    case _:
                        return jsonify({
                            'error_msg': "Invalid content type, must be 'application/json' or 'application/octet-stream'"
                        }), 400

            # brute force serialization method if one is not provided
            if request.args.get('sm'):
                methods = [request.args.get('sm')]
            else:
                # Get serialization methods
                r = requests.get(f"http://{self._host}:{self._port}/{API_VERSION}/identify?muid={muid}")
                if r.status_code != 200:
                    return jsonify({'error_msg': 'No supported serialization methods'}), 400
                methods = r.json().get('serialized_methods', [])
                if not methods:
                    return jsonify({'error_msg': 'No valid serialization methods found'}), 400
                methods = r.json()['serialized_methods']
            try:
                # perform actual scans
                result_files = [self._cache_manager.cache_scan(muid, m) for m in methods]

                # return csv if sm provided
                if request.args.get('sm'):
                    return send_file(
                        result_files[0],
                        mimetype="text/csv",
                        as_attachment=True,
                        download_name=os.path.basename(result_files[0])
                    ), 200

                # else compress results as zip
                memory_file = BytesIO()
                with ZipFile(memory_file, 'w') as zf:
                    for file_path in result_files:
                        zf.write(file_path, arcname=file_path.split(os.sep)[-1])
                memory_file.seek(0)

                # return zipped contents
                return send_file(
                    memory_file,
                    mimetype='application/zip',
                    as_attachment=True,
                    download_name=f"{muid}_scan_results.zip"
                ), 200
            except Exception as e:
                return jsonify({'error_msg': str(e)}), 500

        @self._app.route(f"{API_VERSION}/cache", methods=['DELETE'])
        def delete_from_cache():
            """
            Delete model and related files from cache

            Request Params
                muid: UID of cached model to use
            Return codes
                204: Success, model was deleted
                400: Missing muid param
                404: muid is not found
            """
            logger.debug_msg(f"{request.remote_addr} | {API_VERSION}/cache")
            muid = request.args.get('muid')
            # ensure muid present
            if not muid:
                return jsonify({'error_msg': "Missing 'muid' argument"}), 400
            # check muid available
            if muid not in self._cache_manager.index:
                return jsonify({'error_msg': f"muid '{muid}' not found"}), 404
            try:
                self._cache_manager.evict(muid)
                return '', 204
            except Exception as e:
                return jsonify({'error_msg': str(e)}), 500

        @self._app.errorhandler(404)
        def not_found_error(e):
            return jsonify({'error_msg': 'Resource not found'}), 404

    def run(self):
        """
        Launch the Flask application
        """
        # no reload so no 2 cache directories
        self._app.run(host=self._host, port=self._port, debug=self._debug, use_reloader=False)

    @property
    def app(self):
        return self._app


def _generate_uid(uri: str | bytes) -> str:
    """
    Generate a five character uid from a hash of the given uri

    :param uri: URI of the resource
    :return: uid hash string
    """
    if isinstance(uri, str):
        encoding = uri.encode('utf-8')
    else:
        encoding = uri
    # else just hash uri
    return hashlib.md5(encoding).hexdigest()[:5]


def prod() -> Flask:
    """
    Create a production instance of the mald cli server.
    Used with gunicorn for prod deployment

    :return: Flask App
    """
    cache_manager = CacheManager()
    server = MaldAPIServer(cache_manager)
    return server.app
