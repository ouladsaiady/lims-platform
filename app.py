
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from werkzeug.security import generate_password_hash, check_password_hash
from flask_swagger_ui import get_swaggerui_blueprint
import os
from dotenv import load_dotenv
load_dotenv()
from functools import wraps
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timezone
from datetime import timedelta
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate


app = Flask(__name__)

# -----------------------------
# Swagger Configuration
# -----------------------------

SWAGGER_URL = "/docs"
API_URL = "/static/swagger.json"

swagger_ui = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={
        "app_name": "LIMS API"
    }
)

app.register_blueprint(swagger_ui, url_prefix=SWAGGER_URL)


# -----------------------------
# Database Configuration
# -----------------------------

database_url = os.getenv("DATABASE_URL")

if os.getenv("LIMS_TESTING") == "1":
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be configured for testing"
        )

    from sqlalchemy.engine import make_url

    database_name = make_url(database_url).database

    if database_name != "lims_test_db":
        raise RuntimeError(
            "Tests must use the lims_test_db database"
        )

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# -----------------------------
# JWT Authentication Configuration
# -----------------------------

app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")

if not app.config["JWT_SECRET_KEY"]:
    raise RuntimeError(
        "JWT_SECRET_KEY must be configured in the .env file"
    )

app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(minutes=30)


# -----------------------------
# Initialize Extensions
# -----------------------------

db = SQLAlchemy(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)



class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    medical_record_number = db.Column(db.String(50), unique=True, nullable=False)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    laboratory_id = db.Column(
    db.Integer,
    db.ForeignKey("laboratories.id"),
    nullable=True
    )   

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient.id"), nullable=False)
    status = db.Column(db.String(50), nullable=False, default="PENDING")

    patient = db.relationship("Patient", backref="orders")

    created_at = db.Column(
            db.DateTime,
            nullable=False,
            default=lambda: datetime.now(timezone.utc)
    )

class Sample(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sample_number = db.Column(db.String(50), unique=True, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    sample_type = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(50), nullable=False, default="RECEIVED")

    order = db.relationship("Order", backref="samples")

    created_at = db.Column(
                db.DateTime,
                nullable=False,
                default=lambda: datetime.now(timezone.utc)
    )

class Test(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_code = db.Column(db.String(50), nullable=False)
    test_name = db.Column(db.String(100), nullable=False)
    sample_id = db.Column(db.Integer, db.ForeignKey("sample.id"), nullable=False)
    status = db.Column(db.String(50), nullable=False, default="ORDERED")

    sample = db.relationship("Sample", backref="tests")

    created_at = db.Column(
                db.DateTime,
                nullable=False,
                default=lambda: datetime.now(timezone.utc)
    )

class Result(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)
    result_value = db.Column(db.String(100), nullable=False)
    unit = db.Column(db.String(50))
    reference_range = db.Column(db.String(100))
    status = db.Column(db.String(50), nullable=False, default="PRELIMINARY")

    test = db.relationship("Test", backref="results")

    created_at = db.Column(
               db.DateTime,
               nullable=False,
               default=lambda: datetime.now(timezone.utc)
    ) 

class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)

    action = db.Column(db.String(50), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)

    actor_id = db.Column(db.String(100), nullable=False)

    old_values = db.Column(db.JSON, nullable=True)
    new_values = db.Column(db.JSON, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

class User(db.Model):
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(255),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(50),
        nullable=False,
        default="technician"
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    laboratory_id = db.Column(
    db.Integer,
    db.ForeignKey("laboratories.id"),
    nullable=True
    )

class Laboratory(db.Model):
    __tablename__ = "laboratories"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(150),
        nullable=False
    )

    lab_type = db.Column(
        db.String(50),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

def roles_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user_id = get_jwt_identity()

            user = db.session.get(User, int(user_id))

            if not user or not user.is_active:
                return jsonify({
                    "error": "User account is inactive or unavailable"
                }), 403

            if user.role not in allowed_roles:
                return jsonify({
                    "error": "You do not have permission to perform this action"
                }), 403

            return fn(*args, **kwargs)

        return wrapper
    

    return decorator

def record_audit(
    action,
    entity_type,
    entity_id,
    actor_id,
    old_values=None,
    new_values=None
):
    audit = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        old_values=old_values,
        new_values=new_values
    )

    db.session.add(audit)
    return audit

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "LIMS API connected to MySQL"
    }), 200

