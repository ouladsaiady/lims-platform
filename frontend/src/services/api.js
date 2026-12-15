const API_BASE = '/api'

class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

async function handleResponse(
  response,
  fallbackMessage = `Request failed: ${response.status}`
) {
  const body = await response.text()

  if (!body.trim()) {
    if (response.ok && response.status === 204) {
      return null
    }

    throw new Error(
      `The API returned an empty response (HTTP ${response.status}). Verify Flask is running on port 5001 and the Vite API proxy is configured correctly.`
    )
  }

  let data
  try {
    data = JSON.parse(body)
  } catch {
    const contentType = response.headers.get('content-type')?.toLowerCase() || ''
    const responseType = contentType.includes('json')
      ? 'invalid JSON'
      : 'non-JSON'

    throw new Error(
      `The API returned a ${responseType} response (HTTP ${response.status}). Verify Flask is running on port 5001 and the Vite API proxy is configured correctly.`
    )
  }

  if (!response.ok) {
    const serverMessage =
      data && typeof data === 'object' && (
        (typeof data.error === 'string' && data.error) ||
        (typeof data.message === 'string' && data.message)
      )
    throw new ApiError(serverMessage || fallbackMessage, response.status, data)
  }

  return data
}

export async function login(username, password) {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ username, password }),
  })

  const data = await handleResponse(response)

  if (!data.access_token) {
    throw new Error('No access token received from the server')
  }

  return data
}

async function authenticatedGet(endpoint, token) {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await handleResponse(response)

  if (!Array.isArray(data)) {
    throw new Error(`Invalid data received from ${endpoint}`)
  }

  return data
}

export function getPatients(token) {
  return authenticatedGet('/patients', token)
}

export async function createPatient(token, patientData) {
  const response = await fetch(`${API_BASE}/patients`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(patientData),
  })

  return handleResponse(response)
}

export function getOrders(token) {
  return authenticatedGet('/orders', token)
}

export function getSamples(token) {
  return authenticatedGet('/samples', token)
}

export function getResults(token) {
  return authenticatedGet('/results', token)
}

export function getTests(token) {
  return authenticatedGet('/tests', token)
}

export function getTestCatalog(token, includeInactive = false) {
  const query = includeInactive ? '?include_inactive=true' : ''
  return authenticatedGet(`/catalog/tests${query}`, token)
}

export async function createTestCatalog(token, catalogData) {
  const response = await fetch(`${API_BASE}/catalog/tests`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(catalogData),
  })

  return handleResponse(response)
}

export async function updateTestCatalog(token, catalogId, catalogData) {
  const response = await fetch(
    `${API_BASE}/catalog/tests/${encodeURIComponent(catalogId)}`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(catalogData),
    }
  )

  return handleResponse(response)
}

export function getSampleTypes(token, includeInactive = false) {
  const query = includeInactive ? '?include_inactive=true' : ''
  return authenticatedGet(`/catalog/sample-types${query}`, token)
}

export async function createSampleType(token, name) {
  const response = await fetch(`${API_BASE}/catalog/sample-types`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ name }),
  })

  return handleResponse(response)
}

export async function updateSampleType(token, sampleTypeId, sampleTypeData) {
  const response = await fetch(
    `${API_BASE}/catalog/sample-types/${encodeURIComponent(sampleTypeId)}`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(sampleTypeData),
    }
  )

  return handleResponse(response)
}

export async function createTest(token, testData) {
  const response = await fetch(`${API_BASE}/tests`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(testData),
  })

  return handleResponse(response)
}

export async function createResult(token, resultData) {
  const response = await fetch(`${API_BASE}/results`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(resultData),
  })

  return handleResponse(response)
}

export async function updateResultStatus(token, resultId, status) {
  const response = await fetch(
    `${API_BASE}/results/${encodeURIComponent(resultId)}/status`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(
        typeof status === 'string' ? { status } : status
      ),
    }
  )

  return handleResponse(response)
}

export async function submitResultForReview(token, resultId) {
  const response = await fetch(
    `${API_BASE}/results/${encodeURIComponent(resultId)}/submit`,
    {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }
  )
  return handleResponse(response)
}

export async function submitLegacyFinalForReview(token, resultId, reason) {
  const response = await fetch(
    `${API_BASE}/results/${encodeURIComponent(resultId)}/legacy-review`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ reason }),
    }
  )
  return handleResponse(response)
}

export async function correctResult(token, resultId, correction) {
  const response = await fetch(
    `${API_BASE}/results/${encodeURIComponent(resultId)}`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(correction),
    }
  )
  return handleResponse(response)
}

export async function getQualityControlConfigurations(token) {
  return authenticatedGet('/quality-control/configurations', token)
}

export async function createQualityControlConfiguration(token, values) {
  const response = await fetch(`${API_BASE}/quality-control/configurations`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(values),
  })
  return handleResponse(response)
}

export async function updateQualityControlConfiguration(token, id, values) {
  const response = await fetch(
    `${API_BASE}/quality-control/configurations/${encodeURIComponent(id)}`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(values),
    }
  )
  return handleResponse(response)
}

export async function getQualityControlRecords(token, testId) {
  const query = testId ? `?test_id=${encodeURIComponent(testId)}` : ''
  return authenticatedGet(`/quality-control/records${query}`, token)
}

export async function createQualityControlRecord(token, values) {
  const response = await fetch(`${API_BASE}/quality-control/records`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(values),
  })
  return handleResponse(response)
}

