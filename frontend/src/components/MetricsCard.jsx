export default function MetricsCard({ label, value, unit = '', sub = '', colorClass = 'metric-blue', emoji = '' }) {
    return (
        <div className="metric-card">
            <div className="metric-label">
                {emoji && <span className="metric-token">{emoji}</span>}
                {label}
            </div>
            <div className={`metric-value ${colorClass}`}>
                {value ?? <span style={{ fontSize: '1.2rem', color: 'var(--text-muted)' }}>--</span>}
                {value != null && unit && <span style={{ fontSize: '1rem', fontWeight: 600, marginLeft: 4 }}>{unit}</span>}
            </div>
            {sub && <div className="metric-sub">{sub}</div>}
        </div>
    )
}
