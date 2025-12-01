import {Button, Card, Col, Container, Form, Row} from "react-bootstrap";
import LogBox from "../components/LogBox";
import {useState} from "react";
import axios from "axios";
import AirGapStatus from "../components/AirGapStatus";

const DEFAULT_PAYLOAD = "with open('exploit.txt', 'w') as f:\\n\\tf.write('HACKED')"

const PayloadInject = () => {
    // form data
    const [modelFile, setModelFile] = useState(null);
    const [payloadContent, updatePayloadContent] = useState('');
    const [payloadFile, setPayloadFile] = useState(null);
    // logging
    const [loading, setLoading] = useState(false);
    const [logs, setLogs] = useState([]);

    /**
     * Append a log message to the logs
     *
     * @param {string} msg Message to add
     */
    const appendLog = (msg) => {
        setLogs((prev) => [...prev, msg]);  // append messages to the log box
    };

    /**
     * Get reported filename of response
     *
     * @param disposition Headers or response
     * @return {string} File name, default to inject_model
     */
    const getFileName = (disposition) => {
        if (disposition && disposition.includes('filename=')) {
            const match = disposition.match(/filename="?([^"]+)"?/);
            if (match?.[1]) {
                return match[1];
            }
        } else {
            return "inject_model"
        }
    }

    /**
     * Download the model with inject locally
     *
     * @param filename Name of model file
     * @param file Blob of file to download
     */
    const downloadModel = (filename, file) => {
        const url = window.URL.createObjectURL(new Blob([file]));
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;

        document.body.appendChild(link);
        link.click();

        link.remove();
        window.URL.revokeObjectURL(url);
    }

    /**
     * Handle form submit
     */
    const handleSubmit = async (e) => {
        e.preventDefault();   // prevents page reload
        setLogs([]);    // clear previous logs
        setLoading(true);

        // Show alert if not all required part are filled in
        if (!modelFile) {
            alert("Form Incomplete: \n\n- Please provide a model file\n");
            setLoading(false);
            return; // Cancel form submit
        }

        // build form
        const formData = new FormData();
        formData.append('modelFile', modelFile);
        formData.append('payloadContent', payloadContent);
        formData.append('payloadFile', payloadFile);

        try {
            // inject payload
            appendLog("Injecting payload. . .")
            const res = await axios.post('/api/inject', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                },
                responseType: 'blob',
            });
            appendLog("Starting download. . .")
            // download model
            downloadModel(getFileName(res.headers['content-disposition']), res.data);
            appendLog("Inject complete")

        } catch (e) {
            console.error(e);
            appendLog("Failed to inject payload into model")
        } finally {
            setLoading(false);
        }
    }

    return (
        <Container className="mt-0">
            <AirGapStatus/>
            <Row>
                {/* left side form */}
                <Col md={6}>
                    <Card bg="dark" text="light">
                        <Card.Body>
                            <Card.Title>Inject Malicious Payload</Card.Title>
                            <p>Inject python code to attempt to be run when loading model</p>

                            <Form onSubmit={handleSubmit}>
                                <Form.Group controlId="targetModelFile">
                                    <Form.Label column={"sm"}>Upload target model file</Form.Label>
                                    <Form.Control
                                        type="file"
                                        onChange={e => setModelFile(e.target.files[0])}
                                    />
                                </Form.Group>
                                <br/>
                                <Form.Group controlId="payloadContent">
                                    <Form.Label column={"sm"}>Enter custom payload</Form.Label>
                                    <Form.Control
                                        type="text"
                                        placeholder={DEFAULT_PAYLOAD}
                                        onChange={e => {
                                            updatePayloadContent(e.target.value);
                                            setPayloadFile(null);   // disable file
                                        }}
                                        disabled={!!payloadFile} // Disable if file is uploaded
                                        className={payloadFile ? 'input-muted' : ''}
                                    />
                                    <br/>
                                    <div className="mx-auto" style={{width: '50px'}}><p>- OR -</p></div>
                                    <Form.Label column={"sm"}>Upload complex payload</Form.Label>
                                    <Form.Control
                                        type="file"
                                        onChange={(e) => {
                                            setPayloadFile(e.target.files[0]);
                                        }}
                                        disabled={!!payloadContent} // Disable if payload is typed
                                        className={payloadContent ? 'input-muted' : ''}
                                    />
                                </Form.Group>

                                <Button variant="primary" type="submit" disabled={loading} className="mt-3">
                                    {loading ? 'Injecting payload. . .' : 'Download Inject'}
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
        </Container>
    );

}


export default PayloadInject;