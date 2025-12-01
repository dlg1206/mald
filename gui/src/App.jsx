import {Navigate, Route, Routes} from 'react-router-dom';
import NavBar from './components/NavBar';
import ScanModel from './pages/ScanModel';
import 'bootstrap/dist/css/bootstrap.min.css';
import 'react-bootstrap';
import PayloadInject from "./pages/PayloadInject";

function App() {
    return (
        <>
            <NavBar/>
            <main className="p-4 bg-dark text-light" style={{minHeight: '100vh'}}>
                <Routes>
                    <Route path="/" element={<Navigate to="/monitor" replace/>}/>
                    <Route path="/monitor" element={<ScanModel/>}/>
                    <Route path="/payload-inject" element={<PayloadInject/>}/>
                </Routes>
            </main>
        </>
    );
}

export default App;