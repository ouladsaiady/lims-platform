import { useState } from 'react'
import {
  getLabEmployees,
  createLabEmployee,
  updateLabEmployeeRole
} from '../services/api'


function LabAdminDashboard({
  accessToken,
  laboratoryId,
  employeeId
}) {



  const [employees, setEmployees] = useState([])
  const [showEmployees, setShowEmployees] = useState(false)
  const [showAddEmployee, setShowAddEmployee] = useState(false)
  const [employeeUsername, setEmployeeUsername] = useState('')
  const [employeeEmail, setEmployeeEmail] = useState('')
  const [employeePassword, setEmployeePassword] = useState('')
  const [employeeRole, setEmployeeRole] = useState('')
  const [creatingEmployee, setCreatingEmployee] = useState(false)
  const [employeeMessage, setEmployeeMessage] = useState('')
  const [loadingEmployees, setLoadingEmployees] = useState(false)
  const [employeeError, setEmployeeError] = useState('')
  const [updatingRoleId, setUpdatingRoleId] = useState(null)
  const [selectedRoles, setSelectedRoles] = useState({})

  async function handleCreateEmployee(e) {
    e.preventDefault()

    setCreatingEmployee(true)
    setEmployeeError('')
    setEmployeeMessage('')

    try {
      await createLabEmployee(
        accessToken,
        employeeUsername.trim(),
        employeeEmail.trim(),
        employeePassword,
        employeeRole
      )

      setEmployeeMessage('Employee created successfully!')

      // Refresh the employee list
      const updatedEmployees = await getLabEmployees(accessToken)
      setEmployees(updatedEmployees)

      // Clear the form
      setEmployeeUsername('')
      setEmployeeEmail('')
      setEmployeePassword('')
      setEmployeeRole('')
      setShowAddEmployee(false)

    } catch (err) {
      setEmployeeError(err.message)
    } finally {
      setCreatingEmployee(false)
    }
  }

  async function handleChangeRole(employeeId) {
    const employee = employees.find(
      (item) => item.id === employeeId
    )

    if (!employee) return

    const newRole = selectedRoles[employeeId]

    if (!newRole || newRole === employee.role) {
      return
    }

    setUpdatingRoleId(employeeId)
    setEmployeeError('')
    setEmployeeMessage('')

    try {
      await updateLabEmployeeRole(
        accessToken,
        employeeId,
        newRole
      )

      // Refresh employee list
      const updatedEmployees = await getLabEmployees(accessToken)
      setEmployees(updatedEmployees)

      setEmployeeMessage(
        `${employee.username}'s role updated successfully!`
      )

      setSelectedRoles((previous) => {
        const updated = { ...previous }
        delete updated[employeeId]
        return updated
      })

    } catch (err) {
      setEmployeeError(err.message)
    } finally {
      setUpdatingRoleId(null)
    }
  }


  async function handleViewEmployees() {
    if (showEmployees) {
      setShowEmployees(false)
      return
    }

    setLoadingEmployees(true)
    setEmployeeError('')

    try {
      const data = await getLabEmployees(accessToken)
      setEmployees(data)
      setShowEmployees(true)
    } catch (err) {
      setEmployeeError(err.message)
    } finally {
      setLoadingEmployees(false)
    }
  }

  return (
    <div style={{ padding: '30px' }}>
      <h2> Employee Management</h2>
      <h2>Employee Management</h2>
      {employeeMessage && (
        <p style={{ color: 'green' }}>
          {employeeMessage}
        </p>
      )}

      <button onClick={() => setShowAddEmployee(!showAddEmployee)}>
        {showAddEmployee ? 'Cancel' : '+ Add Employee'}
      </button>
      {showAddEmployee && (
        <div style={{ marginTop: '20px' }}>
          <h3>Create New Employee</h3>

          <p>
            Laboratory ID: <strong>{laboratoryId}</strong>
          </p>

          <form onSubmit={handleCreateEmployee}>

            <div>
              <label htmlFor="employeeUsername">Username:</label>
              <br />
              <input
                id="employeeUsername"
                type="text"
                placeholder="Enter employee username"
                value={employeeUsername}
                onChange={(e) => setEmployeeUsername(e.target.value)}
                required
              />
            </div>

            <br />

            <div>
              <label htmlFor="employeeEmail">Email:</label>
              <br />
              <input
                id="employeeEmail"
                type="email"
                placeholder="Enter employee email"
                value={employeeEmail}
                onChange={(e) => setEmployeeEmail(e.target.value)}
                required
              />
            </div>

            <br />

            <div>
              <label htmlFor="employeePassword">Password:</label>
              <br />
              <input
                id="employeePassword"
                type="password"
                placeholder="Minimum 12 characters"
                minLength={12}
                autoComplete="new-password"
                value={employeePassword}
                onChange={(e) => setEmployeePassword(e.target.value)}
                required
              />
            </div>

            <br />

            <div>
              <select
                id="employeeRole"
                value={employeeRole}
                onChange={(e) => setEmployeeRole(e.target.value)}
                required
              >
                <option value="" disabled>-- Select Role --</option>
                <option value="technician">Technician</option>
                <option value="reviewer">Reviewer</option>
                <option value="readonly">Readonly</option>
                <option value="admin">Administrator</option>
              </select>
            </div>

            <br />

            <button type="submit" disabled={creatingEmployee}>
              {creatingEmployee ? 'Creating...' : 'Create Employee'}
            </button>

          </form>
        </div>
      )}

      <button
        onClick={handleViewEmployees}
        disabled={loadingEmployees}
        style={{ marginLeft: '10px' }}
      >
        {loadingEmployees
          ? 'Loading...'
          : showEmployees
            ? 'Hide Employees'
            : 'View Employees'}
      </button>
      {employeeError && (
        <p style={{ color: 'red' }}>{employeeError}</p>
      )}

      {showEmployees && (
        <div style={{ marginTop: '20px' }}>
          <h3>Laboratory Employees</h3>

          {employees.length === 0 ? (
            <p>No employees found.</p>
          ) : (
            <table border="1" cellPadding="10">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Current Role</th>
                  <th>Status</th>
                  <th>Change Role</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {employees.map((employee) => {
                  const isSelf = employee.id === Number(employeeId)
                  const isUpdating = updatingRoleId === employee.id

                  const selectedRole =
                    selectedRoles[employee.id] ?? employee.role

                  const canUpdate =
                    !isSelf &&
                    employee.is_active &&
                    selectedRole !== employee.role &&
                    !isUpdating

                  return (
                    <tr key={employee.id}>
                      <td>
                        {employee.username}
                        {isSelf && ' (You)'}
                      </td>

                      <td>{employee.role}</td>

                      <td>
                        {employee.is_active ? 'Active' : 'Inactive'}
                      </td>

                      <td>
                        <select
                          value={selectedRole}
                          disabled={
                            isSelf ||
                            !employee.is_active ||
                            updatingRoleId !== null
                          }
                          onChange={(e) =>
                            setSelectedRoles((previous) => ({
                              ...previous,
                              [employee.id]: e.target.value
                            }))
                          }
                        >
                          <option value="admin">Administrator</option>
                          <option value="technician">Technician</option>
                          <option value="reviewer">Reviewer</option>
                          <option value="readonly">Read Only</option>
                        </select>
                      </td>

                      <td>
                        <button
                          type="button"
                          disabled={canUpdate === false || updatingRoleId !== null}
                          onClick={() => handleChangeRole(employee.id)}
                        >
                          {isUpdating ? 'Saving...' : 'Save'}
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </div>
      )}

      <hr />

      <h2>Laboratory Operations</h2>

    </div>
  )
}

export default LabAdminDashboard
