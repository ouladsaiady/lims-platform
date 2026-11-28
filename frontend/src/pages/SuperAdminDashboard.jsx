import { useEffect, useState } from 'react'
import {
  getPlatformLaboratories,
  createPlatformLaboratory,
  createLaboratoryAdmin
} from '../services/api'

function SuperAdminDashboard({ username, handleLogout, accessToken }) {
  const [laboratories, setLaboratories] = useState([])
  const [selectedLab, setSelectedLab] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [showAdminForm, setShowAdminForm] = useState(false)
  const [adminUsername, setAdminUsername] = useState('')
  const [adminEmail, setAdminEmail] = useState('')
  const [adminPassword, setAdminPassword] = useState('')
  const [creatingAdmin, setCreatingAdmin] = useState(false)
  const [adminMessage, setAdminMessage] = useState('')
  const [adminError, setAdminError] = useState('')
  const [labName, setLabName] = useState('')
  const [labType, setLabType] = useState('')
  const [creating, setCreating] = useState(false)
  const [createMessage, setCreateMessage] = useState('')

  useEffect(() => {
    async function loadLaboratories() {
      try {
        const data = await getPlatformLaboratories(accessToken)
        setLaboratories(data)
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    loadLaboratories()
  }, [accessToken])

  async function handleCreateLaboratory(e) {
  e.preventDefault()

  setCreating(true)
  setError('')
  setCreateMessage('')

  try {
    await createPlatformLaboratory(
      accessToken,
      labName.trim(),
      labType
    )

    const updatedLabs = await getPlatformLaboratories(accessToken)

    setLaboratories(updatedLabs)
    setLabName('')
    setLabType('')
    setShowCreateForm(false)

    setCreateMessage('Laboratory created successfully!')
  } catch (err) {
    setError(err.message)
  } finally {
    setCreating(false)
  }
}

  async function handleCreateLaboratory(e) {
    e.preventDefault()

    setCreating(true)
    setError('')
    setCreateMessage('')

    try {
      await createPlatformLaboratory(
        accessToken,
        labName.trim(),
        labType
      )

      const updatedLabs = await getPlatformLaboratories(accessToken)

      setLaboratories(updatedLabs)
      setLabName('')
      setLabType('')
      setShowCreateForm(false)

      setCreateMessage('Laboratory created successfully!')
    } catch (err) {
      setError(err.message)
    } finally {
      setCreating(false)
    }
  }

  async function handleCreateAdmin(e) {
    e.preventDefault()

    if (!selectedLab) {
      setAdminError('Please select a laboratory first.')
      return
    }

    setCreatingAdmin(true)
    setAdminError('')
    setAdminMessage('')

    try {
      await createLaboratoryAdmin(
        accessToken,
        selectedLab,
        adminUsername.trim(),
        adminEmail.trim(),
        adminPassword
      )

      setAdminMessage('Laboratory Administrator created successfully!')

      setAdminUsername('')
      setAdminEmail('')
      setAdminPassword('')
      setShowAdminForm(false)

    } catch (err) {
      setAdminError(err.message)
    } finally {
      setCreatingAdmin(false)
    }
  }

  const currentLab = laboratories.find(
    (lab) => String(lab.id) === selectedLab
  )

  return (
    <div style={{ padding: '30px' }}>
      <h1>👑 LIMS Platform Administration</h1>

      <p>Welcome, {username}!</p>

      <button onClick={handleLogout}>
        Logout
      </button>

      <hr />

      <h2>Laboratory Management</h2>

      <label htmlFor="laboratory">
        Select Laboratory:
      </label>

      <br /><br />

      {loading && <p>Loading laboratories...</p>}

      {error && <p style={{ color: 'red' }}>{error}</p>}

      <select
        id="laboratory"
        value={selectedLab}
        onChange={(e) => setSelectedLab(e.target.value)}
        disabled={loading || Boolean(error)}
      >
        <option value="">-- Select a Laboratory --</option>

        {laboratories.map((lab) => (
          <option key={lab.id} value={lab.id}>
            {lab.name}
          </option>
        ))}
      </select>

      {currentLab && (
        <div style={{ marginTop: '25px' }}>
          <h3>Selected Laboratory</h3>
          <p><strong>Name:</strong> {currentLab.name}</p>
          <p><strong>Type:</strong> {currentLab.lab_type}</p>
          <p>
            <strong>Status:</strong>{' '}
            {currentLab.is_active ? 'Active' : 'Inactive'}
          </p>
        </div>
      )}

      <hr />

      <h3>Platform Actions</h3>
      {adminMessage && (
        <p style={{ color: 'green' }}>{adminMessage}</p>
      )}

      {adminError && (
        <p style={{ color: 'red' }}>{adminError}</p>
      )}

      {createMessage && (
        <p style={{ color: 'green' }}>
          {createMessage}
        </p>
      )}

      <button onClick={() => setShowCreateForm(!showCreateForm)}>
        {showCreateForm ? 'Cancel' : '+ Create Laboratory'}
      </button>
      {showCreateForm && (
        <div style={{ marginTop: '20px' }}>
          <h3>Create New Laboratory</h3>

          <form onSubmit={handleCreateLaboratory}>
            <div>
            <label htmlFor="labName">Laboratory Name:</label>
            <br />
            <input
              id="labName"
              type="text"
              placeholder="Enter laboratory name"
              value={labName}
              onChange={(e) => setLabName(e.target.value)}
              required
            />
          </div>

            <br />

            <div>
              <label htmlFor="labType">Laboratory Type:</label>
              <br />
              <select
                id="labType"
                value={labType}
                onChange={(e) => setLabType(e.target.value)}
                required
              >
                <option value="" disabled>-- Select Type --</option>
                <option value="clinical">Clinical</option>
                <option value="veterinary">Veterinary</option>
                <option value="environmental">Environmental</option>
              </select>
            </div>

            <br />

            <button type="submit" disabled={creating}>
              {creating ? 'Creating...' : 'Create Laboratory'}
            </button>
          </form>
        </div>
      )}

      {' '}

      <button
        onClick={() => setShowAdminForm(!showAdminForm)}
        disabled={!selectedLab}
      >
        {showAdminForm ? 'Cancel' : '+ Add Laboratory Administrator'}
      </button>
      {showAdminForm && currentLab && (
        <div style={{ marginTop: '25px' }}>
          <h3>Add Laboratory Administrator</h3>

          <p>
            Selected Laboratory: <strong>{currentLab.name}</strong>
          </p>

          <form onSubmit={handleCreateAdmin}>

            <div>
              <label htmlFor="adminUsername">Username:</label>
              <br />
              <input
                id="adminUsername"
                type="text"
                placeholder="Enter administrator username"
                value={adminUsername}
                onChange={(e) => setAdminUsername(e.target.value)}
                required
              />
            </div>

            <br />

            <div>
              <label htmlFor="adminEmail">Email:</label>
              <br />
              <input
                id="adminEmail"
                type="email"
                placeholder="Enter administrator email"
                value={adminEmail}
                onChange={(e) => setAdminEmail(e.target.value)}
                required
              />
            </div>

            <br />

            <div>
              <label htmlFor="adminPassword">Password:</label>
              <br />
              <input
                id="adminPassword"
                type="password"
                placeholder="Minimum 12 characters"
                minLength={12}
                autoComplete="new-password"
                value={adminPassword}
                onChange={(e) => setAdminPassword(e.target.value)}
                required
              />
            </div>

            <br />

            <button type="submit" disabled={creatingAdmin}>
              {creatingAdmin ? 'Creating...' : 'Create Administrator'}
            </button>

          </form>
        </div>
      )}
    </div>
  )
}

export default SuperAdminDashboard