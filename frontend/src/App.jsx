import { Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import Navbar from './components/Navbar'
import WarehousePage from './pages/WarehousePage'
import DeliveryPage from './pages/DeliveryPage'

export default function App() {
    return (
        <div className="app-layout">
            <Navbar />
            <main className="page-container fade-in">
                <Routes>
                    <Route path="/" element={<Navigate to="/warehouse" replace />} />
                    <Route path="/warehouse" element={<WarehousePage />} />
                    <Route path="/delivery" element={<DeliveryPage />} />
                </Routes>
            </main>
            <Toaster
                position="bottom-right"
                toastOptions={{
                    style: {
                        background: 'hsl(220, 16%, 15%)',
                        color: 'hsl(220, 15%, 95%)',
                        border: '1px solid hsla(220, 30%, 60%, 0.12)',
                        fontFamily: 'Inter, system-ui, sans-serif',
                        fontSize: '0.88rem',
                    },
                }}
            />
        </div>
    )
}