@app.route("/patients", methods=["POST"])
@roles_required("admin", "technician")
def create_patient():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    data = request.get_json()

    if not data:
        return jsonify({
            "error": "Request body is required"
        }), 400
    
    required_fields = [
        "first_name",
        "last_name",
        "date_of_birth",
        "medical_record_number"
    ]

    for field in required_fields:
        if field not in data:
            return jsonify({
                "error": f"{field} is required"
            }), 400

    for field in required_fields:
        if not str(data[field]).strip():
            return jsonify({
                "error": f"{field} cannot be empty"
            }), 400
        
    try:
        date_of_birth = datetime.strptime(
            data["date_of_birth"],
            "%Y-%m-%d"
        ).date()
    except ValueError:
        return jsonify({
            "error": "date_of_birth must be in YYYY-MM-DD format"
        }), 400

    existing_patient = Patient.query.filter_by(
        medical_record_number=data["medical_record_number"],
        laboratory_id=current_user.laboratory_id
    ).first()

    if existing_patient:
        return jsonify({
            "error": "Medical record number already exists"
        }), 409
    
    patient = Patient(
    first_name=data["first_name"],
    last_name=data["last_name"],
    date_of_birth=date_of_birth,
    medical_record_number=data["medical_record_number"],
    laboratory_id=current_user.laboratory_id
    )

    db.session.add(patient)
    db.session.commit()

    return jsonify({
        "id": patient.id,
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "date_of_birth": str(patient.date_of_birth),
        "medical_record_number": patient.medical_record_number
    }), 201

@app.route("/patients", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_patients():
    # Identify the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve patients belonging to this laboratory only
    patients = Patient.query.filter_by(
        laboratory_id=current_user.laboratory_id
    ).all()

    patient_list = []

    for patient in patients:
        patient_list.append({
            "id": patient.id,
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "date_of_birth": str(patient.date_of_birth),
            "medical_record_number": patient.medical_record_number,
            "created_at": patient.created_at.isoformat()
        })

    return jsonify(patient_list), 200

@app.route("/patients/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_patient(id):
    # Identify the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find patient only within the user's laboratory
    patient = Patient.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    return jsonify({
        "id": patient.id,
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "date_of_birth": str(patient.date_of_birth),
        "medical_record_number": patient.medical_record_number
    }), 200

@app.route("/patients/<int:id>", methods=["PUT"])
@roles_required("admin", "technician")
def update_patient(id):
    # Identify the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Only find patients belonging to the user's laboratory
    patient = Patient.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Request body is required"
        }), 400

    required_fields = [
        "first_name",
        "last_name",
        "date_of_birth",
        "medical_record_number"
    ]

    for field in required_fields:
        if field not in data:
            return jsonify({
                "error": f"{field} is required"
            }), 400

        if not isinstance(data[field], str) or not data[field].strip():
            return jsonify({
                "error": f"{field} must be a non-empty string"
            }), 400

    try:
        date_of_birth = datetime.strptime(
            data["date_of_birth"],
            "%Y-%m-%d"
        ).date()
    except ValueError:
        return jsonify({
            "error": "date_of_birth must be in YYYY-MM-DD format"
        }), 400

    # Check for duplicate medical record numbers within this laboratory
    existing_patient = Patient.query.filter_by(
        medical_record_number=data["medical_record_number"],
        laboratory_id=current_user.laboratory_id
    ).first()

    if existing_patient and existing_patient.id != patient.id:
        return jsonify({
            "error": "Medical record number already exists"
        }), 409

    # Update permitted fields only
    patient.first_name = data["first_name"]
    patient.last_name = data["last_name"]
    patient.date_of_birth = date_of_birth
    patient.medical_record_number = data["medical_record_number"]

    db.session.commit()

    return jsonify({
        "id": patient.id,
        "first_name": patient.first_name,
        "last_name": patient.last_name,
        "date_of_birth": str(patient.date_of_birth),
        "medical_record_number": patient.medical_record_number
    }), 200

