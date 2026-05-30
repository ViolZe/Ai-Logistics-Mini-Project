import { useState, useCallback, useMemo, useEffect } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'
import EmptyState from '../components/EmptyState'
import InlineLoading from '../components/InlineLoading'
import MetricsCard from '../components/MetricsCard'
import StatusBanner from '../components/StatusBanner'

const MIN_OPTIMIZER_ITEMS = 4

const CONGESTION_EDGE_COLOR = (score) => {
    if (score >= 0.7) return 'rgba(220, 60, 40, 0.8)'
    if (score >= 0.4) return 'rgba(220, 150, 30, 0.8)'
    return 'rgba(40, 180, 90, 0.6)'
}

function getAisleLabel(index) {
    const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    if (index < alphabet.length) return alphabet[index]
    const major = Math.floor(index / alphabet.length) - 1
    const minor = index % alphabet.length
    return `${alphabet[major]}${alphabet[minor]}`
}

function inferGridSize(warehouseLayout) {
    if (!warehouseLayout) return { aisles: 0, shelves: 0 }
    const coords = Object.values(warehouseLayout)
    if (!coords.length) return { aisles: 0, shelves: 0 }
    const maxAisle = Math.max(...coords.map((coord) => coord[0]))
    const maxShelf = Math.max(...coords.map((coord) => coord[1]))
    return { aisles: maxAisle + 1, shelves: maxShelf + 1 }
}

function intensityColor(value) {
    const red = Math.round(20 + value * 220)
    const green = Math.round(20 + (1 - value) * 100)
    const blue = Math.round(20 + (1 - value) * 60)
    return `rgba(${red},${green},${blue},0.9)`
}

