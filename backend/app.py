import csv
import io
import json
import os
import random
import string
import threading
from enum import Enum
from io import BytesIO
from typing import List, Tuple, Dict, Any, Generator

import requests
from flask import Flask, request, jsonify, stream_with_context, send_file
from flask import Response as FlaskResponse
from flask_cors import CORS
from gevent import sleep
from requests import HTTPError, Response
from werkzeug.datastructures import FileStorage
from werkzeug.http import parse_options_header

from timer import Timer

"""
File: app.py
Description: Backend server to proxy requests to mald container in case it goes down

@author Seri Nakamura 
@author Derek Garcia
"""

app = Flask(__name__)
app.config['DEBUG'] = True
CORS(app)

# get defined endpoints
MALD_SERVICE_HOST = os.getenv('MALD_SERVICE_HOST', 'localhost')
MALD_SERVICE_PORT = os.getenv('MALD_SERVICE_PORT', 5000)
MALD_ENDPOINT = f"http://{MALD_SERVICE_HOST}:{MALD_SERVICE_PORT}/api/v1"
HOST = os.getenv('HOST', 'localhost')
PORT = os.getenv('PORT', 4000)


class Status(Enum):
    CREATED = 'created'
    DOWNLOAD_PRE = 'download_pre'
    DOWNLOAD_POST = 'download_post'
    UPLOAD_PRE = 'upload_pre'
    UPLOAD_POST = 'upload_post'
    IDENTIFY_PRE = 'identify_pre'
    IDENTIFY_POST = 'identify_post'
    SCAN = 'scan'
    COMPLETE = 'complete'
    ERROR = 'error'


class Task:
    url: str
    file: FileStorage
    serialization_method: str
    status: Status
    duration: str = None
    result: Dict[str, str | bytes] = None
    status_code: int = None
    error_msg: str = None

    def __init__(self, url: str, file: FileStorage, serialization_method: str = None):
        """
        Create new task

        :param url: Url to download model from
        :param file: file to upload
        """
        self.url = url
        self.file = file
        self.serialization_method = serialization_method
        self.status = Status.CREATED
        self._timer = Timer(False)

    def start_stage(self, status: Status) -> None:
        """
        Start a stage

        :param status: Status to set
        """
        self._timer.start()
        self.status = status

    def end_stage(self, status: Status) -> None:
        """
        End a stage

        :param status: Status to set
        """
        self.duration = self._timer.format_time()
        self.status = status

    def set_complete(self, result: Dict[str, str | bytes]) -> None:
        """
        Mark this tasks as complete

        :param result: result of operation
        """
        self.duration = self._timer.format_time()
        self.status_code = 200
        self.result = result
        self.status = Status.COMPLETE

    def set_error(self, status_code: int, error_msg: str) -> None:
        """
        Set the task error

        :param status_code: HTTP status of error
        :param error_msg: error message
        """
        self.status = Status.ERROR
        self.status_code = status_code
        self.error_msg = error_msg


# map for tracking statuses
TASK_MAP: Dict[str, Task] = dict()


@app.route('/api/scan/subscribe/<task_id>')
def subscribe(task_id: str):
    """
    Subscribe for updates for the scan task

    :param task_id: ID of tasks to follow
    """
    return FlaskResponse(
        stream_with_context(event_stream(task_id)),
        mimetype="text/event-stream",
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive'
        }
    )


@app.route("/api/scan", methods=["POST"])
def submit_scan_job():
    """
    Submit request to start a scan job on the mald api

    :return:
        202: ID of newly started task
        400: No input provided
    """
    # create resource on mald server
    input_url = request.form.get("url")
    file = request.files.get("file")
    # reject if no data provided
    if not (input_url or file):
        return jsonify({"error": "No input provided"}), 400
    # reject if both provided
    if input_url and file:
        return jsonify({"error": "Provide url or file, not both"}), 400

    # Start background thread for the scan
    task_id = _generate_uid()
    TASK_MAP[task_id] = Task(input_url, file, request.form.get("serialization"))
    thread = threading.Thread(target=_scan_task, args=(task_id,))
    thread.start()

    # Return the task ID for client to subscribe to
    return jsonify({"taskId": task_id}), 202


@app.route("/api/inject", methods=["POST"])
def submit_inject_job():
    # create resource on mald server

    # get form details
    model_file = request.files.get('modelFile')
    payload_content = request.form.get('payloadContent')
    payload_file = request.files.get('payloadFile')

    # reject if no data provided
    if not model_file:
        return jsonify({"error": "No model file provided"}), 400
    # reject if both payloads provided
    if payload_content and payload_file:
        return jsonify({"error": "Provide payload content or file, not both"}), 400

    if payload_file:
        kwargs = {
            'headers': {"Content-Type": "application/octet-stream"},
            'data': BytesIO(payload_file.stream.read())  # read all bytes
        }
        inject_endpoint = f"{MALD_ENDPOINT}/inject-file"
    else:
        kwargs = {
            'headers': {"Content-Type": "application/json"}
        }
        # use custom payload if provided
        if payload_content:
            kwargs['json'] = {'payload': payload_content}
        inject_endpoint = f"{MALD_ENDPOINT}/inject-cmd"

    try:
        # ensure model is available
        muid = _upload_model(model_file)
        # attempt to inject the payload
        with requests.post(inject_endpoint, params={'muid': muid}, **kwargs) as r:
            r.raise_for_status()
            return send_file(
                BytesIO(r.content),
                as_attachment=True,
                download_name=_get_download_name(r),
                mimetype=r.headers.get('Content-Type', 'application/octet-stream')
            )
    except HTTPError as e:
        return jsonify({'error': e.response.json().get('error_msg', str(e))}), e.response.status_code


