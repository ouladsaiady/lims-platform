import { useState } from 'react'
import { createPatient } from '../services/api'

const emptyPatient = {
  first_name: '',
  last_name: '',
  date_of_birth: '',
  medical_record_number: '',
}

function Patients({
  patients,
  token,
  laboratoryId,
  userRole,
  onPatientCreated,
}) {
  const [patient, setPatient] = useState(emptyPatient)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const canRegisterPatient = ['admin', 'technician'].includes(userRole)

  function handleChange(event) {
    const { name, value } = event.target
    setPatient((current) => ({ ...current, [name]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSuccess('')

    const patientData = {
      first_name: patient.first_name.trim(),
      last_name: patient.last_name.trim(),
      date_of_birth: patient.date_of_birth,
      medical_record_number: patient.medical_record_number.trim(),
    }

    if (
      !patientData.first_name ||
      !patientData.last_name ||
      !patientData.date_of_birth ||
      !patientData.medical_record_number
    ) {
      setError('Complete all patient fields before submitting.')
      return
    }

    if (
      patientData.first_name.length > 100 ||
      patientData.last_name.length > 100 ||
      patientData.medical_record_number.length > 50
    ) {
      setError('Names must be 100 characters or fewer and MRN 50 or fewer.')
      return
    }

    setSaving(true)

    try {
      const createdPatient = await createPatient(token, patientData)
      setPatient(emptyPatient)
      setSuccess(
        `Patient ${createdPatient.first_name} ${createdPatient.last_name} registered.`
      )

      try {
        await onPatientCreated()
      } catch (refreshError) {
        setError(
          `Patient was registered, but the list could not be refreshed: ${
            refreshError.message || 'Reload the page to see it.'
          }`
        )
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to register patient.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="table-card">
      <h2>All Patients ({patients.length})</h2>

      {canRegisterPatient && (
        <section aria-labelledby="patient-registration-heading">
          <h3 id="patient-registration-heading">Register Patient</h3>
          {laboratoryId && (
            <p>
              Laboratory {laboratoryId} — the authenticated laboratory will
              own this record.
            </p>
          )}

          <form onSubmit={handleSubmit}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px' }}>
              <label style={{ flex: '1 1 220px' }}>
                First name
                <input
                  name="first_name"
                  value={patient.first_name}
                  onChange={handleChange}
                  maxLength={100}
                  autoComplete="given-name"
                  required
                  disabled={saving}
                  style={{ display: 'block', width: '100%' }}
                />
              </label>

              <label style={{ flex: '1 1 220px' }}>
                Last name
                <input
                  name="last_name"
                  value={patient.last_name}
                  onChange={handleChange}
                  maxLength={100}
                  autoComplete="family-name"
                  required
                  disabled={saving}
                  style={{ display: 'block', width: '100%' }}
                />
              </label>

              <label style={{ flex: '1 1 220px' }}>
                Date of birth
                <input
                  name="date_of_birth"
                  type="date"
                  value={patient.date_of_birth}
                  onChange={handleChange}
                  required
                  disabled={saving}
                  style={{ display: 'block', width: '100%' }}
                />
              </label>

              <label style={{ flex: '1 1 220px' }}>
                Medical record number
                <input
                  name="medical_record_number"
                  value={patient.medical_record_number}
                  onChange={handleChange}
                  maxLength={50}
                  required
                  disabled={saving}
                  style={{ display: 'block', width: '100%' }}
                />
              </label>
            </div>

            {error && <p role="alert" style={{ color: '#dc2626' }}>{error}</p>}
            {success && <p role="status" style={{ color: '#15803d' }}>{success}</p>}

            <button type="submit" disabled={saving} style={{ margin: '16px 0' }}>
              {saving ? 'Registering...' : 'Register Patient'}
            </button>
          </form>
        </section>
      )}

      <div className="table-container">
        <table className="patient-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>First Name</th>
              <th>Last Name</th>
              <th>Date of Birth</th>
              <th>Medical Record #</th>
            </tr>
          </thead>

          <tbody>
            {patients.map((patient) => (
              <tr key={patient.id}>
                <td>{patient.id}</td>
                <td>{patient.first_name}</td>
                <td>{patient.last_name}</td>
                <td>{patient.date_of_birth}</td>
                <td>{patient.medical_record_number}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default Patients