function WarehouseHeatmap({ data }) {
    const [hovered, setHovered] = useState(null)
    if (!data) return null

    const { grid, items, congestion_edges } = data
    const shelves = data.grid_size?.shelves ?? (grid[0]?.length || 0)
    const aisles = data.grid_size?.aisles ?? grid.length
    const CELL_W = 80
    const CELL_H = 44
    const PAD_X = 48
    const PAD_Y = 28

    // Build a lookup from "aisle,shelf" -> intensity for edge rendering
    const edgeSet = congestion_edges || []

    const cellCx = (shelf) => PAD_X + shelf * CELL_W + CELL_W / 2
    const cellCy = (aisle) => PAD_Y + aisle * CELL_H + CELL_H / 2
    const svgW = PAD_X + shelves * CELL_W + 20
    const svgH = PAD_Y + aisles * CELL_H + 20

    return (
        <div>
            <div className="section-header">
                <div className="section-title">
                    Congestion Heatmap
                    <span className="section-badge">{data.total_picks?.toLocaleString()} total picks</span>
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: 'rgba(40,180,90,0.8)', marginRight: 2 }} /><span>Low</span>
                    <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: 'rgba(220,150,30,0.8)', marginRight: 2 }} /><span>Mid</span>
                    <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: '50%', background: 'rgba(220,60,40,0.8)', marginRight: 2 }} /><span>High</span>
                </div>
            </div>

            <div style={{ overflowX: 'auto' }}>
                <svg width={svgW} height={svgH} style={{ display: 'block' }}>
                    {/* Shelf cells */}
                    {Array.from({ length: aisles }, (_, aisle) =>
                        Array.from({ length: shelves }, (_, shelf) => {
                            const intensity = grid?.[aisle]?.[shelf] ?? 0
                            const item = items.find((e) => e.aisle === aisle && e.shelf === shelf)
                            const cx = cellCx(shelf)
                            const cy = cellCy(aisle)
                            return (
                                <g key={`${aisle}-${shelf}`}
                                    onMouseEnter={() => setHovered(item)}
                                    onMouseLeave={() => setHovered(null)}
                                    style={{ cursor: 'pointer' }}
                                >
                                    <rect
                                        x={cx - CELL_W / 2 + 2} y={cy - CELL_H / 2 + 2}
                                        width={CELL_W - 4} height={CELL_H - 4}
                                        rx={5}
                                        fill={intensityColor(intensity)}
                                        stroke={intensity > 0.5 ? 'rgba(255,255,255,0.15)' : 'rgba(80,67,47,0.12)'}
                                        strokeWidth={1}
                                    />
                                    <text x={cx} y={cy - 5} textAnchor="middle" fill={intensity > 0.5 ? '#fff' : 'rgba(255,255,255,0.6)'} fontSize={8} fontWeight="600">
                                        {item?.item?.split(' ')[0]}
                                    </text>
                                    <text x={cx} y={cy + 7} textAnchor="middle" fill={intensity > 0.5 ? 'rgba(255,255,255,0.85)' : 'rgba(255,255,255,0.45)'} fontSize={7}>
                                        {item?.pick_count?.toFixed ? item.pick_count.toFixed(0) : item?.pick_count}
                                    </text>
                                </g>
                            )
                        })
                    )}

                    {/* Aisle labels */}
                    {Array.from({ length: aisles }, (_, aisle) => (
                        <text key={aisle} x={8} y={cellCy(aisle) + 4}
                            fill="rgba(150,140,130,0.9)" fontSize={10} fontWeight="700">
                            {getAisleLabel(aisle)}
                        </text>
                    ))}

                    {/* Shelf labels */}
                    {Array.from({ length: shelves }, (_, shelf) => (
                        <text key={shelf} x={cellCx(shelf)} y={PAD_Y - 10}
                            textAnchor="middle" fill="rgba(150,140,130,0.9)" fontSize={9} fontWeight="600">
                            S{shelf + 1}
                        </text>
                    ))}

                    {/* Congestion edge overlay (green → amber → red) */}
                    {edgeSet.map((ce, idx) => {
                        const [[a1, s1], [a2, s2]] = ce.edge
                        return (
                            <line key={idx}
                                x1={cellCx(s1)} y1={cellCy(a1)}
                                x2={cellCx(s2)} y2={cellCy(a2)}
                                stroke={CONGESTION_EDGE_COLOR(ce.score)}
                                strokeWidth={2.5}
                                strokeLinecap="round"
                                opacity={0.7}
                            />
                        )
                    })}
                </svg>
            </div>

            {hovered && (
                <div style={{ marginTop: 12, padding: '10px 16px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.85rem' }}>
                    <strong>{hovered.item}</strong> — Aisle {getAisleLabel(hovered.aisle)}, Shelf S{hovered.shelf + 1}
                    {' | '}
                    <span style={{ color: 'var(--accent-amber)' }}>{Number(hovered.pick_count).toFixed(0)} picks</span>
                    {' | '}
                    Intensity: <span style={{ color: 'var(--accent-teal)' }}>{(hovered.intensity * 100).toFixed(1)}%</span>
                </div>
            )}
        </div>
    )
}

