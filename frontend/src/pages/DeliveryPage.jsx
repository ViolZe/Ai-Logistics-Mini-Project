import { useState, useCallback, useEffect } from 'react'
import { MapContainer, TileLayer, Marker, Polyline, CircleMarker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import axios from 'axios'
import toast from 'react-hot-toast'
import EmptyState from '../components/EmptyState'
import InlineLoading from '../components/InlineLoading'
import MetricsCard from '../components/MetricsCard'
import StatusBanner from '../components/StatusBanner'
import {
    BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell,
} from 'recharts'

delete L.Icon.Default.prototype._getIconUrl
L.Icon.Default.mergeOptions({
    iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
    iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
    shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
})

// ─── IndexedDB helper ───────────────────────────────────────────────────────
const DB_NAME = 'delivery-app'
const DB_STORE = 'optimization'
const DB_KEY = 'last-result'

function openDB() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, 1)
        request.onupgradeneeded = (event) => {
            event.target.result.createObjectStore(DB_STORE)
        }
        request.onsuccess = (event) => resolve(event.target.result)
        request.onerror = (event) => reject(event.target.error)
    })
}

async function saveToIDB(data) {
    const db = await openDB()
    return new Promise((resolve, reject) => {
        const tx = db.transaction(DB_STORE, 'readwrite')
        tx.objectStore(DB_STORE).put(data, DB_KEY)
        tx.oncomplete = () => resolve()
        tx.onerror = (event) => reject(event.target.error)
    })
}

async function loadFromIDB() {
    const db = await openDB()
    return new Promise((resolve, reject) => {
        const tx = db.transaction(DB_STORE, 'readonly')
        const request = tx.objectStore(DB_STORE).get(DB_KEY)
        request.onsuccess = (event) => resolve(event.target.result ?? null)
        request.onerror = (event) => reject(event.target.error)
    })
}

async function clearIDB() {
    const db = await openDB()
    return new Promise((resolve, reject) => {
        const tx = db.transaction(DB_STORE, 'readwrite')
        tx.objectStore(DB_STORE).delete(DB_KEY)
        tx.oncomplete = () => resolve()
        tx.onerror = (event) => reject(event.target.error)
    })
}
// ────────────────────────────────────────────────────────────────────────────

const DEPOT = [18.5204, 73.8567]
const TRAFFIC_COLOR = { 1: 'var(--accent-green)', 2: 'var(--accent-amber)', 3: 'var(--accent-red)' }
const TRAFFIC_LABEL = { 1: 'Low', 2: 'Medium', 3: 'High' }

function FitBounds({ routes }) {
    const map = useMap()

    useEffect(() => {
        if (!routes?.length) return
        const coords = []
        routes.forEach((route) => route.stops?.forEach((stop) => coords.push([stop.lat, stop.lon])))
        coords.push(DEPOT)
        if (coords.length > 1) {
            map.fitBounds(L.latLngBounds(coords), { padding: [32, 32] })
        }
    }, [routes, map])

    return null
}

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

function RouteSidebar({ result }) {
    if (!result) return null

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {result.routes.map((route) => (
                <div
                    key={route.vehicle_id}
                    style={{
                        background: 'var(--bg-secondary)',
                        border: `1px solid ${route.color}44`,
                        borderLeft: `4px solid ${route.color}`,
                        borderRadius: 'var(--radius-sm)',
                        padding: '10px 14px',
                    }}
                >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontWeight: 700, fontSize: '0.88rem', color: route.color }}>
                            Route {route.vehicle_id + 1}
                        </span>
                        <span className="tag" style={{ fontSize: '0.7rem' }}>{route.num_stops} stops</span>
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                        <strong style={{ color: 'var(--text-primary)' }}>{route.distance_km} km</strong>
                        {route.geometry_source === 'fallback_haversine' && (
                            <span style={{ marginLeft: 6, opacity: 0.65, fontSize: '0.7rem' }}>(straight-line fallback)</span>
                        )}
                    </div>
                    {route.geometry_warning && (
                        <div style={{ marginTop: 6, fontSize: '0.72rem', color: 'var(--accent-amber)' }}>
                            {route.geometry_warning}
                        </div>
                    )}
                    <div style={{ marginTop: 6, display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                        {route.stops.map((stop) => (
                            <span
                                key={stop.id}
                                style={{
                                    fontSize: '0.68rem',
                                    background: `${route.color}1a`,
                                    color: route.color,
                                    border: `1px solid ${route.color}33`,
                                    borderRadius: 4,
                                    padding: '1px 5px',
                                }}
                            >
                                {stop.id}
                            </span>
                        ))}
                    </div>
                </div>
            ))}
        </div>
    )
}

