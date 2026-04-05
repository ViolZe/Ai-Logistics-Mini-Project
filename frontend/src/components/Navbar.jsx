import { NavLink } from 'react-router-dom'

export default function Navbar() {
    return (
        <nav className="navbar">
            <NavLink className="navbar-brand" to="/warehouse">
                <div className="brand-icon">LR</div>
                <div className="brand-copy">
                    <span>Logistics Route Lab</span>
                    <small>Warehouse and delivery intelligence</small>
                </div>
            </NavLink>

            <div className="navbar-tabs">
                <NavLink
                    to="/warehouse"
                    className={({ isActive }) => `nav-tab${isActive ? ' active' : ''}`}
                >
                    Warehouse
                </NavLink>
                <NavLink
                    to="/delivery"
                    className={({ isActive }) => `nav-tab${isActive ? ' active' : ''}`}
                >
                    Delivery
                </NavLink>
            </div>

            <span className="navbar-badge">Reliability Pass</span>
        </nav>
    )
}