function PickingPath({ pathResult, showAdvanced = false }) {
    if (!pathResult?.path_coordinates) return null

    const {
        path_coordinates,
        path_node_coords,
        optimized_order,
        optimized_distance_units,
        baseline_random_mean_distance_units,
        baseline_random_std_distance_units,
        baseline_random_trials,
        improvement_percent,
        congestion_score,
        algorithm,
        grid_size,
        warehouse_layout,
    } = pathResult

    const inferred = inferGridSize(warehouse_layout)
    const rows = grid_size?.aisles ?? inferred.aisles
    const cols = grid_size?.shelves ?? inferred.shelves
    const cellWidth = 80
    const cellHeight = 64
    const padding = 48
    const width = cols * cellWidth + padding * 2
    const height = rows * cellHeight + padding * 2

    const getPosition = (aisle, shelf) => ({
        x: padding + shelf * cellWidth + cellWidth / 2,
        y: padding + aisle * cellHeight + cellHeight / 2,
    })

    // Use full A*-expanded path_node_coords if available, otherwise fall back
    let polyline = ''
    if (path_node_coords && path_node_coords.length > 0) {
        polyline = path_node_coords.map((pt) => `${pt.x},${pt.y}`).join(' ')
    } else {
        const pathPoints = path_coordinates.map((point) => {
            if (point.item === 'DEPOT') return { x: padding - 20, y: padding - 20 }
            return getPosition(point.aisle, point.shelf)
        })
        polyline = pathPoints.map((point) => `${point.x},${point.y}`).join(' ')
    }

    return (
        <div>
            <div className="section-header" style={{ marginBottom: 12 }}>
                <div className="section-title">Optimized Picking Path</div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span className="tag tag-green">Saved {improvement_percent}%</span>
                    <span className="tag tag-blue">{optimized_distance_units} units planned</span>
                    {algorithm && <span className="tag tag-teal">{algorithm}</span>}
                    {congestion_score > 0 && <span className="tag tag-amber">Congestion: {(congestion_score * 100).toFixed(1)}%</span>}
                    {showAdvanced && <span className="tag" style={{ color: 'var(--text-muted)' }}>{baseline_random_mean_distance_units} units unoptimized avg</span>}
                    {showAdvanced && <span className="tag" style={{ color: 'var(--text-muted)' }}>±{baseline_random_std_distance_units} over {baseline_random_trials} trials</span>}
                </div>
            </div>

            <div className="path-svg-wrap" style={{ overflowX: 'auto' }}>
                <svg width={width} height={height} style={{ display: 'block' }}>
                    {Array.from({ length: rows }, (_, aisle) => (
                        Array.from({ length: cols }, (_, shelf) => {
                            const { x, y } = getPosition(aisle, shelf)
                            return (
                                <rect
                                    key={`${aisle}-${shelf}`}
                                    x={x - cellWidth / 2 + 2}
                                    y={y - cellHeight / 2 + 2}
                                    width={cellWidth - 4}
                                    height={cellHeight - 4}
                                    rx={6}
                                    fill="rgba(80, 67, 47, 0.15)"
                                    stroke="rgba(80, 67, 47, 0.12)"
                                    strokeWidth={1}
                                />
                            )
                        })
                    ))}

                    {Array.from({ length: rows }, (_, aisle) => (
                        <text
                            key={aisle}
                            x={12}
                            y={padding + aisle * cellHeight + cellHeight / 2 + 4}
                            fill="rgba(95, 86, 74, 0.9)"
                            fontSize={11}
                            fontWeight="700"
                        >
                            {getAisleLabel(aisle)}
                        </text>
                    ))}

                    {/* A*-expanded or legacy path polyline */}
                    <polyline
                        points={polyline}
                        fill="none"
                        stroke="rgba(31, 138, 120, 0.65)"
                        strokeWidth={2}
                        strokeDasharray="6 3"
                    />

                    {path_coordinates.map((point, index) => {
                        if (point.item === 'DEPOT') return null
                        const { x, y } = getPosition(point.aisle, point.shelf)
                        return (
                            <g key={`${point.item}-${index}`}>
                                <circle cx={x} cy={y} r={18} fill="rgba(45, 108, 223, 0.12)" stroke="rgba(45, 108, 223, 0.42)" strokeWidth={1.5} />
                                <text x={x} y={y - 4} textAnchor="middle" fill="var(--accent-blue)" fontSize={9} fontWeight="700">
                                    {index}
                                </text>
                                <text x={x} y={y + 7} textAnchor="middle" fill="var(--text-secondary)" fontSize={7}>
                                    {point.item.split(' ').slice(0, 2).join(' ')}
                                </text>
                            </g>
                        )
                    })}

                    <g>
                        <rect x={4} y={4} width={36} height={28} rx={6} fill="rgba(196, 107, 45, 0.18)" stroke="rgba(196, 107, 45, 0.42)" strokeWidth={1.5} />
                        <text x={22} y={14} textAnchor="middle" fill="var(--accent-amber)" fontSize={8} fontWeight="700">DEPOT</text>
                        <text x={22} y={26} textAnchor="middle" fill="var(--accent-amber)" fontSize={10}>H</text>
                    </g>
                </svg>
            </div>

            <div style={{ marginTop: 12, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {optimized_order.map((item, index) => (
                    <span key={item} className="tag tag-blue">
                        <span style={{ opacity: 0.5, marginRight: 2 }}>#{index + 1}</span>
                        {item}
                    </span>
                ))}
            </div>
        </div>
    )
}

export default function WarehousePage() {
    const [heatmapData, setHeatmapData] = useState(null)
    const [showHeatmap, setShowHeatmap] = useState(false)
    const [showAdvanced, setShowAdvanced] = useState(false)
    const [appSummary, setAppSummary] = useState(null)
    const [summaryError, setSummaryError] = useState('')
    const [rulesData, setRulesData] = useState(null)
    const [pathResult, setPathResult] = useState(null)
    const [predictions, setPredictions] = useState(null)
    const [selectedItems, setSelectedItems] = useState([])
    const [cartItems, setCartItems] = useState([])
    const [loading, setLoading] = useState({})
    const [congestionPenalty, setCongestionPenalty] = useState(1.0)

    const allItems = useMemo(() => {
        if (appSummary?.warehouse_catalog_items?.length) return appSummary.warehouse_catalog_items
        if (!heatmapData?.items?.length) return []
        return [...heatmapData.items].sort((a, b) => a.item.localeCompare(b.item)).map((entry) => entry.item)
    }, [appSummary, heatmapData])

    const setLoad = (key, value) => setLoading((current) => ({ ...current, [key]: value }))
    const warehouseRows = appSummary?.datasets?.warehouse?.rows
    const warehouseGrid = heatmapData?.grid_size || appSummary?.warehouse_grid
    const catalogUnavailable = !allItems.length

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

    const loadHeatmap = useCallback(async () => {
        setLoad('heatmap', true)
        try {
            const { data } = await axios.get('/api/warehouse/heatmap')
            setHeatmapData(data)
            setShowHeatmap(true)
            toast.success('Heatmap loaded')
        } catch (error) {
            toast.error(`Failed to load heatmap: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('heatmap', false)
        }
    }, [])

    const loadRules = useCallback(async () => {
        setLoad('rules', true)
        try {
            const { data } = await axios.get('/api/warehouse/association-rules?min_support=0.05&min_confidence=0.35')
            setRulesData(data)
            toast.success(`${data.rules.length} rules found`)
        } catch (error) {
            toast.error(`Failed to load rules: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('rules', false)
        }
    }, [])

    const optimizePath = useCallback(async () => {
        if (selectedItems.length < MIN_OPTIMIZER_ITEMS) {
            toast.error(`Select at least ${MIN_OPTIMIZER_ITEMS} items for meaningful optimization`)
            return
        }

        setLoad('path', true)
        try {
            const { data } = await axios.post(
                `/api/warehouse/optimize-path?congestion_penalty=${congestionPenalty}`,
                { items: selectedItems, congestion_penalty: congestionPenalty }
            )
            setPathResult(data)
            toast.success(`Path optimized via ${data.algorithm || 'optimizer'} — ${data.improvement_percent}% saved`)
        } catch (error) {
            toast.error(`Path optimizer error: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('path', false)
        }
    }, [selectedItems, congestionPenalty])

    const predictNext = useCallback(async () => {
        if (!cartItems.length) {
            toast.error('Add items to the cart first')
            return
        }

        setLoad('predict', true)
        try {
            const { data } = await axios.post('/api/warehouse/predict-sequence', { current_cart: cartItems })
            setPredictions(data.predictions)
            toast.success('Predictions ready')
        } catch (error) {
            toast.error(`Prediction error: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('predict', false)
        }
    }, [cartItems])

    const toggleItem = (item) => {
        setSelectedItems((current) => (current.includes(item) ? current.filter((entry) => entry !== item) : [...current, item]))
    }

    const toggleCart = (item) => {
        setCartItems((current) => (current.includes(item) ? current.filter((entry) => entry !== item) : [...current, item]))
    }

    return (
        <div className="fade-in">
            <div className="page-hero page-hero-compact">
                <div className="hero-panel hero-panel-compact">
                    <div className="hero-kicker">Warehouse operations</div>
                    <h1 className="hero-title">Warehouse Planning Dashboard</h1>
                    <p className="hero-copy">
                        Track congestion, spot common item pairings, build efficient pick routes, and support pickers with better next-item suggestions.
                    </p>
                    <div className="hero-meta">
                        <span className="tag tag-blue">Demand hotspots</span>
                        <span className="tag tag-teal">Pick route planning</span>
                        <span className="tag tag-amber">10 x 6 layout</span>
                    </div>
                </div>
                <div className="hero-aside hero-aside-compact">
                    <div>
                        <div className="hero-aside-label">Active dataset</div>
                        <strong>{warehouseRows?.toLocaleString?.() ?? '--'}</strong>
                    </div>
                    <p>
                        Catalog size, grid dimensions, and warehouse controls now read from backend metadata instead of stale demo copy.
                    </p>
                </div>
            </div>

            {summaryError && (
                <StatusBanner title="Metadata unavailable">
                    Dataset counts and catalog details could not be loaded from the backend. Core warehouse tools still work, but labels may be incomplete until `/api/meta/summary` is reachable.
                </StatusBanner>
            )}

            <div className="card-grid card-grid-4" style={{ marginBottom: 24 }}>
                <MetricsCard
                    emoji="CAT"
                    label="Tracked SKUs"
                    value={allItems.length || '--'}
                    colorClass="metric-blue"
                    sub={`Layout: ${warehouseGrid?.aisles ?? '--'} aisles x ${warehouseGrid?.shelves ?? '--'} shelves`}
                />
                <MetricsCard
                    emoji="ORD"
                    label="Orders Analyzed"
                    value={warehouseRows?.toLocaleString?.() ?? '--'}
                    colorClass="metric-teal"
                    sub={warehouseRows ? 'Historical warehouse orders' : 'Waiting for backend summary'}
                />
                <MetricsCard emoji="FP" label="Common Item Pairings" value={rulesData?.rules?.length ?? '--'} colorClass="metric-amber" sub="Frequent co-picks found" />
                <MetricsCard
                    emoji="SAVE"
                    label="Picking Distance Saved"
                    value={pathResult ? `${pathResult.improvement_percent}%` : '--'}
                    colorClass="metric-green"
                    sub={pathResult?.algorithm ? pathResult.algorithm : 'Compared with unoptimized sequence'}
                />
            </div>

            <div className="card-grid card-grid-3" style={{ marginBottom: 24 }}>
                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>Congestion Heatmap</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                        See which storage locations are used most often so you can reduce congestion and review layout pressure.
                    </p>
                    <div style={{ display: 'flex', gap: 8 }}>
                        <button className="btn btn-primary" onClick={loadHeatmap} disabled={loading.heatmap} style={{ flex: 1 }}>
                            {loading.heatmap ? <InlineLoading label="Loading..." compact /> : (heatmapData ? 'Reload Heatmap' : 'Load Heatmap')}
                        </button>
                        {heatmapData && (
                            <button className="btn btn-ghost" onClick={() => setShowHeatmap((current) => !current)} style={{ flex: 1 }}>
                                {showHeatmap ? 'Hide Heatmap' : 'Show Heatmap'}
                            </button>
                        )}
                    </div>
                </div>

                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>Common Picking Patterns</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                        Find items that are often picked together so you can improve placement and picking flow.
                    </p>
                    <button className="btn btn-primary" onClick={loadRules} disabled={loading.rules} style={{ width: '100%' }}>
                        {loading.rules ? <InlineLoading label="Loading..." compact /> : 'Show Pairings'}
                    </button>
                </div>

                <div className="card">
                    <div className="section-title" style={{ marginBottom: 12 }}>Pick Route Planner</div>
                    <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 8 }}>
                        Select SKUs and generate a practical picking route. OR-Tools TSP solves via A* aisle distances.
                    </p>
                    {catalogUnavailable && (
                        <p style={{ color: 'var(--accent-amber)', fontSize: '0.78rem', marginBottom: 10 }}>
                            Catalog items are not loaded yet. If this persists, check the backend summary and heatmap endpoints.
                        </p>
                    )}
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginBottom: 6 }}>
                        Select at least {MIN_OPTIMIZER_ITEMS} items to generate a useful route.
                    </p>

                    {/* Congestion penalty slider */}
                    <div style={{ marginBottom: 10 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 4 }}>
                            <span>Congestion Penalty</span>
                            <span style={{ color: congestionPenalty > 1.5 ? 'var(--accent-amber)' : 'var(--accent-teal)', fontWeight: 600 }}>
                                {congestionPenalty.toFixed(1)}×
                            </span>
                        </div>
                        <input
                            id="congestion-penalty-slider"
                            type="range"
                            min={0.5}
                            max={3.0}
                            step={0.1}
                            value={congestionPenalty}
                            onChange={(e) => setCongestionPenalty(parseFloat(e.target.value))}
                            style={{ width: '100%', accentColor: 'var(--accent-teal)' }}
                        />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                            <span>0.5× (prefer busy)</span>
                            <span>3.0× (avoid congestion)</span>
                        </div>
                    </div>

                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, maxHeight: 100, overflowY: 'auto', marginBottom: 10 }}>
                        {allItems.map((item) => (
                            <span key={item} className={`tag ${selectedItems.includes(item) ? 'tag-blue' : ''}`} style={{ cursor: 'pointer' }} onClick={() => toggleItem(item)}>
                                {selectedItems.includes(item) ? 'Selected ' : ''}
                                {item}
                            </span>
                        ))}
                    </div>
                    <button
                        className="btn btn-primary"
                        onClick={optimizePath}
                        disabled={loading.path || selectedItems.length < MIN_OPTIMIZER_ITEMS || catalogUnavailable}
                        style={{ width: '100%' }}
                    >
                        {loading.path ? <InlineLoading label="Planning..." compact /> : `Plan Route (${selectedItems.length} items)`}
                    </button>
                </div>
            </div>

            <div className="card" style={{ marginBottom: 24 }}>
                <div className="section-title" style={{ marginBottom: 12 }}>
                    Suggested Next Items
                </div>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: 14 }}>
                    Build a sample cart and get suggestions for what may be needed next based on past order behavior.
                </p>
                {catalogUnavailable && (
                    <p style={{ color: 'var(--accent-amber)', fontSize: '0.78rem', marginBottom: 12 }}>
                        Item catalog is unavailable right now, so the predictor is waiting on backend metadata or heatmap data.
                    </p>
                )}
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 12 }}>
                    <div style={{ flex: 1, minWidth: 200 }}>
                        <div className="input-label" style={{ marginBottom: 6 }}>Current cart (click to add)</div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 8, maxHeight: 140, overflowY: 'auto' }}>
                            {allItems.map((item) => (
                                <span
                                    key={item}
                                    className={`tag ${cartItems.includes(item) ? 'tag-teal' : ''}`}
                                    style={{ cursor: 'pointer', fontSize: '0.7rem' }}
                                    onClick={() => toggleCart(item)}
                                >
                                    {cartItems.includes(item) ? 'In cart ' : ''}
                                    {item}
                                </span>
                            ))}
                        </div>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'flex-end' }}>
                        <button className="btn btn-primary" onClick={predictNext} disabled={loading.predict || !cartItems.length || catalogUnavailable}>
                            {loading.predict ? <InlineLoading label="Finding..." compact /> : 'Show Suggestions'}
                        </button>
                        <button className="btn btn-ghost" onClick={() => { setCartItems([]); setPredictions(null) }}>Clear Cart</button>
                    </div>
                </div>

                {predictions && (
                    <div className="slide-in">
                        <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: 8 }}>Top suggestions:</div>
                        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                            {predictions.map((prediction, index) => (
                                <div key={`${prediction.item}-${index}`} style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', padding: '8px 14px' }}>
                                    <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>#{index + 1} {prediction.item}</div>
                                    <div style={{ fontSize: '0.75rem', color: 'var(--accent-teal)' }}>{(prediction.probability * 100).toFixed(1)}% match strength</div>
                                    <div className="progress-bar-wrap" style={{ marginTop: 4 }}>
                                        <div className="progress-bar-fill" style={{ width: `${prediction.probability * 100}%`, background: 'var(--accent-teal)' }} />
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                )}
            </div>

            {heatmapData && showHeatmap && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <WarehouseHeatmap data={heatmapData} />
                </div>
            )}

            {pathResult && !pathResult.error && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <div>
                        <PickingPath pathResult={pathResult} showAdvanced={showAdvanced} />
                        {showAdvanced && (
                            <div style={{ marginTop: 16, paddingTop: 14, borderTop: '1px solid var(--border)', color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
                                Benchmark view:
                                {' '}
                                average unoptimized distance {pathResult.baseline_random_mean_distance_units} units,
                                {' '}
                                variation {pathResult.baseline_random_std_distance_units} units across {pathResult.baseline_random_trials} test runs.
                            </div>
                        )}
                    </div>
                </div>
            )}

            {rulesData && (
                <div className="card fade-in" style={{ marginBottom: 24 }}>
                    <div>
                        <div className="section-header">
                            <div className="section-title">
                                Common Item Pairings
                                <span className="section-badge">{rulesData.rules.length} pairings</span>
                            </div>
                        </div>
                        <div className="table-wrap">
                            <table>
                                <thead>
                                    <tr>
                                        <th>Picked item</th>
                                        <th>Usually picked with</th>
                                        <th>Match strength</th>
                                        {showAdvanced && (
                                            <>
                                                <th>Confidence</th>
                                                <th>Lift</th>
                                                <th>Support</th>
                                            </>
                                        )}
                                    </tr>
                                </thead>
                                <tbody>
                                    {rulesData.rules.slice(0, 15).map((rule, index) => (
                                        <tr key={index}>
                                            <td>{rule.antecedents.map((item) => <span key={item} className="tag tag-amber" style={{ marginRight: 4 }}>{item}</span>)}</td>
                                            <td>{rule.consequents.map((item) => <span key={item} className="tag tag-teal" style={{ marginRight: 4 }}>{item}</span>)}</td>
                                            <td style={{ color: 'var(--accent-teal)', fontWeight: 600 }}>{(rule.confidence * 100).toFixed(0)}%</td>
                                            {showAdvanced && (
                                                <>
                                                    <td>{(rule.confidence * 100).toFixed(0)}%</td>
                                                    <td>{rule.lift.toFixed(2)}x</td>
                                                    <td>{(rule.support * 100).toFixed(1)}%</td>
                                                </>
                                            )}
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            <div className="card" style={{ marginBottom: 24 }}>
                <div className="section-title" style={{ marginBottom: 10 }}>Advanced Analysis</div>
                <p style={{ color: 'var(--text-secondary)', fontSize: '0.83rem', marginBottom: 12 }}>
                    Show reviewer-facing details such as statistical benchmarks and technical pairing metrics.
                </p>
                <button className="btn btn-ghost" onClick={() => setShowAdvanced((current) => !current)}>
                    {showAdvanced ? 'Hide Advanced Details' : 'Show Advanced Details'}
                </button>
                {showAdvanced && (
                    <div style={{ marginTop: 12, color: 'var(--text-secondary)', fontSize: '0.8rem' }}>
                        Pairing analysis is generated with FP-Growth style association mining, and route-quality benchmarks compare the planned pick path against randomized pick orders.
                    </div>
                )}
            </div>

            {!heatmapData && !rulesData && !pathResult && !predictions && (
                <div className="card">
                    <EmptyState
                        compact
                        title="Choose a warehouse task to begin"
                        description="View congestion, review item pairings, plan a pick route, or get next-item suggestions from the controls above."
                    />
                </div>
            )}
        </div>
    )
}
