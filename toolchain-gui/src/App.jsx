import { Routes, Route } from 'react-router-dom';
import NavBar from './components/NavBar';
import ScanModel from './pages/ScanModel';

function App() {
  return (
    <>
      <NavBar />
      <main className="p-4 bg-dark text-light" style={{ minHeight: '100vh' }}>
        <Routes>
          <Route path="/scan" element={<ScanModel />} />
        </Routes>
      </main>
    </>
  );
}

export default App;