@app.route("/patients/<int:id>", methods=["DELETE"])
@roles_required("admin")
def delete_patient(id):
    # Identify the logged-in administrator
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find patient only within the administrator's laboratory
    patient = Patient.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    db.session.delete(patient)
    db.session.commit()

    return jsonify({
        "message": "Patient deleted successfully"
    }), 200

@app.route("/orders", methods=["POST"])
@roles_required("admin", "technician")
def create_order():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Request body is required"
        }), 400

    required_fields = [
        "order_number",
        "patient_id"
    ]

    for field in required_fields:
        if field not in data:
            return jsonify({
                "error": f"{field} is required"
            }), 400

    # Validate order number
    if (
        not isinstance(data["order_number"], str)
        or not data["order_number"].strip()
    ):
        return jsonify({
            "error": "order_number must be a non-empty string"
        }), 400

    # Validate patient ID
    if (
        not isinstance(data["patient_id"], int)
        or isinstance(data["patient_id"], bool)
    ):
        return jsonify({
            "error": "patient_id must be an integer"
        }), 400

    

    # Find patient ONLY within the user's laboratory
    patient = Patient.query.filter_by(
        id=data["patient_id"],
        laboratory_id=current_user.laboratory_id
    ).first()

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    # Check for duplicate order numbers
    existing_order = Order.query.filter_by(
        order_number=data["order_number"]
    ).first()

    if existing_order:
        return jsonify({
            "error": "Order number already exists"
        }), 409

    # Validate order status
    allowed_order_statuses = [
        "PENDING",
        "IN_PROGRESS",
        "COMPLETED"
    ]

    status_value = data.get("status", "PENDING")

    if not isinstance(status_value, str):
        return jsonify({
            "error": "Invalid order status",
            "allowed_statuses": allowed_order_statuses
        }), 400

    order_status = status_value.upper()

    if order_status not in allowed_order_statuses:
        return jsonify({
            "error": "Invalid order status",
            "allowed_statuses": allowed_order_statuses
        }), 400

    # Create the order
    order = Order(
        order_number=data["order_number"],
        patient_id=patient.id,
        status=order_status
    )

    db.session.add(order)
    db.session.commit()

    return jsonify({
        "id": order.id,
        "order_number": order.order_number,
        "patient_id": order.patient_id,
        "status": order.status
    }), 201

