import {useState} from 'react';
import {Button, Card, Col, Container, Form, Row} from 'react-bootstrap';
import LogBox from '../components/LogBox';
import CsvOutput from '../components/CsvOutput';
import AirGapStatus from '../components/AirGapStatus'
import axios from 'axios';

const isAirGapped = import.meta.env.VITE_DISABLE_FORM === 'true';

/**
 * Monitor the scan status and update the log accordingly
 *
 * @param {string} taskID ID of task to subscribe to
 * @param {function(string): void} appendLogCallback Logging callback method
 * @returns {Promise<void>}
 */
async function monitorScan(taskID, appendLogCallback) {
    return new Promise((resolve, reject) => {
        const eventSource = new EventSource(`/scan/subscribe/${taskID}`);
        // receive update
        eventSource.onmessage = (event) => {
            const message = JSON.parse(event.data);
            const status = message.status;
            switch (status) {
                case 'download_pre':
                    appendLogCallback("Downloading model. . .");
                    break;
                case 'download_post':
                    appendLogCallback(`Downloaded model in ${message.duration}s`);
                    break;
                case 'upload_pre':
                    appendLogCallback("Uploading model. . .");
                    break;
                case 'upload_post':
                    appendLogCallback(`Uploaded model in ${message.duration}s`);
                    break;
                case 'identify_pre':
                    appendLogCallback("Identifying model. . .");
                    break;
                case 'identify_post':
                    appendLogCallback(`Identified model in ${message.duration}s as '${message.sm}'`);
                    break;
                case 'scan':
                    appendLogCallback("Scanning model. . .");
                    break;
                case 'complete':
                    appendLogCallback(`Scan completed in ${message.duration}s`);
                    // done
                    resolve(status);
                    eventSource.close();
                    break;
                case 'error':
                    // done
                    resolve(status);
                    eventSource.close();
                    break;
            }
        };

        // error
        eventSource.onerror = (e) => {
            console.error("SSE connection error");
            eventSource.close();
            reject(new Error(e))
        };

    });
}

function ScanModel() {
    const [url, setUrl] = useState('');
    const [loading, setLoading] = useState(false);   // sets loading state of button
    const [response, setResponse] = useState(null);
    const [logs, setLogs] = useState([]);            // stores status/output messages
    const [selectedSerialization, setSelectedSerialization] = useState('');   // dropdown selection
    const [csvData, setCsvData] = useState([]);
    const [scanCompleted, setScanCompleted] = useState(false);  // controls visibility of table section
    const [file, setFile] = useState([]);       // for model file upload

    const appendLog = (msg) => {
        setLogs((prev) => [...prev, msg]);  // append messages to the log box
    };

    const handleSubmit = async (e) => {
        e.preventDefault(); // prevents page reload
        setLoading(true);   // show loading state
        setResponse(null);
        setLogs([]);                     // clear previous logs
        setCsvData([]);
        setScanCompleted(false);          // reset table view

        // Show alert if not all required part are filled in
        if (!url && file.length === 0) {
            alert("Form Incomplete: \n\n- Please provide either a URL or upload a file.\n");
            setLoading(false);
            return; // Cancel form submit
        }
        // queue task
        const formData = new FormData();
        formData.append("file", file);
        formData.append("url", url);
        formData.append("serialization", selectedSerialization);
        try {
            const {data} = await axios.post('/scan', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                }
            });

            // wait for task to finish
            await monitorScan(data.taskId, appendLog)

            const res = await axios.get(`/scan/${data.taskId}`);

            // log error
            if (res.data.status === 'error') {
                console.error({
                    'statusCode': res.data.statusCode,
                    'errorMsg': res.data.errorMsg
                })
                appendLog(`Error: ${res.data.errorMsg}`)
                return;
            }
            // guard against early returns
            if (res.data.status !== 'complete') {
                appendLog(`Error: early exit at stage '${res.data.status}'`);
                return
            }

            // was successful
            setCsvData(res.data.scanResult.rows);
            appendLog(res.data.scanResult.rows.length + " hits detected.");
            setScanCompleted(true);

        } catch (e) {
            console.error(e);
            setResponse({error: 'Error reaching backend'});
        } finally {
            setLoading(false);              // Stop loading state
        }
    };

    return (
        <Container className="mt-0">
            <AirGapStatus/>
            <Row>
                {/* left side form */}
                <Col md={6}>
                    <Card bg="dark" text="light">
                        <Card.Body>
                            <Card.Title>Scan for Suspicious System Calls</Card.Title>

                            {/*todo - brief blip on what's happening*/}

                            <Form onSubmit={handleSubmit}>
                                <Form.Group
                                    controlId="formUrl-formFile"
                                >
                                    <Form.Label column={"sm"}>STEP 1: </Form.Label>
                                    {/*todo - replace url option with download service*/}
                                    {
                                        !isAirGapped && (
                                            <div className="mb-3">
                                                <p>Insert the link of an open source model you want to scan.</p>
                                                <Form.Control
                                                    type="url"
                                                    placeholder="https://example.com/model"
                                                    value={url}
                                                    onChange={(e) => {
                                                        setUrl(e.target.value);
                                                        setFile([]);  // disable file
                                                    }}
                                                    disabled={file.length > 0} // Disable if file is uploaded
                                                    className={file.length > 0 ? 'input-muted' : ''}
                                                />
                                                <br/>
                                                <div className="mx-auto" style={{width: '50px'}}><p>- OR -</p></div>
                                            </div>
                                        )
                                    }

                                    <Form.Label column={"sm"}>Upload a model file.</Form.Label>
                                    <Form.Control
                                        type="file"
                                        //multiple      <--uncomment all if you ant multiple files
                                        //webkitdirectory="true"
                                        //directory=""
                                        onChange={(e) => {
                                            setFile(e.target.files[0]);
                                            setUrl('');
                                        }}
                                        disabled={url.trim().length > 0} // Disable if URL is typed
                                        className={url.trim().length > 0 ? 'input-muted' : ''}
                                    />
                                </Form.Group>
                                <p></p>
                                <Form.Group controlId="SerializationSelect">
                                    <Form.Label column={"sm"}>STEP 2 (optional):</Form.Label>
                                    <p>Select a serialization method</p>
                                    <Form.Select
                                        value={selectedSerialization}
                                        onChange={(e) => setSelectedSerialization(e.target.value)}
                                        className="white-dropdown mt-1"
                                    >
                                        {/*todo - dynamic list?*/}
                                        <option value="">-- Please choose an option --</option>
                                        <option value="tensorflow">Tensorflow</option>
                                        <option value="numpy">Numpy</option>
                                        <option value="onnx">Onnx</option>
                                        <option value="torchscript">Torchscript</option>
                                        <option value="joblib">Joblib</option>
                                        <option value="dill">Dill</option>
                                        <option value="pickle">Pickle</option>
                                        <option value="torch">Torch</option>
                                        <option value="safetensors">Safe Tensors</option>
                                    </Form.Select>
                                </Form.Group>

                                <Button variant="primary" type="submit" disabled={loading} className="mt-3">
                                    {loading ? 'Scanning...' : 'Submit'}
                                </Button>
                            </Form>

                        </Card.Body>
                    </Card>
                </Col>

                {/* right side output box */}
                <Col md={6}>
                    <LogBox logs={logs}/>
                </Col>
            </Row>

            {
                // only show card when complete
                scanCompleted ? (
                    <CsvOutput data={csvData}/>
                ) : null
            }
        </Container>
    );
}

export default ScanModel;