@app.route("/api/scan/<task_id>", methods=["GET"])
def get_task(task_id: str):
    """
    Get the final status of a task, will remove after access

    :param task_id: ID of task to get status of
    :return:
        200: Task results
        404: Task ID does not exist
    """
    # ensure task exists
    task = TASK_MAP.pop(task_id)
    if not task:
        return jsonify({'error': "Task ID does not exist"}), 404
    # return content
    return jsonify({
        'status': task.status.value,
        'scanResult': task.result,
        'statusCode': task.status_code,
        'errorMsg': task.error_msg
    }), 200


def event_stream(task_id: str) -> Generator[str, Any, None]:
    """
    Generator function to stream Server-Sent Events (SSE) for task status updates.

    :param task_id: Identifier of the task to stream status for.
    :yield: SSE formatted string containing JSON with the task status.
    """
    last_status = None
    while True:
        task = TASK_MAP.get(task_id)
        if not task:
            # If task not found, optionally yield error or break
            data = json.dumps({"error": "Task not found"})
            yield f"data: {data}\n\n"
            break
        status = task.status
        if status != last_status:
            data = json.dumps({"status": status.value, "duration": task.duration, "sm": task.serialization_method})
            yield f"data: {data}\n\n"
            last_status = status
        if status == Status.COMPLETE:
            break
        # todo - introduce locks
        sleep(1)


#
# Scan methods
#

def _scan_task(task_id: str) -> None:
    """
    Download and scan a model

    :param task_id: Task ID with task details
    """
    task = TASK_MAP[task_id]
    muid = None  # model uid
    try:
        if task.url:
            task.start_stage(Status.DOWNLOAD_PRE)
            muid = _download_model(task.url)
            task.end_stage(Status.DOWNLOAD_POST)
        elif task.file:
            task.start_stage(Status.UPLOAD_PRE)
            muid = _upload_model(task.file)
            task.end_stage(Status.UPLOAD_POST)

        # fetch serialization method
        if not task.serialization_method:
            task.start_stage(Status.IDENTIFY_PRE)
            task.serialization_method = _identify_serialization_method(muid)
            task.end_stage(Status.IDENTIFY_POST)

        # scan model
        task.start_stage(Status.SCAN)
        file_name, csv_bytes = _scan_model(muid, task.serialization_method)
        task.set_complete({'file_name': file_name, 'rows': _load_csv(csv_bytes)})
    except HTTPError as e:
        task.set_error(e.response.status_code, e.response.json().get('error_msg', str(e)))


def _upload_model(file: FileStorage) -> str:
    """
    Upload file to mald server

    :param file: File to upload
    :raises: HTTPError if fail to upload
    :return: UID of model uploaded
    """
    file_bytes = file.stream.read()  # read all bytes

    buffer = BytesIO(file_bytes)  # create a new BytesIO stream

    headers = {"Content-Type": "application/octet-stream"}
    with requests.post(f"{MALD_ENDPOINT}/upload", headers=headers, data=buffer) as r:
        r.raise_for_status()
        return r.json()['model_uid']


def _download_model(url: str) -> str:
    """
    Download model to mald server

    :param url: URL to download model from
    :raises: HTTPError if fail to download
    :return: UID of model downloaded
    """
    headers = {"Content-Type": "application/json"}
    with requests.post(f"{MALD_ENDPOINT}/download", headers=headers, json={'url': url}) as r:
        r.raise_for_status()
        return r.json()['model_uid']


def _identify_serialization_method(muid: str) -> str:
    """
    Identify serialization method of a model

    :param muid: Model ID to attempt to get the serialization method of
    :raises: HTTPError if fail to ID
    :return: serialization method
    """
    with requests.get(f"{MALD_ENDPOINT}/identify", params={'muid': muid}) as r:
        r.raise_for_status()
        return r.json()['serialized_method']


def _scan_model(muid: str, serialization_method: str) -> Tuple[str, bytes]:
    """
    Scan a model

    :param muid: Model ID to attempt to scan
    :param serialization_method: Serialization method to attempt to use
    :raises: HTTPError if fail to ID
    :return: file name and csv bytes
    """
    with requests.get(f"{MALD_ENDPOINT}/scan", params={'muid': muid, 'sm': serialization_method}) as r:
        r.raise_for_status()
        return _get_download_name(r), r.content


#
# util methods
#

def _generate_uid(length: int = 5):
    """
    Create short uid

    :param length: Length of uid (Default: 5)
    :return: uid
    """
    alphabet = string.ascii_letters + string.digits
    return ''.join(random.choices(alphabet, k=length)).lower()


def _get_download_name(response: Response) -> str:
    """
    Parse the download name from the response object
    
    :param response: Response object to get file name from
    :return: download file name, (default: scan_results.csv)
    """
    value = response.headers.get('Content-Disposition')
    if value:
        _, params = parse_options_header(value)
        return params.get('filename', 'scan_results.csv')
    return 'scan_results.csv'


def _load_csv(csv_bytes: bytes) -> List[Dict[str | int, str | int]]:
    """
    Load csv bytes into dict

    :param csv_bytes: CSV bytes to load
    :return: List of csv rows
    """
    text_stream = io.StringIO(csv_bytes.decode('utf-8'))
    reader = csv.DictReader(text_stream)
    # each csv parsed into a list of rows
    return [row for row in reader]


if __name__ == '__main__':
    # launch the app
    app.run(host=HOST, port=PORT, debug=True)
