export default function InlineLoading({ label = 'Loading...', compact = false }) {
    return (
        <div className={`inline-loading${compact ? ' inline-loading-compact' : ''}`}>
            <span className="spinner" style={{ width: compact ? 14 : 18, height: compact ? 14 : 18, borderWidth: 2 }} />
            <span>{label}</span>
        </div>
    )
}
