import { useState, useCallback, useRef, useEffect } from 'react'
import { MapContainer, TileLayer, Marker, Polyline, CircleMarker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import axios from 'axios'
import toast from 'react-hot-toast'
import MetricsCard from '../components/MetricsCard'
import {
    BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell
} from 'recharts'

// Fix leaflet default icon paths
delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
    iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
    iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
    shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

// Depot: Pune city centre
const DEPOT = [18.5204, 73.8567]

// Fit map to visible bounds after data loads
function FitBounds({ routes }) {
    const map = useMap()
    useEffect(() => {
        if (!routes?.length) return
        const coords = []
        routes.forEach(r => r.stops?.forEach(s => coords.push([s.lat, s.lon])))
        coords.push(DEPOT)
        if (coords.length > 1) {
            map.fitBounds(L.latLngBounds(coords), { padding: [32, 32] })
        }
    }, [routes, map])
    return null
}

// Custom depot icon
const depotIcon = L.divIcon({
    html: `<div style="
    width:36px;height:36px;
    background:linear-gradient(135deg,hsl(38,100%,58%),hsl(28,100%,50%));
    border-radius:50% 50% 50% 0;
    transform:rotate(-45deg);
    border:3px solid #fff;
    box-shadow:0 4px 12px rgba(0,0,0,0.4);
  "></div>`,
    iconSize: [36, 36],
    iconAnchor: [18, 36],
    className: '',
})

function makeStopIcon(color) {
    return L.divIcon({
        html: `<div style="
      width:16px;height:16px;
      background:${color};
      border-radius:50%;
      border:2.5px solid #fff;
      box-shadow:0 2px 6px rgba(0,0,0,0.4);
    "></div>`,
        iconSize: [16, 16],
        iconAnchor: [8, 8],
        className: '',
    })
}

// ETA Traffic slider colours
const TRAFFIC_COLOR = { 1: 'var(--accent-green)', 2: 'var(--accent-amber)', 3: 'var(--accent-red)' }
const TRAFFIC_LABEL = { 1: '🟢 Low', 2: '🟡 Medium', 3: '🔴 High' }

// ── Route summary sidebar ─────────────────────────────────────────────────────
function RouteSidebar({ result }) {
    if (!result) return null
    const { routes, total_optimized_distance_km, total_naive_distance_km, improvement_percent, num_vehicles } = result

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {routes.map(r => (
                <div key={r.vehicle_id} style={{
                    background: 'var(--bg-secondary)',
                    border: `1px solid ${r.color}44`,
                    borderLeft: `4px solid ${r.color}`,
                    borderRadius: 'var(--radius-sm)',
                    padding: '10px 14px',
                }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontWeight: 700, fontSize: '0.88rem', color: r.color }}>
                            🚚 Vehicle {r.vehicle_id + 1}
                        </span>
                        <span className="tag" style={{ fontSize: '0.7rem' }}>{r.num_stops} stops</span>
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                        <strong style={{ color: 'var(--text-primary)' }}>{r.distance_km} km</strong>
                        {r.geometry_source === 'fallback_haversine' && (
                            <span style={{ marginLeft: 6, opacity: 0.5, fontSize: '0.7rem' }}>(haversine)</span>
                        )}
                    </div>
                    <div style={{ marginTop: 6, display: 'flex', flexWrap: 'wrap', gap: 3 }}>
                        {r.stops.map((s, i) => (
                            <span key={i} style={{ fontSize: '0.68rem', background: `${r.color}1a`, color: r.color, border: `1px solid ${r.color}33`, borderRadius: 4, padding: '1px 5px' }}>
                                {s.id}
                            </span>
                        ))}
                    </div>
                </div>
            ))}
        </div>
    )
}

