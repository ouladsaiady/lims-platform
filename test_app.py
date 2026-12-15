import os

os.environ["LIMS_TESTING"] = "1"

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import uuid
import pytest
from app import (
    app,
    db,
    AuditLog,
    Sample,
    Order,
    Laboratory,
    Patient,
    User,
    Test,
    Result,
    TestCatalog,
    QualityControlConfiguration,
    QualityControlRecord,
    Farm,
    Flock,
    Registration,
)
from flask_jwt_extended import create_access_token
from app import User
from datetime import datetime, timedelta, timezone


def get_auth_headers():
    with app.app_context():

        # Find or create a test laboratory
        lab = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        if not lab:
            lab = Laboratory(
                name="Test Veterinary Lab",
                lab_type="veterinary",
                is_active=True
            )
            db.session.add(lab)
            db.session.commit()

        # Find or create a test technician
        user = User.query.filter_by(
            username="test_technician"
        ).first()

        if not user:
            user = User(
                username="test_technician",
                email="test_technician@example.com",
                role="technician",
                is_active=True,
                laboratory_id=lab.id
            )

            user.set_password("TestPassword123!")
            db.session.add(user)

        else:
            # Ensure existing technician belongs to the test laboratory
            user.laboratory_id = lab.id
            user.is_active = True

        db.session.commit()

        # Generate JWT token
        token = create_access_token(identity=str(user.id))

    return {
        "Authorization": f"Bearer {token}"
    }

def get_admin_auth_headers():
    with app.app_context():

        lab = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        if not lab:
            lab = Laboratory(
                name="Test Veterinary Lab",
                lab_type="veterinary",
                is_active=True
            )
            db.session.add(lab)
            db.session.commit()

        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        if not admin:
            admin = User(
                username="test_lab_admin",
                email="test_lab_admin@example.com",
                role="admin",
                is_active=True,
                laboratory_id=lab.id
            )

            admin.set_password("TestAdminPassword123!")
            db.session.add(admin)

        else:
            admin.role = "admin"
            admin.is_active = True
            admin.laboratory_id = lab.id

        db.session.commit()

        token = create_access_token(identity=str(admin.id))

    return {
        "Authorization": f"Bearer {token}"
    }

def get_super_admin_auth_headers():
    with app.app_context():

        super_admin = User.query.filter_by(
            username="test_super_admin"
        ).first()

        if not super_admin:
            super_admin = User(
                username="test_super_admin",
                email="test_super_admin@example.com",
                role="super_admin",
                is_active=True,
                laboratory_id=None
            )

            super_admin.set_password("TestSuperAdminPassword123!")
            db.session.add(super_admin)

        else:
            super_admin.role = "super_admin"
            super_admin.is_active = True
            super_admin.laboratory_id = None

        db.session.commit()

        token = create_access_token(
            identity=str(super_admin.id)
        )

    return {
        "Authorization": f"Bearer {token}"
    }

def create_secondary_lab_admin_auth_headers(lab_type="environmental"):
    with app.app_context():
        suffix = uuid.uuid4().hex
        laboratory = Laboratory(
            name=f"Catalog isolation lab {suffix}",
            lab_type=lab_type,
            is_active=True
        )
        db.session.add(laboratory)
        db.session.flush()

        admin = User(
            username=f"catalog_admin_{suffix}",
            email=f"catalog_admin_{suffix}@example.com",
            role="admin",
            is_active=True,
            laboratory_id=laboratory.id
        )
        admin.set_password("TestCatalogAdminPassword123!")
        db.session.add(admin)
        db.session.commit()

        token = create_access_token(identity=str(admin.id))
        return laboratory.id, {
            "Authorization": f"Bearer {token}"
        }

def test_home():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/")

    assert response.status_code == 200
    assert response.get_json()["message"] == "LIMS API connected to MySQL"

def test_get_patients():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/patients", headers=headers)

    assert response.status_code == 200

def test_create_patient():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.post("/patients", json={
        "first_name": "Test",
        "last_name": "Patient",
        "date_of_birth": "1995-01-15",
        "medical_record_number": f"MRN-TEST-{uuid.uuid4()}"
    }, headers=headers)

    assert response.status_code == 201

    data = response.get_json()

    assert data["first_name"] == "Test"
    assert data["last_name"] == "Patient"
    assert data["medical_record_number"].startswith("MRN-TEST-")

def test_duplicate_patient():
    client = app.test_client()
    headers = get_auth_headers()

    unique_mrn = f"MRN-DUP-{uuid.uuid4()}"

    patient_data = {
        "first_name": "Duplicate",
        "last_name": "Patient",
        "date_of_birth": "1990-05-10",
        "medical_record_number": unique_mrn
    }

    first_response = client.post("/patients", json=patient_data, headers=headers)
    assert first_response.status_code == 201

    second_response = client.post("/patients", json=patient_data, headers=headers)

    assert second_response.status_code == 409
    assert second_response.get_json()["error"] == "Medical record number already exists"    

def test_create_patient_invalid_date():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.post("/patients", json={
        "first_name": "Test",
        "last_name": "Patient",
        "date_of_birth": "15-01-1995",
        "medical_record_number": f"MRN-TEST-{uuid.uuid4()}"
    }, headers=headers)

    assert response.status_code == 400

    data = response.get_json()

    assert data["error"] == "date_of_birth must be in YYYY-MM-DD format"

def test_sample_status_workflow():
    client = app.test_client()
    headers = get_auth_headers()

    patient_response = client.post("/patients", json={
        "first_name": "Workflow",
        "last_name": "Patient",
        "date_of_birth": "1990-01-01",
        "medical_record_number": f"MRN-WF-{uuid.uuid4()}"
    },
    headers=headers
    )

    assert patient_response.status_code == 201
    patient_id = patient_response.get_json()["id"]

    order_response = client.post("/orders", json={
        "order_number": f"ORD-WF-{uuid.uuid4()}",
        "patient_id": patient_id,
        "status": "PENDING"
    }, headers=headers
    )

    assert order_response.status_code == 201
    order_id = order_response.get_json()["id"]

    sample_response = client.post("/samples", json={
        "sample_number": f"SMP-WF-{uuid.uuid4()}",
        "order_id": order_id,
        "sample_type": "Blood",
        "status": "RECEIVED"
    }, headers=headers
    )

    assert sample_response.status_code == 201
    sample_id = sample_response.get_json()["id"]

    response = client.patch(f"/samples/{sample_id}/status", json={
        "status": "PROCESSING"
    }, headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["previous_status"] == "RECEIVED"
    assert data["status"] == "PROCESSING"

def test_sample_status_workflow():
    client = app.test_client()
    headers = get_auth_headers()

    # Create patient
    patient_response = client.post("/patients", json={
        "first_name": "Workflow",
        "last_name": "Patient",
        "date_of_birth": "1990-01-01",
        "medical_record_number": f"MRN-WORKFLOW-{uuid.uuid4()}"
    }, 
    headers=headers
    )

    assert patient_response.status_code == 201
    patient_id = patient_response.get_json()["id"]

    # Create order
    order_response = client.post("/orders", json={
        "order_number": f"ORD-WORKFLOW-{uuid.uuid4()}",
        "patient_id": patient_id,
        "status": "PENDING"
    }, headers=headers
    )

    assert order_response.status_code == 201
    order_id = order_response.get_json()["id"]

    # Create sample
    sample_response = client.post("/samples", json={
        "sample_number": f"SMP-WORKFLOW-{uuid.uuid4()}",
        "order_id": order_id,
        "sample_type": "Blood",
        "status": "RECEIVED"
    }, 
    headers=headers
    )

    assert sample_response.status_code == 201
    sample_id = sample_response.get_json()["id"]

    # Move sample from RECEIVED to PROCESSING
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={
            "status": "PROCESSING"
        },
        headers=headers
        )
 
    assert response.status_code == 200

    data = response.get_json()

    assert data["previous_status"] == "RECEIVED"
    assert data["status"] == "PROCESSING"

def test_invalid_sample_status_workflow():
    client = app.test_client()
    headers = get_auth_headers()

    patient_response = client.post("/patients", json={
        "first_name": "Invalid",
        "last_name": "Workflow",
        "date_of_birth": "1990-01-01",
        "medical_record_number": f"MRN-INVALID-{uuid.uuid4()}"
    }, headers=headers
    )

    patient_id = patient_response.get_json()["id"]

    order_response = client.post("/orders", json={
        "order_number": f"ORD-INVALID-{uuid.uuid4()}",
        "patient_id": patient_id,
        "status": "PENDING"
    }, headers=headers
    )

    order_id = order_response.get_json()["id"]

    sample_response = client.post("/samples", json={
        "sample_number": f"SMP-INVALID-{uuid.uuid4()}",
        "order_id": order_id,
        "sample_type": "Blood",
        "status": "RECEIVED"
    }, headers=headers
    )

    sample_id = sample_response.get_json()["id"]

    response = client.patch(
        f"/samples/{sample_id}/status",
        json={
            "status": "COMPLETED"
        },
        headers=headers
    )

    assert response.status_code == 400

    data = response.get_json()

    assert data["error"] == "Invalid workflow transition"
    assert data["current_status"] == "RECEIVED"
    assert data["expected_status"] == "PROCESSING"

def test_get_orders():
    client = app.test_client()
    headers = get_auth_headers()


    response = client.get("/orders", headers=headers)

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)

def test_get_samples():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/samples", headers=headers)

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)

def test_get_tests():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/tests", headers=headers)

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)

def test_get_results():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/results", headers=headers)

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)
    
def test_get_patient_not_found():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/patients/999999", headers=headers)

    assert response.status_code == 404
    assert response.get_json()["error"] == "Patient not found"

def create_test_order_for_authenticated_lab(headers):
    from flask_jwt_extended import decode_token

    # Flask application context is required for decode_token()
    with app.app_context():
        token = headers["Authorization"].split(" ")[1]
        user_id = int(decode_token(token)["sub"])

        user = db.session.get(User, user_id)

        assert user is not None
        assert user.laboratory_id is not None

        # Create a patient belonging to the user's laboratory
        patient = Patient(
            first_name="Audit",
            last_name="Test",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=user.laboratory_id
        )

        db.session.add(patient)
        db.session.flush()

        # Create an order for that patient
        order = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient.id,
            status="PENDING"
        )

        db.session.add(order)
        db.session.commit()

        return order.id

def create_test_sample_for_lab(client, headers):
    order_id = create_test_order_for_authenticated_lab(headers)
    response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": f"CAT-SAMPLE-{uuid.uuid4().hex}",
            "sample_type": "Legacy sample type",
            "order_id": order_id
        }
    )
    assert response.status_code == 201
    return response.get_json()["id"]

def test_sample_creation_creates_audit_log():
    client = app.test_client()
    headers = get_auth_headers()

    sample_number = f"AUDIT-TEST-{uuid.uuid4()}"

    # Create an order belonging to the authenticated user's lab
    order_id = create_test_order_for_authenticated_lab(headers)

    response = client.post(
        "/samples",
        json={
            "sample_number": sample_number,
            "order_id": order_id,
            "sample_type": "Tracheal swab",
            "status": "RECEIVED"
        },
        headers=headers
    )

    assert response.status_code == 201

    sample_data = response.get_json()

    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Sample",
            entity_id=sample_data["id"]
        ).first()

        assert audit is not None

        from flask_jwt_extended import decode_token

        expected_user_id = decode_token(
            headers["Authorization"].split(" ")[1]
        )["sub"]

        assert audit.actor_id == expected_user_id
        assert audit.new_values["sample_number"] == sample_number
        assert audit.new_values["sample_type"] == "Tracheal swab"

def test_sample_status_change_creates_audit_log():
    client = app.test_client()
    headers = get_auth_headers()

    # Create an order belonging to the authenticated user's laboratory
    order_id = create_test_order_for_authenticated_lab(headers)

    # Create a sample for that order
    with app.app_context():
        sample = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample)
        db.session.commit()

        sample_id = sample.id

    # Update sample status
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "PROCESSING"},
        headers=headers
    )

    assert response.status_code == 200

    # Verify audit log
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="UPDATE_STATUS",
            entity_type="Sample",
            entity_id=sample_id
        ).order_by(AuditLog.id.desc()).first()

        assert audit is not None
        assert audit.old_values["status"] == "RECEIVED"
        assert audit.new_values["status"] == "PROCESSING"

        from flask_jwt_extended import decode_token

        expected_user_id = decode_token(
            headers["Authorization"].split(" ")[1]
        )["sub"]

        assert str(audit.actor_id) == str(expected_user_id)

def test_sample_audit_requires_authentication():
    client = app.test_client()
    headers = get_auth_headers()

    response = client.get("/samples/1/audit")

    assert response.status_code == 401

    data = response.get_json()

    assert data["msg"] == "Missing Authorization Header"

