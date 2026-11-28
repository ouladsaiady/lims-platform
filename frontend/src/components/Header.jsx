function Header({ activePage, username, employeeId, handleLogout }) {
  return (
    <header className="dashboard-header">
      <div>
        <h1>{activePage}</h1>

        {employeeId != null && (
          <small
            style={{
              color: '#888',
              fontSize: '12px'
            }}
          >
            Employee ID: {employeeId}
          </small>
        )}
      </div>

      <button
        type="button"
        className="logout-button"
        onClick={handleLogout}
      >
        Sign Out
      </button>
    </header>
  )
}

export default Header