// ── Vehicle distance bar chart ────────────────────────────────────────────────
function VehicleChart({ routes }) {
    if (!routes?.length) return null
    return (
        <ResponsiveContainer width="100%" height={160}>
            <BarChart data={routes} margin={{ left: -10, right: 8, top: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsla(220,30%,60%,0.08)" />
                <XAxis dataKey="vehicle_id" tickFormatter={v => `V${v + 1}`} tick={{ fill: 'hsl(220,10%,55%)', fontSize: 11 }} />
                <YAxis tick={{ fill: 'hsl(220,10%,55%)', fontSize: 11 }} unit=" km" />
                <Tooltip
                    contentStyle={{ background: 'hsl(220,16%,15%)', border: '1px solid hsla(220,30%,60%,0.12)', borderRadius: 8, fontSize: '0.82rem' }}
                    formatter={(v) => [`${v} km`, 'Distance']}
                    labelFormatter={v => `Vehicle ${v + 1}`}
                />
                <Bar dataKey="distance_km" radius={[4, 4, 0, 0]}>
                    {routes.map((r, i) => <Cell key={i} fill={r.color} />)}
                </Bar>
            </BarChart>
        </ResponsiveContainer>
    )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function DeliveryPage() {
    const [result, setResult] = useState(null)
    const [etaForm, setEtaForm] = useState({ distance_km: 8.5, hour_of_day: 9, traffic_level: 2 })
    const [etaResult, setEtaResult] = useState(null)
    const [modelMetrics, setModelMetrics] = useState(null)
    const [nClusters, setNClusters] = useState('')
    const [loading, setLoading] = useState({})

    const setLoad = (k, v) => setLoading(l => ({ ...l, [k]: v }))

    // Train ETA model
    const trainModel = useCallback(async () => {
        setLoad('train', true)
        try {
            const { data } = await axios.post('/api/delivery/train-eta-model')
            setModelMetrics(data)
            toast.success(`Model trained — R² ${data.r2_score}`)
        } catch (e) {
            toast.error('Training failed: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('train', false) }
    }, [])

    // Full optimize pipeline
    const runOptimize = useCallback(async () => {
        setLoad('optimize', true)
        setResult(null)
        try {
            const payload = {}
            if (nClusters) payload.n_clusters = parseInt(nClusters, 10)
            const { data } = await axios.post('/api/delivery/full-optimize', payload)
            setResult(data)
            toast.success(`Optimized! ${data.improvement_percent}% distance saved across ${data.num_vehicles} vehicles`)
        } catch (e) {
            toast.error('Optimization error: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('optimize', false) }
    }, [nClusters])

    // ETA prediction
    const predictEta = useCallback(async () => {
        setLoad('eta', true)
        try {
            const { data } = await axios.post('/api/delivery/predict-eta', etaForm)
            setEtaResult(data)
        } catch (e) {
            toast.error('ETA prediction failed: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('eta', false) }
    }, [etaForm])

    return (
        <div className="fade-in">
            {/* Header */}
            <div style={{ marginBottom: 28 }}>
                <h1 style={{ fontSize: '1.6rem', fontWeight: 800, marginBottom: 6 }}>
                    🗺️ Delivery Route Optimization
                </h1>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem' }}>
                    K-Means clustering · Gradient Boosting ETA prediction · Clarke-Wright VRP · OSRM road routing
                </p>
            </div>

            {/* Metrics row */}
            <div className="card-grid card-grid-4" style={{ marginBottom: 24 }}>
                <MetricsCard emoji="📦" label="Total Deliveries" value={result?.total_deliveries ?? '500'} colorClass="metric-blue" sub="Simulated dataset (Pune)" />
                <MetricsCard emoji="🚚" label="Vehicles Used" value={result?.num_vehicles ?? '—'} colorClass="metric-teal" sub="After VRP clustering" />
                <MetricsCard emoji="📏" label="Optimized Distance" value={result ? `${result.total_optimized_distance_km} km` : '—'} colorClass="metric-amber" sub={result ? `vs ${result.total_naive_distance_km} km naive` : 'Run optimizer to see'} />
                <MetricsCard emoji="⬇️" label="Distance Saved" value={result ? `${result.improvement_percent}%` : '—'} colorClass="metric-green" sub="Clarke-Wright vs naive" />
            </div>

            {/* Controls row */}
            <div className="card-grid card-grid-3" style={{ marginBottom: 24 }}>
                {/* ETA Model */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 8 }}>🧠 ETA Model
                        <span className="section-badge">Gradient Boosting</span>
                    </div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                        Trains on 500 delivery records. Reports RMSE and R² on held-out test set.
                    </p>
                    {modelMetrics && (
                        <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
                            <span className="tag tag-green">R² {modelMetrics.r2_score}</span>
                            <span className="tag tag-teal">RMSE {modelMetrics.rmse_minutes} min</span>
                            <span className="tag tag-blue">{modelMetrics.train_samples} train samples</span>
                        </div>
                    )}
                    <button className="btn btn-primary" onClick={trainModel} disabled={loading.train} style={{ width: '100%' }}>
                        {loading.train ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Training…</> : '🧠 Train ETA Model'}
                    </button>
                </div>

                {/* Optimizer */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 8 }}>⚡ Route Optimizer</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                        Cluster → VRP → OSRM routes in one pipeline call.
                    </p>
                    <div className="input-group" style={{ marginBottom: 12 }}>
                        <label className="input-label">Number of clusters (blank = auto)</label>
                        <input
                            className="input"
                            type="number"
                            min={2} max={12}
                            placeholder="Auto (elbow method)"
                            value={nClusters}
                            onChange={e => setNClusters(e.target.value)}
                        />
                    </div>
                    <button className="btn btn-primary" onClick={runOptimize} disabled={loading.optimize} style={{ width: '100%' }}>
                        {loading.optimize
                            ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Optimizing…</>
                            : '⚡ Run Full Optimizer'}
                    </button>
                </div>

                {/* ETA Predictor */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 8 }}>⏱️ ETA Predictor</div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 14 }}>
                        <div className="input-group">
                            <label className="input-label">Distance (km)</label>
                            <input className="input" type="number" step="0.5" min={0.5} max={30}
                                value={etaForm.distance_km}
                                onChange={e => setEtaForm(f => ({ ...f, distance_km: parseFloat(e.target.value) }))}
                            />
                        </div>
                        <div className="input-group">
                            <label className="input-label">Hour of Day ({etaForm.hour_of_day}:00)</label>
                            <input type="range" min={6} max={22} step={1}
                                value={etaForm.hour_of_day}
                                onChange={e => setEtaForm(f => ({ ...f, hour_of_day: parseInt(e.target.value) }))}
                                style={{ width: '100%', accentColor: 'var(--accent-blue)' }}
                            />
                        </div>
                        <div className="input-group">
                            <label className="input-label">Traffic: {TRAFFIC_LABEL[etaForm.traffic_level]}</label>
                            <input type="range" min={1} max={3} step={1}
                                value={etaForm.traffic_level}
                                onChange={e => setEtaForm(f => ({ ...f, traffic_level: parseInt(e.target.value) }))}
                                style={{ width: '100%', accentColor: TRAFFIC_COLOR[etaForm.traffic_level] }}
                            />
                        </div>
                    </div>
                    <button className="btn btn-primary" onClick={predictEta} disabled={loading.eta} style={{ width: '100%', marginBottom: 10 }}>
                        {loading.eta ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Predicting…</> : '⏱️ Predict ETA'}
                    </button>
                    {etaResult && (
                        <div className="slide-in" style={{ padding: '12px 14px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 2 }}>Predicted delivery time</div>
                            <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--accent-teal)', lineHeight: 1 }}>
                                {etaResult.predicted_duration_min} <span style={{ fontSize: '1rem', fontWeight: 600 }}>min</span>
                            </div>
                        </div>
                    )}
                </div>
            </div>

            {/* Map + Sidebar */}
            {result && (
                <div className="fade-in" style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 16, marginBottom: 24 }}>
                    {/* Map */}
                    <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
                        <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                            <div className="section-title">🗺️ Delivery Map
                                <span className="section-badge">{result.n_clusters} clusters · {result.num_vehicles} vehicles</span>
                            </div>
                            <div style={{ display: 'flex', gap: 6 }}>
                                <span className="tag tag-green">⬇️ {result.improvement_percent}% saved</span>
                            </div>
                        </div>
                        <MapContainer
                            center={DEPOT}
                            zoom={12}
                            style={{ height: 460, width: '100%' }}
                            scrollWheelZoom={true}
                        >
                            <TileLayer
                                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                            />
                            <FitBounds routes={result.routes} />

                            {/* Depot marker */}
                            <Marker position={DEPOT} icon={depotIcon}>
                                <Popup>
                                    <strong>🏠 Depot</strong><br />
                                    Lat: {DEPOT[0]}, Lon: {DEPOT[1]}
                                </Popup>
                            </Marker>

                            {/* Routes */}
                            {result.routes.map(route => {
                                const icon = makeStopIcon(route.color)
                                return (
                                    <div key={route.vehicle_id}>
                                        {/* Stop markers */}
                                        {route.stops.map((stop, i) => (
                                            <CircleMarker
                                                key={stop.id}
                                                center={[stop.lat, stop.lon]}
                                                radius={7}
                                                pathOptions={{ color: '#fff', weight: 2, fillColor: route.color, fillOpacity: 0.9 }}
                                            >
                                                <Popup>
                                                    <strong>{stop.id}</strong><br />
                                                    Vehicle {route.vehicle_id + 1} · Stop #{i + 1}<br />
                                                    {stop.lat.toFixed(4)}, {stop.lon.toFixed(4)}
                                                </Popup>
                                            </CircleMarker>
                                        ))}

                                        {/* Route polyline from geometry */}
                                        {route.geometry?.coordinates && (
                                            <Polyline
                                                positions={route.geometry.coordinates.map(c => [c[1], c[0]])}
                                                pathOptions={{ color: route.color, weight: 3, opacity: 0.8 }}
                                            />
                                        )}
                                    </div>
                                )
                            })}
                        </MapContainer>
                    </div>

                    {/* Sidebar */}
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                        <div className="card" style={{ flex: '0 0 auto' }}>
                            <div className="section-title" style={{ marginBottom: 12 }}>📊 Distance by Vehicle</div>
                            <VehicleChart routes={result.routes} />
                        </div>
                        <div className="card" style={{ flex: 1, overflowY: 'auto', maxHeight: 340 }}>
                            <div className="section-title" style={{ marginBottom: 12 }}>🚚 Route Details</div>
                            <RouteSidebar result={result} />
                        </div>
                    </div>
                </div>
            )}

            {/* Comparison table */}
            {result && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <div className="section-title" style={{ marginBottom: 16 }}>📈 Optimization Comparison
                        <span className="section-badge">Academic result</span>
                    </div>
                    <div className="table-wrap">
                        <table>
                            <thead>
                                <tr>
                                    <th>Metric</th>
                                    <th>Naive (Out-&-Back)</th>
                                    <th>AI-Optimized (Clarke-Wright)</th>
                                    <th>Improvement</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td>Total Distance</td>
                                    <td style={{ color: 'var(--accent-red)' }}>{result.total_naive_distance_km} km</td>
                                    <td style={{ color: 'var(--accent-green)' }}>{result.total_optimized_distance_km} km</td>
                                    <td>
                                        <span className="tag tag-green">⬇️ {result.improvement_percent}%</span>
                                    </td>
                                </tr>
                                <tr>
                                    <td>Vehicles Used</td>
                                    <td style={{ color: 'var(--accent-red)' }}>{result.total_deliveries}</td>
                                    <td style={{ color: 'var(--accent-green)' }}>{result.num_vehicles}</td>
                                    <td>
                                        <span className="tag tag-green">
                                            ⬇️ {(((result.total_deliveries - result.num_vehicles) / result.total_deliveries) * 100).toFixed(1)}% fewer trips
                                        </span>
                                    </td>
                                </tr>
                                <tr>
                                    <td>Delivery Groups</td>
                                    <td style={{ color: 'var(--text-secondary)' }}>None (individual)</td>
                                    <td style={{ color: 'var(--accent-blue)' }}>{result.n_clusters} clusters</td>
                                    <td><span className="tag tag-blue">K-Means auto-grouped</span></td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            {/* Empty state */}
            {!result && (
                <div className="card" style={{ textAlign: 'center', padding: '60px 32px' }}>
                    <div style={{ fontSize: '3.5rem', marginBottom: 16 }}>🗺️</div>
                    <div style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: 8 }}>Run the optimizer to see routes</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', maxWidth: 380, margin: '0 auto 20px' }}>
                        The full pipeline will cluster 500 deliveries into groups, solve VRP with Clarke-Wright, and overlay routes on a live map.
                    </p>
                    <button className="btn btn-primary" onClick={runOptimize} disabled={loading.optimize}>
                        {loading.optimize ? '⏳ Running…' : '⚡ Run Full Optimizer'}
                    </button>
                </div>
            )}
        </div>
    )
}
