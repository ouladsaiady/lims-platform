import { useEffect, useState } from "react";
import { getFarms, createFarm, updateFarm } from "../services/api";

const emptyFarm = {
  name: "",
  location: "",
  contact_name: "",
  phone: "",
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

const fields = [
  ["name", "Farm Name"],
  ["location", "Location"],
  ["contact_name", "Contact Name"],
  ["phone", "Phone Number"],
];

export default function FarmManagement({ token, userRole }) {
  const [farms, setFarms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");

  // Add Farm
  const [showForm, setShowForm] = useState(false);
  const [newFarm, setNewFarm] = useState({ ...emptyFarm });

  // Edit Farm
  const [editingFarmId, setEditingFarmId] = useState(null);
  const [editFarm, setEditFarm] = useState({ ...emptyFarm });

  const [saving, setSaving] = useState(false);

  const canManage = ["admin", "technician"].includes(userRole);

  // Load farms
  useEffect(() => {
    let cancelled = false;

    async function loadFarms() {
      setLoading(true);
      setError("");

      try {
        const data = await getFarms(token);

        if (!cancelled) {
          setFarms(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load farms.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    if (token) {
      loadFarms();
    } else {
      setFarms([]);
      setError("Please log in to view farms.");
      setLoading(false);
    }

    return () => {
      cancelled = true;
    };
  }, [token]);

  // Filter farms by search
  const filteredFarms = farms.filter((farm) =>
    farm.name.toLowerCase().includes(search.toLowerCase())
  );

  // Add a new farm
  async function handleCreateFarm(event) {
    event.preventDefault();

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const createdFarm = await createFarm(token, newFarm);

      setFarms((previousFarms) =>
        [...previousFarms, createdFarm].sort((a, b) =>
          a.name.localeCompare(b.name)
        )
      );

      setNewFarm({ ...emptyFarm });
      setShowForm(false);

      setSuccess("Farm registered successfully.");
    } catch (err) {
      setError(err.message || "Failed to create farm.");
    } finally {
      setSaving(false);
    }
  }

  // Open the edit form
  function handleEditClick(farm) {
    setShowForm(false);
    setEditingFarmId(farm.id);

    setEditFarm({
      name: farm.name || "",
      location: farm.location || "",
      contact_name: farm.contact_name || "",
      phone: farm.phone || "",
    });

    setError("");
    setSuccess("");
  }

  // Cancel editing
  function handleCancelEdit() {
    setEditingFarmId(null);
    setEditFarm({ ...emptyFarm });
    setError("");
  }

  // Save changes to an existing farm
  async function handleUpdateFarm(event) {
    event.preventDefault();

    if (editingFarmId === null) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updatedFarm = await updateFarm(
        token,
        editingFarmId,
        editFarm
      );

      // Replace the updated farm in the table
      setFarms((previousFarms) =>
        previousFarms
          .map((farm) =>
            farm.id === updatedFarm.id ? updatedFarm : farm
          )
          .sort((a, b) => a.name.localeCompare(b.name))
      );

      setEditingFarmId(null);
      setEditFarm({ ...emptyFarm });

      setSuccess("Farm updated successfully.");
    } catch (err) {
      setError(err.message || "Failed to update farm.");
    } finally {
      setSaving(false);
    }
  }

  // Reusable form fields
  function renderFields(values, setValues, prefix) {
    return fields.map(([field, label]) => (
      <div key={field} style={{ marginBottom: "16px" }}>
        <label htmlFor={`${prefix}-${field}`}>
          <strong>
            {label}
            {field === "name" ? " *" : ""}
          </strong>
        </label>

        <input
          id={`${prefix}-${field}`}
          type={field === "phone" ? "tel" : "text"}
          value={values[field]}
          required={field === "name"}
          maxLength={
            field === "location"
              ? 255
              : field === "phone"
                ? 50
                : 150
          }
          onChange={(event) =>
            setValues((previous) => ({
              ...previous,
              [field]: event.target.value,
            }))
          }
          style={inputStyle}
        />
      </div>
    ));
  }

  return (
    <div
      style={{
        padding: "24px",
        maxWidth: "1200px",
        margin: "0 auto",
      }}
    >
      <h2>Farm Management</h2>

      <p style={{ color: "#64748b" }}>
        Manage farms registered with your veterinary laboratory.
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

      {/* Add Farm Button */}
      {canManage && (
        <button
          type="button"
          disabled={saving}
          onClick={() => {
            setShowForm((previous) => !previous);
            setEditingFarmId(null);
            setError("");
            setSuccess("");
          }}
          style={{
            ...buttonStyle,
            backgroundColor: "#0d9488",
            color: "white",
            marginBottom: "20px",
          }}
        >
          {showForm ? "Cancel" : "➕ Add New Farm"}
        </button>
      )}

      {/* Add Farm Form */}
      {showForm && canManage && (
        <form
          onSubmit={handleCreateFarm}
          style={{
            backgroundColor: "#f8fafc",
            padding: "24px",
            border: "1px solid #e2e8f0",
            borderRadius: "12px",
            marginBottom: "24px",
            maxWidth: "550px",
          }}
        >
          <h3>Register New Farm</h3>

          {renderFields(newFarm, setNewFarm, "new")}

          <button
            type="submit"
            disabled={saving}
            style={{
              ...buttonStyle,
              backgroundColor: "#0d9488",
              color: "white",
            }}
          >
            {saving ? "Saving..." : "Save Farm"}
          </button>
        </form>
      )}

      {/* Edit Farm Form */}
      {editingFarmId !== null && canManage && (
        <form
          onSubmit={handleUpdateFarm}
          style={{
            backgroundColor: "#f0fdfa",
            padding: "24px",
            border: "1px solid #99f6e4",
            borderRadius: "12px",
            marginBottom: "24px",
            maxWidth: "550px",
          }}
        >
          <h3> Edit Farm</h3>

          {renderFields(editFarm, setEditFarm, "edit")}

          <div
            style={{
              display: "flex",
              gap: "12px",
            }}
          >
            <button
              type="submit"
              disabled={saving}
              style={{
                ...buttonStyle,
                backgroundColor: "#0d9488",
                color: "white",
              }}
            >
              {saving ? "Saving..." : "Save Changes"}
            </button>

            <button
              type="button"
              disabled={saving}
              onClick={handleCancelEdit}
              style={{
                ...buttonStyle,
                backgroundColor: "#e2e8f0",
                color: "#334155",
              }}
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
          placeholder="Search farms..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          style={{
            ...inputStyle,
            maxWidth: "350px",
          }}
        />
      </div>

      {/* Farms Table */}
      {loading && <p>Loading farms...</p>}

      {!loading && (
        <div style={{ overflowX: "auto" }}>
          <table
            style={{
              width: "100%",
              borderCollapse: "collapse",
              backgroundColor: "white",
            }}
          >
            <thead>
              <tr style={{ backgroundColor: "#f1f5f9" }}>
                {[
                  "Farm Name",
                  "Location",
                  "Contact",
                  "Phone",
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
              {filteredFarms.map((farm) => (
                <tr key={farm.id}>
                  <td style={{ padding: "14px" }}>
                    {farm.name}
                  </td>

                  <td style={{ padding: "14px" }}>
                    {farm.location || "-"}
                  </td>

                  <td style={{ padding: "14px" }}>
                    {farm.contact_name || "-"}
                  </td>

                  <td style={{ padding: "14px" }}>
                    {farm.phone || "-"}
                  </td>

                  <td style={{ padding: "14px" }}>
                    {farm.is_active ? "Active" : "Inactive"}
                  </td>

                  {canManage && (
                    <td style={{ padding: "14px" }}>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => handleEditClick(farm)}
                        style={{
                          ...buttonStyle,
                          backgroundColor: "#e0f2fe",
                          color: "#0369a1",
                        }}
                      >
                         Edit
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>

          {filteredFarms.length === 0 && (
            <p>No farms found.</p>
          )}
        </div>
      )}
    </div>
  );
}