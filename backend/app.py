import io
import os
import zipfile
from zipfile import ZipFile
import logging
import requests
from flask import Flask, request, jsonify, Response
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


def parse_csv(csv_text):
    lines = csv_text.strip().split('\n')
    headers = lines[0].split(',')

    result = []
    for line in lines[1:]:
        values = line.split(',')
        obj = {header: value for header, value in zip(headers, values)}
        result.append(obj)

    return result


@app.route("/test")
def hello_world():
    return jsonify(status="api is up!"), 200


@app.route("/scanner", methods=["POST"])
def sendrequest():
    input_url = request.form.get("url")
    folder_files = request.files.getlist("folder")

    if input_url:
        scan_response = requests.get(
            f"http://{MALD_SERVICE_HOST}:{MALD_SERVICE_PORT}/api/v1/scan?sm=tensorflow",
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

    try:
        logging.info(f'attempt unzip')
        logging.info(str(scan_response))
        zip_bytes = io.BytesIO(scan_response.content.read())
        all_csv_data = []

        with zipfile.ZipFile(zip_bytes) as z:
            for filename in z.namelist():
                if filename.endswith('.csv'):
                    with z.open(filename) as f:
                        decoded = io.TextIOWrapper(f, encoding='utf-8', errors='replace')
                        reader = csv.DictReader(decoded)
                        # each csv parsed into a list of rows
                        data = [row for row in reader]
                        all_csv_data.append({'filename':filename, 'data':data})
        
        
        return jsonify(all_csv_data)

    except Exception as e:
        # failed to export file
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    # launch the app
    app.run(host=HOST, port=PORT, debug=True)
