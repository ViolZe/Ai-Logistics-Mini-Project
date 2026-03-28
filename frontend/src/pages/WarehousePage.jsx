import { useState, useCallback } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'
import MetricsCard from '../components/MetricsCard'

const ALL_ITEMS = [
    "Engine Oil", "Oil Filter", "Air Filter", "Spark Plug", "Brake Pad",
    "Wiper Blade", "Coolant", "Transmission Fluid", "Battery", "Headlight Bulb",
    "Tail Light", "Fuel Filter", "Timing Belt", "Alternator", "Starter Motor",
    "Radiator", "Thermostat", "Water Pump", "Power Steering Fluid", "Clutch Plate",
    "Shock Absorber", "CV Joint", "Tie Rod", "Ball Joint", "Brake Disc",
    "Exhaust Pipe", "Oxygen Sensor", "MAF Sensor", "Cabin Filter", "TPMS Sensor",
]

const AISLE_LABEL = ['A', 'B', 'C', 'D', 'E', 'F']

// Intensity → RGBA color
function intensityColor(v) {
    const r = Math.round(20 + v * 220)
    const g = Math.round(20 + (1 - v) * 100)
    const b = Math.round(20 + (1 - v) * 60)
    return `rgba(${r},${g},${b},0.9)`
}

// ── Heatmap Component ──────────────────────────────────────────────────────────
function WarehouseHeatmap({ data }) {
    const [hovered, setHovered] = useState(null)
    if (!data) return null

    const { grid, items } = data
    const SHELVES = grid[0]?.length || 5

    return (
        <div>
            <div className="section-header">
                <div className="section-title">🔥 Congestion Heatmap
                    <span className="section-badge">{data.total_picks?.toLocaleString()} total picks</span>
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    <span>Low</span>
                    <div style={{
                        width: 80, height: 8, borderRadius: 4,
                        background: 'linear-gradient(to right, rgba(20,20,20,0.9), rgba(240,120,20,0.9))'
                    }} />
                    <span>High</span>
                </div>
            </div>

            <div style={{ display: 'flex', gap: 16 }}>
                {/* Grid */}
                <div style={{ flex: 1 }}>
                    {/* Shelf headers */}
                    <div style={{ display: 'grid', gridTemplateColumns: `44px repeat(${SHELVES}, 1fr)`, gap: 4, marginBottom: 4 }}>
                        <div />
                        {Array.from({ length: SHELVES }, (_, s) => (
                            <div key={s} style={{ textAlign: 'center', fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 600 }}>
                                S{s + 1}
                            </div>
                        ))}
                    </div>
                    {grid.map((row, aisle) => (
                        <div
                            key={aisle}
                            style={{ display: 'grid', gridTemplateColumns: `44px repeat(${SHELVES}, 1fr)`, gap: 4, marginBottom: 4 }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 700 }}>
                                {AISLE_LABEL[aisle]}
                            </div>
                            {row.map((intensity, shelf) => {
                                const item = items.find(i => i.aisle === aisle && i.shelf === shelf)
                                return (
                                    <div
                                        key={shelf}
                                        className="heatmap-cell"
                                        style={{ background: intensityColor(intensity), position: 'relative' }}
                                        onMouseEnter={() => setHovered(item)}
                                        onMouseLeave={() => setHovered(null)}
                                    >
                                        <span style={{ fontSize: '0.55rem', color: intensity > 0.5 ? '#fff' : 'rgba(255,255,255,0.6)', overflow: 'hidden', maxWidth: '100%', display: 'block', textOverflow: 'ellipsis', whiteSpace: 'nowrap', padding: '0 2px' }}>
                                            {item?.item?.split(' ')[0]}
                                        </span>
                                        <span style={{ fontSize: '0.5rem', color: intensity > 0.5 ? 'rgba(255,255,255,0.8)' : 'rgba(255,255,255,0.4)' }}>
                                            {item?.pick_count}
                                        </span>
                                    </div>
                                )
                            })}
                        </div>
                    ))}
                </div>
            </div>

            {/* Tooltip */}
            {hovered && (
                <div style={{ marginTop: 12, padding: '10px 16px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.85rem' }}>
                    <strong>{hovered.item}</strong> — Aisle {AISLE_LABEL[hovered.aisle]}, Shelf S{hovered.shelf + 1}
                    &nbsp;·&nbsp; <span style={{ color: 'var(--accent-amber)' }}>{hovered.pick_count} picks</span>
                    &nbsp;·&nbsp; Intensity: <span style={{ color: 'var(--accent-teal)' }}>{(hovered.intensity * 100).toFixed(1)}%</span>
                </div>
            )}
        </div>
    )
}

