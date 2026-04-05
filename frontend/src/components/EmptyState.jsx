export default function EmptyState({ title, description, action, compact = false }) {
    return (
        <div className={`empty-state${compact ? ' empty-state-compact' : ''}`}>
            <div className="empty-state-title">{title}</div>
            {description && <p className="empty-state-copy">{description}</p>}
            {action && <div className="empty-state-action">{action}</div>}
        </div>
    )
}
