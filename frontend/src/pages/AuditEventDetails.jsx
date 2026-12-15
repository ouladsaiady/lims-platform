import {
  getAdvancedAuditDetails,
  getAuditActionLabel,
  getAuditActivitySummary,
  getAuditChanges,
  getAuditEventTitle,
  getAuditStatusTransition,
  resolveAuditActor,
  formatAuditTimestamp,
} from './auditFormatting'

function AuditEventDetails({ log, employeeLookup, userRole }) {
  const changes = getAuditChanges(log, employeeLookup)
  const transition = getAuditStatusTransition(log, employeeLookup)
  const technicalDetails = getAdvancedAuditDetails(log, userRole)

  return (
    <div className="audit-details-content">
      <span
        className={`audit-action-badge audit-action-${String(log.action)
          .toLowerCase()
          .replace(/_/g, '-')}`}
      >
        {getAuditActionLabel(log.action)}
      </span>
      <h4 className="audit-event-title">{getAuditEventTitle(log)}</h4>
      <p className="audit-activity-summary">
        {getAuditActivitySummary(log, changes)}
      </p>

      <dl className="audit-detail-metadata">
        <div>
          <dt>Employee</dt>
          <dd>{resolveAuditActor(log, employeeLookup)}</dd>
        </div>
        <div>
          <dt>Record</dt>
          <dd>
            {log.entity_type || 'Record'} · ID {log.entity_id ?? 'Unavailable'}
          </dd>
        </div>
        <div>
          <dt>Recorded</dt>
          <dd>{formatAuditTimestamp(log.created_at)}</dd>
        </div>
      </dl>

      {transition && (
        <div
          className="audit-status-transition"
          aria-label={`Status changed from ${transition.previous} to ${transition.next}`}
        >
          <div>
            <span>Previous status</span>
            <strong>{transition.previous}</strong>
          </div>
          <span className="audit-transition-arrow" aria-hidden="true">
            →
          </span>
          <div>
            <span>New status</span>
            <strong>{transition.next}</strong>
          </div>
        </div>
      )}

      <section className="audit-change-section" aria-labelledby="audit-changes-title">
        <h4 id="audit-changes-title">Changed fields</h4>
        {changes.length ? (
          <div className="audit-change-list">
            {changes.map((change) => (
              <article className="audit-change-item" key={change.field}>
                <h5>{change.label}</h5>
                <dl className="audit-change-values">
                  <div>
                    <dt>Previous value</dt>
                    <dd>{change.previousValue}</dd>
                  </div>
                  <div>
                    <dt>New value</dt>
                    <dd>{change.newValue}</dd>
                  </div>
                </dl>
              </article>
            ))}
          </div>
        ) : (
          <p className="audit-no-values">
            No field-level changes were captured for this event.
          </p>
        )}
      </section>

      {technicalDetails && (
        <details
          className="audit-technical-details"
          open={technicalDetails.expandedByDefault}
        >
          <summary>{technicalDetails.summary}</summary>
          <p>
            Original audit event data for authorized technical review. The
            recorded values have not been changed.
          </p>
          <pre>{technicalDetails.json}</pre>
        </details>
      )}
    </div>
  )
}

export default AuditEventDetails