def test_sample_audit_rejects_unauthorized_role():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a JWT for a user whose role is not permitted
    from flask_jwt_extended import create_access_token
    from app import User

    with app.app_context():
        user = User(
            username="unauthorized_test_user",
            email="unauthorized_test@example.com",
            role="guest",
            is_active=True
        )

        user.set_password("TestPassword123!")
        db.session.add(user)
        db.session.commit()

        user_id = user.id

        token = create_access_token(identity=str(user_id))

    response = client.get(
        "/samples/1/audit",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == (
        "You do not have permission to perform this action"
    )

    # Remove the test user
    with app.app_context():
        user = db.session.get(User, user_id)
        db.session.delete(user)
        db.session.commit()

def test_sample_status_update_requires_authentication():
    client = app.test_client()

    response = client.patch(
        "/samples/1/status",
        json={"status": "PROCESSING"}
    )

    assert response.status_code == 401
    assert response.get_json()["msg"] == "Missing Authorization Header"

def test_reviewer_cannot_update_sample_status():
    client = app.test_client()

    from flask_jwt_extended import create_access_token
    from app import User

    username = f"reviewer_{uuid.uuid4().hex[:12]}"
    email = f"{username}@example.com"

    with app.app_context():
        user = User(
            username=username,
            email=email,
            role="reviewer",
            is_active=True
        )

        user.set_password("TestPassword123!")

        db.session.add(user)
        db.session.commit()

        user_id = user.id
        token = create_access_token(identity=str(user_id))

    try:
        response = client.patch(
            "/samples/1/status",
            json={"status": "PROCESSING"},
            headers={
                "Authorization": f"Bearer {token}"
            }
        )

        assert response.status_code == 403
        assert response.get_json()["error"] == (
            "You do not have permission to perform this action"
        )

    finally:
        # Clean up the test user even if an assertion fails
        with app.app_context():
            db.session.rollback()
            user = db.session.get(User, user_id)

            if user:
                db.session.delete(user)
                db.session.commit()

def test_sample_audit_displays_username():
    client = app.test_client()
    headers = get_auth_headers()

    # Create an order belonging to the authenticated user's lab
    order_id = create_test_order_for_authenticated_lab(headers)

    sample_response = client.post(
        "/samples",
        json={
            "sample_number": f"USERNAME-TEST-{uuid.uuid4()}",
            "order_id": order_id,
            "sample_type": "Tracheal swab",
            "status": "RECEIVED"
        },
        headers=headers
    )

    assert sample_response.status_code == 201

    sample_id = sample_response.get_json()["id"]

    # Retrieve the sample's audit history
    response = client.get(
        f"/samples/{sample_id}/audit",
        headers=headers
    )

    assert response.status_code == 200

    audit_logs = response.get_json()["audit_logs"]

    create_log = next(
        log for log in audit_logs
        if log["action"] == "CREATE"
    )

    assert create_log["actor_username"] == "test_technician"

def test_results_require_authentication():
    client = app.test_client()

    response = client.get("/results")

    assert response.status_code == 401

def test_readonly_cannot_create_result():
    client = app.test_client()

    with app.app_context():
        user = User.query.filter_by(username="test_readonly").first()

        if not user:
            user = User(
                username="test_readonly",
                email="test_readonly@example.com",
                role="readonly"
            )
            user.set_password("TestPassword123!")
            db.session.add(user)
            db.session.commit()

        user_id = user.id

    with app.app_context():
        token = create_access_token(identity=str(user_id))

    response = client.post(
        "/results",
        json={},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403

def test_technician_cannot_update_result_status():
    client = app.test_client()

    # Generate a token for our existing technician user
    headers = get_auth_headers()

    # Attempt to update a result's status
    response = client.patch(
        "/results/999999/status",
        json={"status": "APPROVED"},
        headers=headers
    )

    # Technician must be denied before the result is accessed
    assert response.status_code == 403

def test_patients_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two separate laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="environmental"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician for Lab A
        user_a = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        user_a.set_password("TestPassword123!")
        db.session.add(user_a)
        db.session.flush()

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Isolation",
            last_name="Test",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.commit()

        patient_b_id = patient_b.id

        # Generate authentication token for Lab A
        token = create_access_token(identity=str(user_a.id))

    # Lab A requests its patient list
    response = client.get(
        "/patients",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    patient_ids = [
        patient["id"] for patient in response.get_json()
    ]

    # Lab B's patient must not appear
    assert patient_b_id not in patient_ids

def test_cannot_access_patient_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="clinical"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        user_a = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        user_a.set_password("TestPassword123!")
        db.session.add(user_a)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Private",
            last_name="Patient",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.commit()

        patient_b_id = patient_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(user_a.id)
        )

    # Attempt to access Lab B's patient
    response = client.get(
        f"/patients/{patient_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Must return 404 to avoid exposing another lab's data
    assert response.status_code == 404

def test_cannot_update_patient_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="clinical"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        user_a = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        user_a.set_password("TestPassword123!")
        db.session.add(user_a)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Original",
            last_name="Patient",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.commit()

        patient_b_id = patient_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(user_a.id)
        )

    # Lab A attempts to update Lab B's patient
    response = client.put(
        f"/patients/{patient_b_id}",
        json={
            "first_name": "Modified",
            "last_name": "Patient",
            "date_of_birth": "1990-01-01",
            "medical_record_number": f"MRN-{uuid.uuid4()}"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory update must be blocked
    assert response.status_code == 404

    # Verify the patient was not modified
    with app.app_context():
        patient = db.session.get(Patient, patient_b_id)
        assert patient.first_name == "Original"

def test_cannot_delete_patient_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="clinical"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create an administrator for Lab A
        admin_a = User(
            username=f"admin_{uuid.uuid4().hex[:12]}",
            email=f"admin_{uuid.uuid4().hex}@example.com",
            role="admin",
            laboratory_id=lab_a.id,
            is_active=True
        )

        admin_a.set_password("TestPassword123!")
        db.session.add(admin_a)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Protected",
            last_name="Patient",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.commit()

        patient_b_id = patient_b.id

        # Generate JWT for Lab A administrator
        token = create_access_token(
            identity=str(admin_a.id)
        )

    # Lab A administrator attempts to delete Lab B's patient
    response = client.delete(
        f"/patients/{patient_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory deletion must be blocked
    assert response.status_code == 404

    # Verify the patient still exists
    with app.app_context():
        patient = db.session.get(Patient, patient_b_id)
        assert patient is not None
        assert patient.first_name == "Protected"

def test_cannot_view_other_laboratory_patient_orders():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient = Patient(
            first_name="Other",
            last_name="Laboratory",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient)
        db.session.commit()

        patient_id = patient.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests Lab B patient's orders
    response = client.get(
        f"/patients/{patient_id}/orders",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Access must be denied
    assert response.status_code == 404

def test_orders_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )
        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create one patient for each laboratory
        patient_a = Patient(
            first_name="Patient",
            last_name="A",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_a.id
        )

        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add_all([patient_a, patient_b])
        db.session.flush()

        # Create one order for each patient
        order_a = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_a.id,
            status="PENDING"
        )

        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add_all([order_a, order_b])
        db.session.commit()

        order_a_id = order_a.id
        order_b_id = order_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests all orders
    response = client.get(
        "/orders",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    order_ids = [
        order["id"] for order in response.get_json()
    ]

    # Lab A order is visible
    assert order_a_id in order_ids

    # Lab B order must be hidden
    assert order_b_id not in order_ids

def test_cannot_access_order_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order belonging to Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.commit()

        order_b_id = order_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests Lab B's order
    response = client.get(
        f"/orders/{order_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Order not found"

def test_cannot_create_order_for_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.commit()

        patient_b_id = patient_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to create an order for Lab B's patient
    response = client.post(
        "/orders",
        json={
            "order_number": f"ORD-{uuid.uuid4()}",
            "patient_id": patient_b_id,
            "status": "PENDING"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory order creation must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Patient not found"

def test_cannot_view_other_laboratory_order_samples():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order belonging to Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.commit()

        order_b_id = order_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests samples from Lab B's order
    response = client.get(
        f"/orders/{order_b_id}/samples",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Order not found"

def test_cannot_view_other_laboratory_order_results():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order belonging to Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.commit()

        order_b_id = order_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests results from Lab B's order
    response = client.get(
        f"/orders/{order_b_id}/results",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Order not found"

def test_cannot_create_sample_for_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order belonging to Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.commit()

        order_b_id = order_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to create a sample for Lab B's order
    response = client.post(
        "/samples",
        json={
            "sample_number": f"SAMPLE-{uuid.uuid4()}",
            "order_id": order_b_id,
            "sample_type": "Blood",
            "status": "RECEIVED"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory sample creation must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Order not found"

def test_samples_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create one patient for each laboratory
        patient_a = Patient(
            first_name="Patient",
            last_name="A",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_a.id
        )

        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add_all([patient_a, patient_b])
        db.session.flush()

        # Create one order for each patient
        order_a = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_a.id,
            status="PENDING"
        )

        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add_all([order_a, order_b])
        db.session.flush()

        # Create one sample for each order
        sample_a = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_a.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add_all([sample_a, sample_b])
        db.session.commit()

        sample_a_id = sample_a.id
        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests all samples
    response = client.get(
        "/samples",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    sample_ids = [
        sample["id"] for sample in response.get_json()
    ]

    # Lab A sample must be visible
    assert sample_a_id in sample_ids

    # Lab B sample must be hidden
    assert sample_b_id not in sample_ids

def test_cannot_access_sample_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B's patient
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample for Lab B's order
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.commit()

        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to access Lab B's sample
    response = client.get(
        f"/samples/{sample_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Sample not found"

def test_cannot_update_sample_status_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.commit()

        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to update Lab B's sample
    response = client.patch(
        f"/samples/{sample_b_id}/status",
        json={"status": "PROCESSING"},
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory update must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Sample not found"

    # Verify the sample status was not changed
    with app.app_context():
        sample = db.session.get(Sample, sample_b_id)

        assert sample.status == "RECEIVED"

        # Verify no status-change audit record was created
        audit = AuditLog.query.filter_by(
            action="UPDATE_STATUS",
            entity_type="Sample",
            entity_id=sample_b_id
        ).first()

        assert audit is None

def test_cannot_view_sample_audit_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B's patient
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.commit()

        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to view Lab B's sample audit history
    response = client.get(
        f"/samples/{sample_b_id}/audit",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Sample not found"

def test_cannot_view_sample_tests_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B's patient
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.commit()

        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to view Lab B's sample tests
    response = client.get(
        f"/samples/{sample_b_id}/tests",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Sample not found"

def test_cannot_create_test_for_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.commit()

        sample_b_id = sample_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to create a test for Lab B's sample
    response = client.post(
        "/tests",
        json={
            "test_code": f"TEST-{uuid.uuid4()}",
            "test_name": "Blood Analysis",
            "sample_id": sample_b_id,
            "status": "ORDERED"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Sample not found"

def test_tests_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create one patient for each laboratory
        patient_a = Patient(
            first_name="Patient",
            last_name="A",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_a.id
        )

        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add_all([patient_a, patient_b])
        db.session.flush()

        # Create one order for each patient
        order_a = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_a.id,
            status="PENDING"
        )

        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add_all([order_a, order_b])
        db.session.flush()

        # Create one sample for each order
        sample_a = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_a.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add_all([sample_a, sample_b])
        db.session.flush()

        # Create one test for each sample
        test_a = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Lab A Blood Analysis",
            sample_id=sample_a.id,
            status="ORDERED"
        )

        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Lab B Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add_all([test_a, test_b])
        db.session.commit()

        test_a_id = test_a.id
        test_b_id = test_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests all tests
    response = client.get(
        "/tests",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    test_ids = [
        test["id"] for test in response.get_json()
    ]

    # Lab A test must be visible
    assert test_a_id in test_ids

    # Lab B test must be hidden
    assert test_b_id not in test_ids

def test_cannot_access_test_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test belonging to Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.commit()

        test_b_id = test_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to access Lab B's test
    response = client.get(
        f"/tests/{test_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Test not found"

def test_cannot_update_test_status_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test belonging to Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.commit()

        test_b_id = test_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to update Lab B's test
    response = client.patch(
        f"/tests/{test_b_id}/status",
        json={"status": "IN_PROGRESS"},
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory update must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Test not found"

    # Verify the test status was not changed
    with app.app_context():
        test = db.session.get(Test, test_b_id)

        assert test.status == "ORDERED"

def test_cannot_create_result_for_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample belonging to Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test belonging to Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.commit()

        test_b_id = test_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to create a result for Lab B's test
    response = client.post(
        "/results",
        json={
            "test_id": test_b_id,
            "result_value": "Positive",
            "status": "PRELIMINARY"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Test not found"

    # Verify no result was created for Lab B's test
    with app.app_context():
        result = Result.query.filter_by(
            test_id=test_b_id
        ).first()

        assert result is None

def test_results_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create one patient for each laboratory
        patient_a = Patient(
            first_name="Patient",
            last_name="A",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_a.id
        )

        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add_all([patient_a, patient_b])
        db.session.flush()

        # Create one order for each patient
        order_a = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_a.id,
            status="PENDING"
        )

        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add_all([order_a, order_b])
        db.session.flush()

        # Create one sample for each order
        sample_a = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_a.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add_all([sample_a, sample_b])
        db.session.flush()

        # Create one test for each sample
        test_a = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Lab A Blood Analysis",
            sample_id=sample_a.id,
            status="ORDERED"
        )

        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Lab B Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add_all([test_a, test_b])
        db.session.flush()

        # Create one result for each test
        result_a = Result(
            test_id=test_a.id,
            result_value="95",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        result_b = Result(
            test_id=test_b.id,
            result_value="120",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        db.session.add_all([result_a, result_b])
        db.session.commit()

        result_a_id = result_a.id
        result_b_id = result_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician requests all results
    response = client.get(
        "/results",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    result_ids = [
        result["id"] for result in response.get_json()
    ]

    # Lab A result must be visible
    assert result_a_id in result_ids

    # Lab B result must be hidden
    assert result_b_id not in result_ids

def test_cannot_get_result_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample for Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test for Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.flush()

        # Create a result for Lab B
        result_b = Result(
            test_id=test_b.id,
            result_value="120",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        db.session.add(result_b)
        db.session.commit()

        result_b_id = result_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to retrieve Lab B's result
    response = client.get(
        f"/results/{result_b_id}",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Result not found"

def test_cannot_update_result_status_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a reviewer assigned to Lab A
        reviewer = User(
            username=f"reviewer_{uuid.uuid4().hex[:12]}",
            email=f"reviewer_{uuid.uuid4().hex}@example.com",
            role="reviewer",
            laboratory_id=lab_a.id,
            is_active=True
        )

        reviewer.set_password("TestPassword123!")
        db.session.add(reviewer)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Patient",
            last_name="B",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample for Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test for Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.flush()

        # Create a preliminary result for Lab B
        result_b = Result(
            test_id=test_b.id,
            result_value="120",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        db.session.add(result_b)
        db.session.commit()

        result_b_id = result_b.id

        # Generate JWT for Lab A reviewer
        token = create_access_token(
            identity=str(reviewer.id)
        )

    # Lab A reviewer attempts to finalize Lab B's result
    response = client.patch(
        f"/results/{result_b_id}/status",
        json={
            "status": "FINAL"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Cross-laboratory access must be blocked
    assert response.status_code == 404
    assert response.get_json()["error"] == "Result not found"

    # Verify Lab B's result remains unchanged
    with app.app_context():
        result = db.session.get(Result, result_b_id)

        assert result is not None
        assert result.status == "PRELIMINARY"

def test_result_creation_generates_audit_log():
    client = app.test_client()

    with app.app_context():
        # Create a laboratory
        lab = Laboratory(
            name=f"Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add(lab)
        db.session.flush()

        # Create a technician
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient
        patient = Patient(
            first_name="Audit",
            last_name="Patient",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab.id
        )

        db.session.add(patient)
        db.session.flush()

        # Create an order
        order = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient.id,
            status="PENDING"
        )

        db.session.add(order)
        db.session.flush()

        # Create a sample
        sample = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample)
        db.session.flush()

        # Create a test
        test = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample.id,
            status="ORDERED"
        )

        db.session.add(test)
        db.session.commit()

        test_id = test.id
        technician_id = technician.id
        technician_username = technician.username
        laboratory_id = lab.id

        # Generate authentication token
        token = create_access_token(
            identity=str(technician_id)
        )

    # Create a result through the API
    response = client.post(
        "/results",
        json={
            "test_id": test_id,
            "result_value": "95",
            "unit": "mg/dL",
            "reference_range": "70-100",
            "status": "PRELIMINARY"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 201

    result_id = response.get_json()["id"]

    # Verify the audit record was created
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Result",
            entity_id=result_id
        ).first()

        assert audit is not None

        # Verify employee information
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify laboratory information
        assert audit.laboratory_id == laboratory_id

        # Verify timestamp
        assert audit.created_at is not None

        # Verify this is a creation event
        assert audit.action == "CREATE"
        assert audit.entity_type == "Result"
        assert audit.entity_id == result_id

        # Verify no previous values exist for a new result
        assert audit.old_values is None

        assert audit.new_values["test_id"] == test_id
        assert audit.new_values["result_value"] == "95"
        assert audit.new_values["unit"] == "mg/dL"
        assert audit.new_values["reference_range"] == "70-100"
        assert audit.new_values["status"] == "PRELIMINARY"

def test_preliminary_result_cannot_bypass_review_with_legacy_final_status():
    client = app.test_client()

    with app.app_context():
        # Create a laboratory
        lab = Laboratory(
            name=f"Audit Finalization Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add(lab)
        db.session.flush()

        # Create a reviewer
        reviewer = User(
            username=f"reviewer_{uuid.uuid4().hex[:12]}",
            email=f"reviewer_{uuid.uuid4().hex}@example.com",
            role="reviewer",
            laboratory_id=lab.id,
            is_active=True
        )

        reviewer.set_password("TestPassword123!")
        db.session.add(reviewer)

        # Create a patient
        patient = Patient(
            first_name="Audit",
            last_name="Finalization",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab.id
        )

        db.session.add(patient)
        db.session.flush()

        # Create an order
        order = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient.id,
            status="PENDING"
        )

        db.session.add(order)
        db.session.flush()

        # Create a sample
        sample = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample)
        db.session.flush()

        # Create a test
        test = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample.id,
            status="ORDERED"
        )

        db.session.add(test)
        db.session.flush()

        # Create a preliminary result
        result = Result(
            test_id=test.id,
            result_value="95",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        db.session.add(result)
        db.session.commit()

        result_id = result.id
        reviewer_id = reviewer.id

        # Generate JWT for reviewer
        token = create_access_token(
            identity=str(reviewer_id)
        )

    # Finalize result through the API
    response = client.patch(
        f"/results/{result_id}/status",
        json={
            "status": "FINAL"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 400

    # Verify the result is unchanged and no release audit was recorded.
    with app.app_context():
        updated_result = db.session.get(Result, result_id)

        assert updated_result is not None
        assert updated_result.status == "PRELIMINARY"

        audit = AuditLog.query.filter_by(
            action="STATUS_CHANGE",
            entity_type="Result",
            entity_id=result_id
        ).first()
        assert audit is None

def test_cannot_get_result_audit_from_another_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two laboratories
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create a technician assigned to Lab A
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab_a.id,
            is_active=True
        )

        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create a patient belonging to Lab B
        patient_b = Patient(
            first_name="Audit",
            last_name="Patient",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab_b.id
        )

        db.session.add(patient_b)
        db.session.flush()

        # Create an order for Lab B
        order_b = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient_b.id,
            status="PENDING"
        )

        db.session.add(order_b)
        db.session.flush()

        # Create a sample for Lab B
        sample_b = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order_b.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample_b)
        db.session.flush()

        # Create a test for Lab B
        test_b = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample_b.id,
            status="ORDERED"
        )

        db.session.add(test_b)
        db.session.flush()

        # Create a result belonging to Lab B
        result_b = Result(
            test_id=test_b.id,
            result_value="120",
            unit="mg/dL",
            reference_range="70-100",
            status="PRELIMINARY"
        )

        db.session.add(result_b)
        db.session.flush()

        # Create an audit record for Lab B's result
        audit_b = AuditLog(
            action="CREATE",
            entity_type="Result",
            entity_id=result_b.id,
            actor_id=str(technician.id),
            old_values=None,
            new_values={
                "status": "PRELIMINARY",
                "result_value": "120"
            }
        )

        db.session.add(audit_b)
        db.session.commit()

        result_b_id = result_b.id

        # Generate JWT for Lab A technician
        token = create_access_token(
            identity=str(technician.id)
        )

    # Lab A technician attempts to access Lab B's result audit history
    response = client.get(
        f"/results/{result_b_id}/audit",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    # Access must be denied
    assert response.status_code == 404
    assert response.get_json()["error"] == "Result not found"

def test_can_get_result_audit_from_own_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create laboratory
        lab = Laboratory(
            name=f"Audit History Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add(lab)
        db.session.flush()

        # Create technician and reviewer
        technician = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")

        reviewer = User(
            username=f"reviewer_{uuid.uuid4().hex[:12]}",
            email=f"reviewer_{uuid.uuid4().hex}@example.com",
            role="reviewer",
            laboratory_id=lab.id,
            is_active=True
        )
        reviewer.set_password("TestPassword123!")

        db.session.add_all([technician, reviewer])

        # Create patient
        patient = Patient(
            first_name="Audit",
            last_name="History",
            date_of_birth=datetime.strptime(
                "1990-01-01", "%Y-%m-%d"
            ).date(),
            medical_record_number=f"MRN-{uuid.uuid4()}",
            laboratory_id=lab.id
        )

        db.session.add(patient)
        db.session.flush()

        # Create order
        order = Order(
            order_number=f"ORD-{uuid.uuid4()}",
            patient_id=patient.id,
            status="PENDING"
        )

        db.session.add(order)
        db.session.flush()

        # Create sample
        sample = Sample(
            sample_number=f"SAMPLE-{uuid.uuid4()}",
            order_id=order.id,
            sample_type="Blood",
            status="RECEIVED"
        )

        db.session.add(sample)
        db.session.flush()

        # Create test
        test = Test(
            test_code=f"TEST-{uuid.uuid4()}",
            test_name="Blood Analysis",
            sample_id=sample.id,
            status="ORDERED"
        )

        db.session.add(test)
        db.session.commit()

        test_id = test.id
        technician_id = technician.id
        reviewer_id = reviewer.id

        technician_username = technician.username
        reviewer_username = reviewer.username

        technician_token = create_access_token(
            identity=str(technician_id)
        )

        reviewer_token = create_access_token(
            identity=str(reviewer_id)
        )

    # Technician creates result
    create_response = client.post(
        "/results",
        json={
            "test_id": test_id,
            "result_value": "95",
            "unit": "mg/dL",
            "reference_range": "70-100",
            "status": "PRELIMINARY"
        },
        headers={
            "Authorization": f"Bearer {technician_token}"
        }
    )

    assert create_response.status_code == 201
    result_id = create_response.get_json()["id"]

    submitted = client.post(
        f"/results/{result_id}/submit",
        headers={"Authorization": f"Bearer {technician_token}"}
    )
    assert submitted.status_code == 200
    approved = client.patch(
        f"/results/{result_id}/status",
        json={"status": "APPROVED"},
        headers={"Authorization": f"Bearer {reviewer_token}"}
    )
    assert approved.status_code == 200
    finalize_response = client.patch(
        f"/results/{result_id}/status",
        json={"status": "RELEASED"},
        headers={"Authorization": f"Bearer {reviewer_token}"}
    )

    assert finalize_response.status_code == 200

    # Retrieve result audit history
    audit_response = client.get(
        f"/results/{result_id}/audit",
        headers={
            "Authorization": f"Bearer {reviewer_token}"
        }
    )

    assert audit_response.status_code == 200

    data = audit_response.get_json()

    assert data["result_id"] == result_id
    assert data["test_id"] == test_id

    audit_logs = data["audit_logs"]

    assert len(audit_logs) == 4

    # Verify result creation audit
    create_audit = audit_logs[0]

    assert create_audit["action"] == "CREATE"
    assert create_audit["actor_id"] == str(technician_id)
    assert create_audit["actor_username"] == technician_username
    assert create_audit["old_values"] is None
    assert create_audit["new_values"]["status"] == "PRELIMINARY"
    assert create_audit["new_values"]["result_value"] == "95"
    assert create_audit["created_at"] is not None

    # Verify result release audit
    finalize_audit = audit_logs[3]

    assert finalize_audit["action"] == "STATUS_CHANGE"
    assert finalize_audit["actor_id"] == str(reviewer_id)
    assert finalize_audit["actor_username"] == reviewer_username
    assert finalize_audit["old_values"]["status"] == "APPROVED"
    assert finalize_audit["new_values"]["status"] == "RELEASED"
    assert finalize_audit["created_at"] is not None

def test_admin_can_create_employee():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    response = client.post(
        "/admin/users",
        json={
            "username": f"employee_{unique_id}",
            "email": f"employee_{unique_id}@example.com",
            "password": "TestEmployeePassword123!",
            "role": "technician"
        },
        headers=headers
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Employee created successfully"
    assert data["user"]["role"] == "technician"

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        employee = db.session.get(User, data["user"]["id"])

        assert employee is not None
        assert employee.laboratory_id == admin.laboratory_id
        assert employee.check_password("TestEmployeePassword123!")

def test_technician_cannot_create_employee():
    client = app.test_client()

    # Authenticate as a technician
    headers = get_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    response = client.post(
        "/admin/users",
        json={
            "username": f"unauthorized_{unique_id}",
            "email": f"unauthorized_{unique_id}@example.com",
            "password": "TestPassword123!",
            "role": "technician"
        },
        headers=headers
    )

    # Technicians must not be allowed to create employees
    assert response.status_code == 403

    # Confirm no employee was created
    with app.app_context():
        employee = User.query.filter_by(
            username=f"unauthorized_{unique_id}"
        ).first()

        assert employee is None

def test_admin_only_sees_own_lab_employees():
    client = app.test_client()

    # Authenticate as the administrator of Laboratory A
    headers = get_admin_auth_headers()

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        # Create a separate Laboratory B
        unique_id = uuid.uuid4().hex[:8]

        other_lab = Laboratory(
            name=f"Other Test Lab {unique_id}",
            lab_type="clinical",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        # Create an employee belonging to Laboratory B
        other_employee = User(
            username=f"other_employee_{unique_id}",
            email=f"other_employee_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=other_lab.id
        )

        other_employee.set_password("TestPassword123!")

        db.session.add(other_employee)
        db.session.commit()

        other_employee_id = other_employee.id
        admin_lab_id = admin.laboratory_id

    # Request the employee list as Laboratory A's admin
    response = client.get(
        "/admin/users",
        headers=headers
    )

    assert response.status_code == 200

    users = response.get_json()

    # Every returned employee must belong to Laboratory A
    assert all(
        user["laboratory_id"] == admin_lab_id
        for user in users
    )

    # Laboratory B's employee must not appear
    assert other_employee_id not in [
        user["id"] for user in users
    ]

def test_lab_admin_cannot_access_platform_management():
    client = app.test_client()

    headers = get_admin_auth_headers()

    response = client.get(
        "/platform/laboratories",
        headers=headers
    )

    assert response.status_code == 403

def test_super_admin_can_list_laboratories():
    client = app.test_client()

    # Authenticate as Platform Super Admin
    headers = get_super_admin_auth_headers()

    response = client.get(
        "/platform/laboratories",
        headers=headers
    )

    # Super Admin should have access
    assert response.status_code == 200

    laboratories = response.get_json()

    # Response should be a list
    assert isinstance(laboratories, list)

    # Verify laboratory information
    for lab in laboratories:
        assert "id" in lab
        assert "name" in lab
        assert "lab_type" in lab
        assert "is_active" in lab

    # Super Admin should not belong to one laboratory
    with app.app_context():
        super_admin = User.query.filter_by(
            username="test_super_admin"
        ).first()

        assert super_admin.role == "super_admin"
        assert super_admin.laboratory_id is None

def test_super_admin_can_create_laboratory():
    client = app.test_client()

    # Authenticate as Super Admin
    headers = get_super_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    lab_name = f"Veterinary Lab {unique_id}"

    response = client.post(
        "/platform/laboratories",
        json={
            "name": lab_name,
            "lab_type": "veterinary"
        },
        headers=headers
    )

    # Laboratory should be created
    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Laboratory created successfully"
    assert data["laboratory"]["name"] == lab_name
    assert data["laboratory"]["lab_type"] == "veterinary"
    assert data["laboratory"]["is_active"] is True

    # Verify the laboratory exists in MySQL
    with app.app_context():
        laboratory = db.session.get(
            Laboratory,
            data["laboratory"]["id"]
        )

        assert laboratory is not None
        assert laboratory.name == lab_name

def test_lab_admin_cannot_create_laboratory():
    client = app.test_client()

    # Authenticate as a regular laboratory administrator
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    lab_name = f"Unauthorized Lab {unique_id}"

    response = client.post(
        "/platform/laboratories",
        json={
            "name": lab_name,
            "lab_type": "clinical"
        },
        headers=headers
    )

    # Only Super Admin can create laboratories
    assert response.status_code == 403

    # Verify that no laboratory was created
    with app.app_context():
        laboratory = Laboratory.query.filter_by(
            name=lab_name
        ).first()

        assert laboratory is None

def test_super_admin_can_create_lab_admin():
    client = app.test_client()

    # Authenticate as Super Admin
    headers = get_super_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create a laboratory in the test database
    with app.app_context():
        laboratory = Laboratory(
            name=f"Admin Test Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(laboratory)
        db.session.commit()

        laboratory_id = laboratory.id

    # Create an administrator for this laboratory
    response = client.post(
        f"/platform/laboratories/{laboratory_id}/admins",
        json={
            "username": f"lab_admin_{unique_id}",
            "email": f"lab_admin_{unique_id}@example.com",
            "password": "TestAdminPassword123!"
        },
        headers=headers
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Laboratory administrator created successfully"
    assert data["user"]["role"] == "admin"
    assert data["user"]["laboratory_id"] == laboratory_id

    # Verify the administrator was saved correctly
    with app.app_context():
        new_admin = db.session.get(
            User,
            data["user"]["id"]
        )

        assert new_admin is not None
        assert new_admin.role == "admin"
        assert new_admin.laboratory_id == laboratory_id

        # Verify password hashing
        assert new_admin.password_hash != "TestAdminPassword123!"
        assert new_admin.check_password("TestAdminPassword123!")

def test_lab_admin_cannot_create_platform_lab_admin():
    client = app.test_client()

    # Authenticate as a regular laboratory administrator
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    username = f"blocked_admin_{unique_id}"

    # Use the administrator's existing laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        laboratory_id = admin.laboratory_id

    response = client.post(
        f"/platform/laboratories/{laboratory_id}/admins",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "TestAdminPassword123!"
        },
        headers=headers
    )

    # Regular lab administrators must be denied
    assert response.status_code == 403

    # Verify that no account was created
    with app.app_context():
        new_admin = User.query.filter_by(
            username=username
        ).first()

        assert new_admin is None

def test_super_admin_cannot_create_admin_for_inactive_lab():
    client = app.test_client()
    headers = get_super_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    username = f"inactive_admin_{unique_id}"

    # Create an inactive laboratory
    with app.app_context():
        laboratory = Laboratory(
            name=f"Inactive Test Lab {unique_id}",
            lab_type="veterinary",
            is_active=False
        )

        db.session.add(laboratory)
        db.session.commit()

        laboratory_id = laboratory.id

    # Attempt to create an administrator
    response = client.post(
        f"/platform/laboratories/{laboratory_id}/admins",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "TestAdminPassword123!"
        },
        headers=headers
    )

    # Inactive laboratories must reject new administrators
    assert response.status_code == 403

    # Verify no administrator was created
    with app.app_context():
        new_admin = User.query.filter_by(
            username=username
        ).first()

        assert new_admin is None

def test_super_admin_login_returns_role():
    client = app.test_client()

    # Ensure the Super Admin exists in the test database
    get_super_admin_auth_headers()

    response = client.post(
        "/auth/login",
        json={
            "username": "test_super_admin",
            "password": "TestSuperAdminPassword123!"
        }
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "access_token" in data
    assert data["role"] == "super_admin"
    assert data["username"] == "test_super_admin"
    assert data["laboratory_id"] is None

def test_inactive_laboratory_user_cannot_login():
    client = app.test_client()
    unique_id = uuid.uuid4().hex[:8]
    username = f"inactive_lab_user_{unique_id}"

    with app.app_context():
        laboratory = Laboratory(
            name=f"Inactive Login Lab {unique_id}",
            lab_type="clinical",
            is_active=False
        )
        db.session.add(laboratory)
        db.session.flush()

        user = User(
            username=username,
            email=f"{username}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=laboratory.id
        )
        user.set_password("TestPassword123!")
        db.session.add(user)
        db.session.commit()

    response = client.post(
        "/auth/login",
        json={
            "username": username,
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid username or password"

def test_existing_token_is_blocked_when_laboratory_is_inactive():
    client = app.test_client()
    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        laboratory = Laboratory(
            name=f"Deactivated Access Lab {unique_id}",
            lab_type="clinical",
            is_active=True
        )
        db.session.add(laboratory)
        db.session.flush()

        user = User(
            username=f"deactivated_user_{unique_id}",
            email=f"deactivated_user_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=laboratory.id
        )
        user.set_password("TestPassword123!")
        db.session.add(user)
        db.session.commit()

        headers = {
            "Authorization": (
                f"Bearer {create_access_token(identity=str(user.id))}"
            )
        }
        laboratory_id = laboratory.id

    with app.app_context():
        laboratory = db.session.get(Laboratory, laboratory_id)
        laboratory.is_active = False
        db.session.commit()

    read_response = client.get("/patients", headers=headers)
    assert read_response.status_code == 403

    create_response = client.post(
        "/patients",
        json={
            "first_name": "Blocked",
            "last_name": "Patient",
            "date_of_birth": "1990-01-01",
            "medical_record_number": f"MRN-BLOCKED-{unique_id}"
        },
        headers=headers
    )
    assert create_response.status_code == 403

    with app.app_context():
        assert Patient.query.filter_by(
            medical_record_number=f"MRN-BLOCKED-{unique_id}"
        ).first() is None

        laboratory = db.session.get(Laboratory, laboratory_id)
        laboratory.is_active = True
        db.session.commit()

    # Reactivating the laboratory restores access for the existing token.
    assert client.get("/patients", headers=headers).status_code == 200

def test_active_environmental_laboratory_can_complete_registration():
    client = app.test_client()
    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        laboratory = Laboratory(
            name=f"Active Environmental Lab {unique_id}",
            lab_type="environmental",
            is_active=True
        )
        db.session.add(laboratory)
        db.session.flush()

        user = User(
            username=f"environmental_user_{unique_id}",
            email=f"environmental_user_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=laboratory.id
        )
        user.set_password("TestPassword123!")
        db.session.add(user)
        db.session.commit()

        headers = {
            "Authorization": (
                f"Bearer {create_access_token(identity=str(user.id))}"
            )
        }

    response = client.post(
        "/registrations/complete",
        json={
            "samples": [
                {
                    "sample_type": "Water",
                    "tests": []
                }
            ]
        },
        headers=headers
    )

    assert response.status_code == 201
    assert (
        response.get_json()["registration"]["registration_type"]
        == "environmental"
    )

def test_admin_can_change_employee_role():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create an employee in the administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        employee = User(
            username=f"role_employee_{unique_id}",
            email=f"role_employee_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )

        employee.set_password("TestPassword123!")

        db.session.add(employee)
        db.session.commit()

        employee_id = employee.id
        admin_id = admin.id

    # Change the employee's role
    response = client.patch(
        f"/admin/users/{employee_id}/role",
        headers=headers,
        json={"role": "reviewer"}
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["user"]["role"] == "reviewer"
    assert data["user"]["old_role"] == "technician"

    # Verify the database and audit log
    with app.app_context():
        updated_employee = db.session.get(User, employee_id)

        assert updated_employee.role == "reviewer"

        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="User",
            entity_id=employee_id
        ).order_by(AuditLog.id.desc()).first()

        assert audit is not None

        # Verify who performed the action
        assert audit.actor_id == str(admin_id)
        assert audit.actor_username == "test_lab_admin"

        # Verify laboratory isolation
        assert audit.laboratory_id == updated_employee.laboratory_id

        # Verify previous and new roles
        assert audit.old_values["role"] == "technician"
        assert audit.new_values["role"] == "reviewer"

        # Verify timestamp
        assert audit.created_at is not None

def test_admin_cannot_change_other_lab_employee_role():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        # Create Laboratory B
        other_lab = Laboratory(
            name=f"Role Security Lab {unique_id}",
            lab_type="clinical",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        # Create an employee in Laboratory B
        employee = User(
            username=f"cross_role_{unique_id}",
            email=f"cross_role_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=other_lab.id
        )

        employee.set_password("TestPassword123!")

        db.session.add(employee)
        db.session.commit()

        employee_id = employee.id

    # Laboratory A admin attempts to change Laboratory B employee
    response = client.patch(
        f"/admin/users/{employee_id}/role",
        headers=headers,
        json={"role": "admin"}
    )

    assert response.status_code == 404

    # Verify the employee's role was not changed
    with app.app_context():
        employee = db.session.get(User, employee_id)

        assert employee.role == "technician"

        # Verify no role-change audit record was created
        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="User",
            entity_id=employee_id
        ).first()

        assert audit is None

def test_technician_cannot_change_employee_role():
    client = app.test_client()

    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        # Create two employees in the same laboratory
        technician = User(
            username=f"technician_{unique_id}",
            email=f"technician_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )

        technician.set_password("TestPassword123!")

        employee = User(
            username=f"employee_{unique_id}",
            email=f"employee_{unique_id}@example.com",
            role="readonly",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )

        employee.set_password("TestPassword123!")

        db.session.add_all([technician, employee])
        db.session.commit()

        # Save values before leaving the application context
        employee_id = employee.id
        technician_username = technician.username

    # Log in as the technician
    login_response = client.post(
        "/auth/login",
        json={
            "username": technician_username,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200

    token = login_response.get_json()["access_token"]

    # Technician attempts to promote an employee to admin
    response = client.patch(
        f"/admin/users/{employee_id}/role",
        headers={
            "Authorization": f"Bearer {token}"
        },
        json={"role": "admin"}
    )

    # Technician should not have permission
    assert response.status_code == 403

    # Verify the employee's role remains unchanged
    with app.app_context():
        updated_employee = db.session.get(User, employee_id)

        assert updated_employee is not None
        assert updated_employee.role == "readonly"

def test_admin_cannot_change_own_role():
    client = app.test_client()
    headers = get_admin_auth_headers()

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None

        admin_id = admin.id
        original_role = admin.role

    # Administrator attempts to change their own role
    response = client.patch(
        f"/admin/users/{admin_id}/role",
        headers=headers,
        json={"role": "technician"}
    )

    # Self-role changes must be rejected
    assert response.status_code == 403

    # Verify the administrator's role remains unchanged
    with app.app_context():
        updated_admin = db.session.get(User, admin_id)

        assert updated_admin.role == original_role

        # Verify no audit record was created for this attempt
        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="User",
            entity_id=admin_id
        ).filter(
            AuditLog.old_values["role"].as_string() == original_role,
            AuditLog.new_values["role"].as_string() == "technician"
        ).first()

        assert audit is None

def test_admin_cannot_assign_invalid_roles():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None

        employee = User(
            username=f"invalid_role_{unique_id}",
            email=f"invalid_role_{unique_id}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )

        employee.set_password("TestPassword123!")

        db.session.add(employee)
        db.session.commit()

        employee_id = employee.id

    # Attempt to assign unauthorized roles
    invalid_roles = [
        "super_admin",
        "manager",
        "owner",
        "",
        None,
        123
    ]

    for role in invalid_roles:
        response = client.patch(
            f"/admin/users/{employee_id}/role",
            headers=headers,
            json={"role": role}
        )

        assert response.status_code == 400

    # Verify the employee's role never changed
    with app.app_context():
        updated_employee = db.session.get(User, employee_id)

        assert updated_employee.role == "technician"

        # No audit record should exist for rejected changes
        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="User",
            entity_id=employee_id
        ).first()

        assert audit is None

def test_admin_loses_permissions_after_role_change():
    client = app.test_client()

    # Create a separate administrator for this test
    unique_id = uuid.uuid4().hex[:8]

    with app.app_context():
        lab = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        assert lab is not None

        admin = User(
            username=f"demotion_admin_{unique_id}",
            email=f"demotion_admin_{unique_id}@example.com",
            role="admin",
            is_active=True,
            laboratory_id=lab.id
        )

        admin.set_password("TestPassword123!")

        db.session.add(admin)
        db.session.commit()

        admin_id = admin.id
        admin_username = admin.username

    # Log in as administrator
    login_response = client.post(
        "/auth/login",
        json={
            "username": admin_username,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200

    token = login_response.get_json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    # Verify administrator initially has access
    response = client.get(
        "/admin/users",
        headers=headers
    )

    assert response.status_code == 200

    # Simulate another administrator changing this user's role
    with app.app_context():
        admin = db.session.get(User, admin_id)
        admin.role = "technician"
        db.session.commit()

    # Attempt to access admin endpoint with ORIGINAL token
    response = client.get(
        "/admin/users",
        headers=headers
    )

    # Access must now be denied
    assert response.status_code == 403

    # Verify the database contains the updated role
    with app.app_context():
        updated_user = db.session.get(User, admin_id)

        assert updated_user.role == "technician"

def test_veterinary_lab_admin_can_create_farm():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    farm_name = f"Atlas Poultry Farm {unique_id}"

    # Get the administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None
        laboratory_id = admin.laboratory_id

    # Register a new farm
    response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": farm_name,
            "location": "Safi, Morocco",
            "contact_name": "Ahmed",
            "phone": "0612345678"
        }
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Farm registered successfully"
    assert data["farm"]["name"] == farm_name
    assert data["farm"]["laboratory_id"] == laboratory_id
    assert data["farm"]["location"] == "Safi, Morocco"

    # Verify the farm was saved in MySQL
    with app.app_context():
        farm = Farm.query.filter_by(
            name=farm_name,
            laboratory_id=laboratory_id
        ).first()

        assert farm is not None
        assert farm.is_active is True
        assert farm.contact_name == "Ahmed"
        assert farm.phone == "0612345678"

def test_cannot_register_duplicate_farm():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    farm_name = f"Duplicate Test Farm {unique_id}"

    farm_data = {
        "name": farm_name,
        "location": "Safi, Morocco",
        "contact_name": "Ahmed",
        "phone": "0612345678"
    }

    # Register the farm for the first time
    first_response = client.post(
        "/farms",
        headers=headers,
        json=farm_data
    )

    assert first_response.status_code == 201

    # Attempt to register the same farm again
    second_response = client.post(
        "/farms",
        headers=headers,
        json=farm_data
    )

    assert second_response.status_code == 409

    data = second_response.get_json()

    assert data["error"] == "Farm already exists in this laboratory"

    # Verify only one farm was created
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        farms = Farm.query.filter_by(
            name=farm_name,
            laboratory_id=admin.laboratory_id
        ).all()

        assert len(farms) == 1

def test_veterinary_lab_can_get_farms():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    farm_names = [
        f"Zebra Farm {unique_id}",
        f"Atlas Farm {unique_id}"
    ]

    # Register two farms
    for name in farm_names:
        response = client.post(
            "/farms",
            headers=headers,
            json={"name": name}
        )

        assert response.status_code == 201

    # Retrieve farms
    response = client.get(
        "/farms",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "farms" in data

    returned_farms = data["farms"]

    returned_names = [
        farm["name"] for farm in returned_farms
    ]

    # Verify both farms are returned
    for name in farm_names:
        assert name in returned_names

    # Verify alphabetical ordering
    assert returned_names == sorted(returned_names)

    # Verify all returned farms belong to this laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        laboratory_id = admin.laboratory_id

    for farm in returned_farms:
        assert farm["laboratory_id"] == laboratory_id
        assert farm["is_active"] is True

def test_farms_are_isolated_between_laboratories():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    own_farm_name = f"Own Farm {unique_id}"
    other_farm_name = f"Other Lab Farm {unique_id}"

    # Identify the authenticated administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None
        own_laboratory_id = admin.laboratory_id

        # Create another veterinary laboratory
        other_lab = Laboratory(
            name=f"Other Veterinary Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_laboratory_id = other_lab.id

        # Create a farm belonging to the other laboratory
        other_farm = Farm(
            name=other_farm_name,
            laboratory_id=other_laboratory_id,
            is_active=True
        )

        db.session.add(other_farm)
        db.session.commit()

    # Register a farm in our own laboratory through the API
    response = client.post(
        "/farms",
        headers=headers,
        json={"name": own_farm_name}
    )

    assert response.status_code == 201

    # Retrieve farms using our administrator's credentials
    response = client.get(
        "/farms",
        headers=headers
    )

    assert response.status_code == 200

    farms = response.get_json()["farms"]

    returned_names = [farm["name"] for farm in farms]

    # Our laboratory's farm must be visible
    assert own_farm_name in returned_names

    # The other laboratory's farm must remain hidden
    assert other_farm_name not in returned_names

    # Every returned farm must belong to our laboratory
    assert all(
        farm["laboratory_id"] == own_laboratory_id
        for farm in farms
    )

def test_inactive_farms_are_not_returned():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    active_farm_name = f"Active Farm {unique_id}"
    inactive_farm_name = f"Inactive Farm {unique_id}"

    # Get the current laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None
        laboratory_id = admin.laboratory_id

        # Create an active farm
        active_farm = Farm(
            name=active_farm_name,
            laboratory_id=laboratory_id,
            is_active=True
        )

        # Create an inactive farm
        inactive_farm = Farm(
            name=inactive_farm_name,
            laboratory_id=laboratory_id,
            is_active=False
        )

        db.session.add_all([
            active_farm,
            inactive_farm
        ])

        db.session.commit()

    # Retrieve farms through the API
    response = client.get(
        "/farms",
        headers=headers
    )

    assert response.status_code == 200

    farms = response.get_json()["farms"]

    returned_names = [
        farm["name"] for farm in farms
    ]

    # Active farm should appear
    assert active_farm_name in returned_names

    # Inactive farm should NOT appear
    assert inactive_farm_name not in returned_names

def test_veterinary_lab_admin_can_create_flock():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    farm_name = f"Atlas Poultry Farm {unique_id}"
    flock_number = f"FLK-{unique_id}"

    # Get the administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None
        laboratory_id = admin.laboratory_id

    # Step 1: Register a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": farm_name,
            "location": "Safi, Morocco",
            "contact_name": "Ahmed",
            "phone": "0612345678"
        }
    )

    assert farm_response.status_code == 201

    farm_data = farm_response.get_json()
    farm_id = farm_data["farm"]["id"]

    # Step 2: Register a flock under that farm
    response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_number": flock_number,
            "species": "Chicken",
            "population": 12000,
            "house": "House A"
        }
    )

    assert response.status_code == 201, response.get_json()

    data = response.get_json()

    assert data["message"] == "Flock registered successfully"

    assert data["flock"]["farm_id"] == farm_id
    assert data["flock"]["laboratory_id"] == laboratory_id
    assert data["flock"]["flock_number"] == flock_number
    assert data["flock"]["species"] == "Chicken"
    assert data["flock"]["population"] == 12000
    assert data["flock"]["house"] == "House A"

    # Step 3: Verify the flock was saved in MySQL
    with app.app_context():
        flock = Flock.query.filter_by(
            flock_number=flock_number,
            laboratory_id=laboratory_id
        ).first()

        assert flock is not None
        assert flock.farm_id == farm_id
        assert flock.species == "Chicken"
        assert flock.population == 12000
        assert flock.house == "House A"
        assert flock.is_active is True

def test_cannot_register_duplicate_flock():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": f"Duplicate Test Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201
    farm_id = farm_response.get_json()["farm"]["id"]

    flock_data = {
        "farm_id": farm_id,
        "flock_number": f"FLK-{unique_id}",
        "species": "Chicken",
        "population": 5000,
        "house": "House A"
    }

    # First registration should succeed
    first_response = client.post(
        "/flocks",
        headers=headers,
        json=flock_data
    )

    assert first_response.status_code == 201

    # Register the same flock number again
    second_response = client.post(
        "/flocks",
        headers=headers,
        json=flock_data
    )

    assert second_response.status_code == 409

    assert second_response.get_json()["error"] == (
        "Flock number already exists in this laboratory"
    )

def test_cannot_register_flock_under_another_labs_farm():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Get the logged-in administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None

        laboratory_id = admin.laboratory_id

        # Create a farm belonging to a different laboratory
        other_lab = Laboratory(
            name=f"Other Veterinary Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_farm = Farm(
            name=f"Other Farm {unique_id}",
            laboratory_id=other_lab.id,
            location="Casablanca, Morocco"
        )

        db.session.add(other_farm)
        db.session.commit()

        other_farm_id = other_farm.id

    # Try to register a flock under the other lab's farm
    response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": other_farm_id,
            "flock_number": f"FLK-{unique_id}",
            "species": "Chicken",
            "population": 3000,
            "house": "House B"
        }
    )

    # Access must be denied
    assert response.status_code == 404

    assert response.get_json()["error"] == (
        "Farm not found in your laboratory"
    )

    # Verify no flock was created
    with app.app_context():
        flock = Flock.query.filter_by(
            laboratory_id=laboratory_id,
            flock_number=f"FLK-{unique_id}"
        ).first()

        assert flock is None

def test_cannot_register_flock_with_negative_population():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": f"Population Test Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201

    farm_id = farm_response.get_json()["farm"]["id"]

    # Attempt to register a flock with negative population
    response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_number": f"FLK-{unique_id}",
            "species": "Chicken",
            "population": -500,
            "house": "House A"
        }
    )

    # API must reject negative population
    assert response.status_code == 400

    assert response.get_json()["error"] == (
        "Population cannot be negative"
    )

    # Verify the invalid flock was not saved
    with app.app_context():
        flock = Flock.query.filter_by(
            flock_number=f"FLK-{unique_id}"
        ).first()

        assert flock is None

def test_veterinary_lab_can_get_flocks():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Step 1: Register a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": f"Flock Retrieval Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201
    farm_id = farm_response.get_json()["farm"]["id"]

    # Step 2: Register two flocks
    flock_numbers = [
        f"FLK-A-{unique_id}",
        f"FLK-B-{unique_id}"
    ]

    for flock_number in flock_numbers:
        response = client.post(
            "/flocks",
            headers=headers,
            json={
                "farm_id": farm_id,
                "flock_number": flock_number,
                "species": "Chicken",
                "population": 5000,
                "house": "House A"
            }
        )

        assert response.status_code == 201

    # Step 3: Retrieve flocks belonging to this farm
    response = client.get(
        f"/flocks?farm_id={farm_id}",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "flocks" in data
    assert len(data["flocks"]) == 2

    returned_numbers = {
        flock["flock_number"]
        for flock in data["flocks"]
    }

    assert returned_numbers == set(flock_numbers)

    # Verify both flocks belong to the selected farm
    for flock in data["flocks"]:
        assert flock["farm_id"] == farm_id
        assert flock["species"] == "Chicken"
        assert flock["population"] == 5000

def test_cannot_get_flocks_from_another_laboratory():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create another veterinary laboratory and its farm
    with app.app_context():
        other_lab = Laboratory(
            name=f"Other Veterinary Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_farm = Farm(
            name=f"Other Farm {unique_id}",
            laboratory_id=other_lab.id,
            location="Casablanca, Morocco"
        )

        db.session.add(other_farm)
        db.session.flush()

        other_flock = Flock(
            flock_number=f"OTHER-{unique_id}",
            farm_id=other_farm.id,
            laboratory_id=other_lab.id,
            species="Chicken",
            population=3000,
            house="House B"
        )

        db.session.add(other_flock)
        db.session.commit()

        other_farm_id = other_farm.id
        other_flock_number = other_flock.flock_number

    # Try to retrieve flocks from the other laboratory's farm
    response = client.get(
        f"/flocks?farm_id={other_farm_id}",
        headers=headers
    )

    assert response.status_code == 404

    assert response.get_json()["error"] == (
        "Farm not found in your laboratory"
    )

    # Retrieve all flocks visible to the current laboratory
    response = client.get(
        "/flocks",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    returned_numbers = {
        flock["flock_number"]
        for flock in data["flocks"]
    }

    # Another laboratory's flock must never appear
    assert other_flock_number not in returned_numbers

def test_lab_admin_can_create_registration():
    client = app.test_client()
    headers = get_admin_auth_headers()

    # Get the authenticated administrator's laboratory
    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        assert admin is not None
        assert admin.laboratory_id is not None

        laboratory = db.session.get(
            Laboratory,
            admin.laboratory_id
        )

        assert laboratory is not None

        laboratory_id = laboratory.id
        laboratory_type = laboratory.lab_type
        admin_id = admin.id

    # Create a new registration
    response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert response.status_code == 201

    data = response.get_json()
    registration = data["registration"]

    assert data["message"] == "Registration created successfully"

    expected_prefixes = {
        "veterinary": "VET",
        "clinical": "CLN",
        "environmental": "ENV",
    }

    expected_prefix = expected_prefixes[laboratory_type]

    assert registration["registration_number"].startswith(
        f"{expected_prefix}-"
    )

    assert registration["laboratory_id"] == laboratory_id
    assert registration["registered_by"] == admin_id
    assert registration["registration_type"] == laboratory_type
    assert registration["status"] == "PENDING"

    # Verify the registration was saved in MySQL
    with app.app_context():
        saved_registration = db.session.get(
            Registration,
            registration["id"]
        )

        assert saved_registration is not None
        assert saved_registration.registration_number == registration["registration_number"]
        assert saved_registration.laboratory_id == laboratory_id
        assert saved_registration.registered_by == admin_id
        assert saved_registration.registration_type == laboratory_type

def test_technician_can_create_registration():
    client = app.test_client()
    headers = get_auth_headers()

    with app.app_context():
        technician = User.query.filter_by(
            username="test_technician"
        ).first()

        assert technician is not None

        technician_id = technician.id
        laboratory_id = technician.laboratory_id

        laboratory = db.session.get(
            Laboratory,
            laboratory_id
        )

        assert laboratory is not None
        laboratory_type = laboratory.lab_type

    response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert response.status_code == 201

    data = response.get_json()
    registration = data["registration"]

    assert registration["registered_by"] == technician_id
    assert registration["laboratory_id"] == laboratory_id
    assert registration["registration_type"] == laboratory_type
    assert registration["status"] == "PENDING"

    # Verify the record exists in MySQL
    with app.app_context():
        saved_registration = db.session.get(
            Registration,
            registration["id"]
        )

        assert saved_registration is not None
        assert saved_registration.registered_by == technician_id
        assert saved_registration.laboratory_id == laboratory_id

def test_cannot_create_registration_without_authentication():
    client = app.test_client()

    response = client.post(
        "/registrations",
        json={}
    )

    assert response.status_code == 401

def test_registration_cannot_be_assigned_to_another_laboratory():
    client = app.test_client()
    headers = get_auth_headers()

    # Identify the technician's laboratory
    with app.app_context():
        technician = User.query.filter_by(
            username="test_technician"
        ).first()

        assert technician is not None
        own_lab_id = technician.laboratory_id

        # Create another laboratory
        other_lab = Laboratory(
            name=f"Other Laboratory {uuid.uuid4().hex[:8]}",
            lab_type="clinical",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.commit()

        other_lab_id = other_lab.id

    # Attempt to create a registration for another laboratory
    response = client.post(
        "/registrations",
        headers=headers,
        json={
            "laboratory_id": other_lab_id,
            "registration_type": "clinical"
        }
    )

    assert response.status_code == 201

    registration = response.get_json()["registration"]

    # The backend must ignore unauthorized laboratory values
    assert registration["laboratory_id"] == own_lab_id
    assert registration["registration_type"] == "veterinary"

    assert registration["laboratory_id"] != other_lab_id

    # Verify the database also contains the correct laboratory
    with app.app_context():
        saved_registration = db.session.get(
            Registration,
            registration["id"]
        )

        assert saved_registration is not None
        assert saved_registration.laboratory_id == own_lab_id

def test_registrations_are_isolated_between_laboratories():
    client = app.test_client()
    headers = get_auth_headers()

    # Identify the technician's laboratory
    with app.app_context():
        technician = User.query.filter_by(
            username="test_technician"
        ).first()

        assert technician is not None
        own_lab_id = technician.laboratory_id

        # Create a second laboratory
        other_lab = Laboratory(
            name=f"Other Registration Lab {uuid.uuid4().hex[:8]}",
            lab_type="clinical",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        # Create a user belonging to the second laboratory
        other_user = User(
            username=f"other_reg_user_{uuid.uuid4().hex[:8]}",
            email=f"other_reg_{uuid.uuid4().hex[:8]}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=other_lab.id
        )

        other_user.set_password("TestPassword123!")

        db.session.add(other_user)
        db.session.flush()

        # Create a registration belonging to Laboratory B
        other_registration = Registration(
            registration_number=f"REG-{uuid.uuid4().hex.upper()}",
            laboratory_id=other_lab.id,
            registered_by=other_user.id,
            registration_type="clinical",
            status="PENDING"
        )

        db.session.add(other_registration)
        db.session.commit()

        other_registration_id = other_registration.id

    # Create a registration for Laboratory A
    response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert response.status_code == 201

    own_registration_id = response.get_json()["registration"]["id"]

    # Retrieve registrations as Laboratory A technician
    response = client.get(
        "/registrations",
        headers=headers
    )

    assert response.status_code == 200

    registrations = response.get_json()["registrations"]

    registration_ids = {
        registration["id"]
        for registration in registrations
    }

    # Own registration must be visible
    assert own_registration_id in registration_ids

    # Other laboratory's registration must not be visible
    assert other_registration_id not in registration_ids

    # Every returned registration belongs to Laboratory A
    assert all(
        registration["laboratory_id"] == own_lab_id
        for registration in registrations
    )

def test_create_sample_under_registration():
    client = app.test_client()
    headers = get_auth_headers()

    # Step 1: Create a registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration_id = registration_response.get_json()["registration"]["id"]

    # Step 2: Create a veterinary sample
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["sample_number"] == sample_number
    assert data["registration_id"] == registration_id
    assert data["order_id"] is None
    assert data["sample_type"] == "Tracheal Swab"
    assert data["status"] == "RECEIVED"

    # Step 3: Verify the sample was saved in MySQL
    with app.app_context():
        saved_sample = db.session.get(Sample, data["id"])

        assert saved_sample is not None
        assert saved_sample.registration_id == registration_id
        assert saved_sample.order_id is None

        # Verify audit logging
        audit = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=saved_sample.id,
            action="CREATE"
        ).first()

        assert audit is not None
        assert audit.new_values["registration_id"] == registration_id

def test_cannot_create_sample_for_another_laboratory_registration():
    client = app.test_client()
    headers = get_auth_headers()

    with app.app_context():
        # Create another laboratory
        other_lab = Laboratory(
            name=f"Other Sample Lab {uuid.uuid4().hex[:8]}",
            lab_type="clinical",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        # Create an employee in the other laboratory
        other_user = User(
            username=f"other_sample_user_{uuid.uuid4().hex[:8]}",
            email=f"other_sample_{uuid.uuid4().hex[:8]}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=other_lab.id
        )

        other_user.set_password("TestPassword123!")

        db.session.add(other_user)
        db.session.flush()

        # Create a registration owned by the other laboratory
        other_registration = Registration(
            registration_number=f"REG-{uuid.uuid4().hex.upper()}",
            laboratory_id=other_lab.id,
            registered_by=other_user.id,
            registration_type="clinical",
            status="PENDING"
        )

        db.session.add(other_registration)
        db.session.commit()

        other_registration_id = other_registration.id

    # Attempt to attach a sample to the other lab's registration
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": other_registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    # The registration must not be accessible
    assert response.status_code == 404

    # Verify that no sample was created
    with app.app_context():
        saved_sample = Sample.query.filter_by(
            sample_number=sample_number
        ).first()

        assert saved_sample is None

def test_get_samples_includes_registration_samples():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a veterinary registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration_id = (
        registration_response.get_json()["registration"]["id"]
    )

    # Create a sample linked to the registration
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    create_response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    assert create_response.status_code == 201

    # Retrieve laboratory samples
    response = client.get(
        "/samples",
        headers=headers
    )

    assert response.status_code == 200

    samples = response.get_json()

    # Find the veterinary sample
    veterinary_sample = next(
        (
            sample
            for sample in samples
            if sample["sample_number"] == sample_number
        ),
        None
    )

    assert veterinary_sample is not None
    assert veterinary_sample["registration_id"] == registration_id
    assert veterinary_sample["order_id"] is None
    assert veterinary_sample["sample_type"] == "Tracheal Swab"
    assert veterinary_sample["status"] == "RECEIVED"
    assert veterinary_sample["registration_number"] is not None

def test_get_registration_sample_by_id():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration_id = (
        registration_response.get_json()["registration"]["id"]
    )

    # Create a veterinary sample
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    create_response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    assert create_response.status_code == 201

    sample_id = create_response.get_json()["id"]

    # Retrieve the sample by ID
    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["id"] == sample_id
    assert data["sample_number"] == sample_number
    assert data["registration_id"] == registration_id
    assert data["registration_number"] is not None

    assert data["order_id"] is None
    assert data["order_number"] is None
    assert data["patient_id"] is None
    assert data["patient_name"] is None

    assert data["sample_type"] == "Tracheal Swab"
    assert data["status"] == "RECEIVED"

def test_veterinary_sample_status_workflow():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a veterinary registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration_id = (
        registration_response.get_json()["registration"]["id"]
    )

    # Create a veterinary sample
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    sample_response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    assert sample_response.status_code == 201

    sample_id = sample_response.get_json()["id"]

    # Verify the complete status workflow
    transitions = [
        ("RECEIVED", "PROCESSING"),
        ("PROCESSING", "TESTING"),
        ("TESTING", "COMPLETED")
    ]

    for previous_status, next_status in transitions:
        response = client.patch(
            f"/samples/{sample_id}/status",
            headers=headers,
            json={"status": next_status}
        )

        assert response.status_code == 200

        data = response.get_json()

        assert data["previous_status"] == previous_status
        assert data["status"] == next_status

    # Completed samples cannot be updated
    response = client.patch(
        f"/samples/{sample_id}/status",
        headers=headers,
        json={"status": "PROCESSING"}
    )

    assert response.status_code == 400

    # Verify database status and audit records
    with app.app_context():
        sample = db.session.get(Sample, sample_id)

        assert sample.status == "COMPLETED"

        audit_logs = (
            AuditLog.query
            .filter_by(
                entity_type="Sample",
                entity_id=sample_id,
                action="UPDATE_STATUS"
            )
            .all()
        )

        assert len(audit_logs) == 3

        assert [
            log.new_values["status"]
            for log in audit_logs
        ] == [
            "PROCESSING",
            "TESTING",
            "COMPLETED"
        ]

def test_get_veterinary_sample_audit_history():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a veterinary registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration_id = (
        registration_response.get_json()["registration"]["id"]
    )

    # Create a veterinary sample
    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    sample_response = client.post(
        "/samples",
        headers=headers,
        json={
            "sample_number": sample_number,
            "registration_id": registration_id,
            "sample_type": "Tracheal Swab"
        }
    )

    assert sample_response.status_code == 201

    sample_id = sample_response.get_json()["id"]

    # Move sample through the workflow
    for status in ["PROCESSING", "TESTING", "COMPLETED"]:
        response = client.patch(
            f"/samples/{sample_id}/status",
            headers=headers,
            json={"status": status}
        )

        assert response.status_code == 200

    # Retrieve sample audit history
    response = client.get(
        f"/samples/{sample_id}/audit",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["sample_id"] == sample_id
    assert data["sample_number"] == sample_number

    audit_logs = data["audit_logs"]

    # One creation event + three status updates
    assert len(audit_logs) == 4

    assert [log["action"] for log in audit_logs] == [
        "CREATE",
        "UPDATE_STATUS",
        "UPDATE_STATUS",
        "UPDATE_STATUS"
    ]

    # Verify creation audit
    assert audit_logs[0]["new_values"]["registration_id"] == registration_id
    assert audit_logs[0]["new_values"]["status"] == "RECEIVED"

    # Verify status transition history
    expected_transitions = [
        ("RECEIVED", "PROCESSING"),
        ("PROCESSING", "TESTING"),
        ("TESTING", "COMPLETED")
    ]

    for log, (previous_status, new_status) in zip(
        audit_logs[1:],
        expected_transitions
    ):
        assert log["old_values"]["status"] == previous_status
        assert log["new_values"]["status"] == new_status

def test_get_multiple_samples_under_registration():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a veterinary registration
    registration_response = client.post(
        "/registrations",
        headers=headers,
        json={}
    )

    assert registration_response.status_code == 201

    registration = registration_response.get_json()["registration"]
    registration_id = registration["id"]

    # Create three different samples
    sample_types = [
        "Tracheal Swab",
        "Blood",
        "Tissue"
    ]

    created_sample_ids = []

    for sample_type in sample_types:
        response = client.post(
            "/samples",
            headers=headers,
            json={
                "sample_number": f"VET-{uuid.uuid4().hex[:12]}",
                "registration_id": registration_id,
                "sample_type": sample_type
            }
        )

        assert response.status_code == 201

        data = response.get_json()

        assert data["registration_id"] == registration_id
        assert data["order_id"] is None

        created_sample_ids.append(data["id"])

    # Retrieve all samples under the registration
    response = client.get(
        f"/registrations/{registration_id}/samples",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    # Verify registration information
    assert data["registration_id"] == registration_id
    assert data["registration_number"] == registration["registration_number"]

    # Verify all three samples were returned
    assert data["total_samples"] == 3
    assert len(data["samples"]) == 3

    # Verify sample IDs
    returned_sample_ids = [
        sample["id"]
        for sample in data["samples"]
    ]

    assert returned_sample_ids == created_sample_ids

    # Verify sample types
    returned_sample_types = [
        sample["sample_type"]
        for sample in data["samples"]
    ]

    assert returned_sample_types == sample_types

    # Verify all samples belong to this registration
    for sample in data["samples"]:
        assert sample["registration_id"] == registration_id
        assert sample["status"] == "RECEIVED"
        assert sample["created_at"] is not None

def test_cannot_view_another_laboratory_registration_samples():
    client = app.test_client()
    headers = get_auth_headers()

    with app.app_context():
        # Get the laboratory of the authenticated user
        current_lab = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        assert current_lab is not None

        # Create a registration in a different laboratory
        other_lab = Laboratory(
            name=f"Other Vet Lab {uuid.uuid4().hex[:8]}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_user = User(
            username=f"other_vet_{uuid.uuid4().hex[:8]}",
            email=f"other_vet_{uuid.uuid4().hex[:8]}@example.com",
            role="technician",
            laboratory_id=other_lab.id,
            is_active=True
        )

        other_user.set_password("TestPassword123!")

        db.session.add(other_user)
        db.session.flush()

        registration = Registration(
            registration_number=f"REG-{uuid.uuid4().hex.upper()}",
            laboratory_id=other_lab.id,
            registered_by=other_user.id,
            registration_type="veterinary",
            status="PENDING"
        )

        db.session.add(registration)
        db.session.commit()

        registration_id = registration.id

    # Attempt to retrieve another laboratory's samples
    response = client.get(
        f"/registrations/{registration_id}/samples",
        headers=headers
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Registration not found"

def test_create_complete_registration_with_multiple_samples_and_tests():
    client = app.test_client()
    headers = get_auth_headers()

    # Use unique sample numbers to avoid conflicts
    sample_number_1 = f"VET-{uuid.uuid4().hex[:12]}"
    sample_number_2 = f"VET-{uuid.uuid4().hex[:12]}"

    # Create a registration with two samples and three tests
    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "samples": [
                {
                    "sample_number": sample_number_1,
                    "sample_type": "Tracheal Swab",
                    "tests": [
                        {
                            "test_code": "AIV-PCR",
                            "test_name": "Avian Influenza PCR"
                        },
                        {
                            "test_code": "NDV-PCR",
                            "test_name": "Newcastle Disease PCR"
                        }
                    ]
                },
                {
                    "sample_number": sample_number_2,
                    "sample_type": "Blood",
                    "tests": [
                        {
                            "test_code": "SERO-001",
                            "test_name": "Serology"
                        }
                    ]
                }
            ]
        }
    )

    assert response.status_code == 201

    data = response.get_json()

    # Verify registration
    assert data["registration"]["id"] is not None
    assert data["registration"]["registration_type"] == "veterinary"
    assert data["registration"]["status"] == "PENDING"

    registration_id = data["registration"]["id"]

    # Verify sample and test counts
    assert data["total_samples"] == 2
    assert data["total_tests"] == 3

    samples = data["samples"]

    assert len(samples) == 2

    # Verify first sample
    assert samples[0]["sample_number"] == sample_number_1
    assert samples[0]["sample_type"] == "Tracheal Swab"
    assert samples[0]["status"] == "RECEIVED"
    assert len(samples[0]["tests"]) == 2

    # Verify second sample
    assert samples[1]["sample_number"] == sample_number_2
    assert samples[1]["sample_type"] == "Blood"
    assert samples[1]["status"] == "RECEIVED"
    assert len(samples[1]["tests"]) == 1

    # Verify all records were saved in the database
    with app.app_context():
        registration = db.session.get(
            Registration,
            registration_id
        )

        assert registration is not None

        saved_samples = (
            Sample.query
            .filter_by(registration_id=registration_id)
            .all()
        )

        assert len(saved_samples) == 2

        saved_sample_ids = {
            sample.id for sample in saved_samples
        }

        saved_tests = (
            Test.query
            .filter(Test.sample_id.in_(saved_sample_ids))
            .all()
        )

        assert len(saved_tests) == 3

        assert {test.test_code for test in saved_tests} == {
            "AIV-PCR",
            "NDV-PCR",
            "SERO-001"
        }

        # Verify both samples have creation audit records
        for sample in saved_samples:
            audit = AuditLog.query.filter_by(
                entity_type="Sample",
                entity_id=sample.id,
                action="CREATE"
            ).first()

            assert audit is not None
            assert audit.new_values["registration_id"] == registration_id

def test_complete_registration_rolls_back_on_database_failure():
    from unittest.mock import patch

    client = app.test_client()
    headers = get_auth_headers()

    sample_number_1 = f"VET-{uuid.uuid4().hex[:12]}"
    sample_number_2 = f"VET-{uuid.uuid4().hex[:12]}"

    payload = {
        "samples": [
            {
                "sample_number": sample_number_1,
                "sample_type": "Tracheal Swab",
                "tests": [
                    {
                        "test_code": "AIV-PCR",
                        "test_name": "Avian Influenza PCR"
                    }
                ]
            },
            {
                "sample_number": sample_number_2,
                "sample_type": "Blood",
                "tests": [
                    {
                        "test_code": "SERO-001",
                        "test_name": "Serology"
                    }
                ]
            }
        ]
    }

    # Simulate a database failure when committing
    with patch.object(
        db.session,
        "commit",
        side_effect=Exception("Simulated database failure")
    ):
        response = client.post(
            "/registrations/complete",
            headers=headers,
            json=payload
        )

    # API should handle the failure
    assert response.status_code == 500

    # Verify that no samples were saved
    with app.app_context():
        samples = Sample.query.filter(
            Sample.sample_number.in_([
                sample_number_1,
                sample_number_2
            ])
        ).all()

        assert len(samples) == 0

def test_complete_registration_with_farm_and_flock():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a farm and flock belonging to the current laboratory
    with app.app_context():
        laboratory = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        assert laboratory is not None

        farm = Farm(
            name=f"Test Farm {uuid.uuid4().hex[:8]}",
            laboratory_id=laboratory.id,
            is_active=True
        )

        db.session.add(farm)
        db.session.flush()

        flock = Flock(
            flock_number=f"FLOCK-{uuid.uuid4().hex[:8]}",
            farm_id=farm.id,
            laboratory_id=laboratory.id,
            species="Chicken",
            population=500,
            is_active=True
        )

        db.session.add(flock)
        db.session.commit()

        farm_id = farm.id
        flock_id = flock.id

    # Create a complete registration
    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_id": flock_id,
            "samples": [
                {
                    "sample_number": f"VET-{uuid.uuid4().hex[:12]}",
                    "sample_type": "Tracheal Swab",
                    "tests": [
                        {
                            "test_code": "AIV-PCR",
                            "test_name": "Avian Influenza PCR"
                        }
                    ]
                }
            ]
        }
    )

    assert response.status_code == 201, response.get_json()

    data = response.get_json()

    # Verify API response
    assert data["registration"]["farm_id"] == farm_id
    assert data["registration"]["flock_id"] == flock_id
    assert data["total_samples"] == 1
    assert data["total_tests"] == 1

    # Verify database relationships
    with app.app_context():
        registration = db.session.get(
            Registration,
            data["registration"]["id"]
        )

        assert registration is not None
        assert registration.farm_id == farm_id
        assert registration.flock_id == flock_id

        assert registration.farm.id == farm_id
        assert registration.flock.id == flock_id

        samples = Sample.query.filter_by(
            registration_id=registration.id
        ).all()

        assert len(samples) == 1

        tests = Test.query.filter_by(
            sample_id=samples[0].id
        ).all()

        assert len(tests) == 1
        assert tests[0].test_code == "AIV-PCR"

def test_complete_registration_rejects_another_laboratory_farm():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a separate laboratory with its own farm and flock
    with app.app_context():
        other_lab = Laboratory(
            name=f"Other Vet Lab {uuid.uuid4().hex[:8]}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_farm = Farm(
            name=f"Other Farm {uuid.uuid4().hex[:8]}",
            laboratory_id=other_lab.id,
            is_active=True
        )

        db.session.add(other_farm)
        db.session.flush()

        other_flock = Flock(
            flock_number=f"OTHER-{uuid.uuid4().hex[:8]}",
            farm_id=other_farm.id,
            laboratory_id=other_lab.id,
            species="Chicken",
            is_active=True
        )

        db.session.add(other_flock)
        db.session.commit()

        farm_id = other_farm.id
        flock_id = other_flock.id

    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    # Attempt to register samples using another lab's farm
    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_id": flock_id,
            "samples": [
                {
                    "sample_number": sample_number,
                    "sample_type": "Tracheal Swab",
                    "tests": [
                        {
                            "test_code": "AIV-PCR",
                            "test_name": "Avian Influenza PCR"
                        }
                    ]
                }
            ]
        }
    )

    # Access must be denied
    assert response.status_code == 404
    assert response.get_json()["error"] == "Farm not found"

    # Verify no sample was created
    with app.app_context():
        sample = Sample.query.filter_by(
            sample_number=sample_number
        ).first()

        assert sample is None

def test_complete_registration_rejects_flock_from_different_farm():
    client = app.test_client()
    headers = get_auth_headers()

    with app.app_context():
        laboratory = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        assert laboratory is not None

        # Create Farm A
        farm_a = Farm(
            name=f"Farm A {uuid.uuid4().hex[:8]}",
            laboratory_id=laboratory.id,
            is_active=True
        )

        # Create Farm B
        farm_b = Farm(
            name=f"Farm B {uuid.uuid4().hex[:8]}",
            laboratory_id=laboratory.id,
            is_active=True
        )

        db.session.add_all([farm_a, farm_b])
        db.session.flush()

        # Create a flock belonging to Farm B
        flock_b = Flock(
            flock_number=f"FLOCK-{uuid.uuid4().hex[:8]}",
            farm_id=farm_b.id,
            laboratory_id=laboratory.id,
            species="Chicken",
            population=1000,
            is_active=True
        )

        db.session.add(flock_b)
        db.session.commit()

        farm_a_id = farm_a.id
        flock_b_id = flock_b.id

    sample_number = f"VET-{uuid.uuid4().hex[:12]}"

    # Attempt to use Farm A with Farm B's flock
    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "farm_id": farm_a_id,
            "flock_id": flock_b_id,
            "samples": [
                {
                    "sample_number": sample_number,
                    "sample_type": "Tracheal Swab",
                    "tests": [
                        {
                            "test_code": "AIV-PCR",
                            "test_name": "Avian Influenza PCR"
                        }
                    ]
                }
            ]
        }
    )

    # Registration must be rejected
    assert response.status_code == 404
    assert response.get_json()["error"] == "Flock not found"

    # Verify no sample was created
    with app.app_context():
        sample = Sample.query.filter_by(
            sample_number=sample_number
        ).first()

        assert sample is None

def test_admin_can_update_farm():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    original_name = f"Original Farm {unique_id}"
    updated_name = f"Updated Farm {unique_id}"

    # Create a farm
    response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": original_name,
            "location": "Safi",
            "contact_name": "Ahmed",
            "phone": "0612345678"
        }
    )

    assert response.status_code == 201

    original_farm = response.get_json()["farm"]
    farm_id = original_farm["id"]
    laboratory_id = original_farm["laboratory_id"]

    # Update the farm
    response = client.patch(
        f"/farms/{farm_id}",
        headers=headers,
        json={
            "name": updated_name,
            "location": "Casablanca",
            "contact_name": "Mohammed",
            "phone": "0698765432"
        }
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Farm updated successfully"
    assert data["farm"]["name"] == updated_name
    assert data["farm"]["location"] == "Casablanca"
    assert data["farm"]["contact_name"] == "Mohammed"
    assert data["farm"]["phone"] == "0698765432"

    # Farm identity must remain unchanged
    assert data["farm"]["id"] == farm_id
    assert data["farm"]["laboratory_id"] == laboratory_id

    # Verify changes were saved in MySQL
    with app.app_context():
        farm = db.session.get(Farm, farm_id)

        assert farm is not None
        assert farm.name == updated_name
        assert farm.location == "Casablanca"
        assert farm.contact_name == "Mohammed"
        assert farm.phone == "0698765432"
        assert farm.laboratory_id == laboratory_id

def test_cannot_update_farm_to_duplicate_name():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    first_name = f"Atlas Farm {unique_id}"
    second_name = f"Sunrise Farm {unique_id}"

    # Create first farm
    response = client.post(
        "/farms",
        headers=headers,
        json={"name": first_name}
    )

    assert response.status_code == 201

    first_farm_id = response.get_json()["farm"]["id"]

    # Create second farm
    response = client.post(
        "/farms",
        headers=headers,
        json={"name": second_name}
    )

    assert response.status_code == 201

    second_farm_id = response.get_json()["farm"]["id"]

    # Attempt to rename second farm to first farm's name
    response = client.patch(
        f"/farms/{second_farm_id}",
        headers=headers,
        json={"name": first_name}
    )

    assert response.status_code == 409

    data = response.get_json()

    assert data["error"] == "Farm already exists in this laboratory"

    # Verify neither farm was incorrectly renamed
    with app.app_context():
        first_farm = db.session.get(Farm, first_farm_id)
        second_farm = db.session.get(Farm, second_farm_id)

        assert first_farm.name == first_name
        assert second_farm.name == second_name

def test_cannot_update_another_laboratory_farm():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]
    original_name = f"Other Lab Farm {unique_id}"

    # Create a separate veterinary laboratory and farm
    with app.app_context():
        other_lab = Laboratory(
            name=f"Other Veterinary Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        other_farm = Farm(
            name=original_name,
            laboratory_id=other_lab.id,
            is_active=True
        )

        db.session.add(other_farm)
        db.session.commit()

        other_farm_id = other_farm.id
        other_lab_id = other_lab.id

    # Attempt to update another laboratory's farm
    response = client.patch(
        f"/farms/{other_farm_id}",
        headers=headers,
        json={
            "name": "Unauthorized Farm Update"
        }
    )

    # The API must reject access
    assert response.status_code == 404

    assert response.get_json()["error"] == "Farm not found"

    # Verify the original farm was not modified
    with app.app_context():
        farm = db.session.get(Farm, other_farm_id)

        assert farm is not None
        assert farm.name == original_name
        assert farm.laboratory_id == other_lab_id

def test_reviewer_and_readonly_cannot_update_farm():
    client = app.test_client()

    admin_headers = get_admin_auth_headers()
    unique_id = uuid.uuid4().hex[:8]

    original_name = f"Protected Farm {unique_id}"

    # Step 1: Create a farm using administrator credentials
    response = client.post(
        "/farms",
        headers=admin_headers,
        json={
            "name": original_name,
            "location": "Safi, Morocco",
            "contact_name": "Ahmed",
            "phone": "0612345678"
        }
    )

    assert response.status_code == 201

    farm_id = response.get_json()["farm"]["id"]

    # Step 2: Create reviewer and read-only users
    with app.app_context():

        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        laboratory_id = admin.laboratory_id

        tokens = {}

        for role in ["reviewer", "readonly"]:

            username = f"{role}_{uuid.uuid4().hex[:12]}"

            user = User(
                username=username,
                email=f"{username}@example.com",
                role=role,
                is_active=True,
                laboratory_id=laboratory_id
            )

            user.set_password("TestPassword123!")

            db.session.add(user)
            db.session.flush()

            tokens[role] = create_access_token(
                identity=str(user.id)
            )

        db.session.commit()

    # Step 3: Attempt updates using restricted roles
    for role, token in tokens.items():

        response = client.patch(
            f"/farms/{farm_id}",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "name": f"Unauthorized Update {role}"
            }
        )

        assert response.status_code == 403

        assert response.get_json()["error"] == (
            "You do not have permission to perform this action"
        )

    # Step 4: Verify farm was not modified
    with app.app_context():

        farm = db.session.get(Farm, farm_id)

        assert farm is not None
        assert farm.name == original_name
        assert farm.location == "Safi, Morocco"
        assert farm.contact_name == "Ahmed"
        assert farm.phone == "0612345678"

def test_admin_can_update_flock():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": f"Flock Update Test Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201

    farm_id = farm_response.get_json()["farm"]["id"]

    # Create a flock
    flock_response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_number": f"FL-{unique_id}",
            "species": "Chicken",
            "population": 5000,
            "house": "House A"
        }
    )

    assert flock_response.status_code == 201

    original_flock = flock_response.get_json()["flock"]

    flock_id = original_flock["id"]
    laboratory_id = original_flock["laboratory_id"]

    # Update the flock
    response = client.patch(
        f"/flocks/{flock_id}",
        headers=headers,
        json={
            "flock_number": f"UPDATED-{unique_id}",
            "species": "Turkey",
            "population": 3500,
            "house": "House B"
        }
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Flock updated successfully"

    updated_flock = data["flock"]

    assert updated_flock["flock_number"] == f"UPDATED-{unique_id}"
    assert updated_flock["species"] == "Turkey"
    assert updated_flock["population"] == 3500
    assert updated_flock["house"] == "House B"

    # Verify flock identity remains unchanged
    assert updated_flock["id"] == flock_id
    assert updated_flock["farm_id"] == farm_id
    assert updated_flock["laboratory_id"] == laboratory_id

    # Verify the changes were saved in MySQL
    with app.app_context():
        flock = db.session.get(Flock, flock_id)

        assert flock is not None
        assert flock.flock_number == f"UPDATED-{unique_id}"
        assert flock.species == "Turkey"
        assert flock.population == 3500
        assert flock.house == "House B"
        assert flock.farm_id == farm_id
        assert flock.laboratory_id == laboratory_id

def test_cannot_update_flock_to_duplicate_number():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Create a farm
    farm_response = client.post(
        "/farms",
        headers=headers,
        json={
            "name": f"Duplicate Flock Test Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201
    farm_id = farm_response.get_json()["farm"]["id"]

    # Create first flock
    first_response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_number": f"FL-A-{unique_id}",
            "species": "Chicken",
            "population": 5000,
            "house": "House A"
        }
    )

    assert first_response.status_code == 201

    first_flock_id = first_response.get_json()["flock"]["id"]

    # Create second flock
    second_response = client.post(
        "/flocks",
        headers=headers,
        json={
            "farm_id": farm_id,
            "flock_number": f"FL-B-{unique_id}",
            "species": "Turkey",
            "population": 3000,
            "house": "House B"
        }
    )

    assert second_response.status_code == 201

    second_flock_id = second_response.get_json()["flock"]["id"]

    # Attempt to rename second flock to first flock's number
    response = client.patch(
        f"/flocks/{second_flock_id}",
        headers=headers,
        json={
            "flock_number": f"FL-A-{unique_id}"
        }
    )

    # Duplicate must be rejected
    assert response.status_code == 409

    assert (
        response.get_json()["error"]
        == "Flock number already exists for this farm"
    )

    # Verify original flock numbers remain unchanged
    with app.app_context():
        first_flock = db.session.get(Flock, first_flock_id)
        second_flock = db.session.get(Flock, second_flock_id)

        assert first_flock.flock_number == f"FL-A-{unique_id}"
        assert second_flock.flock_number == f"FL-B-{unique_id}"

def test_cannot_update_another_laboratory_flock():
    client = app.test_client()
    headers = get_admin_auth_headers()

    unique_id = uuid.uuid4().hex[:8]

    # Identify the administrator's laboratory
    with app.app_context():
        admin_lab = Laboratory.query.filter_by(
            name="Test Veterinary Lab"
        ).first()

        assert admin_lab is not None
        admin_lab_id = admin_lab.id

        # Create another veterinary laboratory
        other_lab = Laboratory(
            name=f"Other Veterinary Lab {unique_id}",
            lab_type="veterinary",
            is_active=True
        )

        db.session.add(other_lab)
        db.session.flush()

        # Create a farm belonging to the other laboratory
        other_farm = Farm(
            name=f"Other Farm {unique_id}",
            laboratory_id=other_lab.id,
            is_active=True
        )

        db.session.add(other_farm)
        db.session.flush()

        # Create a flock belonging to the other laboratory
        other_flock = Flock(
            flock_number=f"OTHER-{unique_id}",
            farm_id=other_farm.id,
            laboratory_id=other_lab.id,
            species="Chicken",
            population=5000,
            house="House A",
            is_active=True
        )

        db.session.add(other_flock)
        db.session.commit()

        other_flock_id = other_flock.id

    # Administrator attempts to edit another laboratory's flock
    response = client.patch(
        f"/flocks/{other_flock_id}",
        headers=headers,
        json={
            "population": 9999
        }
    )

    # Access must be denied
    assert response.status_code == 404

    assert response.get_json()["error"] == "Flock not found"

    # Verify that the flock was not modified
    with app.app_context():
        flock = db.session.get(Flock, other_flock_id)

        assert flock is not None
        assert flock.population == 5000
        assert flock.laboratory_id != admin_lab_id

def test_reviewer_and_readonly_cannot_update_flock():
    client = app.test_client()

    admin_headers = get_admin_auth_headers()
    unique_id = uuid.uuid4().hex[:8]

    # Create a farm
    farm_response = client.post(
        "/farms",
        headers=admin_headers,
        json={
            "name": f"Flock Role Test Farm {unique_id}",
            "location": "Safi, Morocco"
        }
    )

    assert farm_response.status_code == 201
    farm_id = farm_response.get_json()["farm"]["id"]

    # Create a flock
    flock_response = client.post(
        "/flocks",
        headers=admin_headers,
        json={
            "farm_id": farm_id,
            "flock_number": f"ROLE-{unique_id}",
            "species": "Chicken",
            "population": 5000,
            "house": "House A"
        }
    )

    assert flock_response.status_code == 201
    flock_id = flock_response.get_json()["flock"]["id"]
    laboratory_id = flock_response.get_json()["flock"]["laboratory_id"]

    # Create users with restricted roles
    with app.app_context():
        reviewer = User(
            username=f"reviewer_{unique_id}",
            email=f"reviewer_{unique_id}@example.com",
            password_hash="test_hash",
            role="reviewer",
            laboratory_id=laboratory_id,
            is_active=True
        )

        readonly = User(
            username=f"readonly_{unique_id}",
            email=f"readonly_{unique_id}@example.com",
            password_hash="test_hash",
            role="readonly",
            laboratory_id=laboratory_id,
            is_active=True
        )

        db.session.add_all([reviewer, readonly])
        db.session.commit()

        reviewer_id = reviewer.id
        readonly_id = readonly.id

    # Generate tokens for both users
    with app.app_context():
        reviewer_token = create_access_token(
            identity=str(reviewer_id)
        )

        readonly_token = create_access_token(
            identity=str(readonly_id)
        )

    # Both roles must be denied
    for token in [reviewer_token, readonly_token]:
        response = client.patch(
            f"/flocks/{flock_id}",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "population": 9999
            }
        )

        assert response.status_code == 403

    # Verify the flock remains unchanged
    with app.app_context():
        flock = db.session.get(Flock, flock_id)

        assert flock is not None
        assert flock.population == 5000

def test_registration_numbers_are_unique_and_formatted():
    from app import generate_registration_number
    import re
    from datetime import datetime, timezone

    client = app.test_client()
    headers = get_admin_auth_headers()

    registration_numbers = []

    for _ in range(2):
        response = client.post(
            "/registrations",
            headers=headers,
            json={}
        )

        assert response.status_code == 201

        registration = response.get_json()["registration"]
        registration_number = registration["registration_number"]

        # Verify registration number format
        current_year = datetime.now(timezone.utc).year

        assert re.fullmatch(
            rf"VET-{current_year}-\d{{6,}}",
            registration_number
        )

        # Verify the number uses the database registration ID
        assert registration_number == generate_registration_number(
            "veterinary",
            current_year,
            registration["id"]
        )

        registration_numbers.append(registration_number)

        # Verify registration number is stored in MySQL
        with app.app_context():
            saved_registration = db.session.get(
                Registration,
                registration["id"]
            )

            assert saved_registration is not None
            assert saved_registration.registration_number == registration_number

    # Two registrations must never share the same number
    assert len(set(registration_numbers)) == 2

def test_complete_registration_generates_sample_numbers():
    import re
    from datetime import datetime, timezone

    client = app.test_client()
    headers = get_admin_auth_headers()

    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "samples": [
                {
                    "sample_type": "Blood",
                    "tests": []
                },
                {
                    "sample_type": "Swab",
                    "tests": []
                }
            ]
        }
    )

    assert response.status_code == 201, response.get_json()

    data = response.get_json()
    samples = data["samples"]

    assert len(samples) == 2

    sample_numbers = [
        sample["sample_number"]
        for sample in samples
    ]

    current_year = datetime.now(timezone.utc).year

    # Verify automatic Sample ID format
    for sample_number in sample_numbers:
        assert re.fullmatch(
            rf"SMP-{current_year}-\d{{6,}}",
            sample_number
        )

    # Verify each sample has a unique ID
    assert len(set(sample_numbers)) == 2

    # Verify the samples are saved in MySQL
    with app.app_context():
        for sample in samples:
            saved_sample = db.session.get(
                Sample,
                sample["id"]
            )

            assert saved_sample is not None
            assert saved_sample.sample_number == sample["sample_number"]

def test_get_sample_by_barcode():
    client = app.test_client()
    headers = get_admin_auth_headers()

    # Create a registration containing one sample
    response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "samples": [
                {
                    "sample_type": "Blood",
                    "tests": []
                }
            ]
        }
    )

    assert response.status_code == 201, response.get_json()

    registration_data = response.get_json()
    created_sample = registration_data["samples"][0]

    sample_number = created_sample["sample_number"]

    # Simulate scanning the sample barcode
    response = client.get(
        f"/samples/by-number/{sample_number}",
        headers=headers
    )

    assert response.status_code == 200

    sample = response.get_json()

    assert sample["id"] == created_sample["id"]
    assert sample["sample_number"] == sample_number
    assert sample["sample_type"] == "Blood"
    assert sample["status"] == "RECEIVED"

    assert sample["registration_number"] == (
        registration_data["registration"]["registration_number"]
    )

    # Unknown barcode should return 404
    response = client.get(
        "/samples/by-number/UNKNOWN-BARCODE-123",
        headers=headers
    )

    assert response.status_code == 404

    # Unauthenticated lookup should be rejected
    response = client.get(
        f"/samples/by-number/{sample_number}"
    )

    assert response.status_code == 401

def test_patient_creation_records_audit_log():
    import uuid

    client = app.test_client()
    headers = get_auth_headers()

    patient_data = {
        "first_name": "Audit",
        "last_name": "Patient",
        "date_of_birth": "1990-01-15",
        "medical_record_number": f"AUD-{uuid.uuid4().hex[:12]}"
    }

    response = client.post(
        "/patients",
        json=patient_data,
        headers=headers
    )

    assert response.status_code == 201

    patient_id = response.get_json()["id"]

    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Patient",
            entity_id=patient_id
        ).first()

        assert audit is not None
        assert audit.created_at is not None

        patient = db.session.get(Patient, patient_id)

        assert audit.laboratory_id == patient.laboratory_id
        assert audit.actor_username == "test_technician"
        assert audit.actor_id is not None

        assert audit.new_values["laboratory_id"] == patient.laboratory_id

def test_patient_update_records_audit_log():
    client = app.test_client()
    headers = get_auth_headers()

    patient_data = {
        "first_name": "Audit",
        "last_name": "Original",
        "date_of_birth": "1990-01-15",
        "medical_record_number": f"UPD-{uuid.uuid4().hex[:12]}"
    }

    # Create patient
    create_response = client.post(
        "/patients",
        json=patient_data,
        headers=headers
    )

    assert create_response.status_code == 201

    patient_id = create_response.get_json()["id"]

    # Update patient's last name
    updated_data = {
        **patient_data,
        "last_name": "Updated"
    }

    update_response = client.put(
        f"/patients/{patient_id}",
        json=updated_data,
        headers=headers
    )

    assert update_response.status_code == 200

    # Verify audit record
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="Patient",
            entity_id=patient_id
        ).order_by(AuditLog.id.desc()).first()

        assert audit is not None
        assert audit.actor_username == "test_technician"
        assert audit.created_at is not None

        patient = db.session.get(Patient, patient_id)

        assert audit.laboratory_id == patient.laboratory_id
        assert audit.old_values["changed_fields"] == ["last_name"]
        assert audit.new_values["changed_fields"] == ["last_name"]

        # Confirm the database was updated
        assert patient.last_name == "Updated"

def test_patient_deletion_records_audit_log():
    client = app.test_client()
    headers = get_admin_auth_headers()

    patient_data = {
        "first_name": "Audit",
        "last_name": "Deletion",
        "date_of_birth": "1990-01-15",
        "medical_record_number": f"DEL-{uuid.uuid4().hex[:12]}"
    }

    # Create patient
    create_response = client.post(
        "/patients",
        json=patient_data,
        headers=headers
    )

    assert create_response.status_code == 201

    patient_id = create_response.get_json()["id"]

    # Delete patient
    delete_response = client.delete(
        f"/patients/{patient_id}",
        headers=headers
    )

    assert delete_response.status_code == 200

    # Verify audit record
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="DELETE",
            entity_type="Patient",
            entity_id=patient_id
        ).first()

        assert audit is not None
        assert audit.actor_username == "test_lab_admin"
        assert audit.created_at is not None

        assert audit.laboratory_id is not None
        assert audit.old_values["laboratory_id"] == audit.laboratory_id

        # Confirm patient was deleted
        patient = db.session.get(Patient, patient_id)
        assert patient is None

def test_order_creation_records_audit_log():
    client = app.test_client()
    headers = get_auth_headers()

    # Create a patient
    patient_data = {
        "first_name": "Order",
        "last_name": "Audit",
        "date_of_birth": "1990-01-15",
        "medical_record_number": f"ORD-AUD-{uuid.uuid4().hex[:12]}"
    }

    patient_response = client.post(
        "/patients",
        json=patient_data,
        headers=headers
    )

    assert patient_response.status_code == 201
    patient_id = patient_response.get_json()["id"]

    # Create an order
    order_response = client.post(
        "/orders",
        json={
            "order_number": f"ORD-{uuid.uuid4().hex[:12]}",
            "patient_id": patient_id,
            "status": "PENDING"
        },
        headers=headers
    )

    assert order_response.status_code == 201
    order_id = order_response.get_json()["id"]

    # Verify audit event
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Order",
            entity_id=order_id
        ).first()

        assert audit is not None
        assert audit.actor_username == "test_technician"
        assert audit.created_at is not None

        order = db.session.get(Order, order_id)
        patient = db.session.get(Patient, patient_id)

        assert audit.laboratory_id == patient.laboratory_id
        assert audit.new_values["patient_id"] == patient_id
        assert audit.new_values["status"] == "PENDING"
        assert audit.new_values["laboratory_id"] == patient.laboratory_id

def test_farm_creation_records_audit_log():
    client = app.test_client()
    headers = get_auth_headers()

    farm_name = f"Audit Farm {uuid.uuid4().hex[:12]}"

    # Create farm through the API
    response = client.post(
        "/farms",
        json={
            "name": farm_name,
            "location": "Massachusetts"
        },
        headers=headers
    )

    assert response.status_code == 201

    farm_id = response.get_json()["farm"]["id"]

    # Verify the audit record
    with app.app_context():
        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Farm",
            entity_id=farm_id
        ).first()

        assert audit is not None

        # Verify employee
        assert audit.actor_username == "test_technician"

        # Verify laboratory
        farm = db.session.get(Farm, farm_id)

        assert farm is not None
        assert audit.laboratory_id == farm.laboratory_id

        # Verify recorded information
        assert audit.new_values["name"] == farm_name
        assert audit.new_values["laboratory_id"] == farm.laboratory_id
        assert audit.new_values["is_active"] is True

        # Verify timestamp
        assert audit.created_at is not None

def test_farm_update_records_audit_log():
    client = app.test_client()

    # Create a veterinary laboratory and technician
    with app.app_context():
        lab = Laboratory(
            name=f"Farm Update Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"farm_audit_{uuid.uuid4().hex[:12]}",
            email=f"farm_audit_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        farm = Farm(
            name=f"Original Farm {uuid.uuid4().hex[:12]}",
            location="Boston",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.commit()

        farm_id = farm.id
        technician_id = technician.id
        technician_username = technician.username
        laboratory_id = lab.id

        token = create_access_token(
            identity=str(technician_id)
        )

    # Update the farm through the API
    response = client.patch(
        f"/farms/{farm_id}",
        json={
            "location": "Worcester"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    # Verify the farm and audit record
    with app.app_context():
        updated_farm = db.session.get(Farm, farm_id)

        assert updated_farm is not None
        assert updated_farm.location == "Worcester"

        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="Farm",
            entity_id=farm_id
        ).first()

        assert audit is not None

        # Verify employee identity
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify laboratory isolation
        assert audit.laboratory_id == laboratory_id

        # Verify previous and new values
        assert audit.old_values == {
            "location": "Boston"
        }

        assert audit.new_values == {
            "location": "Worcester"
        }

        # Verify timestamp
        assert audit.created_at is not None

def test_unchanged_farm_update_does_not_create_audit_log():
    client = app.test_client()

    with app.app_context():
        lab = Laboratory(
            name=f"No Change Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"nochange_{uuid.uuid4().hex[:12]}",
            email=f"nochange_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        farm = Farm(
            name=f"Unchanged Farm {uuid.uuid4().hex[:12]}",
            location="Boston",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.commit()

        farm_id = farm.id
        token = create_access_token(
            identity=str(technician.id)
        )

    # Submit the same location without changing anything
    response = client.patch(
        f"/farms/{farm_id}",
        json={"location": "Boston"},
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    # Verify no UPDATE audit event was created
    with app.app_context():
        audits = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="Farm",
            entity_id=farm_id
        ).all()

        assert len(audits) == 0

        updated_farm = db.session.get(Farm, farm_id)
        assert updated_farm.location == "Boston"

def test_flock_creation_records_audit_log():
    client = app.test_client()

    # Create a veterinary laboratory and technician
    with app.app_context():
        lab = Laboratory(
            name=f"Flock Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"flock_audit_{uuid.uuid4().hex[:12]}",
            email=f"flock_audit_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        farm = Farm(
            name=f"Flock Test Farm {uuid.uuid4().hex[:12]}",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.commit()

        farm_id = farm.id
        laboratory_id = lab.id
        technician_id = technician.id
        technician_username = technician.username

        token = create_access_token(
            identity=str(technician_id)
        )

    # Create flock through the API
    response = client.post(
        "/flocks",
        json={
            "farm_id": farm_id,
            "flock_number": f"FLK-{uuid.uuid4().hex[:12]}",
            "species": "Chicken",
            "population": 5000,
            "house": "House A"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 201

    flock_id = response.get_json()["flock"]["id"]

    # Verify the audit record
    with app.app_context():
        flock = db.session.get(Flock, flock_id)

        assert flock is not None
        assert flock.farm_id == farm_id
        assert flock.laboratory_id == laboratory_id

        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Flock",
            entity_id=flock_id
        ).first()

        assert audit is not None

        # Verify employee identity
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify laboratory
        assert audit.laboratory_id == laboratory_id

        # Verify flock information
        assert audit.new_values["farm_id"] == farm_id
        assert audit.new_values["laboratory_id"] == laboratory_id
        assert audit.new_values["flock_number"] == flock.flock_number
        assert audit.new_values["species"] == "Chicken"
        assert audit.new_values["population"] == 5000
        assert audit.new_values["house"] == "House A"

        # Verify timestamp
        assert audit.created_at is not None

def test_flock_update_records_audit_log():
    client = app.test_client()

    # Create a veterinary laboratory and technician
    with app.app_context():
        lab = Laboratory(
            name=f"Flock Update Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"flock_update_{uuid.uuid4().hex[:12]}",
            email=f"flock_update_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        farm = Farm(
            name=f"Update Test Farm {uuid.uuid4().hex[:12]}",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.flush()

        flock = Flock(
            farm_id=farm.id,
            laboratory_id=lab.id,
            flock_number=f"FLK-{uuid.uuid4().hex[:12]}",
            species="Chicken",
            population=5000,
            house="House A"
        )
        db.session.add(flock)
        db.session.commit()

        flock_id = flock.id
        technician_id = technician.id
        technician_username = technician.username
        laboratory_id = lab.id

        token = create_access_token(
            identity=str(technician_id)
        )

    # Update the flock through the API
    response = client.patch(
        f"/flocks/{flock_id}",
        json={
            "population": 4800,
            "house": "House B"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    # Verify the flock and audit record
    with app.app_context():
        updated_flock = db.session.get(Flock, flock_id)

        assert updated_flock is not None
        assert updated_flock.population == 4800
        assert updated_flock.house == "House B"

        audit = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="Flock",
            entity_id=flock_id
        ).first()

        assert audit is not None

        # Verify employee identity
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify laboratory
        assert audit.laboratory_id == laboratory_id

        # Verify previous values
        assert audit.old_values == {
            "population": 5000,
            "house": "House A"
        }

        # Verify new values
        assert audit.new_values == {
            "population": 4800,
            "house": "House B"
        }

        # Verify timestamp
        assert audit.created_at is not None

def test_unchanged_flock_update_does_not_create_audit_log():
    client = app.test_client()

    with app.app_context():
        lab = Laboratory(
            name=f"Unchanged Flock Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"flock_nochange_{uuid.uuid4().hex[:12]}",
            email=f"flock_nochange_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        farm = Farm(
            name=f"No Change Farm {uuid.uuid4().hex[:12]}",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.flush()

        flock = Flock(
            farm_id=farm.id,
            laboratory_id=lab.id,
            flock_number=f"FLK-{uuid.uuid4().hex[:12]}",
            species="Chicken",
            population=5000,
            house="House A"
        )
        db.session.add(flock)
        db.session.commit()

        flock_id = flock.id

        token = create_access_token(
            identity=str(technician.id)
        )

    # Submit unchanged information
    response = client.patch(
        f"/flocks/{flock_id}",
        json={
            "population": 5000,
            "house": "House A"
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 200

    # Verify no UPDATE audit record was created
    with app.app_context():
        audits = AuditLog.query.filter_by(
            action="UPDATE",
            entity_type="Flock",
            entity_id=flock_id
        ).all()

        assert len(audits) == 0

        updated_flock = db.session.get(Flock, flock_id)

        assert updated_flock is not None
        assert updated_flock.population == 5000
        assert updated_flock.house == "House A"

def test_registration_creation_records_audit_log():
    client = app.test_client()

    # Create a veterinary laboratory and technician
    with app.app_context():
        lab = Laboratory(
            name=f"Registration Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        technician = User(
            username=f"reg_audit_{uuid.uuid4().hex[:12]}",
            email=f"reg_audit_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")

        db.session.add(technician)
        db.session.commit()

        laboratory_id = lab.id
        technician_id = technician.id
        technician_username = technician.username

        token = create_access_token(
            identity=str(technician_id)
        )

    # Create registration through the API
    response = client.post(
        "/registrations",
        json={},
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 201

    registration_data = response.get_json()["registration"]
    registration_id = registration_data["id"]

    # Verify registration and audit record
    with app.app_context():
        registration = db.session.get(
            Registration,
            registration_id
        )

        assert registration is not None
        assert registration.laboratory_id == laboratory_id
        assert registration.registered_by == technician_id
        assert registration.status == "PENDING"

        audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Registration",
            entity_id=registration_id
        ).first()

        assert audit is not None

        # Verify employee identity
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify laboratory
        assert audit.laboratory_id == laboratory_id

        # Verify registration information
        assert audit.new_values == {
            "registration_number": registration.registration_number,
            "laboratory_id": laboratory_id,
            "registration_type": "veterinary",
            "status": "PENDING"
        }

        # Verify timestamp
        assert audit.created_at is not None

def test_complete_registration_records_audit_log():
    client = app.test_client()

    with app.app_context():
        # Create veterinary laboratory
        lab = Laboratory(
            name=f"Complete Registration Audit Lab {uuid.uuid4()}",
            lab_type="veterinary"
        )
        db.session.add(lab)
        db.session.flush()

        # Create technician
        technician = User(
            username=f"complete_audit_{uuid.uuid4().hex[:12]}",
            email=f"complete_audit_{uuid.uuid4().hex}@example.com",
            role="technician",
            laboratory_id=lab.id,
            is_active=True
        )
        technician.set_password("TestPassword123!")
        db.session.add(technician)

        # Create farm
        farm = Farm(
            name=f"Complete Audit Farm {uuid.uuid4().hex[:12]}",
            laboratory_id=lab.id,
            is_active=True
        )
        db.session.add(farm)
        db.session.flush()

        # Create flock
        flock = Flock(
            farm_id=farm.id,
            laboratory_id=lab.id,
            flock_number=f"FLK-{uuid.uuid4().hex[:12]}",
            species="Chicken",
            population=5000,
            house="House A"
        )
        db.session.add(flock)
        db.session.commit()

        laboratory_id = lab.id
        farm_id = farm.id
        flock_id = flock.id
        technician_id = technician.id
        technician_username = technician.username

        token = create_access_token(
            identity=str(technician_id)
        )

    # Create complete registration
    response = client.post(
        "/registrations/complete",
        json={
            "farm_id": farm_id,
            "flock_id": flock_id,
            "samples": [
                {
                    "sample_type": "Swab",
                    "tests": [
                        {
                            "test_code": "AI-PCR",
                            "test_name": "Avian Influenza PCR"
                        }
                    ]
                }
            ]
        },
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 201

    response_data = response.get_json()

    assert response_data["total_samples"] == 1
    assert response_data["total_tests"] == 1

    registration_id = response_data["registration"]["id"]

    # Verify registration and audit record
    with app.app_context():
        registration = db.session.get(
            Registration,
            registration_id
        )

        assert registration is not None
        assert registration.laboratory_id == laboratory_id
        assert registration.farm_id == farm_id
        assert registration.flock_id == flock_id
        assert registration.status == "PENDING"

        audits = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Registration",
            entity_id=registration_id,
            laboratory_id=laboratory_id
        ).all()

        # Exactly one registration creation audit event
        assert len(audits) == 1

        audit = audits[0]

        # Verify employee
        assert audit.actor_id == str(technician_id)
        assert audit.actor_username == technician_username

        # Verify registration information
        assert audit.new_values == {
            "registration_number": registration.registration_number,
            "laboratory_id": laboratory_id,
            "registration_type": "veterinary",
            "farm_id": farm_id,
            "flock_id": flock_id,
            "status": "PENDING",
            "total_samples": 1,
            "total_tests": 1
        }

        assert audit.created_at is not None

        # Verify the sample also has an audit event
        sample_id = response_data["samples"][0]["id"]

        sample_audit = AuditLog.query.filter_by(
            action="CREATE",
            entity_type="Sample",
            entity_id=sample_id,
            laboratory_id=laboratory_id
        ).first()

        assert sample_audit is not None
        assert sample_audit.actor_id == str(technician_id)

def test_sample_details_show_employee_tracking():
    client = app.test_client()
    headers = get_auth_headers()

    # Create an order in the authenticated employee's laboratory
    order_id = create_test_order_for_authenticated_lab(headers)

    # Create a sample
    response = client.post(
        "/samples",
        json={
            "sample_number": f"TRACKING-{uuid.uuid4()}",
            "order_id": order_id,
            "sample_type": "Tracheal swab",
            "status": "RECEIVED"
        },
        headers=headers
    )

    assert response.status_code == 201
    sample_id = response.get_json()["id"]

    # Verify initial audit history
    with app.app_context():
        initial_audits = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=sample_id
        ).count()

        assert initial_audits == 1

    # Retrieve sample details
    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    # Verify who registered the sample
    assert data["received_by"] == "test_technician"
    assert data["received_at"] is not None

    # No actual update has occurred
    assert data["last_updated_by"] is None
    assert data["last_updated_at"] is None

    # Verify viewing the sample did not create an audit event
    with app.app_context():
        audits_after_view = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=sample_id
        ).count()

        assert audits_after_view == initial_audits

    # Perform an actual status change
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "PROCESSING"},
        headers=headers
    )

    assert response.status_code == 200

    # Retrieve updated sample details
    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["status"] == "PROCESSING"

    # Original employee information remains unchanged
    assert data["received_by"] == "test_technician"
    assert data["received_at"] is not None

    # Last update now identifies the employee
    assert data["last_updated_by"] == "test_technician"
    assert data["last_updated_at"] is not None

    # Verify exactly one update audit event was created
    with app.app_context():
        update_audits = AuditLog.query.filter_by(
            action="UPDATE_STATUS",
            entity_type="Sample",
            entity_id=sample_id
        ).all()

        assert len(update_audits) == 1
        assert update_audits[0].old_values["status"] == "RECEIVED"
        assert update_audits[0].new_values["status"] == "PROCESSING"

    # Attempt to submit the same status again
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "PROCESSING"},
        headers=headers
    )

    assert response.status_code == 400

    # An unchanged status must not create another audit event
    with app.app_context():
        update_count = AuditLog.query.filter_by(
            action="UPDATE_STATUS",
            entity_type="Sample",
            entity_id=sample_id
        ).count()

        assert update_count == 1

def test_sample_activity_timeline():


    client = app.test_client()
    headers = get_auth_headers()

    # Create an order in the authenticated laboratory
    order_id = create_test_order_for_authenticated_lab(headers)

    # Create a sample
    response = client.post(
        "/samples",
        json={
            "sample_number": f"ACTIVITY-{uuid.uuid4()}",
            "order_id": order_id,
            "sample_type": "Tracheal swab",
            "status": "RECEIVED"
        },
        headers=headers
    )

    assert response.status_code == 201
    sample_id = response.get_json()["id"]

    # Check initial activity
    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    activity = response.get_json()["activity"]

    assert len(activity) == 1
    assert activity[0]["employee"] == "test_technician"
    assert activity[0]["activity"] == "Sample registered"
    assert activity[0]["timestamp"] is not None

    # Move sample to PROCESSING
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "PROCESSING"},
        headers=headers
    )

    assert response.status_code == 200

    # Move sample to TESTING
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "TESTING"},
        headers=headers
    )

    assert response.status_code == 200

    # Retrieve updated timeline
    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    activity = response.get_json()["activity"]

    assert len(activity) == 3

    assert [event["activity"] for event in activity] == [
        "Sample registered",
        "Processing started",
        "Testing started"
    ]

    assert all(
        event["employee"] == "test_technician"
        for event in activity
    )

    # Viewing the timeline must not create audit records
    with app.app_context():
        audit_count = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=sample_id
        ).count()

    response = client.get(
        f"/samples/{sample_id}",
        headers=headers
    )

    assert response.status_code == 200

    with app.app_context():
        new_audit_count = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=sample_id
        ).count()

    assert new_audit_count == audit_count

    # Submitting the same status must not create an update
    response = client.patch(
        f"/samples/{sample_id}/status",
        json={"status": "TESTING"},
        headers=headers
    )

    assert response.status_code == 400

    with app.app_context():
        final_audit_count = AuditLog.query.filter_by(
            entity_type="Sample",
            entity_id=sample_id
        ).count()

    assert final_audit_count == audit_count

def test_admin_can_view_laboratory_audit_logs():
    client = app.test_client()
    headers = get_admin_auth_headers()

    response = client.get(
        "/admin/audit-logs",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "laboratory_id" in data
    assert "audit_logs" in data
    assert "pagination" in data

    assert isinstance(data["audit_logs"], list)

    assert data["pagination"]["page"] == 1
    assert data["pagination"]["per_page"] == 25

    # Every returned audit event must belong to this laboratory
    with app.app_context():
        for log in data["audit_logs"]:
            audit = db.session.get(AuditLog, log["id"])

            assert audit is not None
            assert audit.laboratory_id == data["laboratory_id"]

def test_non_admin_cannot_view_laboratory_audit_logs():
    client = app.test_client()

    # Authenticate as a technician
    headers = get_auth_headers()

    response = client.get(
        "/admin/audit-logs",
        headers=headers
    )

    # Technicians must not access centralized audit history
    assert response.status_code == 403

def test_admin_audit_logs_are_isolated_by_laboratory():
    client = app.test_client()

    with app.app_context():
        # Create two independent laboratories
        lab_a = Laboratory(
            name=f"Audit Lab A {uuid.uuid4()}",
            lab_type="veterinary"
        )

        lab_b = Laboratory(
            name=f"Audit Lab B {uuid.uuid4()}",
            lab_type="veterinary"
        )

        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        # Create an administrator assigned to Laboratory A
        admin_a = User(
            username=f"admin_{uuid.uuid4().hex[:12]}",
            email=f"admin_{uuid.uuid4().hex}@example.com",
            role="admin",
            laboratory_id=lab_a.id,
            is_active=True
        )

        admin_a.set_password("TestPassword123!")
        db.session.add(admin_a)
        db.session.flush()

        # Create audit records belonging to each laboratory
        audit_a = AuditLog(
            action="CREATE",
            entity_type="Sample",
            entity_id=100001,
            actor_id=str(admin_a.id),
            actor_username=admin_a.username,
            laboratory_id=lab_a.id,
            new_values={"sample_number": "LAB-A-SAMPLE"}
        )

        audit_b = AuditLog(
            action="CREATE",
            entity_type="Sample",
            entity_id=200002,
            actor_id="system",
            actor_username="System",
            laboratory_id=lab_b.id,
            new_values={"sample_number": "LAB-B-SAMPLE"}
        )

        db.session.add_all([audit_a, audit_b])
        db.session.commit()

        lab_a_id = lab_a.id
        audit_a_id = audit_a.id
        audit_b_id = audit_b.id
        admin_a_id = admin_a.id

    # Authenticate as Laboratory A's administrator
    with app.app_context():
        token = create_access_token(identity=str(admin_a_id))

    headers = {
        "Authorization": f"Bearer {token}"
    }

    # Request Laboratory A's audit history
    response = client.get(
        "/admin/audit-logs?per_page=100",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["laboratory_id"] == lab_a_id

    returned_ids = {
        log["id"] for log in data["audit_logs"]
    }

    # Administrator A can see Laboratory A's record
    assert audit_a_id in returned_ids

    # Administrator A cannot see Laboratory B's record
    assert audit_b_id not in returned_ids

    # Verify the endpoint did not create additional audit records
    with app.app_context():
        assert db.session.get(AuditLog, audit_a_id) is not None
        assert db.session.get(AuditLog, audit_b_id) is not None

def test_admin_audit_logs_pagination():
    client = app.test_client()
    headers = get_admin_auth_headers()

    # Retrieve the first page
    response = client.get(
        "/admin/audit-logs?page=1&per_page=2",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["pagination"]["page"] == 1
    assert data["pagination"]["per_page"] == 2
    assert len(data["audit_logs"]) <= 2

    total = data["pagination"]["total"]

    assert data["pagination"]["pages"] == (total + 1) // 2

    # Retrieve the second page
    response = client.get(
        "/admin/audit-logs?page=2&per_page=2",
        headers=headers
    )

    assert response.status_code == 200

    second_page = response.get_json()

    assert second_page["pagination"]["page"] == 2
    assert len(second_page["audit_logs"]) <= 2

    # Records must not be duplicated between pages
    first_ids = {
        log["id"] for log in data["audit_logs"]
    }

    second_ids = {
        log["id"] for log in second_page["audit_logs"]
    }

    assert first_ids.isdisjoint(second_ids)

    # Reject invalid pagination values
    for query in [
        "?page=0",
        "?page=-1",
        "?per_page=0",
        "?per_page=101",
        "?page=invalid",
    ]:
        response = client.get(
            f"/admin/audit-logs{query}",
            headers=headers
        )

        assert response.status_code == 400

def test_admin_audit_logs_action_filter():
    client = app.test_client()
    headers = get_admin_auth_headers()

    # Request only CREATE actions
    response = client.get(
        "/admin/audit-logs?action=CREATE&per_page=100",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert "audit_logs" in data
    assert "pagination" in data

    # Every returned record must have the CREATE action
    for log in data["audit_logs"]:
        assert log["action"] == "CREATE"

    # Verify case-insensitive filtering
    response = client.get(
        "/admin/audit-logs?action=create&per_page=100",
        headers=headers
    )

    assert response.status_code == 200

    lowercase_data = response.get_json()

    for log in lowercase_data["audit_logs"]:
        assert log["action"] == "CREATE"

    # Both requests should return the same total
    assert (
        data["pagination"]["total"]
        == lowercase_data["pagination"]["total"]
    )

def test_admin_audit_logs_employee_filter():
    client = app.test_client()
    headers = get_admin_auth_headers()
    employee_username = f"audit_employee_{uuid.uuid4().hex[:12]}"

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        employee = User(
            username=employee_username,
            email=f"{employee_username}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )
        employee.set_password("TestPassword123!")
        db.session.add(employee)
        db.session.flush()

        matching_log = AuditLog(
            action="CREATE",
            entity_type="Patient",
            entity_id=uuid.uuid4().int % 1000000,
            actor_id=str(employee.id),
            actor_username=employee.username,
            laboratory_id=admin.laboratory_id
        )
        other_log = AuditLog(
            action="CREATE",
            entity_type="Patient",
            entity_id=uuid.uuid4().int % 1000000,
            actor_id=str(admin.id),
            actor_username=admin.username,
            laboratory_id=admin.laboratory_id
        )
        db.session.add_all([matching_log, other_log])
        db.session.commit()
        matching_log_id = matching_log.id

    response = client.get(
        f"/admin/audit-logs?employee={employee_username}&per_page=100",
        headers=headers
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["pagination"]["total"] == 1
    assert [log["id"] for log in data["audit_logs"]] == [matching_log_id]
    assert data["audit_logs"][0]["actor_username"] == employee_username

def test_admin_audit_logs_combined_action_and_employee_filters():
    client = app.test_client()
    headers = get_admin_auth_headers()
    employee_username = f"audit_filter_employee_{uuid.uuid4().hex[:12]}"

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()

        employee = User(
            username=employee_username,
            email=f"{employee_username}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=admin.laboratory_id
        )
        employee.set_password("TestPassword123!")
        db.session.add(employee)
        db.session.flush()

        create_log = AuditLog(
            action="CREATE",
            entity_type="Sample",
            entity_id=uuid.uuid4().int % 1000000,
            actor_id=str(employee.id),
            actor_username=employee.username,
            laboratory_id=admin.laboratory_id
        )
        update_log = AuditLog(
            action="UPDATE",
            entity_type="Sample",
            entity_id=uuid.uuid4().int % 1000000,
            actor_id=str(employee.id),
            actor_username=employee.username,
            laboratory_id=admin.laboratory_id
        )
        db.session.add_all([create_log, update_log])
        db.session.commit()
        create_log_id = create_log.id

    response = client.get(
        f"/admin/audit-logs?action=CREATE&employee={employee_username}",
        headers=headers
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["pagination"]["total"] == 1
    assert [log["id"] for log in data["audit_logs"]] == [create_log_id]
    assert data["audit_logs"][0]["action"] == "CREATE"
    assert data["audit_logs"][0]["actor_username"] == employee_username

def test_admin_audit_logs_employee_filter_preserves_lab_isolation():
    client = app.test_client()
    headers = get_admin_auth_headers()
    employee_username = f"other_lab_employee_{uuid.uuid4().hex[:12]}"

    with app.app_context():
        admin = User.query.filter_by(
            username="test_lab_admin"
        ).first()
        other_lab = Laboratory(
            name=f"Employee Filter Lab {uuid.uuid4().hex[:12]}",
            lab_type="clinical",
            is_active=True
        )
        db.session.add(other_lab)
        db.session.flush()

        foreign_log = AuditLog(
            action="CREATE",
            entity_type="Patient",
            entity_id=uuid.uuid4().int % 1000000,
            actor_id="foreign-actor",
            actor_username=employee_username,
            laboratory_id=other_lab.id
        )
        db.session.add(foreign_log)
        db.session.commit()
        foreign_log_id = foreign_log.id

    response = client.get(
        f"/admin/audit-logs?employee={employee_username}&per_page=100",
        headers=headers
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["pagination"]["total"] == 0
    assert all(
        log["id"] != foreign_log_id
        for log in data["audit_logs"]
    )

def test_registration_sample_supports_test_and_result_workflow():
    client = app.test_client()
    headers = get_auth_headers()

    sample_number = f"VET-{uuid.uuid4().hex[:12]}"
    with app.app_context():
        technician = User.query.filter_by(
            username="test_technician"
        ).first()
        laboratory = db.session.get(Laboratory, technician.laboratory_id)

        reviewer = User(
            username=f"reviewer_{uuid.uuid4().hex[:12]}",
            email=f"reviewer_{uuid.uuid4().hex}@example.com",
            role="reviewer",
            is_active=True,
            laboratory_id=laboratory.id
        )
        reviewer.set_password("TestPassword123!")
        db.session.add(reviewer)
        db.session.commit()
        reviewer_headers = {
            "Authorization": (
                f"Bearer {create_access_token(identity=str(reviewer.id))}"
            )
        }

    registration_response = client.post(
        "/registrations/complete",
        headers=headers,
        json={
            "samples": [
                {
                    "sample_number": sample_number,
                    "sample_type": "Tracheal Swab",
                    "tests": []
                }
            ]
        }
    )
    assert registration_response.status_code == 201
    registration_data = registration_response.get_json()
    registration_number = registration_data["registration"]["registration_number"]
    sample_id = registration_data["samples"][0]["id"]

    test_response = client.post(
        "/tests",
        headers=headers,
        json={
            "sample_id": sample_id,
            "test_code": "AIV-PCR",
            "test_name": "Avian Influenza PCR"
        }
    )
    assert test_response.status_code == 201
    test_id = test_response.get_json()["id"]

    listed_tests = client.get("/tests", headers=headers)
    assert listed_tests.status_code == 200
    listed_test = next(
        item for item in listed_tests.get_json()
        if item["id"] == test_id
    )
    assert listed_test["registration_number"] == registration_number
    assert listed_test["order_number"] is None

    sample_tests = client.get(
        f"/samples/{sample_id}/tests",
        headers=headers
    )
    assert sample_tests.status_code == 200
    assert sample_tests.get_json()["registration_number"] == registration_number
    assert sample_tests.get_json()["tests"][0]["id"] == test_id

    unreviewed_final = client.post(
        "/results",
        headers=headers,
        json={
            "test_id": test_id,
            "result_value": "Positive",
            "status": "FINAL"
        }
    )
    assert unreviewed_final.status_code == 400

    for next_status in ("IN_PROGRESS", "COMPLETED"):
        status_response = client.patch(
            f"/tests/{test_id}/status",
            headers=headers,
            json={"status": next_status}
        )
        assert status_response.status_code == 200

    result_response = client.post(
        "/results",
        headers=headers,
        json={
            "test_id": test_id,
            "result_value": "Positive",
            "status": "PRELIMINARY"
        }
    )
    assert result_response.status_code == 201
    result_id = result_response.get_json()["id"]

    quantitative_test = client.post(
        "/tests",
        headers=headers,
        json={
            "sample_id": sample_id,
            "test_code": "PCR-CT",
            "test_name": "PCR Cycle Threshold"
        }
    )
    assert quantitative_test.status_code == 201
    quantitative_result = client.post(
        "/results",
        headers=headers,
        json={
            "test_id": quantitative_test.get_json()["id"],
            "result_value": 23.5,
            "unit": "cycles",
            "reference_range": "Validated laboratory range"
        }
    )
    assert quantitative_result.status_code == 201
    assert quantitative_result.get_json()["result_value"] == "23.5"

    listed_results = client.get("/results", headers=headers)
    assert listed_results.status_code == 200
    listed_result = next(
        item for item in listed_results.get_json()
        if item["id"] == result_id
    )
    assert listed_result["registration_number"] == registration_number
    assert listed_result["order_number"] is None
    assert listed_result["sample_number"] == sample_number

    submitted = client.post(
        f"/results/{result_id}/submit",
        headers=headers
    )
    assert submitted.status_code == 200
    approved = client.patch(
        f"/results/{result_id}/status",
        headers=reviewer_headers,
        json={"status": "APPROVED"}
    )
    assert approved.status_code == 200
    reviewer_response = client.patch(
        f"/results/{result_id}/status",
        headers=reviewer_headers,
        json={"status": "RELEASED"}
    )
    assert reviewer_response.status_code == 200

    result_audit = client.get(
        f"/results/{result_id}/audit",
        headers=reviewer_headers
    )
    assert result_audit.status_code == 200
    assert [
        log["action"]
        for log in result_audit.get_json()["audit_logs"]
    ] == ["CREATE", "STATUS_CHANGE", "STATUS_CHANGE", "STATUS_CHANGE"]

    with app.app_context():
        test_logs = AuditLog.query.filter_by(
            entity_type="Test",
            entity_id=test_id
        ).order_by(AuditLog.id.asc()).all()
        assert [log.action for log in test_logs] == [
            "CREATE",
            "STATUS_CHANGE",
            "STATUS_CHANGE"
        ]

def test_registration_test_and_result_endpoints_preserve_lab_isolation():
    client = app.test_client()

    with app.app_context():
        lab_a = Laboratory(
            name=f"Lab A {uuid.uuid4().hex[:12]}",
            lab_type="veterinary",
            is_active=True
        )
        lab_b = Laboratory(
            name=f"Lab B {uuid.uuid4().hex[:12]}",
            lab_type="environmental",
            is_active=True
        )
        db.session.add_all([lab_a, lab_b])
        db.session.flush()

        technician_a = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=lab_a.id
        )
        reviewer_a = User(
            username=f"reviewer_{uuid.uuid4().hex[:12]}",
            email=f"reviewer_{uuid.uuid4().hex}@example.com",
            role="reviewer",
            is_active=True,
            laboratory_id=lab_a.id
        )
        technician_b = User(
            username=f"tech_{uuid.uuid4().hex[:12]}",
            email=f"tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=lab_b.id
        )
        for user in (technician_a, reviewer_a, technician_b):
            user.set_password("TestPassword123!")
        db.session.add_all([technician_a, reviewer_a, technician_b])
        db.session.flush()

        registration_b = Registration(
            registration_number=f"ENV-{uuid.uuid4().hex.upper()}",
            laboratory_id=lab_b.id,
            registered_by=technician_b.id,
            registration_type="environmental",
            status="PENDING"
        )
        db.session.add(registration_b)
        db.session.flush()

        sample_b = Sample(
            sample_number=f"WATER-{uuid.uuid4().hex[:12]}",
            registration_id=registration_b.id,
            sample_type="Water",
            status="RECEIVED"
        )
        db.session.add(sample_b)
        db.session.flush()

        test_b = Test(
            test_code="WATER-PH",
            test_name="Water pH",
            sample_id=sample_b.id,
            status="ORDERED"
        )
        db.session.add(test_b)
        db.session.flush()

        result_b = Result(
            test_id=test_b.id,
            result_value="7.2",
            unit="pH",
            reference_range="6.5-8.5",
            status="PRELIMINARY"
        )
        db.session.add(result_b)
        db.session.commit()

        sample_b_id = sample_b.id
        test_b_id = test_b.id
        result_b_id = result_b.id
        technician_headers = {
            "Authorization": (
                f"Bearer {create_access_token(identity=str(technician_a.id))}"
            )
        }
        reviewer_headers = {
            "Authorization": (
                f"Bearer {create_access_token(identity=str(reviewer_a.id))}"
            )
        }

    assert all(
        item["id"] != test_b_id
        for item in client.get(
            "/tests",
            headers=technician_headers
        ).get_json()
    )
    assert client.get(
        f"/tests/{test_b_id}",
        headers=technician_headers
    ).status_code == 404
    assert client.patch(
        f"/tests/{test_b_id}/status",
        headers=technician_headers,
        json={"status": "IN_PROGRESS"}
    ).status_code == 404
    assert client.get(
        f"/samples/{sample_b_id}/tests",
        headers=technician_headers
    ).status_code == 404
    assert client.post(
        "/tests",
        headers=technician_headers,
        json={
            "sample_id": sample_b_id,
            "test_code": "UNAUTHORIZED",
            "test_name": "Unauthorized test"
        }
    ).status_code == 404

    assert all(
        item["id"] != result_b_id
        for item in client.get(
            "/results",
            headers=technician_headers
        ).get_json()
    )
    assert client.get(
        f"/results/{result_b_id}",
        headers=technician_headers
    ).status_code == 404
    assert client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": test_b_id,
            "result_value": "Unauthorized"
        }
    ).status_code == 404
    assert client.patch(
        f"/results/{result_b_id}/status",
        headers=reviewer_headers,
        json={"status": "FINAL"}
    ).status_code == 404
    assert client.get(
        f"/results/{result_b_id}/audit",
        headers=reviewer_headers
    ).status_code == 404

    with app.app_context():
        assert db.session.get(Test, test_b_id).status == "ORDERED"
        assert db.session.get(Result, result_b_id).status == "PRELIMINARY"

def test_registration_context_is_saved_and_supports_lab_specific_data():
    client = app.test_client()
    veterinary_headers = get_auth_headers()
    veterinary_context = {
        "suspected_disease": "Avian influenza",
        "suspected_pathogen": "Influenza A virus",
        "investigation_notes": "Increased mortality in the flock"
    }

    veterinary_response = client.post(
        "/registrations/complete",
        headers=veterinary_headers,
        json={
            "context_data": veterinary_context,
            "samples": [
                {
                    "sample_type": "Tracheal Swab",
                    "tests": []
                }
            ]
        }
    )
    assert veterinary_response.status_code == 201
    veterinary_data = veterinary_response.get_json()
    registration_id = veterinary_data["registration"]["id"]
    sample_id = veterinary_data["samples"][0]["id"]
    assert veterinary_data["registration"]["context_data"] == veterinary_context

    sample_response = client.get(
        f"/samples/{sample_id}",
        headers=veterinary_headers
    )
    assert sample_response.status_code == 200
    assert sample_response.get_json()["context_data"] == veterinary_context

    with app.app_context():
        veterinary_registration = db.session.get(
            Registration,
            registration_id
        )
        assert veterinary_registration.context_data == veterinary_context

        environmental_lab = Laboratory(
            name=f"Environmental Context Lab {uuid.uuid4().hex[:12]}",
            lab_type="environmental",
            is_active=True
        )
        db.session.add(environmental_lab)
        db.session.flush()

        environmental_user = User(
            username=f"env_tech_{uuid.uuid4().hex[:12]}",
            email=f"env_tech_{uuid.uuid4().hex}@example.com",
            role="technician",
            is_active=True,
            laboratory_id=environmental_lab.id
        )
        environmental_user.set_password("TestPassword123!")
        db.session.add(environmental_user)
        db.session.commit()
        environmental_headers = {
            "Authorization": (
                "Bearer "
                f"{create_access_token(identity=str(environmental_user.id))}"
            )
        }

    environmental_context = {
        "sampling_location": "North well",
        "collection_depth_m": 2.5,
        "matrix": "Groundwater"
    }
    environmental_response = client.post(
        "/registrations/complete",
        headers=environmental_headers,
        json={
            "context_data": environmental_context,
            "samples": [
                {
                    "sample_type": "Water",
                    "tests": [
                        {
                            "test_code": "WATER-PH",
                            "test_name": "Water pH"
                        }
                    ]
                }
            ]
        }
    )
    assert environmental_response.status_code == 201
    environmental_data = environmental_response.get_json()
    assert environmental_data["registration"]["context_data"] == environmental_context
    environmental_test_id = environmental_data["samples"][0]["tests"][0]["id"]
    environmental_result = client.post(
        "/results",
        headers=environmental_headers,
        json={
            "test_id": environmental_test_id,
            "result_value": 7.2,
            "unit": "pH"
        }
    )
    assert environmental_result.status_code == 201

def test_registration_context_rejects_non_object_and_oversized_values():
    client = app.test_client()
    headers = get_auth_headers()
    samples = [{"sample_type": "Swab", "tests": []}]

    for context_data in ("not-an-object", ["unexpected"], {"notes": "x" * 8200}):
        response = client.post(
            "/registrations/complete",
            headers=headers,
            json={
                "context_data": context_data,
                "samples": samples
            }
        )
        assert response.status_code == 400
        assert "context_data" in response.get_json()["error"]

def test_test_catalog_is_lab_scoped_and_admin_managed():
    client = app.test_client()
    admin_headers = get_admin_auth_headers()
    technician_headers = get_auth_headers()
    _, other_admin_headers = create_secondary_lab_admin_auth_headers()
    test_code = f"CAT-{uuid.uuid4().hex[:12]}"
    catalog_data = {
        "test_code": test_code,
        "test_name": "Configured assay",
        "category": "Microbiology",
        "result_type": "qualitative",
        "qualitative_values": ["Detected", "Not detected"]
    }

    created = client.post(
        "/catalog/tests",
        headers=admin_headers,
        json=catalog_data
    )
    assert created.status_code == 201
    own_catalog = created.get_json()

    duplicate = client.post(
        "/catalog/tests",
        headers=admin_headers,
        json=catalog_data
    )
    assert duplicate.status_code == 409

    other_created = client.post(
        "/catalog/tests",
        headers=other_admin_headers,
        json=catalog_data
    )
    assert other_created.status_code == 201
    other_catalog = other_created.get_json()

    own_list = client.get("/catalog/tests", headers=technician_headers)
    other_list = client.get("/catalog/tests", headers=other_admin_headers)
    assert own_catalog["id"] in [item["id"] for item in own_list.get_json()]
    assert other_catalog["id"] not in [item["id"] for item in own_list.get_json()]
    assert other_catalog["id"] in [item["id"] for item in other_list.get_json()]

    forbidden_create = client.post(
        "/catalog/tests",
        headers=technician_headers,
        json={
            **catalog_data,
            "test_code": f"TECH-{uuid.uuid4().hex[:10]}"
        }
    )
    assert forbidden_create.status_code == 403

    cross_lab_update = client.patch(
        f"/catalog/tests/{other_catalog['id']}",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert cross_lab_update.status_code == 404

    deactivated = client.patch(
        f"/catalog/tests/{own_catalog['id']}",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert deactivated.get_json()["is_active"] is False

    active_list = client.get("/catalog/tests", headers=technician_headers)
    all_list = client.get(
        "/catalog/tests?include_inactive=true",
        headers=admin_headers
    )
    assert own_catalog["id"] not in [item["id"] for item in active_list.get_json()]
    assert own_catalog["id"] in [item["id"] for item in all_list.get_json()]

    with app.app_context():
        catalog_audits = AuditLog.query.filter_by(
            entity_type="TestCatalog",
            entity_id=own_catalog["id"]
        ).order_by(AuditLog.id).all()
        assert [audit.action for audit in catalog_audits] == ["CREATE", "UPDATE"]
        assert catalog_audits[-1].new_values["is_active"] is False

def test_sample_type_catalog_is_lab_scoped_and_admin_managed():
    client = app.test_client()
    admin_headers = get_admin_auth_headers()
    technician_headers = get_auth_headers()
    _, other_admin_headers = create_secondary_lab_admin_auth_headers()
    sample_type_name = f"Water sample {uuid.uuid4().hex[:8]}"

    created = client.post(
        "/catalog/sample-types",
        headers=admin_headers,
        json={"name": sample_type_name}
    )
    assert created.status_code == 201
    own_type = created.get_json()

    duplicate = client.post(
        "/catalog/sample-types",
        headers=admin_headers,
        json={"name": sample_type_name}
    )
    assert duplicate.status_code == 409

    other_created = client.post(
        "/catalog/sample-types",
        headers=other_admin_headers,
        json={"name": sample_type_name}
    )
    assert other_created.status_code == 201
    other_type = other_created.get_json()

    own_list = client.get("/catalog/sample-types", headers=technician_headers)
    other_list = client.get(
        "/catalog/sample-types",
        headers=other_admin_headers
    )
    assert own_type["id"] in [item["id"] for item in own_list.get_json()]
    assert other_type["id"] not in [item["id"] for item in own_list.get_json()]
    assert other_type["id"] in [item["id"] for item in other_list.get_json()]

    order_id = create_test_order_for_authenticated_lab(technician_headers)
    sample_response = client.post(
        "/samples",
        headers=technician_headers,
        json={
            "sample_number": f"CAT-TYPE-{uuid.uuid4().hex}",
            "sample_type_id": own_type["id"],
            "order_id": order_id
        }
    )
    assert sample_response.status_code == 201
    assert sample_response.get_json()["sample_type"] == own_type["name"]
    assert sample_response.get_json()["sample_type_id"] == own_type["id"]

    foreign_sample_response = client.post(
        "/samples",
        headers=technician_headers,
        json={
            "sample_number": f"FOREIGN-TYPE-{uuid.uuid4().hex}",
            "sample_type_id": other_type["id"],
            "order_id": order_id
        }
    )
    assert foreign_sample_response.status_code == 404

    forbidden_create = client.post(
        "/catalog/sample-types",
        headers=technician_headers,
        json={"name": f"Unauthorized {uuid.uuid4().hex[:8]}"}
    )
    assert forbidden_create.status_code == 403

    cross_lab_update = client.patch(
        f"/catalog/sample-types/{other_type['id']}",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert cross_lab_update.status_code == 404

    deactivated = client.patch(
        f"/catalog/sample-types/{own_type['id']}",
        headers=admin_headers,
        json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert own_type["id"] not in [
        item["id"]
        for item in client.get(
            "/catalog/sample-types",
            headers=technician_headers
        ).get_json()
    ]
    with app.app_context():
        sample_type_audits = AuditLog.query.filter_by(
            entity_type="SampleType",
            entity_id=own_type["id"]
        ).order_by(AuditLog.id).all()
        assert [audit.action for audit in sample_type_audits] == [
            "CREATE",
            "UPDATE"
        ]

def test_catalog_assignments_validate_scope_duplicates_and_results():
    client = app.test_client()
    admin_headers = get_admin_auth_headers()
    technician_headers = get_auth_headers()
    _, other_admin_headers = create_secondary_lab_admin_auth_headers()
    sample_id = create_test_sample_for_lab(client, technician_headers)

    qualitative_catalog = client.post(
        "/catalog/tests",
        headers=admin_headers,
        json={
            "test_code": f"QUAL-{uuid.uuid4().hex[:10]}",
            "test_name": "Qualitative screening",
            "result_type": "qualitative",
            "qualitative_values": ["Positive", "Negative"]
        }
    )
    assert qualitative_catalog.status_code == 201
    qualitative_id = qualitative_catalog.get_json()["id"]

    quantitative_catalog = client.post(
        "/catalog/tests",
        headers=admin_headers,
        json={
            "test_code": f"QUANT-{uuid.uuid4().hex[:10]}",
            "test_name": "Quantitative measurement",
            "result_type": "quantitative",
            "unit": "mg/L",
            "reference_min": 0.1,
            "reference_max": 5
        }
    )
    assert quantitative_catalog.status_code == 201
    quantitative_id = quantitative_catalog.get_json()["id"]

    other_catalog = client.post(
        "/catalog/tests",
        headers=other_admin_headers,
        json={
            "test_code": f"FOREIGN-{uuid.uuid4().hex[:10]}",
            "test_name": "Foreign test",
            "result_type": "qualitative",
            "qualitative_values": ["Present", "Absent"]
        }
    )
    assert other_catalog.status_code == 201

    assignment = client.post(
        "/tests",
        headers=technician_headers,
        json={"sample_id": sample_id, "catalog_id": qualitative_id}
    )
    assert assignment.status_code == 201
    qualitative_test_id = assignment.get_json()["id"]
    assert assignment.get_json()["test_code"] == qualitative_catalog.get_json()["test_code"]

    duplicate_assignment = client.post(
        "/tests",
        headers=technician_headers,
        json={"sample_id": sample_id, "catalog_id": qualitative_id}
    )
    assert duplicate_assignment.status_code == 409
    with app.app_context():
        assignment_audit = AuditLog.query.filter_by(
            entity_type="Test",
            entity_id=qualitative_test_id
        ).first()
        assert assignment_audit.new_values["catalog_id"] == qualitative_id

    foreign_assignment = client.post(
        "/tests",
        headers=technician_headers,
        json={
            "sample_id": sample_id,
            "catalog_id": other_catalog.get_json()["id"]
        }
    )
    assert foreign_assignment.status_code == 404

    invalid_qualitative_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": qualitative_test_id,
            "result_value": "Unconfigured"
        }
    )
    assert invalid_qualitative_result.status_code == 400

    valid_qualitative_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": qualitative_test_id,
            "result_value": "positive"
        }
    )
    assert valid_qualitative_result.status_code == 201
    assert valid_qualitative_result.get_json()["result_value"] == "Positive"

    quantitative_assignment = client.post(
        "/tests",
        headers=technician_headers,
        json={"sample_id": sample_id, "catalog_id": quantitative_id}
    )
    assert quantitative_assignment.status_code == 201
    quantitative_test_id = quantitative_assignment.get_json()["id"]

    invalid_numeric_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": quantitative_test_id,
            "result_value": "not numeric"
        }
    )
    assert invalid_numeric_result.status_code == 400

    invalid_unit_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": quantitative_test_id,
            "result_value": 2.5,
            "unit": "ppm"
        }
    )
    assert invalid_unit_result.status_code == 400

    valid_numeric_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": quantitative_test_id,
            "result_value": 7.2
        }
    )
    assert valid_numeric_result.status_code == 201
    assert valid_numeric_result.get_json()["unit"] == "mg/L"
    assert valid_numeric_result.get_json()["reference_range"] == "0.1 - 5.0"

def test_complete_registration_uses_lab_catalog_ids():
    client = app.test_client()
    admin_headers = get_admin_auth_headers()
    technician_headers = get_auth_headers()
    _, other_admin_headers = create_secondary_lab_admin_auth_headers()

    sample_type_response = client.post(
        "/catalog/sample-types",
        headers=admin_headers,
        json={"name": f"Swab {uuid.uuid4().hex[:8]}"}
    )
    catalog_response = client.post(
        "/catalog/tests",
        headers=admin_headers,
        json={
            "test_code": f"REG-{uuid.uuid4().hex[:10]}",
            "test_name": "Registration catalog test",
            "result_type": "qualitative",
            "qualitative_values": ["Detected", "Not detected"]
        }
    )
    foreign_sample_type = client.post(
        "/catalog/sample-types",
        headers=other_admin_headers,
        json={"name": f"Foreign type {uuid.uuid4().hex[:8]}"}
    )
    foreign_catalog = client.post(
        "/catalog/tests",
        headers=other_admin_headers,
        json={
            "test_code": f"FOREIGN-REG-{uuid.uuid4().hex[:8]}",
            "test_name": "Foreign registration test",
            "result_type": "qualitative",
            "qualitative_values": ["Detected", "Not detected"]
        }
    )
    assert all(
        response.status_code == 201
        for response in (
            sample_type_response,
            catalog_response,
            foreign_sample_type,
            foreign_catalog
        )
    )

    registration = client.post(
        "/registrations/complete",
        headers=technician_headers,
        json={
            "context_data": {"suspected_pathogen": "Example organism"},
            "samples": [
                {
                    "sample_type_id": sample_type_response.get_json()["id"],
                    "tests": [
                        {"catalog_id": catalog_response.get_json()["id"]}
                    ]
                }
            ]
        }
    )
    assert registration.status_code == 201
    sample = registration.get_json()["samples"][0]
    assert sample["sample_type"] == sample_type_response.get_json()["name"]
    assert sample["sample_type_id"] == sample_type_response.get_json()["id"]
    assert sample["tests"][0]["catalog_id"] == catalog_response.get_json()["id"]
    assert sample["tests"][0]["test_code"] == catalog_response.get_json()["test_code"]

    registered_result = client.post(
        "/results",
        headers=technician_headers,
        json={
            "test_id": sample["tests"][0]["id"],
            "result_value": "detected"
        }
    )
    assert registered_result.status_code == 201
    assert registered_result.get_json()["result_value"] == "Detected"

    foreign_type_registration = client.post(
        "/registrations/complete",
        headers=technician_headers,
        json={
            "samples": [
                {
                    "sample_type_id": foreign_sample_type.get_json()["id"],
                    "tests": []
                }
            ]
        }
    )
    assert foreign_type_registration.status_code == 404

    foreign_test_registration = client.post(
        "/registrations/complete",
        headers=technician_headers,
        json={
            "samples": [
                {
                    "sample_type_id": sample_type_response.get_json()["id"],
                    "tests": [
                        {"catalog_id": foreign_catalog.get_json()["id"]}
                    ]
                }
            ]
        }
    )
    assert foreign_test_registration.status_code == 404


def create_interpretation_fixture(result_type="quantitative"):
    suffix = uuid.uuid4().hex
    lab = Laboratory(
        name=f"Interpretation Lab {suffix}",
        lab_type="environmental"
    )
    db.session.add(lab)
    db.session.flush()
    users = {}
    for role in ("admin", "technician", "reviewer"):
        user = User(
            username=f"feature_{role}_{suffix}",
            email=f"feature_{role}_{suffix}@example.com",
            role=role,
            laboratory_id=lab.id,
            is_active=True
        )
        user.set_password(f"FeaturePassword-{role}-123!")
        db.session.add(user)
        users[role] = user
    db.session.flush()
    choices = ["Detected", "Not Detected", "Inconclusive"]
    catalog = TestCatalog(
        laboratory_id=lab.id,
        test_code=f"FEAT-{suffix[:10]}",
        test_name="Configured analysis",
        method="Spectrometry",
        result_type=result_type,
        unit="units" if result_type == "quantitative" else None,
        qualitative_values=choices if result_type == "qualitative" else None,
        qualitative_interpretations=(
            {"Detected": "Positive", "Not Detected": "Negative",
             "Inconclusive": "Inconclusive"}
            if result_type == "qualitative" else None
        ),
        reference_min=2.0 if result_type == "quantitative" else None,
        reference_max=8.0 if result_type == "quantitative" else None,
        critical_min=1.0 if result_type == "quantitative" else None,
        critical_max=9.0 if result_type == "quantitative" else None,
        is_active=True
    )
    db.session.add(catalog)
    db.session.flush()
    registration = Registration(
        registration_number=f"REG-FEATURE-{suffix}",
        laboratory_id=lab.id,
        registered_by=users["technician"].id,
        registration_type="environmental",
        status="PENDING"
    )
    db.session.add(registration)
    db.session.flush()
    sample = Sample(
        sample_number=f"SMP-FEATURE-{suffix}",
        registration_id=registration.id,
        sample_type="Water",
        status="RECEIVED"
    )
    db.session.add(sample)
    db.session.flush()
    test = Test(
        test_code=catalog.test_code,
        test_name=catalog.test_name,
        sample_id=sample.id,
        catalog_id=catalog.id,
        status="ORDERED"
    )
    db.session.add(test)
    db.session.commit()
    tokens = {
        role: {
            "Authorization": "Bearer " + create_access_token(
                identity=str(user.id)
            )
        }
        for role, user in users.items()
    }
    return {
        "laboratory_id": lab.id,
        "catalog_id": catalog.id,
        "test_id": test.id,
        "registration_id": registration.id,
        "headers": tokens
    }


def test_result_interpretation_snapshots_catalog_thresholds():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()

    created = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 0.5}
    )
    assert created.status_code == 201
    payload = created.get_json()
    assert payload["abnormal_flag"] == "LOW"
    assert payload["is_critical"] is True
    assert payload["reference_min"] == 2.0
    assert payload["reference_max"] == 8.0

    changed = client.patch(
        f"/catalog/tests/{fixture['catalog_id']}",
        headers=fixture["headers"]["admin"],
        json={
            "reference_min": 4,
            "reference_max": 10,
            "critical_min": 3,
            "critical_max": 12
        }
    )
    assert changed.status_code == 200
    fetched = client.get(
        f"/results/{payload['id']}",
        headers=fixture["headers"]["technician"]
    )
    assert fetched.status_code == 200
    assert fetched.get_json()["reference_min"] == 2.0
    assert fetched.get_json()["reference_range"] == "2.0 - 8.0"


def test_qualitative_result_uses_configured_interpretation():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture("qualitative")

    response = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": "Detected"}
    )
    assert response.status_code == 201
    assert response.get_json()["interpretation"] == "Positive"
    assert response.get_json()["abnormal_flag"] == "ABNORMAL"


def test_qc_blocks_release_until_required_controls_pass():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()
        original_test = db.session.get(Test, fixture["test_id"])
        original_sample = db.session.get(Sample, original_test.sample_id)
        unrelated_sample = Sample(
            sample_number=f"OTHER-{uuid.uuid4().hex[:12]}",
            registration_id=original_sample.registration_id,
            sample_type=original_sample.sample_type,
            status="RECEIVED"
        )
        db.session.add(unrelated_sample)
        db.session.flush()
        unrelated_test = Test(
            test_code=f"OTHER-{uuid.uuid4().hex[:10]}",
            test_name="Unrelated analysis",
            sample_id=unrelated_sample.id,
            catalog_id=fixture["catalog_id"],
            status="ORDERED"
        )
        db.session.add(unrelated_test)
        db.session.commit()
        unrelated_test_id = unrelated_test.id

    result = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 5}
    ).get_json()
    configuration = client.post(
        "/quality-control/configurations",
        headers=fixture["headers"]["admin"],
        json={
            "catalog_id": fixture["catalog_id"],
            "control_type": "REFERENCE_STANDARD",
            "expected_value": "10",
            "tolerance": 0.2,
            "validity_hours": 1
        }
    )
    assert configuration.status_code == 201
    config_id = configuration.get_json()["id"]
    assert configuration.get_json()["validity_hours"] == 1

    legacy_release = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "FINAL"}
    )
    assert legacy_release.status_code == 400
    assert client.post(
        f"/results/{result['id']}/submit",
        headers=fixture["headers"]["technician"]
    ).status_code == 200
    assert client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    ).status_code == 200

    blocked = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert blocked.status_code == 409

    unrelated_pass = client.post(
        "/quality-control/records",
        headers=fixture["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": unrelated_test_id,
            "observed_value": "10"
        }
    )
    assert unrelated_pass.status_code == 201
    assert unrelated_pass.get_json()["status"] == "PASS"
    unrelated_block = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert unrelated_block.status_code == 409

    failed = client.post(
        "/quality-control/records",
        headers=fixture["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture["test_id"],
            "observed_value": "11"
        }
    )
    assert failed.status_code == 201
    assert failed.get_json()["status"] == "FAIL"
    still_blocked = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert still_blocked.status_code == 409
    with app.app_context():
        failed_record = db.session.get(
            QualityControlRecord, failed.get_json()["id"]
        )
        failed_record.created_at = datetime.now(timezone.utc) - timedelta(hours=3)
        db.session.commit()

    passed = client.post(
        "/quality-control/records",
        headers=fixture["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture["test_id"],
            "observed_value": "10.1"
        }
    )
    assert passed.status_code == 201
    assert passed.get_json()["status"] == "PASS"
    with app.app_context():
        stale_record = db.session.get(
            QualityControlRecord, passed.get_json()["id"]
        )
        stale_record.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.session.commit()
    stale_block = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert stale_block.status_code == 409
    assert stale_block.get_json()["quality_control"][0]["status"] == "STALE"

    fresh_pass = client.post(
        "/quality-control/records",
        headers=fixture["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture["test_id"],
            "observed_value": "10.1"
        }
    )
    assert fresh_pass.status_code == 201
    updated_configuration = client.patch(
        f"/quality-control/configurations/{config_id}",
        headers=fixture["headers"]["admin"],
        json={"expected_value": "9"}
    )
    assert updated_configuration.status_code == 200
    invalidated = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert invalidated.status_code == 409
    cannot_disable = client.patch(
        f"/quality-control/configurations/{config_id}",
        headers=fixture["headers"]["admin"],
        json={"is_active": False}
    )
    assert cannot_disable.status_code == 409
    cannot_make_optional = client.patch(
        f"/quality-control/configurations/{config_id}",
        headers=fixture["headers"]["admin"],
        json={"is_required": False}
    )
    assert cannot_make_optional.status_code == 409
    current_pass = client.post(
        "/quality-control/records",
        headers=fixture["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture["test_id"],
            "observed_value": "9"
        }
    )
    assert current_pass.status_code == 201
    released = client.patch(
        f"/results/{result['id']}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert released.status_code == 200


def test_review_permissions_transitions_and_correction_reasons():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()
    result = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 5}
    ).get_json()
    result_id = result["id"]

    submitted = client.post(
        f"/results/{result_id}/submit",
        headers=fixture["headers"]["technician"],
    )
    assert submitted.status_code == 200
    forbidden = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["technician"],
        json={"status": "APPROVED"}
    )
    assert forbidden.status_code == 403
    rejected_without_reason = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "REJECTED"}
    )
    assert rejected_without_reason.status_code == 400
    rejected = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "REJECTED", "reason": "Repeat measurement"}
    )
    assert rejected.status_code == 200
    resubmitted = client.post(
        f"/results/{result_id}/submit",
        headers=fixture["headers"]["technician"],
    )
    assert resubmitted.status_code == 200
    approved = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    )
    assert approved.status_code == 200
    missing_reason = client.patch(
        f"/results/{result_id}",
        headers=fixture["headers"]["reviewer"],
        json={"result_value": 6}
    )
    assert missing_reason.status_code == 400
    corrected = client.patch(
        f"/results/{result_id}",
        headers=fixture["headers"]["reviewer"],
        json={"result_value": 6, "reason": "Corrected transcription"}
    )
    assert corrected.status_code == 200
    assert corrected.get_json()["status"] == "PENDING_REVIEW"
    assert corrected.get_json()["reference_min"] == 2.0

    client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    )
    released = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert released.status_code == 200
    blocked_correction = client.patch(
        f"/results/{result_id}",
        headers=fixture["headers"]["reviewer"],
        json={"result_value": 7, "reason": "Late correction"}
    )
    assert blocked_correction.status_code == 409


