import { useCallback, useEffect, useState } from 'react'
import {
  createSampleType,
  createTestCatalog,
  getSampleTypes,
  getTestCatalog,
  updateSampleType,
  updateTestCatalog,
} from '../services/api'

const emptyCatalog = {
  test_code: '',
  test_name: '',
  category: '',
  method: '',
  result_type: 'qualitative',
  unit: '',
  qualitative_values: '',
  qualitative_interpretations: '',
  reference_min: '',
  reference_max: '',
  critical_min: '',
  critical_max: '',
}

function CatalogManagement({ token }) {
  const [catalog, setCatalog] = useState([])
  const [sampleTypes, setSampleTypes] = useState([])
  const [catalogForm, setCatalogForm] = useState(emptyCatalog)
  const [sampleTypeName, setSampleTypeName] = useState('')
  const [editingCatalogId, setEditingCatalogId] = useState(null)
  const [editingSampleTypeId, setEditingSampleTypeId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadCatalogs = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const [catalogData, sampleTypeData] = await Promise.all([
        getTestCatalog(token, true),
        getSampleTypes(token, true),
      ])
      setCatalog(catalogData)
      setSampleTypes(sampleTypeData)
    } catch (requestError) {
      setError(requestError.message || 'Unable to load laboratory catalogs.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    let cancelled = false

    async function loadInitialCatalogs() {
      try {
        const [catalogData, sampleTypeData] = await Promise.all([
          getTestCatalog(token, true),
          getSampleTypes(token, true),
        ])

        if (!cancelled) {
          setCatalog(catalogData)
          setSampleTypes(sampleTypeData)
        }
      } catch (requestError) {
        if (!cancelled) {
          setError(requestError.message || 'Unable to load laboratory catalogs.')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    loadInitialCatalogs()

    return () => {
      cancelled = true
    }
  }, [token])

  function startCatalogEdit(entry) {
    setEditingCatalogId(entry.id)
    setCatalogForm({
      test_code: entry.test_code,
      test_name: entry.test_name,
      category: entry.category || '',
      method: entry.method || '',
      result_type: entry.result_type,
      unit: entry.unit || '',
      qualitative_values: (entry.qualitative_values || []).join('\n'),
      qualitative_interpretations: Object.entries(
        entry.qualitative_interpretations || {}
      ).map(([value, interpretation]) => `${value}=${interpretation}`).join('\n'),
      reference_min: entry.reference_min ?? '',
      reference_max: entry.reference_max ?? '',
      critical_min: entry.critical_min ?? '',
      critical_max: entry.critical_max ?? '',
    })
    setError('')
    setSuccess('')
  }

  function resetCatalogForm() {
    setEditingCatalogId(null)
    setCatalogForm(emptyCatalog)
  }

  async function handleCatalogSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setSuccess('')

    const payload = {
      test_code: catalogForm.test_code.trim(),
      test_name: catalogForm.test_name.trim(),
      category: catalogForm.category.trim() || null,
      method: catalogForm.method.trim() || null,
      result_type: catalogForm.result_type,
      unit: catalogForm.unit.trim() || null,
      qualitative_values:
        catalogForm.result_type === 'qualitative'
          ? catalogForm.qualitative_values
              .split(/[\n,]/)
              .map((value) => value.trim())
              .filter(Boolean)
          : null,
      qualitative_interpretations:
        catalogForm.result_type === 'qualitative'
          ? Object.fromEntries(
              catalogForm.qualitative_interpretations
                .split('\n')
                .map((line) => line.split('='))
                .filter(([value, interpretation]) => value?.trim() && interpretation?.trim())
                .map(([value, interpretation]) => [
                  value.trim(),
                  interpretation.trim(),
                ])
            )
          : null,
      reference_min:
        catalogForm.result_type === 'quantitative' &&
        catalogForm.reference_min !== ''
          ? Number(catalogForm.reference_min)
          : null,
      reference_max:
        catalogForm.result_type === 'quantitative' &&
        catalogForm.reference_max !== ''
          ? Number(catalogForm.reference_max)
          : null,
      critical_min:
        catalogForm.result_type === 'quantitative' &&
        catalogForm.critical_min !== ''
          ? Number(catalogForm.critical_min)
          : null,
      critical_max:
        catalogForm.result_type === 'quantitative' &&
        catalogForm.critical_max !== ''
          ? Number(catalogForm.critical_max)
          : null,
    }

    try {
      if (editingCatalogId) {
        await updateTestCatalog(token, editingCatalogId, payload)
        setSuccess('Test catalog entry updated.')
      } else {
        await createTestCatalog(token, payload)
        setSuccess('Test catalog entry created.')
      }

      resetCatalogForm()
      await loadCatalogs()
    } catch (requestError) {
      setError(requestError.message || 'Unable to save the test catalog entry.')
    } finally {
      setSaving(false)
    }
  }

  async function handleCatalogStatus(entry) {
    setError('')
    setSuccess('')

    try {
      await updateTestCatalog(token, entry.id, {
        test_code: entry.test_code,
        test_name: entry.test_name,
        category: entry.category,
        result_type: entry.result_type,
        unit: entry.unit,
        qualitative_values: entry.qualitative_values,
        reference_min: entry.reference_min,
        reference_max: entry.reference_max,
        is_active: !entry.is_active,
      })
      setSuccess(`Test ${entry.is_active ? 'deactivated' : 'activated'}.`)
      await loadCatalogs()
    } catch (requestError) {
      setError(requestError.message || 'Unable to update test status.')
    }
  }

  async function handleSampleTypeSubmit(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setSuccess('')

    try {
      if (editingSampleTypeId) {
        await updateSampleType(token, editingSampleTypeId, {
          name: sampleTypeName.trim(),
        })
        setSuccess('Sample type updated.')
      } else {
        await createSampleType(token, sampleTypeName.trim())
        setSuccess('Sample type created.')
      }

      setEditingSampleTypeId(null)
      setSampleTypeName('')
      await loadCatalogs()
    } catch (requestError) {
      setError(requestError.message || 'Unable to save the sample type.')
    } finally {
      setSaving(false)
    }
  }

  async function handleSampleTypeStatus(sampleType) {
    setError('')
    setSuccess('')

    try {
      await updateSampleType(token, sampleType.id, {
        is_active: !sampleType.is_active,
      })
      setSuccess(`Sample type ${sampleType.is_active ? 'deactivated' : 'activated'}.`)
      await loadCatalogs()
    } catch (requestError) {
      setError(requestError.message || 'Unable to update sample type status.')
    }
  }

  return (
    <div className="catalog-workspace">
      <header className="catalog-hero">
        <p className="catalog-eyebrow">Laboratory configuration</p>
        <h2>Test catalog &amp; sample types</h2>
        <p>
          Manage this laboratory’s test definitions and reusable sample types.
          Existing samples and assigned tests remain unchanged when an entry is
          deactivated.
        </p>
      </header>

      {error && <p className="catalog-message catalog-error" role="alert">{error}</p>}
      {success && <p className="catalog-message catalog-success" role="status">{success}</p>}

      <section className="catalog-panel" aria-labelledby="test-catalog-title">
        <div className="catalog-section-heading">
          <div>
            <p className="catalog-eyebrow">Test definitions</p>
            <h3 id="test-catalog-title">Laboratory test catalog</h3>
          </div>
        </div>

        <form className="catalog-form" onSubmit={handleCatalogSubmit}>
          <label>
            Test code
            <input
              required
              maxLength={50}
              value={catalogForm.test_code}
              onChange={(event) =>
                setCatalogForm({ ...catalogForm, test_code: event.target.value })
              }
            />
          </label>
          <label>
            Test name
            <input
              required
              maxLength={100}
              value={catalogForm.test_name}
              onChange={(event) =>
                setCatalogForm({ ...catalogForm, test_name: event.target.value })
              }
            />
          </label>
          <label>
            Category
            <input
              maxLength={100}
              value={catalogForm.category}
              onChange={(event) =>
                setCatalogForm({ ...catalogForm, category: event.target.value })
              }
              placeholder="e.g. Microbiology"
            />
          </label>
          <label>
            Testing method (optional)
            <input
              maxLength={150}
              value={catalogForm.method}
              onChange={(event) =>
                setCatalogForm({ ...catalogForm, method: event.target.value })
              }
              placeholder="Used to apply QC requirements"
            />
          </label>
          <label>
            Result type
            <select
              value={catalogForm.result_type}
              onChange={(event) =>
                setCatalogForm({
                  ...catalogForm,
                  result_type: event.target.value,
                })
              }
            >
              <option value="qualitative">Qualitative</option>
              <option value="quantitative">Quantitative</option>
            </select>
          </label>
          <label>
            Unit (optional)
            <input
              maxLength={50}
              value={catalogForm.unit}
              onChange={(event) =>
                setCatalogForm({ ...catalogForm, unit: event.target.value })
              }
              placeholder="e.g. mg/L"
            />
          </label>

          {catalogForm.result_type === 'qualitative' ? (
            <>
              <label className="catalog-form-wide">
                Allowed result values (one per line or comma-separated)
                <textarea
                  required
                  rows={3}
                  value={catalogForm.qualitative_values}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      qualitative_values: event.target.value,
                    })
                  }
                  placeholder="Configure values for this test"
                />
              </label>
              <label className="catalog-form-wide">
                Qualitative interpretations (one value=interpretation per line)
                <textarea
                  rows={3}
                  value={catalogForm.qualitative_interpretations}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      qualitative_interpretations: event.target.value,
                    })
                  }
                  placeholder={'Positive=Positive\nNegative=Negative\nDetected=Detected'}
                />
              </label>
            </>
          ) : (
            <>
              <label>
                Reference minimum
                <input
                  type="number"
                  step="any"
                  value={catalogForm.reference_min}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      reference_min: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Reference maximum
                <input
                  type="number"
                  step="any"
                  value={catalogForm.reference_max}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      reference_max: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Critical minimum
                <input
                  type="number"
                  step="any"
                  value={catalogForm.critical_min}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      critical_min: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Critical maximum
                <input
                  type="number"
                  step="any"
                  value={catalogForm.critical_max}
                  onChange={(event) =>
                    setCatalogForm({
                      ...catalogForm,
                      critical_max: event.target.value,
                    })
                  }
                />
              </label>
            </>
          )}

          <div className="catalog-form-actions">
            <button type="submit" disabled={saving}>
              {saving
                ? 'Saving…'
                : editingCatalogId
                  ? 'Save test changes'
                  : 'Add test'}
            </button>
            {editingCatalogId && (
              <button
                type="button"
                className="catalog-secondary-button"
                onClick={resetCatalogForm}
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        {loading ? (
          <p className="catalog-empty">Loading test catalog…</p>
        ) : catalog.length === 0 ? (
          <p className="catalog-empty">No test definitions have been added.</p>
        ) : (
          <div className="catalog-table-wrap">
            <table className="catalog-table">
              <thead>
                <tr>
                  <th>Code / name</th>
                  <th>Category</th>
                  <th>Result definition</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {catalog.map((entry) => (
                  <tr key={entry.id}>
                    <td>
                      <strong>{entry.test_code}</strong>
                      <span>{entry.test_name}</span>
                    </td>
                    <td>{entry.category || '—'}</td>
                    <td>
                      <span>{entry.method || 'Method not specified'}</span>
                      <span>{entry.result_type === 'qualitative'
                        ? (entry.qualitative_values || []).join(', ')
                        : [
                            entry.reference_min ?? '—',
                            entry.reference_max ?? '—',
                          ].join(' to ')}
                      </span>
                      {entry.result_type === 'quantitative' &&
                        (entry.critical_min !== null || entry.critical_max !== null) && (
                          <span>
                            Critical: {entry.critical_min ?? '—'} to {entry.critical_max ?? '—'}
                          </span>
                        )}
                      {entry.unit ? ` ${entry.unit}` : ''}
                    </td>
                    <td>{entry.is_active ? 'Active' : 'Inactive'}</td>
                    <td>
                      <div className="catalog-row-actions">
                        <button
                          type="button"
                          className="catalog-secondary-button"
                          onClick={() => startCatalogEdit(entry)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="catalog-secondary-button"
                          onClick={() => handleCatalogStatus(entry)}
                        >
                          {entry.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="catalog-panel" aria-labelledby="sample-types-title">
        <div className="catalog-section-heading">
          <div>
            <p className="catalog-eyebrow">Collection configuration</p>
            <h3 id="sample-types-title">Sample types</h3>
          </div>
        </div>

        <form className="sample-type-form" onSubmit={handleSampleTypeSubmit}>
          <label>
            Sample type name
            <input
              required
              maxLength={100}
              value={sampleTypeName}
              onChange={(event) => setSampleTypeName(event.target.value)}
              placeholder="e.g. Drinking water"
            />
          </label>
          <div className="catalog-form-actions">
            <button type="submit" disabled={saving}>
              {editingSampleTypeId ? 'Save sample type' : 'Add sample type'}
            </button>
            {editingSampleTypeId && (
              <button
                type="button"
                className="catalog-secondary-button"
                onClick={() => {
                  setEditingSampleTypeId(null)
                  setSampleTypeName('')
                }}
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        {loading ? (
          <p className="catalog-empty">Loading sample types…</p>
        ) : sampleTypes.length === 0 ? (
          <p className="catalog-empty">No sample types have been added.</p>
        ) : (
          <ul className="sample-type-list">
            {sampleTypes.map((sampleType) => (
              <li key={sampleType.id}>
                <span>
                  <strong>{sampleType.name}</strong>
                  <small>{sampleType.is_active ? 'Active' : 'Inactive'}</small>
                </span>
                <div className="catalog-row-actions">
                  <button
                    type="button"
                    className="catalog-secondary-button"
                    onClick={() => {
                      setEditingSampleTypeId(sampleType.id)
                      setSampleTypeName(sampleType.name)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="catalog-secondary-button"
                    onClick={() => handleSampleTypeStatus(sampleType)}
                  >
                    {sampleType.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

export default CatalogManagement
