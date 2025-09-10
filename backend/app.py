import csv
import io
import os
from typing import List, Tuple, Dict

import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
from requests import HTTPError, Response
from werkzeug.datastructures import FileStorage
from werkzeug.http import parse_options_header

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


@app.route("/scanner", methods=["POST"])
def sendrequest():
    # create resource on mald server
    input_url = request.form.get("url")
    file = request.files.get("file")
    # reject if no data provided
    if not (input_url or file):
        return jsonify({"error": "No input provided"}), 400
    muid = None  # model uid
    try:
        # todo - only accept 1
        if input_url:
            muid = download_model(input_url)
        elif file:
            muid = upload_model(file)
    except HTTPError as e:
        return jsonify({"error": e.response.json().get('error_msg', str(e))}), e.response.status_code

    # fetch serialization method
    serialization_method = request.form.get("serialization")
    if not serialization_method:
        try:
            serialization_methods = indentify_serialization_methods(muid)
            if not serialization_methods:
                return jsonify({"error": "Could not determine serialization method"}), 500
            # todo user should choose
            serialization_method = serialization_methods[0]
        except HTTPError as e:
            return jsonify({"error": e.response.json().get('error_msg', str(e))}), e.response.status_code

    # scan model
    try:
        file_name, csv_bytes = scan_model(muid, serialization_method)
        # todo return 1 object
        return jsonify([{'file_name': file_name, 'data': _load_csv(csv_bytes)}]), 200
    except HTTPError as e:
        return jsonify({"error": e.response.json().get('error_msg', str(e))}), e.response.status_code


def upload_model(file: FileStorage) -> str:
    """
    Upload file to mald server

    :param file: File to upload
    :raises: HTTPError if fail to upload
    :return: UID of model uploaded
    """
    headers = {"Content-Type": "application/octet-stream"}
    with requests.post(f"{MALD_ENDPOINT}/upload", headers=headers, data=file.stream) as r:
        r.raise_for_status()
        return r.json()['model_uid']


def download_model(url: str) -> str:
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


def indentify_serialization_methods(muid: str) -> List[str]:
    """
    Identify serialization method of a model

    :param muid: Model ID to attempt to get the serialization method of
    :raises: HTTPError if fail to ID
    :return: List of serialization methods
    """
    with requests.get(f"{MALD_ENDPOINT}/identify", params={'muid': muid}) as r:
        r.raise_for_status()
        return r.json()['serialized_methods']


def scan_model(muid: str, serialization_method: str) -> Tuple[str, bytes]:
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


if __name__ == '__main__':
    # launch the app
    app.run(host=HOST, port=PORT, debug=True)
