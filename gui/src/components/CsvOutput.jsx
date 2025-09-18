import {Card, Table} from 'react-bootstrap';
import React from 'react';

// The 'data' prop is expected to be an array of objects (parsed from CSV).
function CsvOutput({data}) {
    const isEmpty = !data || data.length === 0;

    return (
        <Card bg="dark" text="light" className="mt-4">
            <Card.Body>
                <Card.Title>Detected Suspicious System Calls</Card.Title>

                {/* Wait until scan is complete before showing anything */}
                {
                    isEmpty ? (
                        <p>No suspicious syscalls detected.</p>
                    ) : (
                        <div style={{overflowX: 'auto'}}>
                            <Table striped bordered hover variant="dark" responsive>
                                <thead>
                                <tr>
                                    {Object.keys(data[0]).map((header) => (
                                        <th key={header}>{header}</th>
                                    ))}
                                </tr>
                                </thead>
                                <tbody>
                                {data.map((row, idx) => (
                                    <tr key={idx}>
                                        {Object.keys(row).map((header) => (
                                            <td key={header}>{row[header]}</td>
                                        ))}
                                    </tr>
                                ))}
                                </tbody>
                            </Table>
                        </div>)
                }
            </Card.Body>
        </Card>
    );
}

export default CsvOutput;