def test_legacy_final_requires_audited_re_review_before_release():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()
        reviewer = User.query.filter_by(
            laboratory_id=fixture["laboratory_id"],
            role="reviewer"
        ).first()
        result = Result(
            test_id=fixture["test_id"],
            result_value="5",
            status="FINAL",
            released_by=reviewer.id,
            released_at=datetime.now(timezone.utc)
        )
        db.session.add(result)
        db.session.commit()
        result_id = result.id

    missing_reason = client.post(
        f"/results/{result_id}/legacy-review",
        headers=fixture["headers"]["reviewer"],
        json={}
    )
    assert missing_reason.status_code == 400
    unauthorized = client.post(
        f"/results/{result_id}/legacy-review",
        headers=fixture["headers"]["technician"],
        json={"reason": "Authorized re-review"}
    )
    assert unauthorized.status_code == 403

    reopened = client.post(
        f"/results/{result_id}/legacy-review",
        headers=fixture["headers"]["reviewer"],
        json={"reason": "Legacy result requires current review"}
    )
    assert reopened.status_code == 200
    assert reopened.get_json()["status"] == "PENDING_REVIEW"
    with app.app_context():
        stored = db.session.get(Result, result_id)
        assert stored.released_by is None
        assert stored.released_at is None
        history = AuditLog.query.filter_by(
            action="LEGACY_REVIEW",
            entity_type="Result",
            entity_id=result_id
        ).one()
        assert history.old_values["status"] == "FINAL"
        assert history.new_values["status"] == "PENDING_REVIEW"
        assert history.new_values["reason"] == "Legacy result requires current review"

    approved = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    )
    assert approved.status_code == 200
    released = client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    )
    assert released.status_code == 200


