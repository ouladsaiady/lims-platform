import { useEffect, useState } from "react";
import {
  getFarms,
  getFlocks,
  createFlock,
  updateFlock,
} from "../services/api";
import {
  getSavedFarmId,
  saveFarmId,
} from "../services/farmSelection";

const emptyFlock = {
  flock_number: "",
  species: "",
  population: "",
  house: "",
};

const inputStyle = {
  width: "100%",
  padding: "12px",
  marginTop: "6px",
  borderRadius: "8px",
  border: "1px solid #cbd5e1",
  boxSizing: "border-box",
};

const buttonStyle = {
  padding: "10px 16px",
  border: "none",
  borderRadius: "8px",
  cursor: "pointer",
  fontWeight: "600",
};

const tealButton = {
  ...buttonStyle,
  backgroundColor: "#0d9488",
  color: "#ffffff",
};

const cancelButton = {
  ...buttonStyle,
  backgroundColor: "#e2e8f0",
  color: "#334155",
};

const formStyle = {
  backgroundColor: "#f8fafc",
  padding: "24px",
  border: "1px solid #e2e8f0",
  borderRadius: "12px",
  marginBottom: "24px",
  maxWidth: "550px",
};

function prepareFlockData(flock) {
  return {
    flock_number: flock.flock_number.trim(),
    species: flock.species.trim(),
    population:
      flock.population === ""
        ? null
        : Number(flock.population),
    house: flock.house.trim() || null,
  };
}

