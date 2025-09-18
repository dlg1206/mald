import os
from contextlib import asynccontextmanager
from tempfile import NamedTemporaryFile
from typing import Optional

import uvicorn
from fastapi import FastAPI, Request, Response, Body
from fastapi.responses import FileResponse
from starlette.responses import JSONResponse

from model.payloader import insert_payload
from model.serialization import determine_serialization_method, UnknownSerializationMethodError
from nd.malicious_pickler import Payload
from server.cache import CacheManager
from server.cache import ReservedCacheFullError, ExceedsCacheLimitError
from server.dto import DownloadRequest, InjectCommandRequest
from util.logger import logger

"""
File: api.py

Description: FastAPI server for hosting the malicious detection as a service

@author Derek Garcia
"""

API_VERSION = "/api/v1"
DEFAULT_HOST = os.getenv('HOST', "localhost")
DEFAULT_PORT = os.getenv('PORT', 5000)


class MaldAPIServer:
    def __init__(self,
                 cache_manager: CacheManager,
                 app: FastAPI = None,
                 host: str = DEFAULT_HOST, port: int = DEFAULT_PORT,
                 debug: bool = False):
        """
        Create a new Flask API Server for mald cli

        :param cache_manager: Cache manager instance to cache model data
        :param app: Optional FastAPI app to bind route to
        :param host: Host of flask server (Default: localhost)
        :param port: Port of flask server (Default: 5000)
        :param debug: Enable debug mode (Default: False)
        """
        self._cache_manager = cache_manager
        # flask setup
        self._app = app or FastAPI()  # init app if not provided
        # flask config
        self._host = host
        self._port = port
        self._debug = debug
        self.setup_routes()  # create endpoints

    def setup_routes(self):
        """
        Setup all API endpoints
        """

        @self._app.post(f"{API_VERSION}/download")
        async def download(request: Request, data: DownloadRequest):
            """
            Download model from a URL

            :param request: HTTP request
            :param data: DTO with url to download
            :returns:
                200: Success - model already in cache, return UID of model
                201: Success - downloaded model, return UID of model
                400: Url missing from body
                503: There is no space in the cache at the moment, try again later
                507: The file is too big to upload
                500: Generic failure during upload
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/download")
            # ensure url is there
            if not (data and data.url):
                return JSONResponse({'error_msg': "'url' not found in request body"}, 400)
            try:
                # check if model in cache
                model_uid = self._cache_manager.contains(data.url)
                if model_uid:
                    logger.info("Using cached model")
                    return JSONResponse({'model_uid': model_uid}, 200)
                # cache miss, download model
                logger.info("Cache miss - downloading model")
                model_uid = await self._cache_manager.cache_download_model(data.url)
                return JSONResponse({'model_uid': model_uid}, 201)
            except ReservedCacheFullError as e:
                logger.warn(f"{data.url} | {str(e)}", e)
                return JSONResponse({'error_msg': str(e)}, 503)
            except ExceedsCacheLimitError as e:
                logger.warn(f"{data.url} | {str(e)}", e)
                return JSONResponse({'error_msg': str(e)}, 507)
            except Exception as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': str(e)}, 500)

        @self._app.post(f"{API_VERSION}/upload")
        async def upload(request: Request):
            """
            Save an uploaded file to cache

            :param request: HTTP request
            :return:
                200: Success - model already in cache
                201: Success -- file uploaded, return UID of model
                400: File missing from body
                503: There is no space in the cache at the moment, try again later
                507: The file is too big to upload
                500: Generic failure during upload
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/upload")
            # attempt to cache model
            try:
                # load model
                body_chunks = []
                async for chunk in request.stream():
                    body_chunks.append(chunk)
                body_bytes = b''.join(body_chunks)
                # check if model in cache
                model_uid = self._cache_manager.contains(body_bytes)
                if model_uid:
                    logger.info("Using cached model")
                    return JSONResponse({'model_uid': model_uid}, 200)
                # cache miss, upload file
                logger.info("Cache miss - uploading model")
                model_uid = self._cache_manager.cache_upload_model(body_bytes)
                return JSONResponse({'model_uid': model_uid}, 201)
            except ReservedCacheFullError as e:
                logger.warn(e)
                return JSONResponse({'error_msg': str(e)}, 503)
            except ExceedsCacheLimitError as e:
                logger.warn(e)
                return JSONResponse({'error_msg': str(e)}, 507)
            except Exception as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': str(e)}, 500)

        @self._app.post(f"{API_VERSION}/inject-cmd")
        def inject_command(request: Request, muid: str, data: Optional[InjectCommandRequest] = Body(None)):
            """
            Inject a command string into a model

            :param request: HTTP request
            :param muid: ID of model to inject payload into
            :param data: Optional DTO with custom command payload to inject, defaults to default payload
            :return:
                200: Success - muid model file with payload command injected
                400: muid arg missing, unsupported serialization method for payload injection
                404: muid not found
                500: Failed to ID model, failed to inject payload
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/inject-cmd")
            # ensure muid present
            if not muid:
                return JSONResponse({'error_msg': "Missing 'muid' argument"}, 400)
            # check muid available
            if muid not in self._cache_manager.index:
                return JSONResponse({'error_msg': f"muid '{muid}' not found"}, 404)

            tmp_file = None
            try:
                tmp_file = NamedTemporaryFile(prefix='mald-inject-', delete=False)
                serialization_method = determine_serialization_method(self._cache_manager.get_model_file_path(muid))
                # create malicious payload
                payload = Payload(data.payload) if data else Payload()
                insert_payload(self._cache_manager.get_model_file_path(muid), tmp_file.name, payload,
                               serialization_method)
                logger.info(f"Successfully injected payload into model '{muid}' and saved to '{tmp_file.name}'")
                # return model
                return FileResponse(
                    path=tmp_file.name,
                    media_type="application/octet-stream",
                    filename=f"{muid}_with_malicious_payload"
                )
            except UnknownSerializationMethodError as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': 'Failed to determine serialization method'}, 500)
            except RuntimeError as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': str(e)}, 400)
            except Exception as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': 'Failed to inject payload'}, 500)
            finally:
                # rm tmp model
                if tmp_file:
                    tmp_file.close()

        @self._app.post(f"{API_VERSION}/inject-file")
        async def inject_from_file(request: Request, muid: str):
            """
            Load a command from a file and inject it into a model

            :param request: HTTP request with file payload
            :param muid: ID of model to inject payload into
            :return:
                200: Success - muid model file with payload command injected
                400: muid arg missing, unsupported serialization method for payload injection
                404: muid not found
                500: Failed to ID model, failed to inject payload
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/inject-file")
            # ensure muid present
            if not muid:
                return JSONResponse({'error_msg': "Missing 'muid' argument"}, 400)
            # check muid available
            if muid not in self._cache_manager.index:
                return JSONResponse({'error_msg': f"muid '{muid}' not found"}, 404)

            tmp_file = None
            try:
                # load command
                command = ""
                async for chunk in request.stream():
                    command += chunk.decode('utf-8')
                print(command)
                tmp_file = NamedTemporaryFile(prefix='mald-inject-', delete=False)
                serialization_method = determine_serialization_method(self._cache_manager.get_model_file_path(muid))
                # insert payload
                insert_payload(self._cache_manager.get_model_file_path(muid), tmp_file.name, Payload(command),
                               serialization_method)
                logger.info(f"Successfully injected payload into model '{muid}' and saved to '{tmp_file.name}'")
                # return model
                return FileResponse(
                    path=tmp_file.name,
                    media_type="application/octet-stream",
                    filename=f"{muid}_with_malicious_payload"
                )
            except UnknownSerializationMethodError as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': 'Failed to determine serialization method'}, 500)
            except RuntimeError as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': str(e)}, 400)
            except Exception as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': 'Failed to inject payload'}, 500)
            finally:
                # rm tmp model
                if tmp_file:
                    tmp_file.close()

        @self._app.get(f"{API_VERSION}/identify")
        def identify(request: Request, muid: str):
            """
            Brute force identify which serialization method was used for the model

            :param request: HTTP request
            :param muid: ID of model to attempt to identify
            :return:
                200: Success, return valid serialization method
                400: Missing muid param
                404: muid is not found
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/identify")
            # ensure muid present
            if not muid:
                return JSONResponse({'error_msg': "Missing 'muid' argument"}, 400)
            # check muid available
            if muid not in self._cache_manager.index:
                return JSONResponse({'error_msg': f"muid '{muid}' not found"}, 404)
            try:
                serialization_method = determine_serialization_method(self._cache_manager.get_model_file_path(muid))
                logger.info(f"Determined muid '{muid}' as {serialization_method.value[0]}")
                return JSONResponse({"serialized_method": serialization_method.value[0]}, 200)
            except UnknownSerializationMethodError as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': 'Failed to determine serialization method'}, 500)
            except Exception as e:
                logger.error_exp(e)
                return JSONResponse({'error_msg': str(e)}, 500)

        @self._app.get(f"{API_VERSION}/scan")
        def scan(request: Request, muid: str, sm: str):
            """
            Scan model

            :param request: HTTP request
            :param muid: ID of model to scan
            :param sm: Serialization method to attempt to serialize with
            :return:
                200: Success, return zip file of all resulting scans
                404: muid is not found
                500: error when scanning
            """
            logger.debug_msg(f"{request.client.host} | {API_VERSION}/scan")
            # ensure model is available to use
            if muid not in self._cache_manager.index:
                return JSONResponse({'error_msg': f"muid '{muid}' not found -- may have been cleared from cache"}, 404)
            try:
                # perform actual scan
                result_file = self._cache_manager.cache_scan(muid, sm)
                logger.info("Completed scan, returning results")
                # todo 204 if no data
                return FileResponse(
                    path=result_file,
                    media_type='text/csv',
                    filename=os.path.basename(result_file))
            except PermissionError:
                return JSONResponse(
                    {'error_msg': "Attempted to bypass permissions -- rerun mald service as root to allow"}, 403)
            except Exception:
                return JSONResponse({'error_msg': "Failed to scan model"}, 500)

        @self._app.delete(f"{API_VERSION}/cache")
        def delete_from_cache(request: Request, muid: str):
            """
            Delete model and related files from cache

            :param request: HTTP request
            :param muid: ID of model to delete
            :return:
                204: Success, model was deleted
                404: muid is not found
                500: error when deleting
            """
            logger.debug_msg(f"{request.client.host}  | {API_VERSION}/cache")
            # check muid available
            if muid not in self._cache_manager.index:
                return JSONResponse({'error_msg': f"muid '{muid}' not found"}, 404)
            try:
                self._cache_manager.evict(muid)
                return Response(status_code=204)
            except Exception as e:
                return JSONResponse({'error_msg': str(e)}, 500)

    def run(self):
        """
        Launch the FlastAPI application
        """
        # no reload so no 2 cache directories
        uvicorn.run(self._app, host=self._host, port=self._port)

    @property
    def app(self):
        return self._app


def prod() -> FastAPI:
    """
    Create a production instance of the mald cli server.
    Used with uvicorn for prod deployment

    :return: FastAPI
    """
    # configure logger if env set
    if os.getenv('LOG_LEVEL'):
        logger.set_log_level(os.getenv('LOG_LEVEL'))

    # setup cache
    cache_manager = CacheManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # STARTUP: Enter the cache manager context
        cache_manager.__enter__()
        yield
        # SHUTDOWN: Exit the cache manager context
        cache_manager.__exit__(None, None, None)

    # configure api
    server = MaldAPIServer(cache_manager, app=FastAPI(lifespan=lifespan))
    # return api
    return server.app


# only load in prod env
if os.getenv("MALD_ENV") == "production":
    app = prod()