def test_qc_and_investigation_are_tenant_isolated():
    client = app.test_client()
    with app.app_context():
        fixture_a = create_interpretation_fixture()
        fixture_b = create_interpretation_fixture()

    configuration = client.post(
        "/quality-control/configurations",
        headers=fixture_b["headers"]["admin"],
        json={
            "catalog_id": fixture_b["catalog_id"],
            "control_type": "BLANK",
            "expected_value": "0"
        }
    )
    assert configuration.status_code == 201
    config_id = configuration.get_json()["id"]
    assert client.get(
        "/quality-control/configurations",
        headers=fixture_a["headers"]["admin"]
    ).get_json() == []
    foreign_update = client.patch(
        f"/quality-control/configurations/{config_id}",
        headers=fixture_a["headers"]["admin"],
        json={"expected_value": "1"}
    )
    assert foreign_update.status_code == 404
    foreign_record = client.post(
        "/quality-control/records",
        headers=fixture_a["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture_a["test_id"],
            "observed_value": "0"
        }
    )
    assert foreign_record.status_code == 404
    owned_record = client.post(
        "/quality-control/records",
        headers=fixture_b["headers"]["technician"],
        json={
            "configuration_id": config_id,
            "test_id": fixture_b["test_id"],
            "observed_value": "0"
        }
    )
    assert owned_record.status_code == 201
    assert client.get(
        "/quality-control/records",
        headers=fixture_a["headers"]["admin"]
    ).get_json() == []
    assert client.get(
        f"/quality-control/records?test_id={fixture_b['test_id']}",
        headers=fixture_a["headers"]["admin"]
    ).get_json() == []
    foreign_investigation = client.patch(
        f"/registrations/{fixture_b['registration_id']}/investigation",
        headers=fixture_a["headers"]["technician"],
        json={"investigation_notes": "should not be accessible"}
    )
    assert foreign_investigation.status_code == 404


