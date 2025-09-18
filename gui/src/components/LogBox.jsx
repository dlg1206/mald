import {Card} from 'react-bootstrap';

function LogBox({logs}) {
    return (
        <Card bg="secondary" text="light" style={{height: '100%'}}>
            <Card.Body className="d-flex flex-column" style={{height: '100%'}}>
                <Card.Title>Log</Card.Title>

                <div
                    style={{
                        flexGrow: 1,
                        overflowY: 'auto',
                        backgroundColor: '#2c2c2c',
                        padding: '1rem',
                        borderRadius: '0.25rem',
                        fontFamily: 'monospace',
                        fontSize: '0.9rem'
                    }}
                >
                    {
                        logs.length === 0 ? (
                            <em>No logs yet.</em>
                        ) : (
                            logs.map((log, index) => <div key={index}>{log}</div>)
                        )}
                </div>
            </Card.Body>
        </Card>
    );
}

export default LogBox;
