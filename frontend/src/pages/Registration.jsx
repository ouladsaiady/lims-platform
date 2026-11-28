import { useEffect, useState } from 'react';
import {
  getFarms,
  getFlocks,
  createFarm,
  createFlock,
  createCompleteRegistration,
  getSampleTypes,
  getTestCatalog,
} from '../services/api';
import {
  getSavedFarmId,
  saveFarmId,
} from '../services/farmSelection';
import SampleBarcode from '../components/SampleBarcode';


const inputStyle = {
  width: '100%',
  padding: '12px',
  marginTop: '8px',
  borderRadius: '8px',
  border: '1px solid #cbd5e1',
  boxSizing: 'border-box',
  fontSize: '14px',
};

const buttonStyle = {
  padding: '12px 18px',
  backgroundColor: '#0d9488',
  color: '#ffffff',
  border: 'none',
  borderRadius: '8px',
  fontWeight: '600',
  cursor: 'pointer',
};

const fieldStyle = {
  marginBottom: '18px',
};

function Registration({
  token,
  laboratoryId,
  employeeId,
  onRegistrationComplete,
}) {
  // Samples being registered
  const [samples, setSamples] = useState([
    {
      sample_type_id: '',
      tests: [],
    },
  ]);
  const [sampleTypes, setSampleTypes] = useState([]);
  const [testCatalog, setTestCatalog] = useState([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [diagnosticContext, setDiagnosticContext] = useState({
    suspected_disease: '',
    suspected_pathogen: '',
    investigation_notes: '',
  });

  const [savingRegistration, setSavingRegistration] = useState(false);
  const [registrationResult, setRegistrationResult] = useState(null);

  // Farm state
  const [farms, setFarms] = useState([]);
  const [selectedFarm, setSelectedFarm] = useState('');
  const [loadingFarms, setLoadingFarms] = useState(true);

  // Flock state
  const [flocks, setFlocks] = useState([]);
  const [selectedFlock, setSelectedFlock] = useState('');
  const [loadingFlocks, setLoadingFlocks] = useState(false);
  // New flock form
  const [showFlockForm, setShowFlockForm] = useState(false);
  const [savingFlock, setSavingFlock] = useState(false);

  const [newFlock, setNewFlock] = useState({
    flock_number: '',
    species: '',
    population: '',
    house: '',
  });

  // New farm form
  const [showFarmForm, setShowFarmForm] = useState(false);
  const [newFarmName, setNewFarmName] = useState('');
  const [newFarmLocation, setNewFarmLocation] = useState('');
  const [newFarmContact, setNewFarmContact] = useState('');
  const [newFarmPhone, setNewFarmPhone] = useState('');
  const [savingFarm, setSavingFarm] = useState(false);

  // Error handling
  const [error, setError] = useState('');

  // Load farms
  useEffect(() => {
    let cancelled = false;

    async function loadFarms() {
      setLoadingFarms(true);
      setError('');
      setFarms([]);
      setSelectedFarm('');

      try {
        const data = await getFarms(token);

        if (!cancelled) {
          setFarms(data);
          setSelectedFarm(
            getSavedFarmId(laboratoryId, employeeId, data)
          );
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Failed to load farms.');
        }
      } finally {
        if (!cancelled) {
          setLoadingFarms(false);
        }
      }
    }

    loadFarms();

    return () => {
      cancelled = true;
    };
  }, [token, laboratoryId, employeeId]);

  useEffect(() => {
    let cancelled = false;

    async function loadLaboratoryCatalogs() {
      setCatalogLoading(true);

      try {
        const [sampleTypeData, testCatalogData] = await Promise.all([
          getSampleTypes(token),
          getTestCatalog(token),
        ]);

        if (!cancelled) {
          setSampleTypes(sampleTypeData);
          setTestCatalog(testCatalogData);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Failed to load laboratory catalogs.');
        }
      } finally {
        if (!cancelled) {
          setCatalogLoading(false);
        }
      }
    }

    if (token) {
      loadLaboratoryCatalogs();
    }

    return () => {
      cancelled = true;
    };
  }, [token]);

  // Load flocks whenever the selected farm changes
  useEffect(() => {
    let cancelled = false;

    setFlocks([]);
    setSelectedFlock('');

    if (!selectedFarm) {
      setLoadingFlocks(false);
      return;
    }

    async function loadFlocks() {
      setLoadingFlocks(true);
      setError('');

      try {
        const data = await getFlocks(token, selectedFarm);

        if (!cancelled) {
          setFlocks(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Failed to load flocks.');
        }
      } finally {
        if (!cancelled) {
          setLoadingFlocks(false);
        }
      }
    }

    loadFlocks();

    return () => {
      cancelled = true;
    };
  }, [selectedFarm, token]);

  // Create a new farm
  async function handleCreateFarm(event) {
    event.preventDefault();

    const name = newFarmName.trim();

    if (!name) {
      setError('Farm name is required.');
      return;
    }

    setSavingFarm(true);
    setError('');

    try {
      const farm = await createFarm(token, {
        name,
        location: newFarmLocation.trim(),
        contact_name: newFarmContact.trim(),
        phone: newFarmPhone.trim(),
      });

      // Add the new farm to the dropdown
      setFarms((previousFarms) => [...previousFarms, farm]);

      // Automatically select the new farm
      setSelectedFarm(String(farm.id));
      saveFarmId(laboratoryId, employeeId, farm.id);

      // Clear the form
      setNewFarmName('');
      setNewFarmLocation('');
      setNewFarmContact('');
      setNewFarmPhone('');

      setShowFarmForm(false);
    } catch (err) {
      setError(err.message || 'Failed to create farm.');
    } finally {
      setSavingFarm(false);
    }
  }

  // Create a new flock during registration
  async function handleCreateFlock(event) {
    event.preventDefault();

    if (!selectedFarm) {
      setError('Please select a farm first.');
      return;
    }

    const flockNumber = newFlock.flock_number.trim();
    const species = newFlock.species.trim();

    if (!flockNumber || !species) {
      setError('Flock number and species are required.');
      return;
    }

    setSavingFlock(true);
    setError('');

    try {
      const flock = await createFlock(token, {
        farm_id: Number(selectedFarm),
        flock_number: flockNumber,
        species,
        population:
          newFlock.population === ''
            ? null
            : Number(newFlock.population),
        house: newFlock.house.trim() || null,
      });

      // Add new flock to dropdown
      setFlocks((previousFlocks) =>
        [...previousFlocks, flock].sort((a, b) =>
          a.flock_number.localeCompare(b.flock_number)
        )
      );

      // Automatically select new flock
      setSelectedFlock(String(flock.id));

      // Reset form
      setNewFlock({
        flock_number: '',
        species: '',
        population: '',
        house: '',
      });

      setShowFlockForm(false);
    } catch (err) {
      setError(err.message || 'Failed to create flock.');
    } finally {
      setSavingFlock(false);
    }
  }

  // Add another sample
  function handleAddSample() {
    setSamples((previousSamples) => [
      ...previousSamples,
      {
        sample_type_id: '',
        tests: [],
      },
    ]);
  }

  // Update sample information
  function handleSampleChange(index, field, value) {
    setSamples((previousSamples) =>
      previousSamples.map((sample, sampleIndex) =>
        sampleIndex === index
          ? { ...sample, [field]: value }
          : sample
      )
    );
  }

  // Remove a sample
  function handleRemoveSample(index) {
    setSamples((previousSamples) =>
      previousSamples.filter(
        (_, sampleIndex) => sampleIndex !== index
      )
    );
  }

  function handleAddTest(sampleIndex) {
    setSamples((previousSamples) =>
      previousSamples.map((sample, index) =>
        index === sampleIndex
          ? {
              ...sample,
              tests: [
                ...sample.tests,
                { catalog_id: '' },
              ],
            }
          : sample
      )
    );
  }

  function handleTestChange(sampleIndex, testIndex, field, value) {
    setSamples((previousSamples) =>
      previousSamples.map((sample, index) =>
        index === sampleIndex
          ? {
              ...sample,
              tests: sample.tests.map((test, currentTestIndex) =>
                currentTestIndex === testIndex
                  ? { ...test, [field]: value }
                  : test
              ),
            }
          : sample
      )
    );
  }

  function handleRemoveTest(sampleIndex, testIndex) {
    setSamples((previousSamples) =>
      previousSamples.map((sample, index) =>
        index === sampleIndex
          ? {
              ...sample,
              tests: sample.tests.filter(
                (_, currentTestIndex) => currentTestIndex !== testIndex
              ),
            }
          : sample
      )
    );
  }

  async function handleRegisterSamples() {
    if (!selectedFarm || !selectedFlock) {
      setError('Please select a farm and flock.');
      return;
    }

    if (
      samples.length === 0 ||
      samples.some((sample) => !sample.sample_type_id)
    ) {
      setError('Please select a type for every sample.');
      return;
    }

    if (
      samples.some((sample) =>
        sample.tests.some((test) => !test.catalog_id)
      )
    ) {
      setError('Select a catalog test for every requested test.');
      return;
    }

    setSavingRegistration(true);
    setError('');
    setRegistrationResult(null);

    try {
      const result = await createCompleteRegistration(token, {
        farm_id: Number(selectedFarm),
        flock_id: Number(selectedFlock),
        context_data: Object.fromEntries(
          Object.entries(diagnosticContext)
            .map(([key, value]) => [key, value.trim()])
            .filter(([, value]) => value)
        ),
        samples: samples.map((sample) => ({
          sample_type_id: Number(sample.sample_type_id),
          tests: sample.tests.map((test) => ({
            catalog_id: Number(test.catalog_id),
          })),
        })),
      });

      setRegistrationResult(result);

      // Clear the registration form after successful registration
      setSamples([{ sample_type_id: '', tests: [] }]);
      setDiagnosticContext({
        suspected_disease: '',
        suspected_pathogen: '',
        investigation_notes: '',
      });

      // Refresh the laboratory sample list
      if (onRegistrationComplete) {
        try {
          await onRegistrationComplete();
        } catch (refreshError) {
          console.error(
            'Registration saved, but sample list refresh failed:',
            refreshError
          );
        }
      }
    } catch (err) {
      setError(err.message || 'Failed to register samples.');
    } finally {
      setSavingRegistration(false);
    }
  }

  function handlePrintLabel(sample) {
    const registrationNumber =
      registrationResult?.registration?.registration_number;

    if (!registrationNumber) {
      setError('Registration information is missing.');
      return;
    }

    // Find the barcode SVG belonging to this sample
    const barcodeElement = document.getElementById(
      `barcode-${sample.id}`
    );

    if (!barcodeElement) {
      setError('Barcode not found.');
      return;
    }

    const barcodeSVG = barcodeElement.outerHTML;

    const printWindow = window.open('', '_blank');

    if (!printWindow) {
      setError('Please allow pop-ups to print labels.');
      return;
    }

    // Escape text before inserting it into printable HTML
    const escapeHTML = (value) =>
      String(value ?? '').replace(/[&<>"']/g, (character) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
      })[character]);

    printWindow.document.write(`
      <!DOCTYPE html>
      <html>
        <head>
          <title>Sample Label</title>

          <style>
            @page {
              size: 4in 2in;
              margin: 0;
            }

            body {
              margin: 0;
              font-family: Arial, sans-serif;
            }

            .label {
              width: 4in;
              height: 2in;
              box-sizing: border-box;
              padding: 0.12in;
              overflow: hidden;
            }

            .registration {
              font-size: 12px;
              font-weight: bold;
            }

            .sample {
              font-size: 15px;
              font-weight: bold;
              margin-top: 6px;
            }

            .type {
              font-size: 11px;
              margin-top: 4px;
            }

            .barcode {
              text-align: center;
              margin-top: 5px;
            }

            .barcode svg {
              max-width: 100%;
              max-height: 0.9in;
            }
          </style>
        </head>

        <body>
          <div class="label">
            <div class="registration">
              Registration: ${escapeHTML(registrationNumber)}
            </div>

            <div class="sample">
              Sample: ${escapeHTML(sample.sample_number)}
            </div>

            <div class="type">
              Type: ${escapeHTML(sample.sample_type)}
            </div>

            <div class="barcode">
              ${barcodeSVG}
            </div>
          </div>
        </body>
      </html>
    `);

    printWindow.document.close();

    printWindow.addEventListener('load', () => {
      printWindow.focus();
      printWindow.print();
    });
}

  function handlePrintAllLabels() {
    const registrationNumber =
      registrationResult?.registration?.registration_number;

    const registeredSamples = registrationResult?.samples;

    if (!registrationNumber || !registeredSamples?.length) {
      setError('No registered samples available to print.');
      return;
    }

    const escapeHTML = (value) =>
      String(value ?? '').replace(/[&<>"']/g, (character) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
      })[character]);

    const labels = registeredSamples.map((sample) => {
      const barcodeElement = document.getElementById(
        `barcode-${sample.id}`
      );

      if (!barcodeElement) {
        return null;
      }

      return `
        <div class="label">
          <div class="registration">
            Registration: ${escapeHTML(registrationNumber)}
          </div>

          <div class="sample">
            Sample: ${escapeHTML(sample.sample_number)}
          </div>

          <div class="type">
            Type: ${escapeHTML(sample.sample_type)}
          </div>

          <div class="barcode">
            ${barcodeElement.outerHTML}
          </div>
        </div>
      `;
    });

    if (labels.some((label) => label === null)) {
      setError('One or more barcodes could not be found.');
      return;
    }

    const printWindow = window.open('', '_blank');

    if (!printWindow) {
      setError('Please allow pop-ups to print labels.');
      return;
    }

    printWindow.document.write(`
      <!DOCTYPE html>
      <html>
        <head>
          <title>Registration Labels</title>

          <style>
            @page {
              size: 4in 2in;
              margin: 0;
            }

            body {
              margin: 0;
              font-family: Arial, sans-serif;
            }

            .label {
              width: 4in;
              height: 2in;
              box-sizing: border-box;
              padding: 0.12in;
              overflow: hidden;
              break-after: page;
              page-break-after: always;
            }

            .label:last-child {
              break-after: auto;
              page-break-after: auto;
            }

            .registration {
              font-size: 12px;
              font-weight: bold;
            }

            .sample {
              font-size: 15px;
              font-weight: bold;
              margin-top: 6px;
            }

            .type {
              font-size: 11px;
              margin-top: 4px;
            }

            .barcode {
              text-align: center;
              margin-top: 5px;
            }

            .barcode svg {
              max-width: 100%;
              max-height: 0.9in;
            }
          </style>
        </head>

        <body>
          ${labels.join('')}
        </body>
      </html>
    `);

    printWindow.document.close();

    printWindow.addEventListener('load', () => {
      printWindow.focus();
      printWindow.print();
    });
  }

  return (
    <div
      className="registration-page"
      style={{
        padding: '24px',
        maxWidth: '1100px',
        margin: '0 auto',
      }}
    >
      {/* Page Header */}
      <div style={{ marginBottom: '30px' }}>
        <h1>New Veterinary Registration</h1>

        <p style={{ color: '#64748b' }}>
          Register farm and flock information, samples,
          and requested laboratory tests.
        </p>
      </div>

      {/* Registration Information */}
      <section
        style={{
          backgroundColor: '#ffffff',
          padding: '24px',
          borderRadius: '12px',
          border: '1px solid #e2e8f0',
          marginBottom: '24px',
        }}
      >
        <h2 style={{ marginTop: 0 }}>
          Registration Information
        </h2>

        <hr
          style={{
            border: 'none',
            borderTop: '1px solid #e2e8f0',
            marginBottom: '24px',
          }}
        />

        <div style={fieldStyle}>
          <label htmlFor="suspected-disease">
            Suspected Disease or Condition
          </label>
          <input
            id="suspected-disease"
            type="text"
            maxLength={150}
            value={diagnosticContext.suspected_disease}
            onChange={(event) =>
              setDiagnosticContext((previous) => ({
                ...previous,
                suspected_disease: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>

        <div style={fieldStyle}>
          <label htmlFor="suspected-pathogen">
            Suspected Pathogen
          </label>
          <input
            id="suspected-pathogen"
            type="text"
            maxLength={150}
            value={diagnosticContext.suspected_pathogen}
            onChange={(event) =>
              setDiagnosticContext((previous) => ({
                ...previous,
                suspected_pathogen: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>

        <div style={fieldStyle}>
          <label htmlFor="investigation-notes">
            Investigation Notes
          </label>
          <textarea
            id="investigation-notes"
            rows={3}
            maxLength={2000}
            value={diagnosticContext.investigation_notes}
            onChange={(event) =>
              setDiagnosticContext((previous) => ({
                ...previous,
                investigation_notes: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>

        {/* Farm Selection */}
        <div style={fieldStyle}>
          <label htmlFor="farm-select">
            <strong>Farm *</strong>
          </label>

          <div
            style={{
              display: 'flex',
              gap: '12px',
              alignItems: 'center',
              marginTop: '8px',
              flexWrap: 'wrap',
            }}
          >
          <select
            id="farm-select"
            value={selectedFarm}
            onChange={(event) => {
              const farmId = event.target.value;
              setSelectedFarm(farmId);
              saveFarmId(laboratoryId, employeeId, farmId);
              setShowFlockForm(false);
          }}
              disabled={loadingFarms || savingFlock}
              style={{
                ...inputStyle,
                marginTop: 0,
                maxWidth: '350px',
              }}
            >
              <option value="">
                {loadingFarms
                  ? 'Loading farms...'
                  : '-- Select Farm --'}
              </option>

              {farms.map((farm) => (
                <option key={farm.id} value={farm.id}>
                  {farm.name}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setShowFarmForm((previous) => !previous)}
              style={buttonStyle}
            >
              {showFarmForm ? 'Cancel' : '➕ Add Farm'}
            </button>
          </div>
        </div>

        {/* Add Farm Form */}
        {showFarmForm && (
          <form
            onSubmit={handleCreateFarm}
            style={{
              marginTop: '20px',
              marginBottom: '24px',
              padding: '24px',
              backgroundColor: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: '12px',
              maxWidth: '550px',
            }}
          >
            <h3 style={{ marginTop: 0 }}>
              Register New Farm
            </h3>

            {/* Farm Name */}
            <div style={fieldStyle}>
              <label htmlFor="new-farm-name">
                Farm Name *
              </label>

              <input
                id="new-farm-name"
                type="text"
                value={newFarmName}
                onChange={(event) =>
                  setNewFarmName(event.target.value)
                }
                placeholder="Enter farm name"
                maxLength={150}
                required
                style={inputStyle}
              />
            </div>

            {/* Location */}
            <div style={fieldStyle}>
              <label htmlFor="new-farm-location">
                Location
              </label>

              <input
                id="new-farm-location"
                type="text"
                value={newFarmLocation}
                onChange={(event) =>
                  setNewFarmLocation(event.target.value)
                }
                placeholder="Enter farm location"
                style={inputStyle}
              />
            </div>

            {/* Contact Name */}
            <div style={fieldStyle}>
              <label htmlFor="new-farm-contact">
                Contact Name
              </label>

              <input
                id="new-farm-contact"
                type="text"
                value={newFarmContact}
                onChange={(event) =>
                  setNewFarmContact(event.target.value)
                }
                placeholder="Enter contact person's name"
                style={inputStyle}
              />
            </div>

            {/* Phone Number */}
            <div style={fieldStyle}>
              <label htmlFor="new-farm-phone">
                Phone Number
              </label>

              <input
                id="new-farm-phone"
                type="tel"
                value={newFarmPhone}
                onChange={(event) =>
                  setNewFarmPhone(event.target.value)
                }
                placeholder="e.g. 617-555-0123"
                style={inputStyle}
              />
            </div>

            {/* Save Farm */}
            <button
              type="submit"
              disabled={savingFarm}
              style={{
                ...buttonStyle,
                opacity: savingFarm ? 0.6 : 1,
                cursor: savingFarm ? 'wait' : 'pointer',
              }}
            >
              {savingFarm ? 'Saving Farm...' : 'Save Farm'}
            </button>
          </form>
        )}

        {/* Flock Selection */}
        <div style={fieldStyle}>
          <label htmlFor="flock-select">
            <strong>Flock *</strong>
          </label>

          <div
            style={{
              display: 'flex',
              gap: '12px',
              alignItems: 'center',
              marginTop: '8px',
              flexWrap: 'wrap',
            }}
          >
            <select
              id="flock-select"
              value={selectedFlock}
              onChange={(event) =>
                setSelectedFlock(event.target.value)
              }
              disabled={!selectedFarm || loadingFlocks}
              style={{
                ...inputStyle,
                marginTop: 0,
                maxWidth: '350px',
              }}
            >
              <option value="">
                {!selectedFarm
                  ? '-- Select Farm First --'
                  : loadingFlocks
                    ? 'Loading flocks...'
                    : '-- Select Flock --'}
              </option>

              {flocks.map((flock) => (
                <option key={flock.id} value={flock.id}>
                  {flock.flock_number}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!selectedFarm || savingFlock}
              onClick={() => {
                setShowFlockForm((previous) => !previous);
                setError('');
              }}
              style={{
                ...buttonStyle,
                opacity: !selectedFarm || savingFlock ? 0.6 : 1,
              }}
            >
              {showFlockForm ? 'Cancel' : '+ Add Flock'}
            </button>
          </div>

          {selectedFarm &&
            !loadingFlocks &&
            flocks.length === 0 &&
            !error && (
              <p style={{ color: '#64748b' }}>
                No flocks found for this farm.
              </p>
            )}
        </div>

        {/* Add Flock Form */}
        {showFlockForm && selectedFarm && (
          <form
            onSubmit={handleCreateFlock}
            style={{
              marginTop: '20px',
              marginBottom: '24px',
              padding: '24px',
              backgroundColor: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: '12px',
              maxWidth: '550px',
            }}
          >
            <h3 style={{ marginTop: 0 }}>
              Register New Flock
            </h3>

            <div style={fieldStyle}>
              <label htmlFor="new-flock-number">
                Flock Number *
              </label>

              <input
                id="new-flock-number"
                type="text"
                required
                maxLength={50}
                value={newFlock.flock_number}
                onChange={(event) =>
                  setNewFlock((previous) => ({
                    ...previous,
                    flock_number: event.target.value,
                  }))
                }
                placeholder="e.g. FL-001"
                style={inputStyle}
              />
            </div>

            <div style={fieldStyle}>
              <label htmlFor="new-flock-species">
                Species *
              </label>

              <select
                id="new-flock-species"
                required
                value={newFlock.species}
                onChange={(event) =>
                  setNewFlock((previous) => ({
                    ...previous,
                    species: event.target.value,
                  }))
                }
                style={inputStyle}
              >
                <option value="">Select Species</option>
                <option value="Chicken">Chicken</option>
                <option value="Turkey">Turkey</option>
                <option value="Duck">Duck</option>
                <option value="Other">Other</option>
              </select>
            </div>

            <div style={fieldStyle}>
              <label htmlFor="new-flock-population">
                Population
              </label>

              <input
                id="new-flock-population"
                type="number"
                min="0"
                step="1"
                value={newFlock.population}
                onChange={(event) =>
                  setNewFlock((previous) => ({
                    ...previous,
                    population: event.target.value,
                  }))
                }
                placeholder="e.g. 5000"
                style={inputStyle}
              />
            </div>

            <div style={fieldStyle}>
              <label htmlFor="new-flock-house">
                House
              </label>

              <input
                id="new-flock-house"
                type="text"
                maxLength={100}
                value={newFlock.house}
                onChange={(event) =>
                  setNewFlock((previous) => ({
                    ...previous,
                    house: event.target.value,
                  }))
                }
                placeholder="e.g. House A"
                style={inputStyle}
              />
            </div>

            <button
              type="submit"
              disabled={savingFlock}
              style={{
                ...buttonStyle,
                opacity: savingFlock ? 0.6 : 1,
              }}
            >
              {savingFlock ? 'Saving Flock...' : 'Save Flock'}
            </button>
          </form>
        )}

        {/* Error Message */}
        {error && (
          <p
            role="alert"
            style={{
              color: '#dc2626',
              backgroundColor: '#fef2f2',
              padding: '12px',
              borderRadius: '8px',
              marginTop: '16px',
            }}
          >
            {error}
          </p>
        )}
      </section>

      {/* Samples Section */}
      <section
        style={{
          backgroundColor: '#ffffff',
          padding: '24px',
          borderRadius: '12px',
          border: '1px solid #e2e8f0',
          marginBottom: '24px',
        }}
      >
        <h2 style={{ marginTop: 0 }}>Samples</h2>

        <p style={{ color: '#64748b' }}>
          Add the samples received from the selected farm and flock.
          Sample IDs will be generated automatically.
        </p>

        {samples.map((sample, index) => (
          <div
            key={index}
            style={{
              padding: '20px',
              marginBottom: '16px',
              backgroundColor: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: '10px',
            }}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <h3>Sample {index + 1}</h3>

              {samples.length > 1 && (
                <button
                  type="button"
                  onClick={() => handleRemoveSample(index)}
                  style={{
                    padding: '8px 14px',
                    backgroundColor: '#dc2626',
                    color: '#ffffff',
                    border: 'none',
                    borderRadius: '6px',
                    cursor: 'pointer',
                  }}
                >
                  Remove
                </button>
              )}
            </div>

            <div style={fieldStyle}>
              <label>
                <strong>Sample Type *</strong>
              </label>

              <select
                value={sample.sample_type_id}
                onChange={(event) =>
                  handleSampleChange(
                    index,
                    'sample_type_id',
                    event.target.value
                  )
                }
                style={inputStyle}
                disabled={catalogLoading}
                required
              >
                <option value="">-- Select Sample Type --</option>
                {sampleTypes.map((sampleType) => (
                  <option key={sampleType.id} value={sampleType.id}>
                    {sampleType.name}
                  </option>
                ))}
              </select>
              {!catalogLoading && sampleTypes.length === 0 && (
                <small>
                  No active sample types are configured. Ask a laboratory
                  administrator to add them.
                </small>
              )}
            </div>

            <p
              style={{
                fontSize: '13px',
                color: '#64748b',
              }}
            >
              Sample ID: Automatically generated upon registration
            </p>

            <div style={{ marginTop: '20px' }}>
              <h4>Requested Tests / Diagnostic Investigations</h4>
              <p style={{ color: '#64748b', fontSize: '14px' }}>
                Select tests from this laboratory’s active test catalog.
              </p>

              {sample.tests.map((test, testIndex) => (
                <div
                  key={testIndex}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'minmax(180px, 1fr) auto',
                    gap: '10px',
                    alignItems: 'end',
                    marginBottom: '12px',
                  }}
                >
                  <div>
                    <label htmlFor={`sample-${index}-test-${testIndex}-catalog`}>
                      Test
                    </label>
                    <select
                      id={`sample-${index}-test-${testIndex}-catalog`}
                      required
                      value={test.catalog_id}
                      disabled={catalogLoading}
                      onChange={(event) =>
                        handleTestChange(
                          index,
                          testIndex,
                          'catalog_id',
                          event.target.value
                        )
                      }
                      style={inputStyle}
                    >
                      <option value="">-- Select a catalog test --</option>
                      {testCatalog
                        .filter((entry) =>
                          !sample.tests.some(
                            (otherTest, otherIndex) =>
                              otherIndex !== testIndex &&
                              String(otherTest.catalog_id) === String(entry.id)
                          )
                        )
                        .map((entry) => (
                          <option key={entry.id} value={entry.id}>
                            {entry.test_code} — {entry.test_name}
                            {entry.category ? ` · ${entry.category}` : ''}
                          </option>
                        ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRemoveTest(index, testIndex)}
                    style={{
                      ...buttonStyle,
                      backgroundColor: '#b91c1c',
                      marginBottom: '2px',
                    }}
                  >
                    Remove
                  </button>
                </div>
              ))}

              <button
                type="button"
                onClick={() => handleAddTest(index)}
                disabled={catalogLoading || testCatalog.length === 0}
                style={{
                  ...buttonStyle,
                  backgroundColor: '#0f766e',
                  opacity: catalogLoading || testCatalog.length === 0 ? 0.6 : 1,
                }}
              >
                + Add Test
              </button>
              {!catalogLoading && testCatalog.length === 0 && (
                <p style={{ color: '#64748b', fontSize: '13px' }}>
                  No active tests are configured in the laboratory catalog.
                </p>
              )}
            </div>
          </div>
        ))}

        <button
          type="button"
          onClick={handleAddSample}
          style={buttonStyle}
        >
          + Add Another Sample
        </button>
      </section>

      {/* Submit Registration */}
      <div style={{ marginBottom: '24px' }}>
        <button
          type="button"
          onClick={handleRegisterSamples}
          disabled={savingRegistration}
          style={{
            ...buttonStyle,
            opacity: savingRegistration ? 0.6 : 1,
            cursor: savingRegistration ? 'wait' : 'pointer',
          }}
        >
          {savingRegistration ? 'Registering...' : 'Register Samples'}
        </button>
      </div>

      {/* Registration Success */}
      {registrationResult && (
        <section
          style={{
            padding: '24px',
            marginBottom: '24px',
            backgroundColor: '#f0fdf4',
            border: '1px solid #86efac',
            borderRadius: '12px',
          }}
        >
          <h2>Registration Successful!</h2>

          <p>
            <strong>Registration ID:</strong>{' '}
            {registrationResult.registration?.registration_number}
          </p>

          <h3>Registered Samples</h3>

          {registrationResult.samples?.map((sample) => (
            <div
              key={sample.id}
              style={{
                backgroundColor: '#ffffff',
                border: '1px solid #e2e8f0',
                borderRadius: '10px',
                padding: '20px',
                marginBottom: '16px',
                maxWidth: '400px',
              }}
            >
              <p>
                <strong>Registration ID:</strong>{' '}
                {registrationResult.registration?.registration_number}
              </p>

              <p>
                <strong>Sample ID:</strong> {sample.sample_number}
              </p>

              <p>
                <strong>Sample Type:</strong> {sample.sample_type}
              </p>

              <div
                style={{
                  marginTop: '16px',
                  textAlign: 'center',
                  overflowX: 'auto',
                }}
              >
                <div id={`barcode-${sample.id}`}>
                  <SampleBarcode sampleNumber={sample.sample_number} />
                </div>
                <button
                  type="button"
                  onClick={() => handlePrintLabel(sample)}
                  style={{
                    ...buttonStyle,
                    marginTop: '16px',
                    width: '100%',
                  }}
                >
                  Print Label
                </button>
              </div>
            </div>
          ))}
          <button
            type="button"
            onClick={handlePrintAllLabels}
            style={{
              ...buttonStyle,
              marginBottom: '20px',
              backgroundColor: '#2563eb',
            }}
          >
            Print All Labels
          </button>
        </section>
      )}

      {registrationResult && (
        <section
          style={{
            backgroundColor: '#ffffff',
            padding: '24px',
            borderRadius: '12px',
            border: '1px solid #e2e8f0',
          }}
        >
          <h2 style={{ marginTop: 0 }}>Assigned Diagnostic Tests</h2>
          {registrationResult.samples?.map((sample) => (
            <div key={sample.id} style={{ marginBottom: '16px' }}>
              <h3>
                {sample.sample_number} · {sample.sample_type}
              </h3>
              {sample.tests?.length ? (
                <ul>
                  {sample.tests.map((test) => (
                    <li key={test.id}>
                      {test.test_code} — {test.test_name} ({test.status})
                    </li>
                  ))}
                </ul>
              ) : (
                <p>No tests assigned yet.</p>
              )}
            </div>
          ))}
        </section>
      )}
    </div>
  );
}

export default Registration;