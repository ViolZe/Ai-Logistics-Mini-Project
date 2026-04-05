export default function StatusBanner({ title, children }) {
    return (
        <div className="status-banner">
            <strong>{title}</strong>
            <p>{children}</p>
        </div>
    )
}