@app.route("/orders", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_orders():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify the user belongs to a laboratory
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve only orders belonging to patients in this laboratory
    orders = (
        Order.query
        .join(Patient, Order.patient_id == Patient.id)
        .filter(Patient.laboratory_id == current_user.laboratory_id)
        .all()
    )

    order_list = []

    for order in orders:
        order_list.append({
            "id": order.id,
            "order_number": order.order_number,
            "patient_id": order.patient_id,
            "patient_name": f"{order.patient.first_name} {order.patient.last_name}",
            "status": order.status,
            "created_at": order.created_at.isoformat()
        })

    return jsonify(order_list), 200

@app.route("/orders/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_order(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the order only if its patient belongs to this laboratory
    order = (
        Order.query
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Order.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not order:
        return jsonify({
            "error": "Order not found"
        }), 404

    return jsonify({
        "id": order.id,
        "order_number": order.order_number,
        "patient_id": order.patient_id,
        "patient_name": f"{order.patient.first_name} {order.patient.last_name}",
        "status": order.status
    }), 200

@app.route("/patients/<int:id>/orders", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_patient_orders(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify the user belongs to a laboratory
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the patient within the user's laboratory
    patient = Patient.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not patient:
        return jsonify({
            "error": "Patient not found"
        }), 404

    orders = []

    for order in patient.orders:
        orders.append({
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status
        })

    return jsonify({
        "patient_id": patient.id,
        "patient_name": f"{patient.first_name} {patient.last_name}",
        "orders": orders
    }), 200

@app.route("/samples", methods=["POST"])
@roles_required("admin", "technician")
def create_sample():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "A JSON request body is required"
        }), 400

    required_fields = [
        "sample_number",
        "order_id",
        "sample_type"
    ]

    for field in required_fields:
        if field not in data or data[field] is None or data[field] == "":
            return jsonify({
                "error": f"{field} is required"
            }), 400

    # Validate order ID
    if (
        not isinstance(data["order_id"], int)
        or isinstance(data["order_id"], bool)
    ):
        return jsonify({
            "error": "order_id must be an integer"
        }), 400

    # Verify that the order belongs to the user's laboratory
    order = (
        Order.query
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Order.id == data["order_id"],
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not order:
        return jsonify({
            "error": "Order not found"
        }), 404

    # Check for duplicate sample numbers
    existing_sample = Sample.query.filter_by(
        sample_number=data["sample_number"]
    ).first()

    if existing_sample:
        return jsonify({
            "error": "Sample number already exists"
        }), 409

    # Validate sample status
    allowed_sample_statuses = [
        "RECEIVED",
        "PROCESSING",
        "TESTING",
        "COMPLETED"
    ]

    raw_status = data.get("status", "RECEIVED")

    if not isinstance(raw_status, str):
        return jsonify({
            "error": "Invalid sample status",
            "allowed_statuses": allowed_sample_statuses
        }), 400

    sample_status = raw_status.upper()

    if sample_status not in allowed_sample_statuses:
        return jsonify({
            "error": "Invalid sample status",
            "allowed_statuses": allowed_sample_statuses
        }), 400

    # Create the sample
    sample = Sample(
        sample_number=data["sample_number"],
        order_id=order.id,
        sample_type=data["sample_type"],
        status=sample_status
    )

    try:
        db.session.add(sample)

        # Generate sample ID
        db.session.flush()

        # Record audit event
        record_audit(
            action="CREATE",
            entity_type="Sample",
            entity_id=sample.id,
            actor_id=get_jwt_identity(),
            new_values={
                "sample_number": sample.sample_number,
                "order_id": sample.order_id,
                "sample_type": sample.sample_type,
                "status": sample.status
            }
        )

        # Commit sample and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create sample")
        return jsonify({
            "error": "Failed to create sample"
        }), 500

    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "order_id": sample.order_id,
        "sample_type": sample.sample_type,
        "status": sample.status
    }), 201

@app.route("/samples", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_samples():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Get the optional status filter
    status = request.args.get("status")

    # Retrieve samples belonging to the user's laboratory
    query = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Patient.laboratory_id == current_user.laboratory_id
        )
    )

    # Apply status filter if provided
    if status:
        query = query.filter(
            Sample.status == status.upper()
        )

    samples = query.all()

    sample_list = []

    for sample in samples:
        sample_list.append({
            "id": sample.id,
            "sample_number": sample.sample_number,
            "order_id": sample.order_id,
            "order_number": sample.order.order_number,
            "patient_id": sample.order.patient_id,
            "patient_name": (
                f"{sample.order.patient.first_name} "
                f"{sample.order.patient.last_name}"
            ),
            "sample_type": sample.sample_type,
            "status": sample.status,
            "created_at": sample.created_at.isoformat()
        })

    return jsonify(sample_list), 200

@app.route("/samples/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the sample only within the user's laboratory
    sample = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Sample.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "order_id": sample.order_id,
        "order_number": sample.order.order_number,
        "patient_id": sample.order.patient_id,
        "patient_name": (
            f"{sample.order.patient.first_name} "
            f"{sample.order.patient.last_name}"
        ),
        "sample_type": sample.sample_type,
        "status": sample.status
    }), 200