export default function FlockManagement({
  token,
  userRole,
  laboratoryId,
  employeeId,
}) {
  const [farms, setFarms] = useState([]);
  const [selectedFarmId, setSelectedFarmId] = useState("");

  const [flocks, setFlocks] = useState([]);
  const [search, setSearch] = useState("");

  const [loading, setLoading] = useState(false);
  const [loadingFarms, setLoadingFarms] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showForm, setShowForm] = useState(false);
  const [newFlock, setNewFlock] = useState({ ...emptyFlock });

  const [editingFlockId, setEditingFlockId] = useState(null);
  const [editFlock, setEditFlock] = useState({ ...emptyFlock });

  const canManage = ["admin", "technician"].includes(userRole);

  // Load farms
  useEffect(() => {
    let cancelled = false;

    async function loadFarms() {
      setLoadingFarms(true);
      setError("");
      setFarms([]);
      setSelectedFarmId("");
      setFlocks([]);

      try {
        const data = await getFarms(token);

        if (!cancelled) {
          setFarms(data);
          setSelectedFarmId(
            getSavedFarmId(laboratoryId, employeeId, data)
          );
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load farms.");
        }
      } finally {
        if (!cancelled) {
          setLoadingFarms(false);
        }
      }
    }

    if (token) {
      loadFarms();
    } else {
      setFarms([]);
      setLoadingFarms(false);
    }

    return () => {
      cancelled = true;
    };
  }, [token, laboratoryId, employeeId]);

  // Load flocks when selected farm changes
  useEffect(() => {
    let cancelled = false;

    setFlocks([]);
    setEditingFlockId(null);
    setShowForm(false);

    if (!selectedFarmId || !token) {
      setLoading(false);
      return;
    }

    async function loadFlocks() {
      setLoading(true);
      setError("");

      try {
        const data = await getFlocks(token, selectedFarmId);

        if (!cancelled) {
          setFlocks(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load flocks.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadFlocks();

    return () => {
      cancelled = true;
    };
  }, [token, selectedFarmId]);

  const filteredFlocks = flocks.filter((flock) => {
    const searchText = search.toLowerCase();

    return (
      flock.flock_number.toLowerCase().includes(searchText) ||
      flock.species.toLowerCase().includes(searchText) ||
      (flock.house || "").toLowerCase().includes(searchText)
    );
  });

  // Create flock
  async function handleCreateFlock(event) {
    event.preventDefault();

    if (!selectedFarmId) {
      setError("Please select a farm first.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const flockData = {
        farm_id: Number(selectedFarmId),
        ...prepareFlockData(newFlock),
      };

      const createdFlock = await createFlock(token, flockData);

      setFlocks((previous) =>
        [...previous, createdFlock].sort((a, b) =>
          a.flock_number.localeCompare(b.flock_number)
        )
      );

      setNewFlock({ ...emptyFlock });
      setShowForm(false);
      setSuccess("Flock registered successfully.");
    } catch (err) {
      setError(err.message || "Failed to create flock.");
    } finally {
      setSaving(false);
    }
  }

  // Open edit form
  function handleEditClick(flock) {
    setShowForm(false);
    setEditingFlockId(flock.id);

    setEditFlock({
      flock_number: flock.flock_number || "",
      species: flock.species || "",
      population:
        flock.population === null || flock.population === undefined
          ? ""
          : String(flock.population),
      house: flock.house || "",
    });

    setError("");
    setSuccess("");
  }

  // Cancel editing
  function handleCancelEdit() {
    setEditingFlockId(null);
    setEditFlock({ ...emptyFlock });
    setError("");
  }

  // Update flock
  async function handleUpdateFlock(event) {
    event.preventDefault();

    if (editingFlockId === null) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updatedFlock = await updateFlock(
        token,
        editingFlockId,
        prepareFlockData(editFlock)
      );

      setFlocks((previous) =>
        previous
          .map((flock) =>
            flock.id === updatedFlock.id ? updatedFlock : flock
          )
          .sort((a, b) =>
            a.flock_number.localeCompare(b.flock_number)
          )
      );

      setEditingFlockId(null);
      setEditFlock({ ...emptyFlock });

      setSuccess("Flock updated successfully.");
    } catch (err) {
      setError(err.message || "Failed to update flock.");
    } finally {
      setSaving(false);
    }
  }

  // Shared fields for creating and editing
  function renderFields(values, setValues, prefix) {
    return (
      <>
        <div style={{ marginBottom: "16px" }}>
          <label htmlFor={`${prefix}-flock-number`}>
            <strong>Flock Number *</strong>
          </label>

          <input
            id={`${prefix}-flock-number`}
            type="text"
            required
            maxLength={50}
            value={values.flock_number}
            onChange={(event) =>
              setValues((previous) => ({
                ...previous,
                flock_number: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>

        <div style={{ marginBottom: "16px" }}>
          <label htmlFor={`${prefix}-species`}>
            <strong>Species *</strong>
          </label>

          <select
            id={`${prefix}-species`}
            required
            value={values.species}
            onChange={(event) =>
              setValues((previous) => ({
                ...previous,
                species: event.target.value,
              }))
            }
            style={inputStyle}
          >
            <option value="">Select Species</option>
            {values.species &&
              !["Chicken", "Turkey", "Duck", "Other"].includes(
                values.species
              ) && (
                <option value={values.species}>
                  {values.species}
                </option>
              )}
            <option value="Chicken">Chicken</option>
            <option value="Turkey">Turkey</option>
            <option value="Duck">Duck</option>
            <option value="Other">Other</option>
          </select>
        </div>

        <div style={{ marginBottom: "16px" }}>
          <label htmlFor={`${prefix}-population`}>
            <strong>Population</strong>
          </label>

          <input
            id={`${prefix}-population`}
            type="number"
            min="0"
            step="1"
            value={values.population}
            onChange={(event) =>
              setValues((previous) => ({
                ...previous,
                population: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>

        <div style={{ marginBottom: "16px" }}>
          <label htmlFor={`${prefix}-house`}>
            <strong>House</strong>
          </label>

          <input
            id={`${prefix}-house`}
            type="text"
            maxLength={100}
            value={values.house}
            onChange={(event) =>
              setValues((previous) => ({
                ...previous,
                house: event.target.value,
              }))
            }
            style={inputStyle}
          />
        </div>
      </>
    );
  }

  return (
    <div
      style={{
        padding: "24px",
        maxWidth: "1200px",
        margin: "0 auto",
      }}
    >
      <h2>Flock Management</h2>

      <p style={{ color: "#64748b" }}>
        Manage animal flocks registered under your laboratory's farms.
      </p>

      {/* Messages */}
      {error && (
        <p
          role="alert"
          style={{
            color: "#b91c1c",
            backgroundColor: "#fef2f2",
            padding: "12px",
            borderRadius: "8px",
          }}
        >
          {error}
        </p>
      )}

      {success && (
        <p
          role="status"
          style={{
            color: "#047857",
            backgroundColor: "#ecfdf5",
            padding: "12px",
            borderRadius: "8px",
          }}
        >
          {success}
        </p>
      )}

      {/* Select Farm */}
      <div style={{ marginBottom: "24px" }}>
        <label htmlFor="farm-select">
          <strong>Select Farm *</strong>
        </label>

        <br />

        <select
          id="farm-select"
          value={selectedFarmId}
          disabled={loadingFarms || saving}
          onChange={(event) => {
            const farmId = event.target.value;
            setSelectedFarmId(farmId);
            saveFarmId(laboratoryId, employeeId, farmId);
            setSearch("");
            setError("");
            setSuccess("");
          }}
          style={{
            ...inputStyle,
            maxWidth: "350px",
          }}
        >
          <option value="">
            {loadingFarms
              ? "Loading farms..."
              : "-- Select a Farm --"}
          </option>

          {farms.map((farm) => (
            <option key={farm.id} value={farm.id}>
              {farm.name}
            </option>
          ))}
        </select>
      </div>

      {selectedFarmId && (
        <>
          {/* Add Flock Button */}
          {canManage && (
            <button
              type="button"
              disabled={saving}
              onClick={() => {
                setShowForm((previous) => !previous);
                setEditingFlockId(null);
                setError("");
                setSuccess("");
              }}
              style={{
                ...tealButton,
                marginBottom: "20px",
              }}
            >
              {showForm ? "Cancel" : "+ Add New Flock"}
            </button>
          )}

          {/* Add Flock Form */}
          {showForm && canManage && (
            <form onSubmit={handleCreateFlock} style={formStyle}>
              <h3>Register New Flock</h3>

              {renderFields(newFlock, setNewFlock, "new")}

              <button
                type="submit"
                disabled={saving}
                style={tealButton}
              >
                {saving ? "Saving..." : "Save Flock"}
              </button>
            </form>
          )}

          {/* Edit Flock Form */}
          {editingFlockId !== null && canManage && (
            <form
              onSubmit={handleUpdateFlock}
              style={{
                ...formStyle,
                backgroundColor: "#f0fdfa",
                borderColor: "#99f6e4",
              }}
            >
              <h3>Edit Flock</h3>

              {renderFields(editFlock, setEditFlock, "edit")}

              <div style={{ display: "flex", gap: "12px" }}>
                <button
                  type="submit"
                  disabled={saving}
                  style={tealButton}
                >
                  {saving ? "Saving..." : "Save Changes"}
                </button>

                <button
                  type="button"
                  disabled={saving}
                  onClick={handleCancelEdit}
                  style={cancelButton}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}

          {/* Search */}
          <div style={{ marginBottom: "20px" }}>
            <input
              type="text"
              placeholder="Search flocks..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              style={{
                ...inputStyle,
                maxWidth: "350px",
              }}
            />
          </div>

          {/* Flocks Table */}
          {loading ? (
            <p>Loading flocks...</p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table
                style={{
                  width: "100%",
                  borderCollapse: "collapse",
                  backgroundColor: "#ffffff",
                }}
              >
                <thead>
                  <tr style={{ backgroundColor: "#f1f5f9" }}>
                    {[
                      "Flock Number",
                      "Species",
                      "Population",
                      "House",
                      "Status",
                      ...(canManage ? ["Actions"] : []),
                    ].map((heading) => (
                      <th
                        key={heading}
                        style={{
                          padding: "14px",
                          textAlign: "left",
                          borderBottom: "1px solid #e2e8f0",
                        }}
                      >
                        {heading}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {filteredFlocks.map((flock) => (
                    <tr key={flock.id}>
                      <td style={{ padding: "14px" }}>
                        {flock.flock_number}
                      </td>

                      <td style={{ padding: "14px" }}>
                        {flock.species}
                      </td>

                      <td style={{ padding: "14px" }}>
                        {flock.population == null
                          ? "N/A"
                          : flock.population.toLocaleString()}
                      </td>

                      <td style={{ padding: "14px" }}>
                        {flock.house || "N/A"}
                      </td>

                      <td style={{ padding: "14px" }}>
                        {flock.is_active ? "Active" : "Inactive"}
                      </td>

                      {canManage && (
                        <td style={{ padding: "14px" }}>
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleEditClick(flock)}
                            style={tealButton}
                          >
                            Edit
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>

              {filteredFlocks.length === 0 && (
                <p>No flocks found for this farm.</p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}