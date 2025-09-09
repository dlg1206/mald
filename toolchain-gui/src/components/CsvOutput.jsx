import {Card, Table} from 'react-bootstrap';
import React from 'react';

// The 'data' prop is expected to be an array of objects (parsed from CSV).
function CsvOutput({data, scanCompleted}) {
    const isEmpty = !data || data.length === 0;

    return (
        <Card bg="dark" text="light" className="mt-4">
            <Card.Body>
                <Card.Title>Table Results</Card.Title>

                {/* Wait until scan is complete before showing anything */}
                {!scanCompleted ? (
                    <p className="text-muted">Awaiting scan results...</p>
                ) : isEmpty ? (
                    <p>No vulnerabilities in model found.</p>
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
                    </div>
                )}
            </Card.Body>
        </Card>
    );
}

export default CsvOutput;