import { useState } from 'react';
import { getSampleByNumber } from '../services/api';

function SampleTracking({ token }) {
  const [sampleNumber, setSampleNumber] = useState('');
  const [sample, setSample] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleSearch(event) {
    event.preventDefault();

    const number = sampleNumber.trim();

    if (!number) {
      setError('Please scan or enter a Sample ID.');
      setSample(null);
      return;
    }

    setLoading(true);
    setError('');
    setSample(null);

    try {
      const result = await getSampleByNumber(token, number);
      setSample(result);
    } catch (err) {
      setError(err.message || 'Sample not found.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      style={{
        padding: '24px',
        maxWidth: '900px',
        margin: '0 auto',
      }}
    >
      <h1>Sample Tracking</h1>

      <p style={{ color: '#64748b' }}>
        Scan a sample barcode or manually enter its Sample ID.
      </p>

      <form
        onSubmit={handleSearch}
        style={{
          display: 'flex',
          gap: '12px',
          marginTop: '24px',
          marginBottom: '24px',
        }}
      >
        <input
          type="text"
          value={sampleNumber}
          onChange={(event) => setSampleNumber(event.target.value)}
          placeholder="Scan or enter Sample ID"
          autoFocus
          style={{
            flex: 1,
            padding: '12px',
            border: '1px solid #cbd5e1',
            borderRadius: '8px',
            fontSize: '16px',
          }}
        />

        <button
          type="submit"
          disabled={loading}
          style={{
            padding: '12px 20px',
            backgroundColor: '#0d9488',
            color: '#ffffff',
            border: 'none',
            borderRadius: '8px',
            cursor: 'pointer',
          }}
        >
          {loading ? 'Searching...' : 'Find Sample'}
        </button>
      </form>

      {error && (
        <p
          role="alert"
          style={{
            color: '#dc2626',
            backgroundColor: '#fef2f2',
            padding: '12px',
            borderRadius: '8px',
          }}
        >
          {error}
        </p>
      )}

      {sample && (
        <section
          style={{
            backgroundColor: '#ffffff',
            padding: '24px',
            border: '1px solid #e2e8f0',
            borderRadius: '12px',
          }}
        >
          <h2>Sample Information</h2>

          <p>
            <strong>Sample ID:</strong> {sample.sample_number}
          </p>

          <p>
            <strong>Registration ID:</strong>{' '}
            {sample.registration_number || 'N/A'}
          </p>

          <p>
            <strong>Sample Type:</strong> {sample.sample_type}
          </p>

          <p>
            <strong>Current Status:</strong> {sample.status}
          </p>
        </section>
      )}
    </div>
  );
}

export default SampleTracking;
