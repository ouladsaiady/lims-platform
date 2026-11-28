function Sidebar({ activePage, setActivePage, labType, userRole }) {
  const normalizedLabType = (labType || "").toLowerCase();

  const pagesByLabType = {
    clinical: [
      "Dashboard",
      "Patients",
      "Orders",
      "Samples",
      "Results",
    ],

    veterinary: [
      "Dashboard",
      "Registration",
      "Farms",
      "Flocks",
      "Orders",
      "Samples",
      "Results",
    ],

    environmental: [
      "Dashboard",
      "Orders",
      "Samples",
      "Results",
    ],
  };

  const pages = pagesByLabType[normalizedLabType] || ["Dashboard"];

  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        🧬 LIMS Platform
      </div>

      <nav className="sidebar-nav">

        {/* Laboratory Operations */}
        {pages.map((page) => (
          <button
            key={page}
            type="button"
            className={`nav-item ${
              page === 'Registration' ? 'registration-nav' : ''
            } ${activePage === page ? 'active' : ''}`}
            onClick={() => setActivePage(page)}
          >
            {page === 'Registration' ? '➕ New Registration' : page}
          </button>
        ))}

        {/* Laboratory Administration */}
        {userRole === 'admin' && (
          <>
            <hr />

            <p style={{ padding: '10px', fontWeight: 'bold' }}>
              Administration
            </p>

            <button
              type="button"
              className={`nav-item ${
                activePage === 'Employees' ? 'active' : ''
              }`}
              onClick={() => setActivePage('Employees')}
            >
              👥 Manage Employees
            </button>

            <button
              type="button"
              className={`nav-item ${
                activePage === 'Audit History' ? 'active' : ''
              }`}
              onClick={() => setActivePage('Audit History')}
            >
              📋 Audit History
            </button>

            <button
              type="button"
              className={`nav-item ${
                activePage === 'Catalogs' ? 'active' : ''
              }`}
              onClick={() => setActivePage('Catalogs')}
            >
              🧪 Test &amp; Sample Catalogs
            </button>
          </>
        )}

      </nav>
    </aside>
  )
}

export default Sidebar