@app.route("/samples/<int:id>/status", methods=["PATCH"])
@roles_required("admin", "technician")
def update_sample_status(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the sample within the user's laboratory
    sample = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Sample.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "status" not in data:
        return jsonify({
            "error": "status is required"
        }), 400

    if not isinstance(data["status"], str):
        return jsonify({
            "error": "status must be a string"
        }), 400

    new_status = data["status"].upper()

    # Define allowed workflow transitions
    workflow = {
        "RECEIVED": "PROCESSING",
        "PROCESSING": "TESTING",
        "TESTING": "COMPLETED"
    }

    current_status = sample.status

    if current_status == "COMPLETED":
        return jsonify({
            "error": "Sample is already completed"
        }), 400

    expected_status = workflow.get(current_status)

    if new_status != expected_status:
        return jsonify({
            "error": "Invalid workflow transition",
            "current_status": current_status,
            "expected_status": expected_status
        }), 400

    try:
        # Update sample status
        sample.status = new_status

        # Record the change in the audit log
        record_audit(
            action="UPDATE_STATUS",
            entity_type="Sample",
            entity_id=sample.id,
            actor_id=get_jwt_identity(),
            old_values={
                "status": current_status
            },
            new_values={
                "status": new_status
            }
        )

        # Save status change and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to update sample status")

        return jsonify({
            "error": "Failed to update sample status"
        }), 500

    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "previous_status": current_status,
        "status": sample.status
    }), 200

@app.route("/samples/<int:id>/audit", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample_audit(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the sample within the user's laboratory
    sample = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Sample.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Retrieve audit records for the authorized sample
    audit_logs = AuditLog.query.filter_by(
        entity_type="Sample",
        entity_id=sample.id
    ).order_by(
        AuditLog.created_at.asc(),
        AuditLog.id.asc()
    ).all()

    # Find the users associated with audit records
    user_ids = {
        int(log.actor_id)
        for log in audit_logs
        if log.actor_id and str(log.actor_id).isdigit()
    }

    users = User.query.filter(
        User.id.in_(user_ids)
    ).all() if user_ids else []

    # Create a lookup dictionary
    usernames = {
        str(user.id): user.username
        for user in users
    }

    return jsonify({
        "sample_id": sample.id,
        "sample_number": sample.sample_number,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "actor_id": log.actor_id,
                "actor_username": usernames.get(str(log.actor_id)),
                "old_values": log.old_values,
                "new_values": log.new_values,
                "created_at": log.created_at.isoformat()
            }
            for log in audit_logs
        ]
    }), 200

