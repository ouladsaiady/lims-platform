import LabAdminDashboard from './pages/LabAdminDashboard'
import AuditHistory from './pages/AuditHistory'
import Dashboard from './pages/Dashboard'
import SuperAdminDashboard from './pages/SuperAdminDashboard'
import { useState } from 'react'
import Sidebar from './components/Sidebar'
import Patients from './pages/Patients'
import Orders from './pages/Orders'
import Samples from './pages/Samples'
import Login from './pages/Login'
import Results from './pages/Results'
import './App.css'
import {
  login,
  getPatients,
  getOrders,
  getSamples,
  getResults,
} from './services/api'
import Header from './components/Header'
import FarmManagement from "./pages/FarmManagement"
import FlockManagement from "./pages/FlockManagement"
import Registration from './pages/Registration'
import CatalogManagement from './pages/CatalogManagement'




function App() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [accessToken, setAccessToken] = useState(null)
  const [userRole, setUserRole] = useState(null)
  const [labType, setLabType] = useState("");
  const [laboratoryId, setLaboratoryId] = useState(null)
  const [employeeId, setEmployeeId] = useState(null)
  const [patients, setPatients] = useState([])
  const [orders, setOrders] = useState([])
  const [samples, setSamples] = useState([])
  const [results, setResults] = useState([])
  const [sampleSearch, setSampleSearch] = useState('')
  const [orderSearch, setOrderSearch] = useState('')
  const [activePage, setActivePage] = useState('Dashboard')

  const handleLogin = async (event) => {
  event.preventDefault()
  setError('')
  setLoading(true)


  try {
    // Authenticate the user
    const data = await login(username, password)
    const token = data.access_token

    // Retrieve laboratory data
    if (data.role !== 'super_admin') {
      const [patientsData, ordersData, samplesData, resultsData] =
        await Promise.all([
          getPatients(token),
          getOrders(token),
          getSamples(token),
          getResults(token),
        ])

      setPatients(patientsData)
      setOrders(ordersData)
      setSamples(samplesData)
      setResults(resultsData)
    }

     // Save the authenticated user's role
    setUserRole(data.role)
    setLabType(data.lab_type || "")
    setLaboratoryId(data.laboratory_id)
    setEmployeeId(data.employee_id)

    // Save authentication state
    setAccessToken(token)

    setPassword('')
    setActivePage('Dashboard')

  } catch (err) {
    setError(err.message || 'Unable to connect to the server')
  } finally {
    setLoading(false)
  }
}

  // Refresh laboratory samples without requiring another login
  const refreshSamples = async () => {
    if (!accessToken) return

    const updatedSamples = await getSamples(accessToken)
    setSamples(updatedSamples)
  }

  const refreshResults = async () => {
    if (!accessToken) return

    const updatedResults = await getResults(accessToken)
    setResults(updatedResults)
  }

  const refreshPatients = async () => {
    if (!accessToken) return

    const updatedPatients = await getPatients(accessToken)
    setPatients(updatedPatients)
  }

  const handleLogout = () => {
  // Clear authentication information
    setAccessToken(null)
    setUserRole(null)
    setLabType("")
    setLaboratoryId(null)
    setEmployeeId(null)

    // Clear laboratory data
    setPatients([])
    setOrders([])
    setSamples([])
    setResults([])

    // Clear search filters
    setSampleSearch("")
    setOrderSearch("")

    // Reset application state
    setPassword("")
    setError("")
    setActivePage("Dashboard")
  }

  // Super Admin Dashboard
  // Laboratory Administrator Dashboard


  if (accessToken && userRole === 'super_admin') {
    return (
      <SuperAdminDashboard
        username={username}
        handleLogout={handleLogout}
        accessToken={accessToken}
      />
    )
  }

  // Regular Laboratory Dashboard
  if (accessToken) {
    return (
      <div className="dashboard-layout">

        {/* Sidebar */}
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        userRole={userRole}
        labType={labType}
      />

        {/* Main workspace */}
        <main className="dashboard-main">

          <Header
            activePage={
              activePage === 'Employees' && userRole === 'admin'
                ? `Admin: ${username}`
                : activePage
            }
            username={username}
            employeeId={employeeId}
            handleLogout={handleLogout}
          />

          {/* Dashboard */}
          {activePage === 'Dashboard' && (
            <Dashboard
              patients={patients}
              orders={orders}
              samples={samples}
              results={results}
            />
          )}

          {/* New Registration */}
          {activePage === 'Registration' &&
            labType?.toLowerCase() === 'veterinary' &&
            ['admin', 'technician'].includes(userRole) && (
              <Registration
                token={accessToken}
                laboratoryId={laboratoryId}
                employeeId={employeeId}
                onRegistrationComplete={refreshSamples}
              />
          )}

          {/* Patients page */}
          {activePage === 'Patients' && (
            <Patients
              patients={patients}
              token={accessToken}
              laboratoryId={laboratoryId}
              userRole={userRole}
              onPatientCreated={refreshPatients}
            />
          )}

          {/* Orders page */}
          {activePage === 'Orders' && (
            <Orders
              orders={orders}
              orderSearch={orderSearch}
              setOrderSearch={setOrderSearch}
            />
          )}

          {/* Samples page */}
          {activePage === 'Samples' && (
            <Samples
              samples={samples}
              sampleSearch={sampleSearch}
              setSampleSearch={setSampleSearch}
              token={accessToken}
            />
          )}


  {/* Results page */}
  {activePage === 'Results' && (
    <Results
      results={results}
      samples={samples}
      token={accessToken}
      userRole={userRole}
      onResultsChanged={refreshResults}
    />
  )}

  {/* Farm Management */}
  {activePage === 'Farms' && (
    <FarmManagement
      token={accessToken}
      userRole={userRole}
    />
  )}

  {activePage === "Flocks" && (
    <FlockManagement
      token={accessToken}
      userRole={userRole}
      laboratoryId={laboratoryId}
      employeeId={employeeId}
    />
  )}

  {/* Employee Management — Administrators Only */}
  {activePage === 'Employees' && userRole === 'admin' && (
    <LabAdminDashboard
      username={username}
      laboratoryId={laboratoryId}
      handleLogout={handleLogout}
      accessToken={accessToken}
      employeeId={employeeId}
    />
  )}

  {/* Audit History — Laboratory Administrators Only */}
  {activePage === 'Audit History' && userRole === 'admin' && (
    <AuditHistory token={accessToken} userRole={userRole} />
  )}

  {activePage === 'Catalogs' && userRole === 'admin' && (
    <CatalogManagement token={accessToken} />
  )}

        </main>
      </div>
    )
  }


  // Login page
  return (
    <Login
      username={username}
      setUsername={setUsername}
      password={password}
      setPassword={setPassword}
      error={error}
      loading={loading}
      handleLogin={handleLogin}
    />
  )
}

export default App