import csv
import io
import logging
import os
import zipfile

import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO

app = Flask(__name__)
app.config['DEBUG'] = True
CORS(app)
socketit = SocketIO(app, manage_session=False, logger=False)

# get defined endpoints
MALD_SERVICE_HOST = os.getenv('MALD_SERVICE_HOST', 'localhost')
MALD_SERVICE_PORT = os.getenv('MALD_SERVICE_PORT', 5000)
HOST = os.getenv('HOST', 'localhost')
PORT = os.getenv('PORT', 4000)


def parse_csv(res_content):
    print('attempt unzip')
    zip_bytes = io.BytesIO(res_content)
    all_csv_data = []

    with zipfile.ZipFile(zip_bytes) as z:
        for filename in z.namelist():
            if filename.endswith('.csv'):
                with z.open(filename) as f:
                    decoded = io.TextIOWrapper(f, encoding='utf-8', errors='replace')
                    reader = csv.DictReader(decoded)
                    # each csv parsed into a list of rows
                    data = [row for row in reader]
                    all_csv_data.append({'filename': filename, 'data': data})
        
    print(all_csv_data)
    return all_csv_data


@app.route("/test")
def hello_world():
    return jsonify(status="api is up!"), 200


@app.route("/scanner", methods=["POST"])
def sendrequest():
    input_url = request.form.get("url")
    folder_files = request.files.getlist("folder")
    serialization_method = request.form.get("serialization")

    if input_url:
        accessUrl = f"http://{MALD_SERVICE_HOST}:{MALD_SERVICE_PORT}/api/v1/scan"
        if serialization_method:
            accessUrl = f"http://{MALD_SERVICE_HOST}:{MALD_SERVICE_PORT}/api/v1/scan?sm={serialization_method}"

        scan_response = requests.get(
            accessUrl,
            headers={"Content-Type": "application/json"},
            json={"url": input_url}
        )
    elif folder_files:
        return jsonify({"error": "File function not implemented yet"}), 400
    else:
        return jsonify({"error": "No input provided"}), 400

    if scan_response.status_code != 200:
        return jsonify({
            "error": "Backend scan failed",
            "details": scan_response.text
        }), scan_response.status_code
    
    logging.info(str(scan_response.content))
    try:
        return jsonify(parse_csv(scan_response.content))

    except Exception as e:
        return jsonify({"error": str(e)}, 500)


if __name__ == '__main__':
    # launch the app
    app.run(host=HOST, port=PORT, debug=True)
