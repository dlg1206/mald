import {Container, Nav, Navbar} from 'react-bootstrap';
import {LinkContainer} from 'react-router-bootstrap';

function NavBar() {
    return (
        <Navbar bg="black" variant="dark" expand="lg">
            <Container>
                <Navbar.Brand>Untrusted Serialization Sandbox</Navbar.Brand>
                <Navbar.Toggle aria-controls="basic-navbar-nav"/>
                <Navbar.Collapse id="basic-navbar-nav">
                    <Nav>
                        <LinkContainer to="/scan">
                            <Nav.Link>Scan Model</Nav.Link>
                        </LinkContainer>
                        <LinkContainer to="/inject">
                            <Nav.Link>Inject Payload</Nav.Link>
                        </LinkContainer>
                    </Nav>
                </Navbar.Collapse>
            </Container>
        </Navbar>
    );
}

export default NavBar;