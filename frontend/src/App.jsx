import { Suspense, lazy } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import Navbar from './components/Navbar'

const WarehousePage = lazy(() => import('./pages/WarehousePage'))
const DeliveryPage = lazy(() => import('./pages/DeliveryPage'))

export default function App() {
    return (
        <div className="app-layout">
            <Navbar />
            <Suspense
                fallback={
                    <main className="page-container">
                        <div className="loading-panel">
                            <span className="spinner" />
                            <div className="loading-title">Loading dashboard</div>
                            <div className="loading-copy">Preparing the logistics workspace and charts.</div>
                        </div>
                    </main>
                }
            >
                <main className="page-container fade-in">
                    <Routes>
                        <Route path="/" element={<Navigate to="/warehouse" replace />} />
                        <Route path="/warehouse" element={<WarehousePage />} />
                        <Route path="/delivery" element={<DeliveryPage />} />
                    </Routes>
                </main>
            </Suspense>
            <Toaster
                position="bottom-right"
                toastOptions={{
                    style: {
                        background: 'var(--bg-card)',
                        color: 'var(--text-primary)',
                        border: '1px solid var(--border)',
                        fontFamily: 'var(--font)',
                        fontSize: '0.88rem',
                    },
                }}
            />
        </div>
    )
}
