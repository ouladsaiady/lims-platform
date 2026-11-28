function selectionKey(laboratoryId, employeeId) {
  if (!laboratoryId || !employeeId) {
    return null
  }

  return `lims:selected-farm:${laboratoryId}:${employeeId}`
}

export function getSavedFarmId(laboratoryId, employeeId, farms) {
  const key = selectionKey(laboratoryId, employeeId)

  if (!key) {
    return ''
  }

  const savedFarmId = window.localStorage.getItem(key)

  if (!savedFarmId) {
    return ''
  }

  const isAvailable = farms.some(
    (farm) =>
      String(farm.id) === savedFarmId &&
      String(farm.laboratory_id) === String(laboratoryId)
  )

  if (!isAvailable) {
    window.localStorage.removeItem(key)
    return ''
  }

  return savedFarmId
}

export function saveFarmId(laboratoryId, employeeId, farmId) {
  const key = selectionKey(laboratoryId, employeeId)

  if (!key) {
    return
  }

  if (farmId) {
    window.localStorage.setItem(key, String(farmId))
  } else {
    window.localStorage.removeItem(key)
  }
}
