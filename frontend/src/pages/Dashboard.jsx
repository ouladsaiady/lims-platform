function Dashboard({ patients, orders, samples, results }) {
  const completedResults = results.filter(
    (result) => result.status?.toUpperCase() === 'RELEASED'
  ).length
  return (
    <>
      <div className="stats-grid">
        <div className="stat-card">
          <h3>Total Patients</h3>
          <p>{patients.length}</p>
        </div>

        <div className="stat-card">
          <h3>Total Orders</h3>
          <p>{orders.length}</p>
        </div>

        <div className="stat-card">
          <h3>Total Samples</h3>
          <p>{samples.length}</p>
        </div>

        <div className="stat-card">
          <h3>Released Results</h3>
          <p>{completedResults}</p>
        </div>
      </div>

      <div className="table-card">
        <h2>Recent Patients</h2>

        <div className="table-container">
          <table className="patient-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>First Name</th>
                <th>Last Name</th>
                <th>Medical Record #</th>
              </tr>
            </thead>

            <tbody>
              {patients.slice(0, 10).map((patient) => (
                <tr key={patient.id}>
                  <td>{patient.id}</td>
                  <td>{patient.first_name}</td>
                  <td>{patient.last_name}</td>
                  <td>{patient.medical_record_number}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  )
}

export default Dashboard
