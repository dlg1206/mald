import asyncio
import hashlib
import shutil
import tempfile
from datetime import datetime

from flask import Flask, request, jsonify
from flask_cors import CORS

from util.logger import logger
from util.model import download_model, determine_serialization_methods

"""
File: server.py

Description: Flask API server for hosting the malicious detection as a service

@author Derek Garcia
"""

API_VERSION = "/v1"
DEFAULT_FLASK_PORT = 5000


class CacheManager:
    def __init__(self):
        """
        Initialize the cache manager
        """
        self._root_cache_dir = None
        self._model_cache_dir = None
        self._index = dict()

    def _update_last_accessed(self, model_uid: str) -> None:
        """
        Update the last time a model was accessed
        todo - have LRU cache to prevent overwriting

        :param model_uid: Model UID to update the time of
        """
        if model_uid not in self._index:
            logger.debug_msg(f"Adding new model '{model_uid}' to index")
        self._index[model_uid] = datetime.now()

    def cache_download_model(self, model_url: str) -> str:
        """
        Cache a model from a url

        :param model_url: URL to download model from
        :return: UID of model
        """
        logger.debug_msg(f"Caching model from '{model_url}'")
        model_uid = _generate_uid(model_url)
        model_cache_path = asyncio.run(download_model(model_url, self._model_cache_dir, model_uid))
        logger.debug_msg(f"Model cached to '{model_cache_path}'")
        self._update_last_accessed(model_uid)
        return model_uid

    def cache_upload_model(self, model_file_data: bytes) -> str:
        """
        Cache a model from a file upload

        :param model_file_data: Raw bytestream data of model
        :return: UID of model
        """
        logger.debug_msg(f"Caching model via file upload")
        model_uid = _generate_uid(model_file_data)
        model_cache_path = f"{self._model_cache_dir}/{model_uid}"
        # save file
        with open(model_cache_path, 'wb') as f:
            f.write(model_file_data)
        logger.debug_msg(f"Model cached to '{model_cache_path}'")
        self._update_last_accessed(model_uid)
        return model_uid

    def get_model_file_path(self, model_uid: str) -> str:
        """
        Get model file path from model uid

        :param model_uid: UID of model to get
        :return: Path to model file
        """
        return f"{self._model_cache_dir}/{model_uid}"

    @property
    def index(self):
        return self._index

    def __enter__(self):
        """
        Create a new root temporary directory to cache data
        """
        self._root_cache_dir = tempfile.mkdtemp(prefix='mald-')
        self._model_cache_dir = tempfile.mkdtemp(prefix='model-', dir=self._root_cache_dir)
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """
        Delete the cache directory
        """
        if self._root_cache_dir:
            shutil.rmtree(self._root_cache_dir)


class MaldAPIServer:
    def __init__(self, cache_manager: CacheManager,
                 host: str = "localhost", port: int = DEFAULT_FLASK_PORT,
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
            except Exception as e:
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
            model_file_date = request.data
            # attempt to cache model
            try:
                model_uid = self._cache_manager.cache_upload_model(model_file_date)
            except Exception as e:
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

    def run(self):
        """
        Launch the Flask application
        """
        self._app.run(host=self._host, port=self._port, debug=self._debug)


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