@app.route("/orders/<int:id>/samples", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_order_samples(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the order only within the user's laboratory
    order = (
        Order.query
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Order.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not order:
        return jsonify({
            "error": "Order not found"
        }), 404

    samples = []

    for sample in order.samples:
        samples.append({
            "id": sample.id,
            "sample_number": sample.sample_number,
            "sample_type": sample.sample_type,
            "status": sample.status
        })

    return jsonify({
        "order_id": order.id,
        "order_number": order.order_number,
        "patient_name": f"{order.patient.first_name} {order.patient.last_name}",
        "samples": samples
    }), 200

@app.route("/orders/<int:id>/results", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_order_results(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the order only within the user's laboratory
    order = (
        Order.query
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Order.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not order:
        return jsonify({
            "error": "Order not found"
        }), 404

    results = []

    for sample in order.samples:
        for test in sample.tests:
            for result in test.results:
                results.append({
                    "result_id": result.id,
                    "test_id": test.id,
                    "test_code": test.test_code,
                    "test_name": test.test_name,
                    "sample_number": sample.sample_number,
                    "result_value": result.result_value,
                    "unit": result.unit,
                    "reference_range": result.reference_range,
                    "status": result.status
                })

    return jsonify({
        "order_id": order.id,
        "order_number": order.order_number,
        "patient_name": f"{order.patient.first_name} {order.patient.last_name}",
        "results": results
    }), 200

@app.route("/tests", methods=["POST"])
@roles_required("admin", "technician")
def create_test():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Request body is required"
        }), 400

    required_fields = [
        "test_code",
        "test_name",
        "sample_id"
    ]

    for field in required_fields:
        if field not in data or data[field] is None or data[field] == "":
            return jsonify({
                "error": f"{field} is required"
            }), 400

    # Validate sample ID
    if not isinstance(data["sample_id"], int) or isinstance(data["sample_id"], bool):
        return jsonify({
            "error": "sample_id must be an integer"
        }), 400

    # Find the sample only within the user's laboratory
    sample = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Sample.id == data["sample_id"],
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Validate test status
    allowed_test_statuses = [
        "ORDERED",
        "IN_PROGRESS",
        "COMPLETED"
    ]

    raw_status = data.get("status", "ORDERED")

    if not isinstance(raw_status, str):
        return jsonify({
            "error": "Invalid test status",
            "allowed_statuses": allowed_test_statuses
        }), 400

    test_status = raw_status.upper()

    if test_status not in allowed_test_statuses:
        return jsonify({
            "error": "Invalid test status",
            "allowed_statuses": allowed_test_statuses
        }), 400

    # Create the test
    test = Test(
        test_code=data["test_code"],
        test_name=data["test_name"],
        sample_id=sample.id,
        status=test_status
    )

    try:
        db.session.add(test)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create test")

        return jsonify({
            "error": "Failed to create test"
        }), 500

    return jsonify({
        "id": test.id,
        "test_code": test.test_code,
        "test_name": test.test_name,
        "sample_id": test.sample_id,
        "status": test.status
    }), 201

@app.route("/tests", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_tests():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve tests belonging to the user's laboratory
    tests = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Patient.laboratory_id == current_user.laboratory_id
        )
        .all()
    )

    test_list = []

    for test in tests:
        test_list.append({
            "id": test.id,
            "test_code": test.test_code,
            "test_name": test.test_name,
            "sample_id": test.sample_id,
            "sample_number": test.sample.sample_number,
            "order_number": test.sample.order.order_number,
            "patient_name": (
                f"{test.sample.order.patient.first_name} "
                f"{test.sample.order.patient.last_name}"
            ),
            "status": test.status,
            "created_at": test.created_at.isoformat()
        })

    return jsonify(test_list), 200

@app.route("/tests/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_test(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the test only within the user's laboratory
    test = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Test.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not test:
        return jsonify({
            "error": "Test not found"
        }), 404

    return jsonify({
        "id": test.id,
        "test_code": test.test_code,
        "test_name": test.test_name,
        "sample_id": test.sample_id,
        "sample_number": test.sample.sample_number,
        "order_number": test.sample.order.order_number,
        "patient_name": (
            f"{test.sample.order.patient.first_name} "
            f"{test.sample.order.patient.last_name}"
        ),
        "status": test.status
    }), 200

@app.route("/tests/<int:id>/status", methods=["PATCH"])
@roles_required("admin", "technician")
def update_test_status(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the test within the user's laboratory
    test = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Test.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not test:
        return jsonify({
            "error": "Test not found"
        }), 404

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "status" not in data:
        return jsonify({
            "error": "status is required"
        }), 400

    if not isinstance(data["status"], str):
        return jsonify({
            "error": "status must be a string"
        }), 400

    # Define allowed workflow transitions
    workflow = {
        "ORDERED": "IN_PROGRESS",
        "IN_PROGRESS": "COMPLETED"
    }

    current_status = test.status
    new_status = data["status"].upper()

    # Prevent changes to completed tests
    if current_status == "COMPLETED":
        return jsonify({
            "error": "Test is already completed"
        }), 400

    expected_status = workflow.get(current_status)

    # Validate the status transition
    if new_status != expected_status:
        return jsonify({
            "error": "Invalid workflow transition",
            "current_status": current_status,
            "expected_status": expected_status
        }), 400

    try:
        # Update test status
        test.status = new_status

        # Save the change
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to update test status")

        return jsonify({
            "error": "Failed to update test status"
        }), 500

    return jsonify({
        "id": test.id,
        "test_code": test.test_code,
        "previous_status": current_status,
        "status": test.status
    }), 200

@app.route("/samples/<int:id>/tests", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample_tests(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the sample within the user's laboratory
    sample = (
        Sample.query
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Sample.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Retrieve tests associated with the authorized sample
    tests = []

    for test in sample.tests:
        tests.append({
            "id": test.id,
            "test_code": test.test_code,
            "test_name": test.test_name,
            "status": test.status
        })

    return jsonify({
        "sample_id": sample.id,
        "sample_number": sample.sample_number,
        "order_number": sample.order.order_number,
        "patient_name": (
            f"{sample.order.patient.first_name} "
            f"{sample.order.patient.last_name}"
        ),
        "tests": tests
    }), 200

@app.route("/results", methods=["POST"])
@roles_required("admin", "technician")
def create_result():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Request body is required"
        }), 400

    required_fields = [
        "test_id",
        "result_value"
    ]

    for field in required_fields:
        if field not in data or data[field] is None or data[field] == "":
            return jsonify({
                "error": f"{field} is required"
            }), 400

    # Validate test ID
    if not isinstance(data["test_id"], int) or isinstance(data["test_id"], bool):
        return jsonify({
            "error": "test_id must be an integer"
        }), 400

    # Find the test only within the user's laboratory
    test = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Test.id == data["test_id"],
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not test:
        return jsonify({
            "error": "Test not found"
        }), 404

    # Validate result status
    allowed_result_statuses = [
        "PRELIMINARY",
        "FINAL"
    ]

    raw_status = data.get("status", "PRELIMINARY")

    if not isinstance(raw_status, str):
        return jsonify({
            "error": "Invalid result status",
            "allowed_statuses": allowed_result_statuses
        }), 400

    result_status = raw_status.upper()

    if result_status not in allowed_result_statuses:
        return jsonify({
            "error": "Invalid result status",
            "allowed_statuses": allowed_result_statuses
        }), 400

    # Create the result
    result = Result(
        test_id=test.id,
        result_value=data["result_value"],
        unit=data.get("unit"),
        reference_range=data.get("reference_range"),
        status=result_status
    )

    try:
        db.session.add(result)
        db.session.flush()

        audit = AuditLog(
            action="CREATE",
            entity_type="Result",
            entity_id=result.id,
            actor_id=str(current_user.id),
            old_values=None,
            new_values={
                "test_id": result.test_id,
                "result_value": result.result_value,
                "unit": result.unit,
                "reference_range": result.reference_range,
                "status": result.status
            }
        )

        db.session.add(audit)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create result")

        return jsonify({
            "error": "Failed to create result"
        }), 500

    return jsonify({
        "id": result.id,
        "test_id": result.test_id,
        "result_value": result.result_value,
        "unit": result.unit,
        "reference_range": result.reference_range,
        "status": result.status
    }), 201

@app.route("/results", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_results():
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve results belonging to the user's laboratory
    results = (
        Result.query
        .join(Test, Result.test_id == Test.id)
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Patient.laboratory_id == current_user.laboratory_id
        )
        .all()
    )

    result_list = []

    for result in results:
        result_list.append({
            "id": result.id,
            "result_value": result.result_value,
            "unit": result.unit,
            "reference_range": result.reference_range,
            "status": result.status,
            "test_id": result.test_id,
            "test_code": result.test.test_code,
            "test_name": result.test.test_name,
            "sample_number": result.test.sample.sample_number,
            "order_number": result.test.sample.order.order_number,
            "patient_name": (
                f"{result.test.sample.order.patient.first_name} "
                f"{result.test.sample.order.patient.last_name}"
            ),
            "created_at": result.created_at.isoformat()
        })

    return jsonify(result_list), 200

@app.route("/results/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_result(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve result only if it belongs to the user's laboratory
    result = (
        Result.query
        .join(Test, Result.test_id == Test.id)
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Result.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not result:
        return jsonify({
            "error": "Result not found"
        }), 404

    return jsonify({
        "id": result.id,
        "result_value": result.result_value,
        "unit": result.unit,
        "reference_range": result.reference_range,
        "status": result.status,
        "test_id": result.test_id,
        "test_code": result.test.test_code,
        "test_name": result.test.test_name,
        "sample_number": result.test.sample.sample_number,
        "order_number": result.test.sample.order.order_number,
        "patient_name": (
            f"{result.test.sample.order.patient.first_name} "
            f"{result.test.sample.order.patient.last_name}"
        )
    }), 200

@app.route("/results/<int:id>/status", methods=["PATCH"])
@roles_required("admin", "reviewer")
def update_result_status(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Retrieve result only within the user's laboratory
    result = (
        Result.query
        .join(Test, Result.test_id == Test.id)
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Result.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not result:
        return jsonify({
            "error": "Result not found"
        }), 404

    # Validate request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "status" not in data:
        return jsonify({
            "error": "status is required"
        }), 400

    if not isinstance(data["status"], str):
        return jsonify({
            "error": "Invalid result status"
        }), 400

    current_status = result.status
    new_status = data["status"].upper()

    # Prevent changes to finalized results
    if current_status == "FINAL":
        return jsonify({
            "error": "Result is already final"
        }), 400

    # Enforce PRELIMINARY -> FINAL workflow
    if current_status != "PRELIMINARY" or new_status != "FINAL":
        return jsonify({
            "error": "Invalid workflow transition",
            "current_status": current_status,
            "expected_status": "FINAL"
        }), 400

    # Update result status
     
    result.status = new_status

    # Create audit record
    audit = AuditLog(
        action="STATUS_CHANGE",
        entity_type="Result",
        entity_id=result.id,
        actor_id=str(current_user.id),
        old_values={
            "status": current_status
        },
        new_values={
            "status": new_status
        }
    )

    # Save both changes in one transaction
    try:
        db.session.add(audit)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to finalize result")

        return jsonify({
            "error": "Failed to update result status"
        }), 500

    return jsonify({
        "id": result.id,
        "test_id": result.test_id,
        "previous_status": current_status,
        "status": result.status
    }), 200

@app.route("/auth/register", methods=["POST"])
def register_user():
    # Registration is only enabled for local development.
    if not app.debug or request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"error": "Registration is disabled"}), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not all(isinstance(value, str) for value in (username, email, password)):
        return jsonify({"error": "Username, email, and password are required"}), 400

    username = username.strip()
    email = email.strip().lower()

    if not username or not email or not password:
        return jsonify({"error": "Username, email, and password cannot be empty"}), 400

    if len(username) > 80 or len(email) > 255:
        return jsonify({"error": "Username or email is too long"}), 400

    if len(password) < 12:
        return jsonify({"error": "Password must contain at least 12 characters"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409

    user = User(
        username=username,
        email=email,
        role="technician",
        is_active=True
    )

    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("User registration failed")
        return jsonify({"error": "Unable to register user"}), 500

    return jsonify({
        "message": "User registered successfully",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 201

@app.route("/auth/login", methods=["POST"])
def login_user():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Username and password are required"}), 400

    user = User.query.filter_by(username=username).first()

    if not user or not user.is_active or not user.check_password(password):
        return jsonify({"error": "Invalid username or password"}), 401

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role}
    )

    return jsonify({
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "Bearer"
    }), 200
    
@app.route("/results/<int:id>/audit", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_result_audit(id):
    # Get the logged-in user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if not current_user or current_user.laboratory_id is None:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Find the result within the user's laboratory
    result = (
        Result.query
        .join(Test, Result.test_id == Test.id)
        .join(Sample, Test.sample_id == Sample.id)
        .join(Order, Sample.order_id == Order.id)
        .join(Patient, Order.patient_id == Patient.id)
        .filter(
            Result.id == id,
            Patient.laboratory_id == current_user.laboratory_id
        )
        .first()
    )

    if not result:
        return jsonify({
            "error": "Result not found"
        }), 404

    # Retrieve audit records for the authorized result
    audit_logs = AuditLog.query.filter_by(
        entity_type="Result",
        entity_id=result.id
    ).order_by(
        AuditLog.created_at.asc(),
        AuditLog.id.asc()
    ).all()

    # Find users associated with audit records
    user_ids = {
        int(log.actor_id)
        for log in audit_logs
        if log.actor_id and str(log.actor_id).isdigit()
    }

    users = User.query.filter(
        User.id.in_(user_ids)
    ).all() if user_ids else []

    # Create username lookup
    usernames = {
        str(user.id): user.username
        for user in users
    }

    return jsonify({
        "result_id": result.id,
        "test_id": result.test_id,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "actor_id": log.actor_id,
                "actor_username": usernames.get(str(log.actor_id)),
                "old_values": log.old_values,
                "new_values": log.new_values,
                "created_at": log.created_at.isoformat()
            }
            for log in audit_logs
        ]
    }), 200



if __name__ == "__main__":
    app.run(debug=True)