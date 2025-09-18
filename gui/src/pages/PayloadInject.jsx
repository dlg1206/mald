import {Button, Card, Col, Container, Form, Row} from "react-bootstrap";
import LogBox from "../components/LogBox";
import {useState} from "react";
import axios from "axios";

const DEFAULT_PAYLOAD = "with open('exploit.txt', 'w') as f:\\n\\tf.write('HACKED')"

const PayloadInject = () => {
    // form data
    const [modelFile, setModelFile] = useState(null);
    const [payloadContent, updatePayloadContent] = useState(null);
    const [payloadFile, setPayloadFile] = useState(null);
    // logging
    const [loading, setLoading] = useState(false);
    const [logs, setLogs] = useState([]);

    const appendLog = (msg) => {
        setLogs((prev) => [...prev, msg]);  // append messages to the log box
    };

    const downloadModel = (filename, file) => {
        const url = window.URL.createObjectURL(new Blob([file]));
        const link = document.createElement('a');
        link.href = url;

        // Filename could be dynamic or fixed
        link.setAttribute('download', filename);

        document.body.appendChild(link);
        link.click();

        link.remove();
        window.URL.revokeObjectURL(url);
    }

    const handleSubmit = async (e) => {
        e.preventDefault(); // prevents page reload
        setLoading(true);

        // build form
        const formData = new FormData();
        formData.append('modelFile', modelFile);
        formData.append('payloadContent', payloadContent);
        formData.append('payloadFile', payloadFile);

        try {
            // inject payload
            appendLog("Injecting payload. . .")
            const {data} = await axios.post('/inject', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data',
                }
            });
            appendLog("Starting download. . .")
            // download model
            downloadModel(data.filename, data.file);
            appendLog("Inject complete")

        } catch (e) {
            console.error(e);
        } finally {
            setLoading(false);
        }
    }

    return (
        <Container className="mt-5">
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