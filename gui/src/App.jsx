import {Route, Routes} from 'react-router-dom';
import NavBar from './components/NavBar';
import ScanModel from './pages/ScanModel';
import 'bootstrap/dist/css/bootstrap.min.css';
import 'react-bootstrap';

function App() {
    return (
        <>
            <NavBar/>
            <main className="p-4 bg-dark text-light" style={{minHeight: '100vh'}}>
                <Routes>
                    <Route path="/" element={<ScanModel/>}/>
                </Routes>
            </main>
        </>
    );
}

export default App;