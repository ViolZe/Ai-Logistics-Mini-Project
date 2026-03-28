import { NavLink } from 'react-router-dom'

export default function Navbar() {
    return (
        <nav className="navbar">
            <a className="navbar-brand" href="/">
                <div className="brand-icon">🚚</div>
                <span>LogiAI</span>
            </a>

            <div className="navbar-tabs">
                <NavLink
                    to="/warehouse"
                    className={({ isActive }) => `nav-tab${isActive ? ' active' : ''}`}
                >
                    🏭 Warehouse
                </NavLink>
                <NavLink
                    to="/delivery"
                    className={({ isActive }) => `nav-tab${isActive ? ' active' : ''}`}
                >
                    🗺️ Delivery
                </NavLink>
            </div>

            <span className="navbar-badge">AI System v1.0</span>
        </nav>
    )
}
