import { useState, useCallback, useMemo, useEffect } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'
import EmptyState from '../components/EmptyState'
import InlineLoading from '../components/InlineLoading'
import MetricsCard from '../components/MetricsCard'
import StatusBanner from '../components/StatusBanner'

const MIN_OPTIMIZER_ITEMS = 4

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

    const { grid, items } = data
    const shelves = data.grid_size?.shelves ?? (grid[0]?.length || 0)
    const aisles = data.grid_size?.aisles ?? grid.length

    return (
        <div>
            <div className="section-header">
                <div className="section-title">
                    Congestion Heatmap
                    <span className="section-badge">{data.total_picks?.toLocaleString()} total picks</span>
                </div>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    <span>Low</span>
                    <div
                        style={{
                            width: 80,
                            height: 8,
                            borderRadius: 4,
                            background: 'linear-gradient(to right, rgba(20,20,20,0.9), rgba(240,120,20,0.9))',
                        }}
                    />
                    <span>High</span>
                </div>
            </div>

            <div style={{ display: 'flex', gap: 16 }}>
                <div style={{ flex: 1 }}>
                    <div style={{ display: 'grid', gridTemplateColumns: `44px repeat(${shelves}, 1fr)`, gap: 4, marginBottom: 4 }}>
                        <div />
                        {Array.from({ length: shelves }, (_, shelf) => (
                            <div key={shelf} style={{ textAlign: 'center', fontSize: '0.7rem', color: 'var(--text-muted)', fontWeight: 600 }}>
                                S{shelf + 1}
                            </div>
                        ))}
                    </div>
                    {Array.from({ length: aisles }, (_, aisle) => (
                        <div key={aisle} style={{ display: 'grid', gridTemplateColumns: `44px repeat(${shelves}, 1fr)`, gap: 4, marginBottom: 4 }}>
                            <div style={{ display: 'flex', alignItems: 'center', fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 700 }}>
                                {getAisleLabel(aisle)}
                            </div>
                            {Array.from({ length: shelves }, (_, shelf) => {
                                const intensity = grid?.[aisle]?.[shelf] ?? 0
                                const item = items.find((entry) => entry.aisle === aisle && entry.shelf === shelf)
                                return (
                                    <div
                                        key={shelf}
                                        className="heatmap-cell"
                                        style={{ background: intensityColor(intensity), position: 'relative' }}
                                        onMouseEnter={() => setHovered(item)}
                                        onMouseLeave={() => setHovered(null)}
                                    >
                                        <span
                                            style={{
                                                fontSize: '0.55rem',
                                                color: intensity > 0.5 ? '#fff' : 'rgba(255,255,255,0.6)',
                                                overflow: 'hidden',
                                                maxWidth: '100%',
                                                display: 'block',
                                                textOverflow: 'ellipsis',
                                                whiteSpace: 'nowrap',
                                                padding: '0 2px',
                                            }}
                                        >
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

            {hovered && (
                <div style={{ marginTop: 12, padding: '10px 16px', background: 'var(--bg-secondary)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.85rem' }}>
                    <strong>{hovered.item}</strong> - Aisle {getAisleLabel(hovered.aisle)}, Shelf S{hovered.shelf + 1}
                    {' | '}
                    <span style={{ color: 'var(--accent-amber)' }}>{hovered.pick_count} picks</span>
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
        optimized_order,
        optimized_distance_units,
        baseline_random_mean_distance_units,
        baseline_random_std_distance_units,
        baseline_random_trials,
        improvement_percent,
        grid_size,
        warehouse_layout,
    } = pathResult

    const inferred = inferGridSize(warehouse_layout)
    const rows = grid_size?.aisles ?? inferred.aisles
    const cols = grid_size?.shelves ?? inferred.shelves
    const cellWidth = 80
    const cellHeight = 64
    const padding = 40
    const width = cols * cellWidth + padding * 2
    const height = rows * cellHeight + padding * 2

    const getPosition = (aisle, shelf) => ({
        x: padding + shelf * cellWidth + cellWidth / 2,
        y: padding + aisle * cellHeight + cellHeight / 2,
    })

    const pathPoints = path_coordinates.map((point) => {
        if (point.item === 'DEPOT') return { x: padding - 20, y: padding - 20 }
        return getPosition(point.aisle, point.shelf)
    })
    const polyline = pathPoints.map((point) => `${point.x},${point.y}`).join(' ')

    return (
        <div>
            <div className="section-header" style={{ marginBottom: 12 }}>
                <div className="section-title">Optimized Picking Path</div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span className="tag tag-green">Saved {improvement_percent}%</span>
                    <span className="tag tag-blue">{optimized_distance_units} units planned</span>
                    {showAdvanced && <span className="tag" style={{ color: 'var(--text-muted)' }}>{baseline_random_mean_distance_units} units unoptimized average</span>}
                    {showAdvanced && <span className="tag" style={{ color: 'var(--text-muted)' }}>+/- {baseline_random_std_distance_units} over {baseline_random_trials} trials</span>}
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
            const { data } = await axios.post('/api/warehouse/optimize-path', { items: selectedItems })
            setPathResult(data)
            toast.success(`Path optimized with ${data.improvement_percent}% saved`)
        } catch (error) {
            toast.error(`Path optimizer error: ${error.response?.data?.detail || error.message}`)
        } finally {
            setLoad('path', false)
        }
    }, [selectedItems])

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
                <MetricsCard emoji="SAVE" label="Picking Distance Saved" value={pathResult ? `${pathResult.improvement_percent}%` : '--'} colorClass="metric-green" sub="Compared with an unoptimized sequence" />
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
                        Select SKUs and generate a practical picking route for the current list.
                    </p>
                    {catalogUnavailable && (
                        <p style={{ color: 'var(--accent-amber)', fontSize: '0.78rem', marginBottom: 10 }}>
                            Catalog items are not loaded yet. If this persists, check the backend summary and heatmap endpoints.
                        </p>
                    )}
                    <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem', marginBottom: 10 }}>
                        Select at least {MIN_OPTIMIZER_ITEMS} items to generate a useful route.
                    </p>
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