function VehicleChart({ routes }) {
    if (!routes?.length) return null

    return (
        <ResponsiveContainer width="100%" height={160}>
            <BarChart data={routes} margin={{ left: -10, right: 8, top: 8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(67, 52, 31, 0.1)" />
                <XAxis dataKey="vehicle_id" tickFormatter={(value) => `R${value + 1}`} tick={{ fill: 'var(--text-secondary)', fontSize: 11 }} />
                <YAxis tick={{ fill: 'var(--text-secondary)', fontSize: 11 }} unit=" km" />
                <Tooltip
                    contentStyle={{ background: 'var(--bg-card-strong)', border: '1px solid var(--border)', borderRadius: 12, fontSize: '0.82rem' }}
                    formatter={(value) => [`${value} km`, 'Distance']}
                    labelFormatter={(value) => `Route ${value + 1}`}
                />
                <Bar dataKey="distance_km" radius={[4, 4, 0, 0]}>
                    {routes.map((route) => <Cell key={route.vehicle_id} fill={route.color} />)}
                </Bar>
            </BarChart>
        </ResponsiveContainer>
    )
}

export default function DeliveryPage() {
    const [result, setResult] = useState(null)
    const [showMap, setShowMap] = useState(true)
    const [showAdvanced, setShowAdvanced] = useState(false)
    const [appSummary, setAppSummary] = useState(null)
    const [summaryError, setSummaryError] = useState('')
    const [etaForm, setEtaForm] = useState({ distance_km: 8.5, hour_of_day: 9, traffic_level: 2 })
    const [etaResult, setEtaResult] = useState(null)
    const [modelMetrics, setModelMetrics] = useState(null)
    const [nClusters, setNClusters] = useState('')
    const [loading, setLoading] = useState({})

    const setLoad = (key, value) => setLoading((current) => ({ ...current, [key]: value }))
    const deliveryRows = appSummary?.datasets?.delivery?.rows

    useEffect(() => {
        let cancelled = false

        async function loadSummary() {
            try {
                const { data } = await axios.get('/api/meta/summary')
                if (!cancelled) {
                    setAppSummary(data)
                    setSummaryError('')
                }
            } catch (error) {
                if (!cancelled) {
                    setSummaryError(error.response?.data?.detail || error.message)
                }
            }
        }

        loadSummary()
        return () => {
            cancelled = true
        }
    }, [])

    // One-time migration cleanup: remove stale localStorage key from old storage strategy
    useEffect(() => {
        window.localStorage.removeItem('delivery-last-optimize')
    }, [])

    useEffect(() => {
        let cancelled = false

        async function loadSavedOptimization() {
            try {
                const { data } = await axios.get('/api/delivery/last-optimize')
                if (!cancelled) {
                    setResult(data)
                    setShowMap(true)
                }
            } catch (error) {
                if (error.response?.status === 404 && !cancelled) {
                    // API has no result — try IndexedDB fallback
                    try {
                        const cached = await loadFromIDB()
                        if (cached && !cancelled) {
                            setResult(cached)
                            setShowMap(true)
                        }
                    } catch (idbError) {
                        console.warn('IndexedDB read failed:', idbError.message)
                    }
                } else if (!cancelled) {
                    toast.error(`Could not restore saved routes: ${error.response?.data?.detail || error.message}`)
                }
            }
        }

        loadSavedOptimization()
        return () => {
            cancelled = true
        }
    }, [])

    // Save full result to IndexedDB — no geometry stripping needed, no size limit
    useEffect(() => {
        if (!result) return
        saveToIDB(result).catch((err) => {
            console.warn('IndexedDB write failed:', err.message)
        })
    }, [result])

    const trainModel = useCallback(async () => {
        setLoad('train', true)
        try {
            const { data } = await axios.post('/api/delivery/train-eta-model')
            setModelMetrics(data)
            toast.success(`Model trained. R2 ${data.r2_score}`)
        } catch (error) {
            toast.error(`Training failed: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('train', false)
        }
    }, [])

    const runOptimize = useCallback(async () => {
        setLoad('optimize', true)
        setResult(null)
        await clearIDB() // Clear stale cached result before starting a new optimization
        try {
            const payload = {}
            if (nClusters) payload.n_clusters = parseInt(nClusters, 10)
            const { data } = await axios.post('/api/delivery/full-optimize', payload)
            setResult(data)
            setShowMap(true)
            toast.success(`Optimized ${data.num_vehicles} vehicles with ${data.improvement_percent}% distance saved`)
        } catch (error) {
            toast.error(`Optimization failed: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('optimize', false)
        }
    }, [nClusters])

    const predictEta = useCallback(async () => {
        setLoad('eta', true)
        try {
            const { data } = await axios.post('/api/delivery/predict-eta', etaForm)
            setEtaResult(data)
        } catch (error) {
            toast.error(`ETA prediction failed: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('eta', false)
        }
    }, [etaForm])

    return (
        <div className="fade-in">
            <div className="page-hero page-hero-compact">
                <div className="hero-panel hero-panel-compact">
                    <div className="hero-kicker">Dispatch planning</div>
                    <h1 className="hero-title">Delivery Planning Dashboard</h1>
                    <p className="hero-copy">
                        Group deliveries, plan routes, estimate travel time, and review route issues in one operational delivery view.
                    </p>
                    <div className="hero-meta">
                        <span className="tag tag-blue">Route grouping</span>
                        <span className="tag tag-teal">Delivery time estimates</span>
                        <span className="tag tag-amber">Map-based planning</span>
                    </div>
                </div>
                <div className="hero-aside hero-aside-compact">
                    <div>
                        <div className="hero-aside-label">Active delivery pool</div>
                        <strong>{deliveryRows?.toLocaleString?.() ?? '--'}</strong>
                    </div>
                    <p>
                        Use this view to understand delivery workload, route coverage, and route quality at a glance.
                    </p>
                </div>
            </div>

            {summaryError && (
                <StatusBanner title="Metadata unavailable">
                    Delivery dataset counts could not be loaded from the backend. Optimization still works, but labels may stay generic until `/api/meta/summary` is reachable.
                </StatusBanner>
            )}

            <div className="card-grid card-grid-4" style={{ marginBottom: 24 }}>
                <MetricsCard
                    emoji="DLV"
                    label="Total Deliveries"
                    value={result?.total_deliveries ?? (deliveryRows?.toLocaleString?.() ?? '--')}
                    colorClass="metric-blue"
                    sub={deliveryRows ? 'Active delivery workload' : 'Waiting for backend summary'}
                />
                <MetricsCard emoji="VRP" label="Vehicles Used" value={result?.num_vehicles ?? '--'} colorClass="metric-teal" sub="After grouping and route planning" />
                <MetricsCard
                    emoji="KM"
                    label="Total Route Distance"
                    value={result ? `${result.total_optimized_distance_km} km` : '--'}
                    colorClass="metric-amber"
                    sub={result ? `vs ${result.total_naive_distance_km} km without route planning` : 'Plan routes to see'}
                />
                <MetricsCard emoji="SAVE" label="Distance Saved" value={result ? `${result.improvement_percent}%` : '--'} colorClass="metric-green" sub="Compared with planning each delivery separately" />
            </div>

            <div className="card-grid card-grid-2" style={{ marginBottom: 24 }}>
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 8 }}>Delivery Route Planner</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                        Group deliveries and build route plans for the available workload.
                    </p>
                    <div className="input-group" style={{ marginBottom: 12 }}>
                        <label className="input-label">Delivery groups (blank = auto)</label>
                        <input
                            className="input"
                            type="number"
                            min={2}
                            max={12}
                            placeholder="Automatic grouping"
                            value={nClusters}
                            onChange={(event) => setNClusters(event.target.value)}
                        />
                    </div>
                    <button className="btn btn-primary" onClick={runOptimize} disabled={loading.optimize} style={{ width: '100%' }}>
                        {loading.optimize ? <InlineLoading label="Planning..." compact /> : 'Plan Delivery Routes'}
                    </button>
                </div>

                <div className="card">
                    <div className="section-title" style={{ marginBottom: 8 }}>Estimated Delivery Time</div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 14 }}>
                        <div className="input-group">
                            <label className="input-label">Distance (km)</label>
                            <input
                                className="input"
                                type="number"
                                step="0.5"
                                min={0.5}
                                max={30}
                                value={etaForm.distance_km}
                                onChange={(event) => setEtaForm((current) => ({ ...current, distance_km: parseFloat(event.target.value) }))}
                            />
                        </div>
                        <div className="input-group">
                            <label className="input-label">Hour of day ({etaForm.hour_of_day}:00)</label>
                            <input
                                type="range"
                                min={6}
                                max={22}
                                step={1}
                                value={etaForm.hour_of_day}
                                onChange={(event) => setEtaForm((current) => ({ ...current, hour_of_day: parseInt(event.target.value, 10) }))}
                                style={{ width: '100%', accentColor: 'var(--accent-blue)' }}
                            />
                        </div>
                        <div className="input-group">
                            <label className="input-label">Traffic level: {TRAFFIC_LABEL[etaForm.traffic_level]}</label>
                            <input
                                type="range"
                                min={1}
                                max={3}
                                step={1}
                                value={etaForm.traffic_level}
                                onChange={(event) => setEtaForm((current) => ({ ...current, traffic_level: parseInt(event.target.value, 10) }))}
                                style={{ width: '100%', accentColor: TRAFFIC_COLOR[etaForm.traffic_level] }}
                            />
                        </div>
                    </div>
                    <button className="btn btn-primary" onClick={predictEta} disabled={loading.eta} style={{ width: '100%', marginBottom: 10 }}>
                        {loading.eta ? <InlineLoading label="Estimating..." compact /> : 'Estimate Time'}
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

            {result && (
                <div className="fade-in" style={{ display: 'grid', gridTemplateColumns: '1fr 320px', gap: 16, marginBottom: 24 }}>
                    <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
                        <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                            <div className="section-title">
                                Delivery Map
                                <span className="section-badge">{result.n_clusters} groups · {result.num_vehicles} routes</span>
                            </div>
                            <div style={{ display: 'flex', gap: 6 }}>
                                <span className="tag tag-green">{result.improvement_percent}% saved</span>
                                <button
                                    type="button"
                                    className="btn btn-ghost"
                                    onClick={() => setShowMap((current) => !current)}
                                    style={{ padding: '6px 10px', fontSize: '0.75rem' }}
                                >
                                    {showMap ? 'Hide Map' : 'Show Map'}
                                </button>
                            </div>
                        </div>
                        {result.fallback_route_count > 0 && (
                            <div style={{ padding: '10px 18px', borderBottom: '1px solid var(--border)', color: 'var(--accent-amber)', fontSize: '0.82rem' }}>
                                {result.fallback_route_count} route{result.fallback_route_count === 1 ? '' : 's'} shown as straight-line estimates because live road routing was unavailable.
                            </div>
                        )}
                        {showMap ? (
                            <MapContainer center={DEPOT} zoom={12} style={{ height: 460, width: '100%' }} scrollWheelZoom>
                                <TileLayer
                                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                                />
                                <FitBounds routes={result.routes} />

                                <Marker position={DEPOT} icon={depotIcon}>
                                    <Popup>
                                        <strong>Depot</strong>
                                        <br />
                                        Lat: {DEPOT[0]}, Lon: {DEPOT[1]}
                                    </Popup>
                                </Marker>

                                {result.routes.map((route) => (
                                    <div key={route.vehicle_id}>
                                        {route.stops.map((stop, index) => (
                                            <CircleMarker
                                                key={stop.id}
                                                center={[stop.lat, stop.lon]}
                                                radius={7}
                                                pathOptions={{ color: '#fff', weight: 2, fillColor: route.color, fillOpacity: 0.9 }}
                                            >
                                                <Popup>
                                                    <strong>{stop.id}</strong>
                                                    <br />
                                                    Route {route.vehicle_id + 1} · Stop #{index + 1}
                                                    <br />
                                                    {stop.lat.toFixed(4)}, {stop.lon.toFixed(4)}
                                                </Popup>
                                            </CircleMarker>
                                        ))}

                                        {route.geometry?.coordinates && (
                                            <Polyline
                                                positions={route.geometry.coordinates.map((coord) => [coord[1], coord[0]])}
                                                pathOptions={{ color: route.color, weight: 3, opacity: 0.8 }}
                                            />
                                        )}
                                    </div>
                                ))}
                            </MapContainer>
                        ) : (
                            <div style={{ height: 460, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)', fontSize: '0.95rem' }}>
                                Map hidden. Click Show Map to render routes again.
                            </div>
                        )}
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                        <div className="card" style={{ flex: '0 0 auto' }}>
                            <div className="section-title" style={{ marginBottom: 12 }}>Distance by Route</div>
                            <VehicleChart routes={result.routes} />
                        </div>
                        <div className="card" style={{ flex: 1, overflowY: 'auto', maxHeight: 340 }}>
                            <div className="section-title" style={{ marginBottom: 12 }}>Route Details</div>
                            <RouteSidebar result={result} />
                        </div>
                    </div>
                </div>
            )}

            {showAdvanced && result && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <div className="section-title" style={{ marginBottom: 16 }}>
                        Optimization Comparison
                        <span className="section-badge">Advanced view</span>
                    </div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.82rem', marginBottom: 14 }}>
                        Auto-grouping method: {result.auto_k_method}. This comparison is useful for technical review and performance benchmarking.
                    </p>
                    <div className="table-wrap">
                        <table>
                            <thead>
                                <tr>
                                    <th>Metric</th>
                                    <th>Without route planning</th>
                                    <th>Planned with route optimization</th>
                                    <th>Improvement</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td>Total Distance</td>
                                    <td style={{ color: 'var(--accent-red)' }}>{result.total_naive_distance_km} km</td>
                                    <td style={{ color: 'var(--accent-green)' }}>{result.total_optimized_distance_km} km</td>
                                    <td><span className="tag tag-green">{result.improvement_percent}% saved</span></td>
                                </tr>
                                <tr>
                                    <td>Vehicles Used</td>
                                    <td style={{ color: 'var(--accent-red)' }}>{result.total_deliveries}</td>
                                    <td style={{ color: 'var(--accent-green)' }}>{result.num_vehicles}</td>
                                    <td>
                                        <span className="tag tag-green">
                                            {(((result.total_deliveries - result.num_vehicles) / result.total_deliveries) * 100).toFixed(1)}% fewer trips
                                        </span>
                                    </td>
                                </tr>
                                <tr>
                                    <td>Delivery Groups</td>
                                    <td style={{ color: 'var(--text-secondary)' }}>None (individual)</td>
                                    <td style={{ color: 'var(--accent-blue)' }}>{result.n_clusters} groups</td>
                                    <td><span className="tag tag-blue">Automatic grouping</span></td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            <div className="card" style={{ marginBottom: 24 }}>
                <div className="section-title" style={{ marginBottom: 10 }}>Advanced Analysis</div>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                    Show technical routing notes, model controls, and benchmark comparisons for reviewer use.
                </p>
                <button className="btn btn-ghost" onClick={() => setShowAdvanced((current) => !current)}>
                    {showAdvanced ? 'Hide Advanced Details' : 'Show Advanced Details'}
                </button>
                {showAdvanced && (
                    <div className="card-grid card-grid-2" style={{ marginTop: 16 }}>
                        <div className="card" style={{ marginBottom: 0 }}>
                            <div className="section-title" style={{ marginBottom: 8 }}>
                                Delivery Time Model
                            </div>
                            <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                                Train on {deliveryRows ? deliveryRows.toLocaleString() : 'the active'} delivery records and review temporal holdout metrics.
                            </p>
                            {modelMetrics && (
                                <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
                                    <span className="tag tag-green">R2 {modelMetrics.r2_score}</span>
                                    <span className="tag tag-teal">RMSE {modelMetrics.rmse_minutes} min</span>
                                    <span className="tag tag-blue">{modelMetrics.train_samples} train samples</span>
                                </div>
                            )}
                            <button className="btn btn-primary" onClick={trainModel} disabled={loading.train} style={{ width: '100%' }}>
                                {loading.train ? <InlineLoading label="Training..." compact /> : 'Train Delivery Time Model'}
                            </button>
                        </div>
                        <div className="card" style={{ marginBottom: 0 }}>
                            <div className="section-title" style={{ marginBottom: 8 }}>Technical Notes</div>
                            <div style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
                                Route grouping and map geometry may use fallback logic when external road-network services are unavailable.
                            </div>
                        </div>
                    </div>
                )}
            </div>

            {!result && (
                <div className="card">
                    <EmptyState
                        title="Plan routes to see the delivery map"
                        description={`Build a delivery plan to group ${deliveryRows ? deliveryRows.toLocaleString() : 'the active'} deliveries, assign routes, and display them on the map.`}
                        action={(
                            <button className="btn btn-primary" onClick={runOptimize} disabled={loading.optimize}>
                                {loading.optimize ? <InlineLoading label="Planning..." compact /> : 'Plan Delivery Routes'}
                            </button>
                        )}
                    />
                </div>
            )}
        </div>
    )
}