export async function getRegistrations(token) {
  const response = await fetch(`${API_BASE}/registrations`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await handleResponse(response)
  if (!Array.isArray(data.registrations)) {
    throw new Error('Invalid registration data received')
  }
  return data.registrations
}

export async function updateRegistrationInvestigation(token, registrationId, values) {
  const response = await fetch(
    `${API_BASE}/registrations/${encodeURIComponent(registrationId)}/investigation`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(values),
    }
  )
  return handleResponse(response)
}

export async function updateOrderInvestigation(token, orderId, values) {
  const response = await fetch(
    `${API_BASE}/orders/${encodeURIComponent(orderId)}/investigation`,
    {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(values),
    }
  )
  return handleResponse(response)
}

export async function getRegistrationReport(token, registrationId) {
  const response = await fetch(
    `${API_BASE}/registrations/${encodeURIComponent(registrationId)}/report`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  )
  return handleResponse(response)
}

export async function getOrderReport(token, orderId) {
  const response = await fetch(
    `${API_BASE}/orders/${encodeURIComponent(orderId)}/report`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  )
  return handleResponse(response)
}

export async function getResultAudit(token, resultId) {
  const response = await fetch(
    `${API_BASE}/results/${encodeURIComponent(resultId)}/audit`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  return handleResponse(response)
}

// Retrieve laboratories for the Platform Super Admin
export async function getPlatformLaboratories(token) {
  const response = await fetch('/api/platform/laboratories', {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  return handleResponse(response, 'Unable to load laboratories')
}

export async function createPlatformLaboratory(token, name, labType) {
  const response = await fetch('/api/platform/laboratories', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      name: name,
      lab_type: labType,
    }),
  })

  return handleResponse(response, 'Failed to create laboratory')
}

// Create an administrator for a specific laboratory
export async function createLaboratoryAdmin(
  token,
  laboratoryId,
  username,
  email,
  password
) {
  const response = await fetch(
    `${API_BASE}/platform/laboratories/${laboratoryId}/admins`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username,
        email,
        password,
      }),
    }
  )

  return handleResponse(response)
}

// Get employees belonging to the administrator's laboratory
export async function getLabEmployees(token) {
  const response = await fetch(`${API_BASE}/admin/users`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  return handleResponse(response)
}

// Create an employee in the administrator's laboratory
export async function createLabEmployee(
  token,
  username,
  email,
  password,
  role
) {
  const response = await fetch(`${API_BASE}/admin/users`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      username,
      email,
      password,
      role,
    }),
  })

  return handleResponse(response)
}

export async function updateLabEmployeeRole(token, employeeId, role) {
  const response = await fetch(
    `/api/admin/users/${employeeId}/role`,
    {
      method: "PATCH",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ role }),
    }
  );

  return handleResponse(response, "Failed to update employee role");
}

// Retrieve active farms for the logged-in veterinary laboratory
export async function getFarms(token) {
  const response = await fetch(`${API_BASE}/farms`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  const data = await handleResponse(response, "Failed to retrieve farms");

  return data.farms;
}

// Register a new farm
export async function createFarm(token, farmData) {
  const response = await fetch(`${API_BASE}/farms`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(farmData),
  });

  const data = await handleResponse(response, "Failed to register farm");

  return data.farm;
}

export async function getFlocks(token, farmId = null) {
  const url = new URL(`${API_BASE}/flocks`, window.location.origin);

  if (farmId !== null) {
    url.searchParams.set("farm_id", farmId);
  }

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  const data = await handleResponse(response, "Failed to retrieve flocks");

  return data.flocks;
}

export async function createFlock(token, flockData) {
  const response = await fetch(`${API_BASE}/flocks`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(flockData),
  });

  const data = await handleResponse(response, "Failed to register flock");

  return data.flock;
}

// Update an existing farm
export async function updateFarm(token, farmId, farmData) {
  const response = await fetch(`${API_BASE}/farms/${farmId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(farmData),
  });

  const data = await handleResponse(response, 'Failed to update farm');

  return data.farm;
}

// Update an existing flock
export async function updateFlock(token, flockId, flockData) {
  const response = await fetch(`${API_BASE}/flocks/${flockId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(flockData),
  });

  const data = await handleResponse(response, "Failed to update flock");

  return data.flock;
}

// Create a registration with its samples and requested tests
export async function createCompleteRegistration(token, registrationData) {
  const response = await fetch(`${API_BASE}/registrations/complete`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(registrationData),
  });

  return handleResponse(response);
}

// Find a sample using its barcode or sample number
export async function getSampleByNumber(token, sampleNumber) {
  const response = await fetch(
    `${API_BASE}/samples/by-number/${encodeURIComponent(sampleNumber)}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return handleResponse(response);
}

// Retrieve complete sample details, including employee tracking
export async function getSampleDetails(token, sampleId) {
  const response = await fetch(
    `${API_BASE}/samples/${encodeURIComponent(sampleId)}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  return handleResponse(response)
}

export async function getAuditLogs(
  token,
  page = 1,
  perPage = 25,
  action = '',
  employee = ''
) {
  const params = new URLSearchParams({
    page: String(page),
    per_page: String(perPage),
  })

  if (action) {
    params.set('action', action)
  }

  if (employee) {
    params.set('employee', employee)
  }

  const response = await fetch(
    `/api/admin/audit-logs?${params.toString()}`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  return handleResponse(response, 'Failed to load audit history')
}