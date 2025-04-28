import { useState } from 'react';
import { Form, Button, Card, Container, Row, Col } from 'react-bootstrap';
import LogBox from '../components/LogBox';
import CsvOutput from '../components/CsvOutput'; 
//import { parseCsv } from '../utils/parseCsv';     
import axios from 'axios';

function ScanModel() {
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);   // sets loading state of button
  const [response, setResponse] = useState(null);
  const [logs, setLogs] = useState([]);            // stores status/output messages
  const [selectedSerialization, setSelectedSerialization] = useState('');   // dropdown selection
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
    setScanCompleted(false);          // reset table view

    // Show alert if not all required part are filled in
    let errorMessage = '';

    if (!url && folderFiles.length === 0) {
      errorMessage += "- Please provide either a URL or upload a folder.\n";
    }
  
    if (!selectedSerialization) {
      errorMessage += "- Please select a serialization method.\n";
    }
  
    if (errorMessage) {
      alert(`Form Incomplete:\n\n${errorMessage}`);
      setLoading(false);
      return; // Cancel form submit
    }

    appendLog("Scanning model...");  // adds message to log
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
      formData.append("serialization", selectedSerialization);
      const backendEndpoint = "/scanner";
      const res = await axios.post(backendEndpoint, formData, {    // call to backend with the form data
        headers: {
	  'Content-Type':'multipart/form-data',
	},
	responseType: 'blob'
      });
      // response
      appendLog("Scan completed successfully.");
      const text = await res.data.text();
      const { data, errors } = Papa.parse( text, { header:true, skipEmptyLines:true, });
      if (errors.length > 0) {
	appendLog("Error parsing CSV.");
	consol.error(errors);
      } else {
	setCsvData(data);
	appendLog("${data.length} rows parsed from CSV.");
	setScanCompleted(true);
      }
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

                <Form.Group controlId="SerializationSelect">
                  <Form.Label>Select a serialization method</Form.Label>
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
          <LogBox logs={logs} />
        </Col>
      </Row>

      <CsvOutput data={csvData} scanCompleted={scanCompleted} />

    </Container>
  );
}

export default ScanModel;