def test_registration_report_requires_all_results_released():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()
        legacy_result = Result(
            test_id=fixture["test_id"],
            result_value="5",
            status="FINAL"
        )
        db.session.add(legacy_result)
        db.session.commit()
    unavailable = client.get(
        f"/registrations/{fixture['registration_id']}/report",
        headers=fixture["headers"]["reviewer"]
    )
    assert unavailable.status_code == 409
    result = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 5}
    ).get_json()
    still_unavailable = client.get(
        f"/registrations/{fixture['registration_id']}/report",
        headers=fixture["headers"]["reviewer"]
    )
    assert still_unavailable.status_code == 409
    for status in ("PENDING_REVIEW", "APPROVED", "RELEASED"):
        if status == "PENDING_REVIEW":
            transition = client.post(
                f"/results/{result['id']}/submit",
                headers=fixture["headers"]["technician"]
            )
        else:
            transition = client.patch(
                f"/results/{result['id']}/status",
                headers=fixture["headers"]["reviewer"],
                json={"status": status}
            )
        assert transition.status_code == 200
    report = client.get(
        f"/registrations/{fixture['registration_id']}/report",
        headers=fixture["headers"]["reviewer"]
    )
    assert report.status_code == 200
    payload = report.get_json()
    assert payload["laboratory"]["name"].startswith("Interpretation Lab")
    assert payload["samples"][0]["tests"][0]["method"] == "Spectrometry"
    with app.app_context():
        foreign_fixture = create_interpretation_fixture()
    foreign_report = client.get(
        f"/registrations/{foreign_fixture['registration_id']}/report",
        headers=fixture["headers"]["reviewer"]
    )
    assert foreign_report.status_code == 404


