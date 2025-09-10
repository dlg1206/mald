import {useState} from 'react';
import {Button, Card, Col, Container, Form, Row} from 'react-bootstrap';
import LogBox from '../components/LogBox';
import CsvOutput from '../components/CsvOutput';
//import { parseCsv } from '../utils/parseCsv';
import axios from 'axios';

//import Papa from 'papaparse';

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
            return; // Cancel form submit
        }

        try {
            const formData = new FormData();
            //console.log(formData);
            //console.log(e);
            if (url) {
                appendLog("Reading url : " + url);  // adds message to log
                formData.append("url", url);
            } else {
                appendLog("Reading files...");
                formData.append("file", file);
            }
            formData.append("serialization", selectedSerialization);
            appendLog("Scanning model...");  // adds message to log
            const {data} = await axios.post('/scanner', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                }
            });

            // response
            appendLog("Scan completed successfully.");
            // todo return will be one object
            setCsvData(data[0].data);
            appendLog(data[0].data.length + " rows parsed from malicious detection result");
            setScanCompleted(true);
        } catch (err) {
            if (err.response) {
                if (err.response.status === 400) {
                    appendLog("Serialization method required.");
                } else if (err.response.status === 500) {
                    appendLog("Server error occurred. Please try a valid model file.");
                } else {
                    appendLog(`Error: ${err.response.status} - ${err.response.data?.message}`);
                }
            } else if (err.request) {
                appendLog("No response from backend");
            } else {
                appendLog(`Error: ${err.message}`);
            }
            setResponse({error: 'Error reaching backend'});
        } finally {
            setLoading(false);              // Stop loading state
        }
    };

    return (
        <Container className="mt-5">
            <Row>
                {/* left side form */}
                <Col md={6}>
                    <Card bg="dark" text="light">
                        <Card.Body>
                            <Card.Title>Scan AI Model </Card.Title>

                            <Form onSubmit={handleSubmit}>
                                <Form.Group
                                    controlId="formUrl-formFile"
                                >
                                    <Form.Label column={2}>STEP 1:</Form.Label>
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
                                    <p></p>
                                    <p></p>
                                    <div className="mx-auto" style={{width: '50px'}}><p>- OR -</p></div>
                                    <Form.Label column={2}>Upload a model file.</Form.Label>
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
                                    <Form.Label column={2}>STEP 2 (optional):</Form.Label>
                                    <p>Select a serialization method</p>
                                    <Form.Select
                                        value={selectedSerialization}
                                        onChange={(e) => setSelectedSerialization(e.target.value)}
                                        className="white-dropdown mt-1"
                                    >
                                        <option value="">-- Please choose an option --</option>
                                        <option value="tensorflow">Tensorflow</option>
                                        <option value="numpy">Numpy</option>
                                        <option value="onnx">Onnx</option>
                                        <option value="torchscript">Torchscript</option>
                                        <option value="joblib">Joblib</option>
                                        <option value="dill">Dill</option>
                                        <option value="pickle">Pickle</option>
                                        <option value="torch">Torch</option>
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

            <CsvOutput data={csvData} scanCompleted={scanCompleted}/>

        </Container>
    );
}

export default ScanModel;
