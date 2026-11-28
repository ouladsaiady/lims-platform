function Orders({ orders, orderSearch, setOrderSearch }) {
  return (
    <div className="table-card">
      <h2>Laboratory Orders ({orders.length})</h2>

      <input
        type="search"
        placeholder="Search by order number, patient, or status..."
        value={orderSearch}
        onChange={(event) => setOrderSearch(event.target.value)}
        aria-label="Search laboratory orders"
        style={{
          width: '100%',
          maxWidth: '420px',
          padding: '12px',
          marginBottom: '20px',
          border: '1px solid #cbd5e1',
          borderRadius: '8px',
          fontSize: '14px',
        }}
      />

      <div className="table-container">
        <table className="patient-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Order Number</th>
              <th>Patient Name</th>
              <th>Status</th>
              <th>Created At</th>
            </tr>
          </thead>

          <tbody>
            {orders
              .filter((order) => {
                const search = orderSearch.trim().toLowerCase()

                return (
                  String(order.order_number ?? '').toLowerCase().includes(search) ||
                  String(order.patient_name ?? '').toLowerCase().includes(search) ||
                  String(order.status ?? '').toLowerCase().includes(search)
                )
              })
              .map((order) => (
                <tr key={order.id}>
                  <td>{order.id}</td>
                  <td>{order.order_number}</td>
                  <td>{order.patient_name}</td>
                  <td>
                    <span
                      className={`status-badge status-${String(
                        order.status
                      ).toLowerCase()}`}
                    >
                      {order.status}
                    </span>
                  </td>
                  <td>
                    {new Date(order.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default Orders
