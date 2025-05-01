import { useState } from 'react';
import { Form, Button, Card, Container, Row, Col } from 'react-bootstrap';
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
  const [csvData, setCsvData] = useState([]);
  const [scanCompleted, setScanCompleted] = useState(false);  // controls visability of table section
  const [folderFiles, setFolderFiles] = useState([]);       // for model folder uplaod 

  const appendLog = (msg) => {
    setLogs((prev) => [...prev, msg]);  // append messages to the log box
  };
  
  const handleSubmit = async (e) => {
    e.preventDefault(); // prevents page reload
    setLoading(true);   // show loading state
    setResponse(null);
    setLogs([]);                     // clear previous logs
    setCsvData([]);
    appendLog("Scanning model...");  // adds message to log
    setScanCompleted(false);          // reset table view
    //appendLog(e);
    appendLog(url);
    try {
      const formData = new FormData();
      //console.log(formData);
      //console.log(e);
      if (url) {
          formData.append("url", url);
      } else {
        folderFiles.forEach((file) => {
          formData.append("folder", file); // multiple entries with same key
        });
      }
      const backendEndpoint = "/scanner";
      const {data} = await axios.post(backendEndpoint, formData, {
        headers: {
	  'Content-Type':'multipart/form-data',
	}
      });

      // response
      appendLog("Scan completed successfully.");
      //appendLog(JSON.stringify(data[0].data))
      setCsvData(data[0].data);
      appendLog(data[0].data.length + " rows parsed from malicious detection result");
      setScanCompleted(true);
      
      //} else {
//	setCsvData(data);
//	appendLog("${data.length} rows parsed from CSV.");
//	setScanComplete(true);
 //     }
    } catch (err) {
      setResponse({ error: 'Error reaching backend' });   // If request fails, show this
      appendLog(err.message || JSON.stringify(err));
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
                controlId="formUrl"
                >
                  <Form.Label>Insert the link of an open source model you want to scan.</Form.Label>
                  <Form.Control
                    type="url"
                    placeholder="https://example.com/model"
                    value={url}
                    onChange={(e) => {
                      setUrl(e.target.value);
                      setFolderFiles([]);  // disable the folder it input given for url 
                    }}
                    disabled={folderFiles.length > 0} // Disable if folder is uploaded
                    className={folderFiles.length > 0 ? 'input-muted' : ''}
                  />
                </Form.Group>
                <p></p> 
                <div className="mx-auto" style={{ width: '50px' }}><p>- OR -</p> </div>
                <Form.Group 
                controlId="formFolder" 
                >
                  <Form.Label>Upload a model folder.</Form.Label>
                  <Form.Control
                    type="file"
                    multiple
                    webkitdirectory="true"
                    directory=""
                    onChange={(e) => {
                      setFolderFiles(Array.from(e.target.files));
                      setUrl('');    
                    }}
                    disabled={url.trim().length > 0} // Disable if URL is typed
                    className={url.trim().length > 0 ? 'input-muted' : ''}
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
