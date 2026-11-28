import { useState } from 'react'
import {
  getSampleByNumber,
  getSampleDetails
} from '../services/api'



function Samples({ samples, sampleSearch, setSampleSearch, token }) {
  const [selectedSample, setSelectedSample] = useState(null)
  const [lookupError, setLookupError] = useState('')
  const [searching, setSearching] = useState(false)

  async function handleBarcodeSearch(event) {
    if (event.key !== 'Enter') return

    event.preventDefault()

    const number = sampleSearch.trim()

    if (!number) return

    setSearching(true)
    setLookupError('')
    setSelectedSample(null)

    try {
      const result = await getSampleByNumber(token, number)
      const details = await getSampleDetails(token, result.id)
      setSelectedSample(details)
    } catch (error) {
      setLookupError(error.message || 'Sample not found')
    } finally {
      setSearching(false)
    }
  }

  async function handleViewSample(sampleNumber) {
    setSearching(true)
    setLookupError('')
    setSelectedSample(null)

    try {
      const result = await getSampleByNumber(token, sampleNumber)
      const details = await getSampleDetails(token, result.id)
      setSelectedSample(details)
    } catch (error) {
      setLookupError(error.message || 'Unable to load sample')
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="table-card">
      <h2>Laboratory Samples ({samples.length})</h2>

      {/* Search and Barcode Scanner */}
      <input
        type="search"
        placeholder="Search samples or scan a barcode and press Enter..."
        value={sampleSearch}
        onChange={(event) => setSampleSearch(event.target.value)}
        onKeyDown={handleBarcodeSearch}
        aria-label="Search laboratory samples"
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

      {searching && <p>Looking up sample...</p>}

      {lookupError && (
        <p role="alert" style={{ color: '#dc2626' }}>
          {lookupError}
        </p>
      )}

      {/* Selected Sample Details */}
      {selectedSample && (
        <div
          role="presentation"
          onClick={() => setSelectedSample(null)}
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.65)',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            zIndex: 1000,
            padding: '20px',
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="sample-details-title"
            onClick={(event) => event.stopPropagation()}
            style={{
              backgroundColor: '#ffffff',
              borderRadius: '14px',
              padding: '28px',
              width: '100%',
              maxWidth: '650px',
              maxHeight: '90vh',
              overflowY: 'auto',
              boxShadow: '0 20px 50px rgba(0,0,0,0.2)',
            }}
          >
            {/* Header */}
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: '24px',
              }}
            >
              <h2 id="sample-details-title">🧪 Sample Details</h2>

              <button
                type="button"
                onClick={() => setSelectedSample(null)}
                aria-label="Close sample details"
                style={{
                  border: 'none',
                  background: 'transparent',
                  fontSize: '26px',
                  cursor: 'pointer',
                }}
              >
                ×
              </button>
            </div>

            {/* Sample Information */}
            <h3>Sample Information</h3>

            <p>
              <strong>Sample ID:</strong>{' '}
              {selectedSample.sample_number}
            </p>

            <p>
              <strong>Sample Type:</strong>{' '}
              {selectedSample.sample_type}
            </p>

            <p>
              <strong>Status:</strong>{' '}
              <span
                className={`status-badge status-${String(
                  selectedSample.status
                ).toLowerCase()}`}
              >
                {selectedSample.status}
              </span>
            </p>

            <hr style={{ margin: '20px 0' }} />

            {/* Employee Tracking */}
            <h3>Employee Tracking</h3>

            <p>
              <strong>Received By:</strong>{' '}
              {selectedSample.received_by || 'Not available'}
            </p>

            <p>
              <strong>Received At:</strong>{' '}
              {selectedSample.received_at
                ? new Date(selectedSample.received_at).toLocaleString()
                : 'Not available'}
            </p>

            {selectedSample.last_updated_at && (
              <>
                <p>
                  <strong>Last Updated By:</strong>{' '}
                  {selectedSample.last_updated_by || 'Unknown'}
                </p>

                <p>
                  <strong>Last Updated At:</strong>{' '}
                  {new Date(selectedSample.last_updated_at).toLocaleString()}
                </p>
              </>
            )}

            <hr style={{ margin: '20px 0' }} />


            {/* Registration Information */}
            <h3>Registration / Order Information</h3>

            <p>
              <strong>Registration Number:</strong>{' '}
              {selectedSample.registration_number || 'N/A'}
            </p>

            <p>
              <strong>Order Number:</strong>{' '}
              {selectedSample.order_number || 'N/A'}
            </p>

            {selectedSample.patient_name && (
              <p>
                <strong>Patient:</strong>{' '}
                {selectedSample.patient_name}
              </p>
            )}

            <hr style={{ margin: '20px 0' }} />

            {/* Sample Workflow */}
            <h3>Sample Workflow</h3>

            <p>
              RECEIVED → PROCESSING → TESTING → COMPLETED
            </p>

            <p style={{ color: '#64748b', fontSize: '14px' }}>
              Current status: {selectedSample.status}
            </p>

            {/* Sample Activity Timeline */}
            <hr style={{ margin: '20px 0' }} />

            <h3>Sample Activity Timeline</h3>

            {selectedSample.activity?.length > 0 ? (
              <div style={{ marginTop: '16px' }}>
                {selectedSample.activity.map((event, index) => (
                  <div
                    key={`${event.timestamp}-${index}`}
                    style={{
                      borderLeft: '3px solid #0d9488',
                      paddingLeft: '16px',
                      paddingBottom: '18px',
                      marginLeft: '8px',
                    }}
                  >
                    <p style={{ margin: '0 0 6px' }}>
                      <strong>{event.activity}</strong>
                    </p>

                    <p
                      style={{
                        margin: '0 0 4px',
                        color: '#475569',
                        fontSize: '14px',
                      }}
                    >
                      👤 {event.employee}
                    </p>

                    <p
                      style={{
                        margin: 0,
                        color: '#64748b',
                        fontSize: '13px',
                      }}
                    >
                      {new Date(event.timestamp).toLocaleString()}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p style={{ color: '#64748b' }}>
                No activity recorded for this sample.
              </p>
            )}

            {/* Footer */}
            <div
              style={{
                display: 'flex',
                justifyContent: 'flex-end',
                marginTop: '28px',
              }}
            >
              <button
                type="button"
                onClick={() => setSelectedSample(null)}
                style={{
                  padding: '10px 22px',
                  backgroundColor: '#0d9488',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '8px',
                  cursor: 'pointer',
                }}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
      {/* Samples Table */}
      <div className="table-container">
        <table className="patient-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Sample Number</th>
              <th>Order Number</th>
              <th>Patient Name</th>
              <th>Sample Type</th>
              <th>Status</th>
              <th>Created At</th>
              <th>Actions</th>
            </tr>
          </thead>

          <tbody>
            {samples
              .filter((sample) => {
                const search = sampleSearch.trim().toLowerCase()

                return [
                  sample.sample_number,
                  sample.order_number,
                  sample.patient_name,
                  sample.sample_type,
                  sample.status,
                ].some((value) =>
                  String(value ?? '').toLowerCase().includes(search)
                )
              })
              .map((sample) => (
                <tr key={sample.id}>
                  <td>{sample.id}</td>

                  <td>{sample.sample_number}</td>

                  <td>{sample.order_number || 'N/A'}</td>

                  <td>{sample.patient_name || 'N/A'}</td>

                  <td>{sample.sample_type}</td>

                  <td>
                    <span
                      className={`status-badge status-${String(
                        sample.status
                      ).toLowerCase()}`}
                    >
                      {sample.status}
                    </span>
                  </td>

                  <td>
                    {sample.created_at
                      ? new Date(sample.created_at).toLocaleDateString()
                      : 'N/A'}
                  </td>

                  {/* View Sample Button */}
                  <td>
                    <button
                      type="button"
                      onClick={() =>
                        handleViewSample(sample.sample_number)
                      }
                      disabled={searching}
                      style={{
                        padding: '8px 14px',
                        backgroundColor: '#0d9488',
                        color: '#ffffff',
                        border: 'none',
                        borderRadius: '6px',
                        cursor: searching ? 'not-allowed' : 'pointer',
                      }}
                    >
                      View
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default Samples