// ── Picking Path Visualizer ────────────────────────────────────────────────────
function PickingPath({ pathResult }) {
    if (!pathResult || !pathResult.path_coordinates) return null
    const { path_coordinates, optimized_order, optimized_distance_units, baseline_random_distance_units, improvement_percent } = pathResult

    const CELL_W = 80, CELL_H = 64, PAD = 40
    const COLS = 5, ROWS = 6
    const W = COLS * CELL_W + PAD * 2
    const H = ROWS * CELL_H + PAD * 2

    const getPos = (aisle, shelf) => ({
        x: PAD + shelf * CELL_W + CELL_W / 2,
        y: PAD + aisle * CELL_H + CELL_H / 2,
    })

    const pathPoints = path_coordinates.map(p => {
        if (p.item === 'DEPOT') return { x: PAD - 20, y: PAD - 20 }
        return getPos(p.aisle, p.shelf)
    })
    const polyline = pathPoints.map(p => `${p.x},${p.y}`).join(' ')

    return (
        <div>
            <div className="section-header" style={{ marginBottom: 12 }}>
                <div className="section-title">📍 Optimized Picking Path</div>
                <div style={{ display: 'flex', gap: 8 }}>
                    <span className="tag tag-green">Saved {improvement_percent}%</span>
                    <span className="tag tag-blue">{optimized_distance_units} units optimized</span>
                    <span className="tag" style={{ color: 'var(--text-muted)' }}>{baseline_random_distance_units} units random</span>
                </div>
            </div>

            <div className="path-svg-wrap" style={{ overflowX: 'auto' }}>
                <svg width={W} height={H} style={{ display: 'block' }}>
                    {/* Grid cells */}
                    {Array.from({ length: ROWS }, (_, aisle) =>
                        Array.from({ length: COLS }, (_, shelf) => {
                            const { x, y } = getPos(aisle, shelf)
                            return (
                                <rect key={`${aisle}-${shelf}`}
                                    x={x - CELL_W / 2 + 2} y={y - CELL_H / 2 + 2}
                                    width={CELL_W - 4} height={CELL_H - 4}
                                    rx={6}
                                    fill="hsla(220,18%,18%,0.8)"
                                    stroke="hsla(220,30%,60%,0.08)"
                                    strokeWidth={1}
                                />
                            )
                        })
                    )}
                    {/* Aisle labels */}
                    {AISLE_LABEL.map((label, i) => (
                        <text key={label} x={12} y={PAD + i * CELL_H + CELL_H / 2 + 4}
                            fill="hsla(220,10%,50%,0.8)" fontSize={11} fontWeight="700">{label}</text>
                    ))}

                    {/* Path line */}
                    <polyline
                        points={polyline}
                        fill="none"
                        stroke="hsla(175,80%,48%,0.6)"
                        strokeWidth={2}
                        strokeDasharray="6 3"
                    />

                    {/* Stop circles */}
                    {path_coordinates.map((p, idx) => {
                        if (p.item === 'DEPOT') return null
                        const { x, y } = getPos(p.aisle, p.shelf)
                        const isHighlighted = true
                        return (
                            <g key={idx}>
                                <circle cx={x} cy={y} r={18} fill="hsla(210,100%,56%,0.15)" stroke="hsla(210,100%,56%,0.5)" strokeWidth={1.5} />
                                <text x={x} y={y - 4} textAnchor="middle" fill="hsl(210,100%,70%)" fontSize={9} fontWeight="700">
                                    {idx}
                                </text>
                                <text x={x} y={y + 7} textAnchor="middle" fill="hsl(220,10%,70%)" fontSize={7}>
                                    {p.item.split(' ').slice(0, 2).join(' ')}
                                </text>
                            </g>
                        )
                    })}

                    {/* Depot marker */}
                    <g>
                        <rect x={4} y={4} width={36} height={28} rx={6} fill="hsla(38,100%,58%,0.2)" stroke="hsla(38,100%,58%,0.6)" strokeWidth={1.5} />
                        <text x={22} y={14} textAnchor="middle" fill="hsl(38,100%,65%)" fontSize={8} fontWeight="700">DEPOT</text>
                        <text x={22} y={26} textAnchor="middle" fill="hsl(38,100%,65%)" fontSize={10}>🏠</text>
                    </g>
                </svg>
            </div>

            {/* Ordered pick list */}
            <div style={{ marginTop: 12, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {optimized_order.map((item, i) => (
                    <span key={i} className="tag tag-blue">
                        <span style={{ opacity: 0.5, marginRight: 2 }}>#{i + 1}</span> {item}
                    </span>
                ))}
            </div>
        </div>
    )
}

// ── Association Rules Table ────────────────────────────────────────────────────
function RulesTable({ rules }) {
    if (!rules?.length) return null
    return (
        <div>
            <div className="section-header">
                <div className="section-title">🔗 Association Rules
                    <span className="section-badge">{rules.length} rules</span>
                </div>
            </div>
            <div className="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>If customer picks…</th>
                            <th>They also need…</th>
                            <th>Confidence</th>
                            <th>Lift</th>
                            <th>Support</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rules.slice(0, 15).map((r, i) => (
                            <tr key={i}>
                                <td>
                                    {r.antecedents.map(a => <span key={a} className="tag tag-amber" style={{ marginRight: 4 }}>{a}</span>)}
                                </td>
                                <td>
                                    {r.consequents.map(c => <span key={c} className="tag tag-teal" style={{ marginRight: 4 }}>{c}</span>)}
                                </td>
                                <td>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                                        <div className="progress-bar-wrap" style={{ width: 60 }}>
                                            <div className="progress-bar-fill" style={{ width: `${r.confidence * 100}%`, background: 'var(--accent-teal)' }} />
                                        </div>
                                        <span style={{ color: 'var(--accent-teal)', fontWeight: 600 }}>{(r.confidence * 100).toFixed(0)}%</span>
                                    </div>
                                </td>
                                <td><span style={{ color: r.lift > 2 ? 'var(--accent-green)' : 'var(--text-primary)', fontWeight: 600 }}>{r.lift.toFixed(2)}×</span></td>
                                <td style={{ color: 'var(--text-secondary)' }}>{(r.support * 100).toFixed(1)}%</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    )
}

// ── Main Page ──────────────────────────────────────────────────────────────────
export default function WarehousePage() {
    const [heatmapData, setHeatmapData] = useState(null)
    const [rulesData, setRulesData] = useState(null)
    const [pathResult, setPathResult] = useState(null)
    const [predictions, setPredictions] = useState(null)

    const [selectedItems, setSelectedItems] = useState([])
    const [cartItems, setCartItems] = useState([])
    const [loading, setLoading] = useState({})

    const setLoad = (key, val) => setLoading(l => ({ ...l, [key]: val }))

    const loadHeatmap = useCallback(async () => {
        setLoad('heatmap', true)
        try {
            const { data } = await axios.get('/api/warehouse/heatmap')
            setHeatmapData(data)
            toast.success('Heatmap loaded')
        } catch (e) {
            toast.error('Failed to load heatmap: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('heatmap', false) }
    }, [])

    const loadRules = useCallback(async () => {
        setLoad('rules', true)
        try {
            const { data } = await axios.get('/api/warehouse/association-rules?min_support=0.05&min_confidence=0.35')
            setRulesData(data)
            toast.success(`${data.rules.length} rules found`)
        } catch (e) {
            toast.error('Failed to load rules: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('rules', false) }
    }, [])

    const optimizePath = useCallback(async () => {
        if (!selectedItems.length) { toast.error('Select at least 1 item'); return }
        setLoad('path', true)
        try {
            const { data } = await axios.post('/api/warehouse/optimize-path', { items: selectedItems })
            setPathResult(data)
            toast.success(`Path optimized — ${data.improvement_percent}% saved`)
        } catch (e) {
            toast.error('Path optimizer error: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('path', false) }
    }, [selectedItems])

    const predictNext = useCallback(async () => {
        if (!cartItems.length) { toast.error('Add items to cart first'); return }
        setLoad('predict', true)
        try {
            const { data } = await axios.post('/api/warehouse/predict-sequence', { current_cart: cartItems })
            setPredictions(data.predictions)
            toast.success('Predictions ready')
        } catch (e) {
            toast.error('Prediction error: ' + (e.response?.data?.detail || e.message))
        } finally { setLoad('predict', false) }
    }, [cartItems])

    const toggleItem = (item) => {
        setSelectedItems(prev => prev.includes(item) ? prev.filter(i => i !== item) : [...prev, item])
    }
    const toggleCart = (item) => {
        setCartItems(prev => prev.includes(item) ? prev.filter(i => i !== item) : [...prev, item])
    }

    return (
        <div className="fade-in">
            {/* Page header */}
            <div style={{ marginBottom: 28 }}>
                <h1 style={{ fontSize: '1.6rem', fontWeight: 800, marginBottom: 6 }}>
                    🏭 Warehouse Route Optimization
                </h1>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem' }}>
                    FP-Growth association rules · Random Forest sequence prediction · Nearest-neighbor TSP path optimizer
                </p>
            </div>

            {/* Metrics row */}
            <div className="card-grid card-grid-4" style={{ marginBottom: 24 }}>
                <MetricsCard emoji="📦" label="Items in Catalog" value={30} colorClass="metric-blue" sub="30 SKUs across 6 aisles" />
                <MetricsCard emoji="🛒" label="Orders Analyzed" value="2,000" colorClass="metric-teal" sub="Historical order dataset" />
                <MetricsCard emoji="🔗" label="Rules Found" value={rulesData?.rules?.length ?? '—'} colorClass="metric-amber" sub="Min support 5%, confidence 35%" />
                <MetricsCard emoji="⬇️" label="Path Improvement" value={pathResult ? `${pathResult.improvement_percent}%` : '—'} colorClass="metric-green" sub="vs. random picking order" />
            </div>

            {/* Controls row */}
            <div className="card-grid card-grid-3" style={{ marginBottom: 24 }}>
                {/* Heatmap card */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>🔥 Heatmap</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                        Visualize picking frequency per warehouse grid cell from 2,000 orders.
                    </p>
                    <button className="btn btn-primary" onClick={loadHeatmap} disabled={loading.heatmap} style={{ width: '100%' }}>
                        {loading.heatmap ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Loading…</> : '🔥 Load Heatmap'}
                    </button>
                </div>

                {/* Rules card */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>🔗 FP-Growth Rules</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                        Discover frequently co-picked item combinations using FP-Growth.
                    </p>
                    <button className="btn btn-primary" onClick={loadRules} disabled={loading.rules} style={{ width: '100%' }}>
                        {loading.rules ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Mining…</> : '🔗 Mine Rules'}
                    </button>
                </div>

                {/* Path card */}
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>📍 Path Optimizer</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 10 }}>
                        Select items to pick, get an optimized nearest-neighbor path.
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, maxHeight: 80, overflowY: 'auto', marginBottom: 10 }}>
                        {ALL_ITEMS.slice(0, 12).map(item => (
                            <span
                                key={item}
                                className={`tag ${selectedItems.includes(item) ? 'tag-blue' : ''}`}
                                style={{ cursor: 'pointer' }}
                                onClick={() => toggleItem(item)}
                            >
                                {selectedItems.includes(item) ? '✓ ' : ''}{item.split(' ')[0]}
                            </span>
                        ))}
                    </div>
                    <button className="btn btn-primary" onClick={optimizePath} disabled={loading.path || !selectedItems.length} style={{ width: '100%' }}>
                        {loading.path ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Optimizing…</> : `📍 Optimize (${selectedItems.length} items)`}
                    </button>
                </div>
            </div>

            {/* AI Sequence Predictor */}
            <div className="card" style={{ marginBottom: 24 }}>
                <div className="section-title" style={{ marginBottom: 12 }}>🤖 AI Sequence Predictor
                    <span className="section-badge">Random Forest</span>
                </div>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                    Build a cart and let the AI predict what to pick next based on patterns learned from 2,000 historical orders.
                </p>
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 12 }}>
                    <div style={{ flex: 1, minWidth: 200 }}>
                        <div className="input-label" style={{ marginBottom: 6 }}>Current Cart (click to add)</div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 8 }}>
                            {ALL_ITEMS.map(item => (
                                <span
                                    key={item}
                                    className={`tag ${cartItems.includes(item) ? 'tag-teal' : ''}`}
                                    style={{ cursor: 'pointer', fontSize: '0.7rem' }}
                                    onClick={() => toggleCart(item)}
                                >
                                    {cartItems.includes(item) ? '✓ ' : ''}{item}
                                </span>
                            ))}
                        </div>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'flex-end' }}>
                        <button className="btn btn-primary" onClick={predictNext} disabled={loading.predict || !cartItems.length}>
                            {loading.predict ? <><span className="spinner" style={{ width: 14, height: 14, borderWidth: 2 }} /> Predicting…</> : '🤖 Predict Next Items'}
                        </button>
                        <button className="btn btn-ghost" onClick={() => { setCartItems([]); setPredictions(null) }}>Clear Cart</button>
                    </div>
                </div>

                {predictions && (
                    <div className="slide-in">
                        <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: 8 }}>Top suggestions:</div>
                        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                            {predictions.map((p, i) => (
                                <div key={i} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '8px 14px' }}>
                                    <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>#{i + 1} {p.item}</div>
                                    <div style={{ fontSize: '0.75rem', color: 'var(--accent-teal)' }}>{(p.probability * 100).toFixed(1)}% confidence</div>
                                    <div className="progress-bar-wrap" style={{ marginTop: 4 }}>
                                        <div className="progress-bar-fill" style={{ width: `${p.probability * 100}%`, background: 'var(--accent-teal)' }} />
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                )}
            </div>

            {/* Results */}
            {heatmapData && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <WarehouseHeatmap data={heatmapData} />
                </div>
            )}

            {pathResult && !pathResult.error && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <PickingPath pathResult={pathResult} />
                </div>
            )}

            {rulesData && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <RulesTable rules={rulesData.rules} />
                </div>
            )}
        </div>
    )
}
