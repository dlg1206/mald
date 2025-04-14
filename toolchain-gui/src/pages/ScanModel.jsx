import { useState } from 'react';
import { Form, Button, Card, Container, Row, Col } from 'react-bootstrap';
import LogBox from '../components/LogBox';
import CsvOutput from '../components/CsvOutput'; 
import { parseCsv } from '../utils/parseCsv';     

function ScanModel() {
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);   // sets loading state of button
  const [response, setResponse] = useState(null);
  const [logs, setLogs] = useState([]);            // stores status/output messages
  const [csvData, setCsvData] = useState([]);
  const [scanCompleted, setScanCompleted] = useState(false);  // controls visability of table section

  const appendLog = (msg) => {
    setLogs((prev) => [...prev, msg]);  // append messages to the log box
  };

  const handleSubmit = async (e) => {
    e.preventDefault(); // prevents page reload
    setLoading(true);   // show loading state
    setResponse(null);
    setLogs([]);                     // clear previous logs
    appendLog("Scanning model...");  // adds message to log
    setScanCompleted(true);          // reset table view


    try {
            // include a POST request to your backend with the URL as JSON

      const res = await fetch('http://localhost:8000/scan-url', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'  // Tells backend we're sending JSON
        },
        body: JSON.stringify({ url })         // Converts { url } into JSON string
      });

      const data = await res.json();          // Parse response JSON
      setResponse(data);                      // Store backend response in state
      appendLog("Scanning Complete!.");
      
      // if 

      const csvText = await res.text();
      appendLog("Parsing results...");

      const parsed = parseCsv(csvText);
      setCsvData(parsed);

      if (parsed.length === 0) {
        appendLog("No vulnerabilities in model found.");
      } else {
        appendLog("Results displayed.");
      }

      setScanCompleted(true); // makes table visible complete after logs + data set

    } catch (err) {
      setResponse({ error: 'Error reaching backend' });   // If request fails, show this
      appendLog(err.message || String(err));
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
                <Form.Group controlId="formUrl">
                  <Form.Label>Insert the link of an open source model you want to scan.</Form.Label>
                  <Form.Control
                    type="url"
                    placeholder="https://example.com"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    required
                  />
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
          <LogBox logs={logs} />
        </Col>
      </Row>

      <CsvOutput data={csvData} scanCompleted={scanCompleted} />

    </Container>
  );
}

export default ScanModel;