def test_concurrent_result_approvals_only_apply_one_transition():
    with app.app_context():
        if db.engine.dialect.name != "mysql":
            pytest.skip("Row-lock concurrency is validated on MySQL")
        fixture = create_interpretation_fixture()

    client = app.test_client()
    result = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 5}
    ).get_json()
    submitted = client.post(
        f"/results/{result['id']}/submit",
        headers=fixture["headers"]["technician"]
    )
    assert submitted.status_code == 200

    barrier = Barrier(2)

    def approve():
        with app.test_client() as concurrent_client:
            barrier.wait(timeout=10)
            return concurrent_client.patch(
                f"/results/{result['id']}/status",
                headers=fixture["headers"]["reviewer"],
                json={"status": "APPROVED"}
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: approve(), range(2)))

    assert statuses.count(200) == 1
    assert statuses.count(400) == 1
    with app.app_context():
        approval_audits = [
            audit for audit in AuditLog.query.filter_by(
                action="STATUS_CHANGE",
                entity_type="Result",
                entity_id=result["id"]
            ).all()
            if (audit.new_values or {}).get("status") == "APPROVED"
        ]
        assert len(approval_audits) == 1


def test_concurrent_result_release_and_correction_serialize():
    with app.app_context():
        if db.engine.dialect.name != "mysql":
            pytest.skip("Row-lock concurrency is validated on MySQL")
        fixture = create_interpretation_fixture()

    client = app.test_client()
    result = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": fixture["test_id"], "result_value": 5}
    ).get_json()
    result_id = result["id"]
    assert client.post(
        f"/results/{result_id}/submit",
        headers=fixture["headers"]["technician"]
    ).status_code == 200
    assert client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    ).status_code == 200

    barrier = Barrier(2)

    def release():
        with app.test_client() as concurrent_client:
            barrier.wait(timeout=10)
            response = concurrent_client.patch(
                f"/results/{result_id}/status",
                headers=fixture["headers"]["reviewer"],
                json={"status": "RELEASED"}
            )
            return response.status_code

    def correct():
        with app.test_client() as concurrent_client:
            barrier.wait(timeout=10)
            response = concurrent_client.patch(
                f"/results/{result_id}",
                headers=fixture["headers"]["reviewer"],
                json={
                    "result_value": 6,
                    "reason": "Concurrent correction check"
                }
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        release_future = executor.submit(release)
        correction_future = executor.submit(correct)
        release_status = release_future.result()
        correction_status = correction_future.result()

    assert (release_status, correction_status) in {
        (200, 409),
        (400, 200)
    }
    with app.app_context():
        persisted = db.session.get(Result, result_id)
        audit_events = AuditLog.query.filter_by(
            entity_type="Result",
            entity_id=result_id
        ).all()
        if correction_status == 200:
            assert persisted.status == "PENDING_REVIEW"
            assert persisted.result_value == "6"
            assert persisted.correction_reason == "Concurrent correction check"
            assert any(audit.action == "CORRECTION" for audit in audit_events)
            assert not any(
                audit.action == "STATUS_CHANGE"
                and (audit.new_values or {}).get("status") == "RELEASED"
                for audit in audit_events
            )
        else:
            assert persisted.status == "RELEASED"
            assert persisted.result_value == "5"
            assert persisted.released_by is not None
            assert not any(audit.action == "CORRECTION" for audit in audit_events)


def test_clinical_order_report_is_released_and_tenant_scoped():
    client = app.test_client()
    with app.app_context():
        fixture = create_interpretation_fixture()
        suffix = uuid.uuid4().hex
        patient = Patient(
            first_name="Report",
            last_name="Patient",
            date_of_birth=datetime.strptime("1990-01-01", "%Y-%m-%d").date(),
            medical_record_number=f"MRN-REPORT-{suffix}",
            laboratory_id=fixture["laboratory_id"]
        )
        db.session.add(patient)
        db.session.flush()
        order = Order(
            order_number=f"ORD-REPORT-{suffix}",
            patient_id=patient.id,
            status="PENDING"
        )
        db.session.add(order)
        db.session.flush()
        sample = Sample(
            sample_number=f"SMP-ORDER-{suffix}",
            order_id=order.id,
            sample_type="Water",
            status="RECEIVED"
        )
        db.session.add(sample)
        db.session.flush()
        test = Test(
            test_code=f"ORDER-{suffix[:10]}",
            test_name="Order analysis",
            sample_id=sample.id,
            catalog_id=fixture["catalog_id"],
            status="ORDERED"
        )
        db.session.add(test)
        db.session.commit()
        order_id = order.id
        test_id = test.id

    created = client.post(
        "/results",
        headers=fixture["headers"]["technician"],
        json={"test_id": test_id, "result_value": 5}
    )
    assert created.status_code == 201
    result_id = created.get_json()["id"]
    assert client.post(
        f"/results/{result_id}/submit",
        headers=fixture["headers"]["technician"]
    ).status_code == 200
    assert client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "APPROVED"}
    ).status_code == 200
    assert client.patch(
        f"/results/{result_id}/status",
        headers=fixture["headers"]["reviewer"],
        json={"status": "RELEASED"}
    ).status_code == 200
    investigation = client.patch(
        f"/orders/{order_id}/investigation",
        headers=fixture["headers"]["technician"],
        json={
            "suspected_diseases": ["Condition A"],
            "investigation_notes": "Clinical investigation notes",
            "final_conclusion": "No significant finding"
        }
    )
    assert investigation.status_code == 200
    report = client.get(
        f"/orders/{order_id}/report",
        headers=fixture["headers"]["reviewer"]
    )
    assert report.status_code == 200
    payload = report.get_json()
    assert payload["order"]["patient_name"] == "Report Patient"
    assert payload["order"]["final_conclusion"] == "No significant finding"
    assert payload["samples"][0]["tests"][0]["method"] == "Spectrometry"

    with app.app_context():
        foreign = create_interpretation_fixture()
    forbidden = client.get(
        f"/orders/{order_id}/report",
        headers=foreign["headers"]["reviewer"]
    )
    assert forbidden.status_code == 404
    foreign_investigation = client.patch(
        f"/orders/{order_id}/investigation",
        headers=foreign["headers"]["technician"],
        json={"investigation_notes": "cross-tenant"}
    )
    assert foreign_investigation.status_code == 404




