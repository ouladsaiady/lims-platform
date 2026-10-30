import os

os.environ["LIMS_TESTING"] = "1"

import uuid
from app import app, db, AuditLog, Sample, Order, Laboratory, Patient, User, Test, Result
from flask_jwt_extended import create_access_token
from app import User
from datetime import datetime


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
        assert audit.actor_id == str(technician_id)
        assert audit.old_values is None

        assert audit.new_values["test_id"] == test_id
        assert audit.new_values["result_value"] == "95"
        assert audit.new_values["unit"] == "mg/dL"
        assert audit.new_values["reference_range"] == "70-100"
        assert audit.new_values["status"] == "PRELIMINARY"

def test_result_finalization_generates_audit_log():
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

    assert response.status_code == 200

    response_data = response.get_json()

    assert response_data["previous_status"] == "PRELIMINARY"
    assert response_data["status"] == "FINAL"

    # Verify result and audit log
    with app.app_context():
        updated_result = db.session.get(Result, result_id)

        assert updated_result is not None
        assert updated_result.status == "FINAL"

        audit = AuditLog.query.filter_by(
            action="STATUS_CHANGE",
            entity_type="Result",
            entity_id=result_id
        ).first()

        assert audit is not None
        assert audit.actor_id == str(reviewer_id)

        assert audit.old_values == {
            "status": "PRELIMINARY"
        }

        assert audit.new_values == {
            "status": "FINAL"
        }

        assert audit.created_at is not None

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

    # Reviewer finalizes result
    finalize_response = client.patch(
        f"/results/{result_id}/status",
        json={"status": "FINAL"},
        headers={
            "Authorization": f"Bearer {reviewer_token}"
        }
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

    assert len(audit_logs) == 2

    # Verify result creation audit
    create_audit = audit_logs[0]

    assert create_audit["action"] == "CREATE"
    assert create_audit["actor_id"] == str(technician_id)
    assert create_audit["actor_username"] == technician_username
    assert create_audit["old_values"] is None
    assert create_audit["new_values"]["status"] == "PRELIMINARY"
    assert create_audit["new_values"]["result_value"] == "95"
    assert create_audit["created_at"] is not None

    # Verify result finalization audit
    finalize_audit = audit_logs[1]

    assert finalize_audit["action"] == "STATUS_CHANGE"
    assert finalize_audit["actor_id"] == str(reviewer_id)
    assert finalize_audit["actor_username"] == reviewer_username
    assert finalize_audit["old_values"] == {
        "status": "PRELIMINARY"
    }
    assert finalize_audit["new_values"] == {
        "status": "FINAL"
    }
    assert finalize_audit["created_at"] is not None











