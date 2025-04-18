import os
import shutil
from http import HTTPStatus as HTTP
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO
from pathlib import Path
import docker
import pycurl
from io import BytesIO
from zipfile import ZipFile

app = Flask(__name__)
app.config.from_object("src.config.Config")
CORS(app, resources={r"/*": {"origins": "*"}})
socketit = SocketIO(app, manage_session=False,
                    cors_allowed_origins="*", logger=False)

app.config["USER_PATH"] = "/app/user"
app.config["MALD_RES"] = "/app/mald"

def unzipresult(zippath):
    zipfolderpath = zippath[:-4]
    with ZipFile(zippath, 'r' ) as zipObj:
        zipObj.extractall( path=zipfolderpath)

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

@app.route("/calldocker", methods=["GET"])
def sendrequest():
    inputurl = request.get_json()
    headers = ["Content-Type: application/json"]
    datafield = ["{\"url\":\"{inputurl['body']}\"}"]
    buffer = BytesIO()
    path = 'out/results.zip'
    with open( path, 'wb' ) as f:
        curl = pycurl.Curl()
        curl.setopt(curl.URL, "http://localhost:5000/api/v1/scan")
        curl.setopt(curl.HTTPHEADER, headers)
        curl.setopt(curl.POSTFIELDS, datafield)
        curl.setopt(curl.WRITEDATA, f)
        curl.perform()
        curl.close()
        
    unzipresult(path)
    csvreturn = parse_csv(path[:-4])    

    return csvreturn
    
@app.route("/project", methods=["POST"])
def opendocker(url):
    client = docker.from_env()
    host_out_dir = os.path.abspath("./outputs")
    os.makedirs(host_out_dir, exist_ok=True)

    image, logs = client.images.build(path=".", tag="mal_detect", buildargs={ 'modelfile':filename, 'urlname':cloneurl})
#    for log in logs:
#        print(log)
    
    filename = url.split("/")[-1]
    cloneurl = url[:-1]

    commandinput = './run.sh ' + filename + ' ' + cloneurl
    container = client.containers.run(image=image, volumes={OUPUT_DIR: {'bind': '/mal_detect/out', 'mode': 'rw'}}, working_dir='/mal_detect', command=commandinput, detach=True, stdout=True, stderr=True)

    zip_path = os.path.join(host_out_dir, 'output.zip')
    if os.path.exists(zip_path):
        return send_file(zip_path, as_attachment=True)
    else:
        return jsonify({'error': 'No zip file found', 'logs': logs})
#    container.start()
#    print(f"Containers (container.id) started")

    container.remove()

