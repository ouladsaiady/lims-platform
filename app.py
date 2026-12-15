
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from werkzeug.security import generate_password_hash, check_password_hash
from flask_swagger_ui import get_swaggerui_blueprint
import os
import json
import math
from dotenv import load_dotenv
load_dotenv()
from functools import wraps
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timezone
from datetime import timedelta
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import get_jwt_identity
from sqlalchemy.exc import IntegrityError, SQLAlchemyError


app = Flask(__name__)
CORS(
    app,
    resources={
        r"/*": {
            "origins": ["http://localhost:5173"]
        }
    }
)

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
    suspected_diseases = db.Column(db.JSON, nullable=True)
    investigation_notes = db.Column(db.Text, nullable=True)
    preliminary_findings = db.Column(db.Text, nullable=True)
    final_conclusion = db.Column(db.Text, nullable=True)

    patient = db.relationship("Patient", backref="orders")

    created_at = db.Column(
            db.DateTime,
            nullable=False,
            default=lambda: datetime.now(timezone.utc)
    )

def generate_sample_number(year, sample_id):
    return f"SMP-{year}-{sample_id:06d}"

class SampleType(db.Model):
    __tablename__ = "sample_types"

    id = db.Column(db.Integer, primary_key=True)
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False
    )
    name = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "laboratory_id",
            "name",
            name="uq_sample_type_laboratory_name"
        ),
    )

class Sample(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    sample_number = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("order.id"),
        nullable=True
    )

    registration_id = db.Column(
        db.Integer,
        db.ForeignKey("registrations.id"),
        nullable=True
    )

    sample_type = db.Column(
        db.String(50),
        nullable=False
    )

    sample_type_id = db.Column(
        db.Integer,
        db.ForeignKey("sample_types.id"),
        nullable=True
    )

    status = db.Column(
        db.String(50),
        nullable=False,
        default="RECEIVED"
    )

    __table_args__ = (
        db.CheckConstraint(
            "(order_id IS NOT NULL AND registration_id IS NULL) "
            "OR (order_id IS NULL AND registration_id IS NOT NULL)",
            name="ck_sample_exactly_one_parent"
        ),
    )

    order = db.relationship(
        "Order",
        backref="samples"
    )

    sample_type_definition = db.relationship("SampleType")

    registration = db.relationship(
        "Registration",
        backref="samples"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

class TestCatalog(db.Model):
    __tablename__ = "test_catalogs"

    id = db.Column(db.Integer, primary_key=True)
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False
    )
    test_code = db.Column(db.String(50), nullable=False)
    test_name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(100))
    method = db.Column(db.String(150))
    result_type = db.Column(db.String(20), nullable=False)
    unit = db.Column(db.String(50))
    qualitative_values = db.Column(db.JSON)
    qualitative_interpretations = db.Column(db.JSON)
    reference_min = db.Column(db.Float)
    reference_max = db.Column(db.Float)
    critical_min = db.Column(db.Float)
    critical_max = db.Column(db.Float)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "laboratory_id",
            "test_code",
            name="uq_test_catalog_laboratory_code"
        ),
    )

class Test(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_code = db.Column(db.String(50), nullable=False)
    test_name = db.Column(db.String(100), nullable=False)
    sample_id = db.Column(
        db.Integer,
        db.ForeignKey("sample.id"),
        nullable=False,
        index=True
    )
    catalog_id = db.Column(
        db.Integer,
        db.ForeignKey("test_catalogs.id"),
        nullable=True
    )
    status = db.Column(db.String(50), nullable=False, default="ORDERED")

    __table_args__ = (
        db.UniqueConstraint(
            "sample_id",
            "catalog_id",
            name="uq_test_sample_catalog"
        ),
    )

    sample = db.relationship("Sample", backref="tests")
    catalog = db.relationship("TestCatalog")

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
    abnormal_flag = db.Column(db.String(20))
    interpretation = db.Column(db.String(100))
    is_critical = db.Column(db.Boolean, nullable=False, default=False)
    reference_min_snapshot = db.Column(db.Float)
    reference_max_snapshot = db.Column(db.Float)
    critical_min_snapshot = db.Column(db.Float)
    critical_max_snapshot = db.Column(db.Float)
    method_snapshot = db.Column(db.String(150))
    result_type_snapshot = db.Column(db.String(20))
    qualitative_interpretations_snapshot = db.Column(db.JSON)
    qualitative_values_snapshot = db.Column(db.JSON)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reviewed_at = db.Column(db.DateTime(timezone=True))
    released_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    released_at = db.Column(db.DateTime(timezone=True))
    rejection_reason = db.Column(db.Text)
    correction_reason = db.Column(db.Text)

    test = db.relationship("Test", backref="results")
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])
    releaser = db.relationship("User", foreign_keys=[released_by])

    created_at = db.Column(
               db.DateTime,
               nullable=False,
               default=lambda: datetime.now(timezone.utc)
    ) 

class QualityControlConfiguration(db.Model):
    __tablename__ = "quality_control_configurations"

    id = db.Column(db.Integer, primary_key=True)
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )
    catalog_id = db.Column(
        db.Integer,
        db.ForeignKey("test_catalogs.id"),
        nullable=True
    )
    method = db.Column(db.String(150))
    control_type = db.Column(db.String(30), nullable=False)
    expected_value = db.Column(db.String(100), nullable=False)
    tolerance = db.Column(db.Float)
    validity_hours = db.Column(db.Integer, nullable=False, default=24)
    version = db.Column(db.Integer, nullable=False, default=1)
    is_required = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    catalog = db.relationship("TestCatalog")

    __table_args__ = (
        db.CheckConstraint(
            "catalog_id IS NOT NULL OR method IS NOT NULL",
            name="ck_qc_configuration_target"
        ),
    )

class QualityControlRecord(db.Model):
    __tablename__ = "quality_control_records"

    id = db.Column(db.Integer, primary_key=True)
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )
    configuration_id = db.Column(
        db.Integer,
        db.ForeignKey("quality_control_configurations.id"),
        nullable=False
    )
    test_id = db.Column(db.Integer, db.ForeignKey("test.id"), nullable=False)
    expected_value_snapshot = db.Column(db.String(100), nullable=False)
    tolerance_snapshot = db.Column(db.Float)
    configuration_version_snapshot = db.Column(
        db.Integer,
        nullable=False,
        default=1
    )
    observed_value = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(10), nullable=False)
    operator_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    configuration = db.relationship("QualityControlConfiguration")
    test = db.relationship("Test")
    operator = db.relationship("User")

class InvestigationUpdate(db.Model):
    __tablename__ = "investigation_updates"

    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(
        db.Integer,
        db.ForeignKey("registrations.id"),
        nullable=True,
        index=True
    )
    order_id = db.Column(
        db.Integer,
        db.ForeignKey("order.id"),
        nullable=True,
        index=True
    )
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    suspected_diseases = db.Column(db.JSON)
    investigation_notes = db.Column(db.Text)
    preliminary_findings = db.Column(db.Text)
    final_conclusion = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    registration = db.relationship("Registration")
    order = db.relationship("Order")
    actor = db.relationship("User")

    __table_args__ = (
        db.CheckConstraint(
            "(registration_id IS NOT NULL AND order_id IS NULL) OR "
            "(registration_id IS NULL AND order_id IS NOT NULL)",
            name="ck_investigation_update_exactly_one_parent"
        ),
    )

class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)

    action = db.Column(db.String(50), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)

    actor_id = db.Column(db.String(100), nullable=False)

    # Laboratory associated with this audit event
    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=True,
        index=True
    )

    # Preserve username at the time of the event
    actor_username = db.Column(
        db.String(80),
        nullable=True
    )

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

def generate_registration_number(lab_type, year, registration_id):
    prefixes = {
        "veterinary": "VET",
        "clinical": "CLN",
        "environmental": "ENV",
    }

    prefix = prefixes.get(lab_type)

    if prefix is None:
        raise ValueError("Unsupported laboratory type")

    return f"{prefix}-{year}-{registration_id:06d}"

class Registration(db.Model):
    __tablename__ = "registrations"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    registration_number = db.Column(
        db.String(50),
        nullable=False,
        unique=True
    )

    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )

    farm_id = db.Column(
        db.Integer,
        db.ForeignKey("farms.id"),
        nullable=True,
        index=True
    )

    flock_id = db.Column(
        db.Integer,
        db.ForeignKey("flocks.id"),
        nullable=True,
        index=True
    )

    registered_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    registration_type = db.Column(
        db.String(50),
        nullable=False
    )

    status = db.Column(
        db.String(50),
        nullable=False,
        default="PENDING"
    )

    context_data = db.Column(
        db.JSON,
        nullable=True
    )

    suspected_diseases = db.Column(db.JSON, nullable=True)
    investigation_notes = db.Column(db.Text, nullable=True)
    preliminary_findings = db.Column(db.Text, nullable=True)
    final_conclusion = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    laboratory = db.relationship(
        "Laboratory",
        backref="registrations"
    )

    employee = db.relationship(
        "User",
        backref="registrations"
    )

    farm = db.relationship(
        "Farm",
        backref="registrations"
    )

    flock = db.relationship(
        "Flock",
        backref="registrations"
    )

class Farm(db.Model):
    __tablename__ = "farms"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(150),
        nullable=False
    )

    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )

    location = db.Column(
        db.String(255),
        nullable=True
    )

    contact_name = db.Column(
        db.String(150),
        nullable=True
    )

    phone = db.Column(
        db.String(50),
        nullable=True
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "laboratory_id",
            "name",
            name="uq_farm_lab_name"
        ),
    )

class Flock(db.Model):
    __tablename__ = "flocks"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    flock_number = db.Column(
        db.String(50),
        nullable=False
    )

    farm_id = db.Column(
        db.Integer,
        db.ForeignKey("farms.id"),
        nullable=False,
        index=True
    )

    laboratory_id = db.Column(
        db.Integer,
        db.ForeignKey("laboratories.id"),
        nullable=False,
        index=True
    )

    species = db.Column(
        db.String(100),
        nullable=False
    )

    population = db.Column(
        db.Integer,
        nullable=True
    )

    house = db.Column(
        db.String(100),
        nullable=True
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    farm = db.relationship(
        "Farm",
        backref="flocks"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "laboratory_id",
            "flock_number",
            name="uq_flock_lab_number"
        ),
        db.CheckConstraint(
            "population IS NULL OR population >= 0",
            name="ck_flock_population_nonnegative"
        ),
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

            if user.role != "super_admin" and user.laboratory_id is not None:
                laboratory = db.session.get(Laboratory, user.laboratory_id)

                if not laboratory or not laboratory.is_active:
                    return jsonify({
                        "error": "Laboratory is inactive or unavailable"
                    }), 403

            return fn(*args, **kwargs)

        return wrapper
    

    return decorator

@app.route("/platform/laboratories", methods=["GET"])
@roles_required("super_admin")
def get_platform_laboratories():

    laboratories = Laboratory.query.order_by(
        Laboratory.id
    ).all()

    return jsonify([
        {
            "id": lab.id,
            "name": lab.name,
            "lab_type": lab.lab_type,
            "is_active": lab.is_active
        }
        for lab in laboratories
    ]), 200

@app.route("/platform/laboratories", methods=["POST"])
@roles_required("super_admin")
def create_platform_laboratory():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    name = data.get("name")
    lab_type = data.get("lab_type")

    if not isinstance(name, str) or not isinstance(lab_type, str):
        return jsonify({
            "error": "Laboratory name and type are required"
        }), 400

    name = name.strip()
    lab_type = lab_type.strip().lower()

    if not name or not lab_type:
        return jsonify({
            "error": "Laboratory name and type cannot be empty"
        }), 400

    if len(name) > 150 or len(lab_type) > 50:
        return jsonify({
            "error": "Laboratory name or type is too long"
        }), 400

    allowed_types = {"clinical", "veterinary", "environmental"}

    if lab_type not in allowed_types:
        return jsonify({
            "error": "Invalid laboratory type"
        }), 400

    existing_lab = Laboratory.query.filter_by(name=name).first()

    if existing_lab:
        return jsonify({
            "error": "Laboratory name already exists"
        }), 409

    laboratory = Laboratory(
        name=name,
        lab_type=lab_type,
        is_active=True
    )

    try:
        db.session.add(laboratory)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Laboratory creation failed")
        return jsonify({
            "error": "Unable to create laboratory"
        }), 500

    return jsonify({
        "message": "Laboratory created successfully",
        "laboratory": {
            "id": laboratory.id,
            "name": laboratory.name,
            "lab_type": laboratory.lab_type,
            "is_active": laboratory.is_active
        }
    }), 201

@app.route("/platform/laboratories/<int:laboratory_id>/admins", methods=["POST"])
@roles_required("super_admin")
def create_platform_lab_admin(laboratory_id):

    laboratory = db.session.get(Laboratory, laboratory_id)

    if not laboratory:
        return jsonify({"error": "Laboratory not found"}), 404

    if not laboratory.is_active:
        return jsonify({"error": "Laboratory is inactive"}), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not all(isinstance(v, str) for v in (username, email, password)):
        return jsonify({"error": "Invalid administrator information"}), 400

    username = username.strip()
    email = email.strip().lower()

    if not username or not email or not password:
        return jsonify({"error": "Required fields cannot be empty"}), 400

    if len(username) > 80 or len(email) > 255:
        return jsonify({"error": "Username or email is too long"}), 400

    if len(password) < 12:
        return jsonify({
            "error": "Password must contain at least 12 characters"
        }), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409

    new_admin = User(
        username=username,
        email=email,
        role="admin",
        laboratory_id=laboratory.id,
        is_active=True
    )

    new_admin.set_password(password)

    try:
        db.session.add(new_admin)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Laboratory administrator creation failed")
        return jsonify({
            "error": "Unable to create laboratory administrator"
        }), 500

    return jsonify({
        "message": "Laboratory administrator created successfully",
        "user": {
            "id": new_admin.id,
            "username": new_admin.username,
            "email": new_admin.email,
            "role": new_admin.role,
            "laboratory_id": new_admin.laboratory_id
        }
    }), 201

def record_audit(
    action,
    entity_type,
    entity_id,
    actor_id,
    old_values=None,
    new_values=None
):
    # Preserve the actor ID as a string
    actor_id = str(actor_id)

    # Default values for system-generated events
    actor_username = "System"
    laboratory_id = None

    # Resolve the authenticated employee
    if actor_id.isdigit():
        user = db.session.get(User, int(actor_id))

        if user:
            actor_username = user.username
            laboratory_id = user.laboratory_id

    # Create the audit record
    audit = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        actor_username=actor_username,
        laboratory_id=laboratory_id,
        old_values=old_values,
        new_values=new_values
    )

    # Keep audit event in the same transaction
    db.session.add(audit)

    return audit

def samples_for_laboratory(laboratory_id):
    from sqlalchemy import or_

    return (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            or_(
                Patient.laboratory_id == laboratory_id,
                Registration.laboratory_id == laboratory_id
            )
        )
    )

def sample_for_laboratory(sample_id, laboratory_id):
    return samples_for_laboratory(laboratory_id).filter(
        Sample.id == sample_id
    ).first()

def test_for_laboratory(test_id, laboratory_id):
    test = db.session.get(Test, test_id)

    if not test or not sample_for_laboratory(
        test.sample_id,
        laboratory_id
    ):
        return None

    return test

def result_for_laboratory(result_id, laboratory_id, lock=False):
    query = Result.query.filter_by(id=result_id)
    if lock:
        query = query.with_for_update()
    result = query.first()

    if not result or not test_for_laboratory(
        result.test_id,
        laboratory_id
    ):
        return None

    return result

def serialize_test_catalog(catalog):
    return {
        "id": catalog.id,
        "test_code": catalog.test_code,
        "test_name": catalog.test_name,
        "category": catalog.category,
        "method": catalog.method,
        "result_type": catalog.result_type,
        "unit": catalog.unit,
        "qualitative_values": catalog.qualitative_values,
        "qualitative_interpretations": catalog.qualitative_interpretations,
        "reference_min": catalog.reference_min,
        "reference_max": catalog.reference_max,
        "critical_min": catalog.critical_min,
        "critical_max": catalog.critical_max,
        "is_active": catalog.is_active
    }

def serialize_sample_type(sample_type):
    return {
        "id": sample_type.id,
        "name": sample_type.name,
        "is_active": sample_type.is_active
    }

def validate_test_catalog_payload(data, existing=None):
    if not isinstance(data, dict):
        return None, "A JSON object is required"

    allowed_fields = {
        "test_code",
        "test_name",
        "category",
        "method",
        "result_type",
        "unit",
        "qualitative_values",
        "qualitative_interpretations",
        "reference_min",
        "reference_max",
        "critical_min",
        "critical_max",
        "is_active"
    }
    unknown_fields = set(data) - allowed_fields

    if unknown_fields:
        return None, f"Unsupported field: {sorted(unknown_fields)[0]}"

    values = {}

    for field, max_length in (
        ("test_code", 50),
        ("test_name", 100),
        ("category", 100),
        ("method", 150),
        ("unit", 50)
    ):
        value = data.get(
            field,
            getattr(existing, field, None) if existing else None
        )

        if value is not None and not isinstance(value, str):
            return None, f"{field} must be a string"

        value = value.strip() if value is not None else None

        if field in ("test_code", "test_name") and not value:
            return None, f"{field} is required"

        if value and len(value) > max_length:
            return None, f"{field} cannot exceed {max_length} characters"

        values[field] = value or None

    result_type = data.get(
        "result_type",
        existing.result_type if existing else None
    )

    if not isinstance(result_type, str):
        return None, "result_type must be qualitative or quantitative"

    result_type = result_type.strip().lower()

    if result_type not in ("qualitative", "quantitative"):
        return None, "result_type must be qualitative or quantitative"

    values["result_type"] = result_type
    is_active = data.get(
        "is_active",
        existing.is_active if existing else True
    )

    if not isinstance(is_active, bool):
        return None, "is_active must be a boolean"

    values["is_active"] = is_active

    if result_type == "qualitative":
        choices = data.get(
            "qualitative_values",
            existing.qualitative_values if existing else None
        )

        if (
            not isinstance(choices, list)
            or not choices
            or len(choices) > 50
        ):
            return None, (
                "qualitative_values must contain between 1 and 50 values"
            )

        normalized_choices = []

        for choice in choices:
            if not isinstance(choice, str):
                return None, "Each qualitative value must be a string"

            choice = choice.strip()

            if not choice or len(choice) > 100:
                return None, (
                    "Qualitative values must be between 1 and 100 characters"
                )

            if choice.casefold() in {
                existing_choice.casefold()
                for existing_choice in normalized_choices
            }:
                return None, "Qualitative values must be unique"

            normalized_choices.append(choice)

        values["qualitative_values"] = normalized_choices
        values["reference_min"] = None
        values["reference_max"] = None
        values["critical_min"] = None
        values["critical_max"] = None

        interpretations = data.get(
            "qualitative_interpretations",
            existing.qualitative_interpretations if existing else {}
        )
        if not isinstance(interpretations, dict):
            return None, "qualitative_interpretations must be an object"
        normalized_interpretations = {}
        allowed_interpretations = {
            "positive", "negative", "detected", "not detected",
            "inconclusive"
        }
        choice_lookup = {choice.casefold(): choice for choice in normalized_choices}
        for choice, interpretation in interpretations.items():
            if (
                not isinstance(choice, str)
                or choice.casefold() not in choice_lookup
                or not isinstance(interpretation, str)
                or interpretation.strip().casefold() not in allowed_interpretations
            ):
                return None, (
                    "qualitative_interpretations must map allowed values "
                    "to Positive, Negative, Detected, Not Detected, "
                    "or Inconclusive"
                )
            normalized_interpretations[choice_lookup[choice.casefold()]] = (
                interpretation.strip()
            )
        values["qualitative_interpretations"] = normalized_interpretations
    else:
        values["qualitative_values"] = None
        values["qualitative_interpretations"] = None

        for field in (
            "reference_min",
            "reference_max",
            "critical_min",
            "critical_max"
        ):
            value = data.get(
                field,
                getattr(existing, field, None) if existing else None
            )

            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                return None, f"{field} must be a finite number or null"

            values[field] = float(value) if value is not None else None

        lower = values["reference_min"]
        upper = values["reference_max"]

        if lower is not None and upper is not None and lower > upper:
            return None, "reference_min cannot exceed reference_max"

        critical_lower = values["critical_min"]
        critical_upper = values["critical_max"]
        if (
            critical_lower is not None
            and critical_upper is not None
            and critical_lower > critical_upper
        ):
            return None, "critical_min cannot exceed critical_max"

    return values, None

def format_catalog_reference_range(catalog):
    if catalog.reference_min is None and catalog.reference_max is None:
        return None

    lower = "" if catalog.reference_min is None else str(catalog.reference_min)
    upper = "" if catalog.reference_max is None else str(catalog.reference_max)
    return f"{lower} - {upper}"

def interpret_result(catalog, result_value):
    settings = {
        "reference_min_snapshot": catalog.reference_min if catalog else None,
        "reference_max_snapshot": catalog.reference_max if catalog else None,
        "critical_min_snapshot": catalog.critical_min if catalog else None,
        "critical_max_snapshot": catalog.critical_max if catalog else None,
        "method_snapshot": catalog.method if catalog else None,
        "result_type_snapshot": catalog.result_type if catalog else None,
        "qualitative_interpretations_snapshot": (
            catalog.qualitative_interpretations if catalog else None
        ),
        "qualitative_values_snapshot": (
            catalog.qualitative_values if catalog else None
        ),
    }
    return interpret_result_from_snapshot(result_value, settings)

def interpret_result_from_snapshot(result_value, settings):
    snapshot = {
        **settings,
        "abnormal_flag": None,
        "interpretation": None,
        "is_critical": False,
    }

    if not settings.get("result_type_snapshot"):
        return snapshot

    if settings["result_type_snapshot"] == "quantitative":
        numeric_value = float(result_value)
        lower = settings.get("reference_min_snapshot")
        upper = settings.get("reference_max_snapshot")
        if lower is not None and numeric_value < lower:
            snapshot["abnormal_flag"] = "LOW"
            snapshot["interpretation"] = "LOW"
        elif upper is not None and numeric_value > upper:
            snapshot["abnormal_flag"] = "HIGH"
            snapshot["interpretation"] = "HIGH"
        elif lower is not None or upper is not None:
            snapshot["abnormal_flag"] = "NORMAL"
            snapshot["interpretation"] = "NORMAL"

        snapshot["is_critical"] = (
            (settings.get("critical_min_snapshot") is not None
             and numeric_value < settings["critical_min_snapshot"])
            or (settings.get("critical_max_snapshot") is not None
                and numeric_value > settings["critical_max_snapshot"])
        )
        return snapshot

    configured = {
        key.casefold(): value
        for key, value in (
            settings.get("qualitative_interpretations_snapshot") or {}
        ).items()
    }
    interpretation = configured.get(result_value.casefold())
    if interpretation is None:
        defaults = {
            "positive": "Positive",
            "negative": "Negative",
            "detected": "Detected",
            "not detected": "Not Detected",
            "inconclusive": "Inconclusive",
        }
        interpretation = defaults.get(result_value.casefold())
    snapshot["interpretation"] = interpretation
    if interpretation:
        if interpretation.casefold() in {"positive", "detected"}:
            snapshot["abnormal_flag"] = "ABNORMAL"
        elif interpretation.casefold() in {"negative", "not detected"}:
            snapshot["abnormal_flag"] = "NORMAL"
        else:
            snapshot["abnormal_flag"] = "INCONCLUSIVE"
    return snapshot

def required_qc_for_test(test, laboratory_id):
    query = QualityControlConfiguration.query.filter_by(
        laboratory_id=laboratory_id,
        is_active=True,
        is_required=True
    ).order_by(QualityControlConfiguration.id).with_for_update()
    matching = []
    for configuration in query.all():
        if (
            configuration.catalog_id is not None
            and configuration.catalog_id == test.catalog_id
        ) or (
            configuration.method
            and test.catalog
            and configuration.method.casefold()
            == (test.catalog.method or "").casefold()
        ):
            matching.append(configuration)
    return matching

def qc_release_check(test, laboratory_id):
    db.session.query(Laboratory.id).filter_by(
        id=laboratory_id
    ).with_for_update().first()
    missing = []
    now = datetime.now(timezone.utc)

    def as_utc(value):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    for configuration in required_qc_for_test(test, laboratory_id):
        record = QualityControlRecord.query.filter_by(
            configuration_id=configuration.id,
            test_id=test.id,
            laboratory_id=laboratory_id
        ).order_by(
            QualityControlRecord.created_at.desc(),
            QualityControlRecord.id.desc()
        ).first()
        stale = False
        if record:
            recorded_at = as_utc(record.created_at)
            test_created_at = as_utc(test.created_at)
            stale = (
                recorded_at < now - timedelta(hours=configuration.validity_hours)
                or recorded_at < test_created_at
            )
        if (
            not record
            or record.status != "PASS"
            or record.configuration_version_snapshot != configuration.version
            or stale
        ):
            missing.append({
                "configuration_id": configuration.id,
                "control_type": configuration.control_type,
                "status": (
                    "STALE"
                    if record and stale
                    else record.status if record else "INCOMPLETE"
                )
            })
    return missing

def serialize_result(result):
    sample = result.test.sample
    return {
        "id": result.id,
        "result_value": result.result_value,
        "unit": result.unit,
        "reference_range": result.reference_range,
        "reference_min": result.reference_min_snapshot,
        "reference_max": result.reference_max_snapshot,
        "abnormal_flag": result.abnormal_flag,
        "interpretation": result.interpretation,
        "is_critical": result.is_critical,
        "method": result.method_snapshot,
        "status": result.status,
        "test_id": result.test_id,
        "test_code": result.test.test_code,
        "test_name": result.test.test_name,
        "catalog_id": result.test.catalog_id,
        "sample_id": sample.id,
        "sample_number": sample.sample_number,
        "reviewed_by": result.reviewed_by,
        "reviewed_at": result.reviewed_at.isoformat()
            if result.reviewed_at else None,
        "reviewer_name": result.reviewer.username if result.reviewer else None,
        "released_by": result.released_by,
        "released_at": result.released_at.isoformat()
            if result.released_at else None,
        "releaser_name": result.releaser.username if result.releaser else None,
        "rejection_reason": result.rejection_reason,
        **sample_parent_details(sample),
        "created_at": result.created_at.isoformat()
    }

def sample_parent_details(sample):
    if sample.registration_id:
        registration = sample.registration
        farm = registration.farm if registration else None
        flock = registration.flock if registration else None
        return {
            "registration_number": (
                registration.registration_number
                if registration else None
            ),
            "registration_id": registration.id if registration else None,
            "order_id": None,
            "registration_type": (
                registration.registration_type
                if registration else None
            ),
            "order_number": None,
            "patient_name": None,
            "patient_id": None,
            "farm_id": farm.id if farm else None,
            "farm_name": farm.name if farm else None,
            "flock_id": flock.id if flock else None,
            "flock_number": flock.flock_number if flock else None,
            "species": flock.species if flock else None,
            "context_data": (
                registration.context_data
                if registration else None
            )
        }

    if sample.order:
        return {
            "registration_number": None,
            "registration_id": None,
            "order_id": sample.order.id,
            "registration_type": None,
            "order_number": sample.order.order_number,
            "patient_name": (
                f"{sample.order.patient.first_name} "
                f"{sample.order.patient.last_name}"
            ),
            "patient_id": sample.order.patient_id,
            "farm_id": None,
            "farm_name": None,
            "flock_id": None,
            "flock_number": None,
            "species": None,
            "context_data": None
        }

    return {
        "registration_number": None,
        "registration_id": None,
        "order_id": None,
        "registration_type": None,
        "order_number": None,
        "patient_name": None,
        "patient_id": None,
        "farm_id": None,
        "farm_name": None,
        "flock_id": None,
        "flock_number": None,
        "species": None,
        "context_data": None
    }

def validate_registration_context(data):
    context_data = data.get("context_data")

    if context_data is None:
        return None, None

    if not isinstance(context_data, dict):
        return None, "context_data must be an object"

    if any(
        not isinstance(key, str) or not key or len(key) > 100
        for key in context_data
    ):
        return None, "context_data keys must be non-empty strings up to 100 characters"

    try:
        encoded_context = json.dumps(
            context_data,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":")
        )
    except (TypeError, ValueError):
        return None, "context_data must contain valid JSON values"

    if len(encoded_context.encode("utf-8")) > 8192:
        return None, "context_data cannot exceed 8192 bytes"

    return context_data, None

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

    try:
        # Add patient to the database
        db.session.add(patient)

        # Generate the patient ID before recording the audit event
        db.session.flush()

        # Record patient creation
        record_audit(
            action="CREATE",
            entity_type="Patient",
            entity_id=patient.id,
            actor_id=get_jwt_identity(),
            new_values={
                "laboratory_id": patient.laboratory_id,
                "medical_record_number": patient.medical_record_number
            }
        )

        # Save patient and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create patient")

        return jsonify({
            "error": "Failed to create patient"
        }), 500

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

   # Capture only which fields changed, without copying patient PHI
    changes = {}

    new_values = {
        "first_name": data["first_name"],
        "last_name": data["last_name"],
        "date_of_birth": date_of_birth,
        "medical_record_number": data["medical_record_number"]
    }

    for field, new_value in new_values.items():
        old_value = getattr(patient, field)

        if old_value != new_value:
            changes[field] = True

    try:
        # Update permitted fields
        patient.first_name = data["first_name"]
        patient.last_name = data["last_name"]
        patient.date_of_birth = date_of_birth
        patient.medical_record_number = data["medical_record_number"]

        # Record the update only if something actually changed
        if changes:
            record_audit(
                action="UPDATE",
                entity_type="Patient",
                entity_id=patient.id,
                actor_id=user_id,
                old_values={
                    "changed_fields": list(changes.keys())
                },
                new_values={
                    "changed_fields": list(changes.keys())
                }
            )

        # Save patient changes and audit event together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to update patient")

        return jsonify({
            "error": "Failed to update patient"
        }), 500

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

    try:
        # Record deletion before removing the patient
        record_audit(
            action="DELETE",
            entity_type="Patient",
            entity_id=patient.id,
            actor_id=user_id,
            old_values={
                "laboratory_id": patient.laboratory_id
            }
        )

        # Delete patient and save the audit event together
        db.session.delete(patient)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to delete patient")

        return jsonify({
            "error": "Failed to delete patient"
        }), 500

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

    try:
        # Add the order
        db.session.add(order)

        # Generate the order ID before recording the audit
        db.session.flush()

        # Record order creation
        record_audit(
            action="CREATE",
            entity_type="Order",
            entity_id=order.id,
            actor_id=user_id,
            new_values={
                "patient_id": order.patient_id,
                "status": order.status,
                "laboratory_id": current_user.laboratory_id
            }
        )

        # Save order and audit event together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create order")

        return jsonify({
            "error": "Failed to create order"
        }), 500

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
            "suspected_diseases": order.suspected_diseases or [],
            "investigation_notes": order.investigation_notes,
            "preliminary_findings": order.preliminary_findings,
            "final_conclusion": order.final_conclusion,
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
        "status": order.status,
        "suspected_diseases": order.suspected_diseases or [],
        "investigation_notes": order.investigation_notes,
        "preliminary_findings": order.preliminary_findings,
        "final_conclusion": order.final_conclusion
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
    # Get the authenticated employee
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to an active laboratory"
        }), 403

    # Verify laboratory is active
    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Validate JSON request body
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "A JSON request body is required"
        }), 400

    sample_number = data.get("sample_number")

    if not isinstance(sample_number, str) or not sample_number.strip():
        return jsonify({"error": "sample_number is required"}), 400

    sample_type_id = data.get("sample_type_id")
    sample_type_definition = None

    if sample_type_id is not None:
        if type(sample_type_id) is not int:
            return jsonify({"error": "sample_type_id must be an integer"}), 400

        sample_type_definition = SampleType.query.filter_by(
            id=sample_type_id,
            laboratory_id=current_user.laboratory_id,
            is_active=True
        ).first()

        if not sample_type_definition:
            return jsonify({"error": "Sample type not found"}), 404

        sample_type_name = sample_type_definition.name
    else:
        sample_type_name = data.get("sample_type")

        if not isinstance(sample_type_name, str) or not sample_type_name.strip():
            return jsonify({"error": "sample_type is required"}), 400

        sample_type_name = sample_type_name.strip()

    if len(sample_type_name) > 50:
        return jsonify({"error": "sample_type cannot exceed 50 characters"}), 400

    # A sample must belong to exactly one parent
    order_id = data.get("order_id")
    registration_id = data.get("registration_id")

    if (order_id is None) == (registration_id is None):
        return jsonify({
            "error": (
                "Provide either order_id or registration_id, "
                "but not both"
            )
        }), 400

    order = None
    registration = None

    # -------------------------------------------------
    # Clinical workflow: Order -> Sample
    # -------------------------------------------------
    if order_id is not None:

        if type(order_id) is not int:
            return jsonify({
                "error": "order_id must be an integer"
            }), 400

        # Verify order belongs to employee's laboratory
        order = (
            Order.query
            .join(Patient, Order.patient_id == Patient.id)
            .filter(
                Order.id == order_id,
                Patient.laboratory_id == current_user.laboratory_id
            )
            .first()
        )

        if not order:
            return jsonify({
                "error": "Order not found"
            }), 404

    # -------------------------------------------------
    # Registration workflow: Registration -> Sample
    # -------------------------------------------------
    else:

        if type(registration_id) is not int:
            return jsonify({
                "error": "registration_id must be an integer"
            }), 400

        # Verify registration belongs to employee's laboratory
        registration = (
            Registration.query
            .filter_by(
                id=registration_id,
                laboratory_id=current_user.laboratory_id
            )
            .first()
        )

        if not registration:
            return jsonify({
                "error": "Registration not found"
            }), 404

    # -------------------------------------------------
    # Prevent duplicate sample numbers
    # -------------------------------------------------
    existing_sample = Sample.query.filter_by(
        sample_number=data["sample_number"]
    ).first()

    if existing_sample:
        return jsonify({
            "error": "Sample number already exists"
        }), 409

    # -------------------------------------------------
    # Validate sample status
    # -------------------------------------------------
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

    # -------------------------------------------------
    # Create sample
    # -------------------------------------------------
    sample = Sample(
        sample_number=sample_number.strip(),
        order_id=order.id if order else None,
        registration_id=registration.id if registration else None,
        sample_type=sample_type_name,
        sample_type_id=(
            sample_type_definition.id
            if sample_type_definition else None
        ),
        status=sample_status
    )

    try:
        db.session.add(sample)

        # Generate sample ID before audit logging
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
                "registration_id": sample.registration_id,
                "sample_type": sample.sample_type,
                "sample_type_id": sample.sample_type_id,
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

    # -------------------------------------------------
    # Return created sample
    # -------------------------------------------------
    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "order_id": sample.order_id,
        "registration_id": sample.registration_id,
        "sample_type": sample.sample_type,
        "sample_type_id": sample.sample_type_id,
        "status": sample.status
    }), 201

@app.route("/samples/by-number/<string:sample_number>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample_by_number(sample_number):
    from sqlalchemy import or_

    # Get authenticated user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to an active laboratory"
        }), 403

    # Verify laboratory is active
    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find sample belonging to the authenticated laboratory
    sample = (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            Sample.sample_number == sample_number,
            or_(
                Patient.laboratory_id == current_user.laboratory_id,
                Registration.laboratory_id == current_user.laboratory_id
            )
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Return information for clinical or registration-based samples
    if sample.order_id is not None:
        order_number = sample.order.order_number
        patient_id = sample.order.patient_id
        patient_name = (
            f"{sample.order.patient.first_name} "
            f"{sample.order.patient.last_name}"
        )
        registration_number = None
    else:
        order_number = None
        patient_id = None
        patient_name = None
        registration_number = (
            sample.registration.registration_number
            if sample.registration else None
        )

    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "order_id": sample.order_id,
        "order_number": order_number,
        "patient_id": patient_id,
        "patient_name": patient_name,
        "registration_id": sample.registration_id,
        "registration_number": registration_number,
        "sample_type": sample.sample_type,
        "sample_type_id": sample.sample_type_id,
        "status": sample.status
    }), 200

@app.route("/samples", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_samples():
    from sqlalchemy import or_

    # Get authenticated employee
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Optional status filter
    status = request.args.get("status")

    # Include both clinical and registration-based samples
    query = (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            or_(
                Patient.laboratory_id == current_user.laboratory_id,
                Registration.laboratory_id == current_user.laboratory_id
            )
        )
    )

    if status:
        query = query.filter(
            Sample.status == status.upper()
        )

    samples = query.order_by(Sample.id.desc()).all()

    sample_list = []

    for sample in samples:
        parent_details = sample_parent_details(sample)

        sample_list.append({
            "id": sample.id,
            "sample_number": sample.sample_number,
            "order_id": sample.order_id,
            "registration_id": sample.registration_id,
            **parent_details,
            "sample_type": sample.sample_type,
            "sample_type_id": sample.sample_type_id,
            "status": sample.status,
            "created_at": sample.created_at.isoformat()
        })

    return jsonify(sample_list), 200

@app.route("/samples/<int:id>", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample(id):
    from sqlalchemy import or_

    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find sample within the authenticated laboratory
    sample = (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            Sample.id == id,
            or_(
                Patient.laboratory_id == current_user.laboratory_id,
                Registration.laboratory_id == current_user.laboratory_id
            )
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    parent_details = sample_parent_details(sample)

    # Find who originally created/registered the sample
    creation_audit = (
        AuditLog.query
        .filter_by(
            entity_type="Sample",
            entity_id=sample.id,
            laboratory_id=current_user.laboratory_id,
            action="CREATE"
        )
        .order_by(
            AuditLog.created_at.asc(),
            AuditLog.id.asc()
        )
        .first()
    )

    # Find the most recent actual sample update
    last_update_audit = (
        AuditLog.query
        .filter(
            AuditLog.entity_type == "Sample",
            AuditLog.entity_id == sample.id,
            AuditLog.laboratory_id == current_user.laboratory_id,
            AuditLog.action.in_(["UPDATE", "UPDATE_STATUS", "STATUS_CHANGE"])
        )
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
        .first()
    )

        # Retrieve operational sample activity
    activity_logs = (
        AuditLog.query
        .filter(
            AuditLog.entity_type == "Sample",
            AuditLog.entity_id == sample.id,
            AuditLog.laboratory_id == current_user.laboratory_id,
            AuditLog.action.in_(
                ["CREATE", "UPDATE_STATUS"]
            )
        )
        .order_by(
            AuditLog.created_at.asc(),
            AuditLog.id.asc()
        )
        .all()
    )

    activity = []

    for log in activity_logs:
        if log.action == "CREATE":
            description = "Sample registered"

        elif log.action == "UPDATE_STATUS":
            old_status = (log.old_values or {}).get("status")
            new_status = (log.new_values or {}).get("status")

            # Ignore records without an actual status change
            if old_status == new_status:
                continue

            descriptions = {
                "PROCESSING": "Processing started",
                "TESTING": "Testing started",
                "COMPLETED": "Sample completed"
            }

            description = descriptions.get(
                new_status,
                "Sample status changed"
            )

        else:
            continue

        activity.append({
            "employee": log.actor_username or "Unknown",
            "activity": description,
            "timestamp": log.created_at.isoformat()
        })

    return jsonify({
        "id": sample.id,
        "sample_number": sample.sample_number,
        "order_id": sample.order_id,
        "registration_id": sample.registration_id,
        **parent_details,
        "sample_type": sample.sample_type,
        "sample_type_id": sample.sample_type_id,
        "status": sample.status,

        # Sample receipt information
        "received_by": (
            creation_audit.actor_username
            if creation_audit else None
        ),
        "received_at": (
            creation_audit.created_at.isoformat()
            if creation_audit else None
        ),

        # Last actual update information
        "last_updated_by": (
            last_update_audit.actor_username
            if last_update_audit else None
        ),
        "last_updated_at": (
            last_update_audit.created_at.isoformat()
            if last_update_audit else None
        ),

        "activity": activity
    }), 200

@app.route("/samples/<int:id>/status", methods=["PATCH"])
@roles_required("admin", "technician")
def update_sample_status(id):
    from sqlalchemy import or_

    # Get the authenticated user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to an active laboratory"
        }), 403

    # Verify laboratory is active
    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find sample within the authenticated laboratory
    # Supports both clinical orders and registrations
    sample = (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            Sample.id == id,
            or_(
                Patient.laboratory_id == current_user.laboratory_id,
                Registration.laboratory_id == current_user.laboratory_id
            )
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

    # Completed samples cannot be changed
    if current_status == "COMPLETED":
        return jsonify({
            "error": "Sample is already completed"
        }), 400

    expected_status = workflow.get(current_status)

    # Enforce the next valid status
    if new_status != expected_status:
        return jsonify({
            "error": "Invalid workflow transition",
            "current_status": current_status,
            "expected_status": expected_status
        }), 400

    try:
        # Update sample status
        sample.status = new_status

        # Record audit event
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

        # Commit status change and audit event together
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
    from sqlalchemy import or_

    # Get the authenticated user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to an active laboratory"
        }), 403

    # Verify laboratory is active
    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find the sample within the authenticated laboratory
    # Supports both clinical orders and registrations
    sample = (
        Sample.query
        .outerjoin(Order, Sample.order_id == Order.id)
        .outerjoin(Patient, Order.patient_id == Patient.id)
        .outerjoin(
            Registration,
            Sample.registration_id == Registration.id
        )
        .filter(
            Sample.id == id,
            or_(
                Patient.laboratory_id == current_user.laboratory_id,
                Registration.laboratory_id == current_user.laboratory_id
            )
        )
        .first()
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    # Retrieve audit records for this sample and laboratory
    audit_logs = (
        AuditLog.query
        .filter_by(
            entity_type="Sample",
            entity_id=sample.id,
            laboratory_id=current_user.laboratory_id
        )
        .order_by(
            AuditLog.created_at.asc(),
            AuditLog.id.asc()
        )
        .all()
    )

    # Find users associated with audit records
    user_ids = {
        int(log.actor_id)
        for log in audit_logs
        if log.actor_id and str(log.actor_id).isdigit()
    }

    users = (
        User.query.filter(
            User.id.in_(user_ids)
        ).all()
        if user_ids else []
    )

    # Create username lookup dictionary
    usernames = {
        str(user.id): user.username
        for user in users
    }

    # Return complete sample audit history
    return jsonify({
        "sample_id": sample.id,
        "sample_number": sample.sample_number,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "actor_id": log.actor_id,
                "actor_username": (
                    log.actor_username
                    or usernames.get(str(log.actor_id))
                    or "Unknown"
                ),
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
            "sample_type_id": sample.sample_type_id,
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

    # Validate sample ID
    if "sample_id" not in data:
        return jsonify({"error": "sample_id is required"}), 400

    if not isinstance(data["sample_id"], int) or isinstance(data["sample_id"], bool):
        return jsonify({
            "error": "sample_id must be an integer"
        }), 400

    sample = sample_for_laboratory(
        data["sample_id"],
        current_user.laboratory_id
    )

    if not sample:
        return jsonify({
            "error": "Sample not found"
        }), 404

    catalog_id = data.get("catalog_id")
    catalog = None

    if catalog_id is not None:
        if type(catalog_id) is not int:
            return jsonify({"error": "catalog_id must be an integer"}), 400

        catalog = TestCatalog.query.filter_by(
            id=catalog_id,
            laboratory_id=current_user.laboratory_id,
            is_active=True
        ).first()

        if not catalog:
            return jsonify({"error": "Test catalog entry not found"}), 404

        for field, catalog_value in (
            ("test_code", catalog.test_code),
            ("test_name", catalog.test_name)
        ):
            if field in data and data[field] != catalog_value:
                return jsonify({
                    "error": f"{field} must match the selected catalog entry"
                }), 400

        if Test.query.filter_by(
            sample_id=sample.id,
            catalog_id=catalog.id
        ).first():
            return jsonify({
                "error": "This catalog test is already assigned to the sample"
            }), 409

        test_code = catalog.test_code
        test_name = catalog.test_name
    else:
        test_code = data.get("test_code")
        test_name = data.get("test_name")

        if not isinstance(test_code, str) or not test_code.strip():
            return jsonify({"error": "test_code is required"}), 400

        if not isinstance(test_name, str) or not test_name.strip():
            return jsonify({"error": "test_name is required"}), 400

        test_code = test_code.strip()
        test_name = test_name.strip()

        if len(test_code) > 50 or len(test_name) > 100:
            return jsonify({"error": "Test code or name is too long"}), 400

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
        test_code=test_code,
        test_name=test_name,
        sample_id=sample.id,
        catalog_id=catalog.id if catalog else None,
        status=test_status
    )

    try:
        db.session.add(test)
        db.session.flush()

        record_audit(
            action="CREATE",
            entity_type="Test",
            entity_id=test.id,
            actor_id=user_id,
            new_values={
                "test_code": test.test_code,
                "test_name": test.test_name,
                "sample_id": test.sample_id,
                "catalog_id": test.catalog_id,
                "status": test.status
            }
        )

        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "This catalog test is already assigned to the sample"
        }), 409
    except SQLAlchemyError:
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
        "catalog_id": test.catalog_id,
        "catalog": (
            serialize_test_catalog(test.catalog)
            if test.catalog else None
        ),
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

    authorized_sample_ids = samples_for_laboratory(
        current_user.laboratory_id
    ).with_entities(Sample.id)

    tests = Test.query.filter(
        Test.sample_id.in_(authorized_sample_ids)
    ).order_by(Test.created_at.desc(), Test.id.desc()).all()

    test_list = []

    for test in tests:
        parent_details = sample_parent_details(test.sample)
        test_list.append({
            "id": test.id,
            "test_code": test.test_code,
            "test_name": test.test_name,
            "sample_id": test.sample_id,
            "catalog_id": test.catalog_id,
            "catalog": (
                serialize_test_catalog(test.catalog)
                if test.catalog else None
            ),
            "sample_number": test.sample.sample_number,
            **parent_details,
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

    test = test_for_laboratory(id, current_user.laboratory_id)

    if not test:
        return jsonify({
            "error": "Test not found"
        }), 404

    return jsonify({
        "id": test.id,
        "test_code": test.test_code,
        "test_name": test.test_name,
        "sample_id": test.sample_id,
        "catalog_id": test.catalog_id,
        "catalog": (
            serialize_test_catalog(test.catalog)
            if test.catalog else None
        ),
        "sample_number": test.sample.sample_number,
        **sample_parent_details(test.sample),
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

    test = test_for_laboratory(id, current_user.laboratory_id)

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

        record_audit(
            action="STATUS_CHANGE",
            entity_type="Test",
            entity_id=test.id,
            actor_id=user_id,
            old_values={"status": current_status},
            new_values={"status": new_status}
        )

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

    sample = sample_for_laboratory(
        id,
        current_user.laboratory_id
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
            "catalog_id": test.catalog_id,
            "catalog": (
                serialize_test_catalog(test.catalog)
                if test.catalog else None
            ),
            "status": test.status
        })

    return jsonify({
        "sample_id": sample.id,
        "sample_number": sample.sample_number,
        **sample_parent_details(sample),
        "tests": tests
    }), 200

@app.route("/catalog/tests", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_test_catalog():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    query = TestCatalog.query.filter_by(
        laboratory_id=current_user.laboratory_id
    )

    if not (
        request.args.get("include_inactive") == "true"
        and current_user.role == "admin"
    ):
        query = query.filter_by(is_active=True)

    catalogs = query.order_by(
        TestCatalog.test_name,
        TestCatalog.id
    ).all()

    return jsonify([
        serialize_test_catalog(catalog)
        for catalog in catalogs
    ]), 200

@app.route("/catalog/tests", methods=["POST"])
@roles_required("admin")
def create_test_catalog():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    data = request.get_json(silent=True)
    values, error = validate_test_catalog_payload(data)

    if error:
        return jsonify({"error": error}), 400

    catalog = TestCatalog(
        laboratory_id=current_user.laboratory_id,
        **values
    )

    try:
        db.session.add(catalog)
        db.session.flush()
        record_audit(
            action="CREATE",
            entity_type="TestCatalog",
            entity_id=catalog.id,
            actor_id=user_id,
            new_values=serialize_test_catalog(catalog)
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "A test with this code already exists in this laboratory"
        }), 409
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Test catalog creation failed")
        return jsonify({"error": "Unable to create test catalog entry"}), 500

    return jsonify(serialize_test_catalog(catalog)), 201

@app.route("/catalog/tests/<int:catalog_id>", methods=["PATCH"])
@roles_required("admin")
def update_test_catalog(catalog_id):
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    catalog = TestCatalog.query.filter_by(
        id=catalog_id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not catalog:
        return jsonify({"error": "Test catalog entry not found"}), 404

    data = request.get_json(silent=True)
    values, error = validate_test_catalog_payload(data, existing=catalog)

    if error:
        return jsonify({"error": error}), 400

    old_values = serialize_test_catalog(catalog)

    for field, value in values.items():
        setattr(catalog, field, value)

    try:
        record_audit(
            action="UPDATE",
            entity_type="TestCatalog",
            entity_id=catalog.id,
            actor_id=user_id,
            old_values=old_values,
            new_values=serialize_test_catalog(catalog)
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "A test with this code already exists in this laboratory"
        }), 409
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Test catalog update failed")
        return jsonify({"error": "Unable to update test catalog entry"}), 500

    return jsonify(serialize_test_catalog(catalog)), 200

@app.route("/catalog/sample-types", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_sample_types():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    query = SampleType.query.filter_by(
        laboratory_id=current_user.laboratory_id
    )

    if not (
        request.args.get("include_inactive") == "true"
        and current_user.role == "admin"
    ):
        query = query.filter_by(is_active=True)

    sample_types = query.order_by(SampleType.name, SampleType.id).all()

    return jsonify([
        serialize_sample_type(sample_type)
        for sample_type in sample_types
    ]), 200

@app.route("/catalog/sample-types", methods=["POST"])
@roles_required("admin")
def create_sample_type():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "name is required"}), 400

    name = name.strip()

    if len(name) > 100:
        return jsonify({"error": "name cannot exceed 100 characters"}), 400

    sample_type = SampleType(
        laboratory_id=current_user.laboratory_id,
        name=name
    )

    try:
        db.session.add(sample_type)
        db.session.flush()
        record_audit(
            action="CREATE",
            entity_type="SampleType",
            entity_id=sample_type.id,
            actor_id=user_id,
            new_values=serialize_sample_type(sample_type)
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "This sample type already exists in this laboratory"
        }), 409
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Sample type creation failed")
        return jsonify({"error": "Unable to create sample type"}), 500

    return jsonify(serialize_sample_type(sample_type)), 201

@app.route("/catalog/sample-types/<int:sample_type_id>", methods=["PATCH"])
@roles_required("admin")
def update_sample_type(sample_type_id):
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    sample_type = SampleType.query.filter_by(
        id=sample_type_id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not sample_type:
        return jsonify({"error": "Sample type not found"}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or set(data) - {"name", "is_active"}:
        return jsonify({"error": "Only name and is_active can be updated"}), 400

    if not data:
        return jsonify({"error": "At least one field is required"}), 400

    old_values = serialize_sample_type(sample_type)

    if "name" in data:
        name = data["name"]

        if not isinstance(name, str) or not name.strip():
            return jsonify({"error": "name must be a non-empty string"}), 400

        name = name.strip()

        if len(name) > 100:
            return jsonify({"error": "name cannot exceed 100 characters"}), 400

        sample_type.name = name

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active must be a boolean"}), 400

        sample_type.is_active = data["is_active"]

    try:
        record_audit(
            action="UPDATE",
            entity_type="SampleType",
            entity_id=sample_type.id,
            actor_id=user_id,
            old_values=old_values,
            new_values=serialize_sample_type(sample_type)
        )
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "This sample type already exists in this laboratory"
        }), 409
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Sample type update failed")
        return jsonify({"error": "Unable to update sample type"}), 500

    return jsonify(serialize_sample_type(sample_type)), 200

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

    raw_result_value = data["result_value"]

    if isinstance(raw_result_value, bool) or not isinstance(
        raw_result_value,
        (str, int, float)
    ):
        return jsonify({
            "error": "result_value must be text or a finite number"
        }), 400

    if isinstance(raw_result_value, float) and not math.isfinite(
        raw_result_value
    ):
        return jsonify({
            "error": "result_value must be finite"
        }), 400

    result_value = str(raw_result_value).strip()

    if not result_value or len(result_value) > 100:
        return jsonify({
            "error": "result_value must be between 1 and 100 characters"
        }), 400

    optional_result_fields = {
        "unit": 50,
        "reference_range": 100
    }

    normalized_optional_values = {}

    for field, max_length in optional_result_fields.items():
        value = data.get(field)

        if value is not None and not isinstance(value, str):
            return jsonify({
                "error": f"{field} must be a string"
            }), 400

        value = value.strip() if value else None

        if value and len(value) > max_length:
            return jsonify({
                "error": f"{field} cannot exceed {max_length} characters"
            }), 400

        normalized_optional_values[field] = value or None

    # Validate test ID
    if not isinstance(data["test_id"], int) or isinstance(data["test_id"], bool):
        return jsonify({
            "error": "test_id must be an integer"
        }), 400

    test = test_for_laboratory(
        data["test_id"],
        current_user.laboratory_id
    )

    if not test:
        return jsonify({
            "error": "Test not found"
        }), 404

    catalog = test.catalog

    if test.catalog_id and (
        not catalog
        or catalog.laboratory_id != current_user.laboratory_id
    ):
        return jsonify({
            "error": "Assigned test catalog is unavailable"
        }), 409

    if catalog and catalog.result_type == "qualitative":
        matching_value = next(
            (
                value for value in (catalog.qualitative_values or [])
                if value.casefold() == result_value.casefold()
            ),
            None
        )

        if matching_value is None:
            return jsonify({
                "error": "result_value is not an allowed catalog value",
                "allowed_values": catalog.qualitative_values or []
            }), 400

        result_value = matching_value
        expected_unit = catalog.unit

        if normalized_optional_values["unit"] and (
            normalized_optional_values["unit"] != expected_unit
        ):
            return jsonify({"error": "unit does not match the test catalog"}), 400

        normalized_optional_values["unit"] = expected_unit
        normalized_optional_values["reference_range"] = None
    elif catalog and catalog.result_type == "quantitative":
        try:
            numeric_value = float(result_value)
        except ValueError:
            return jsonify({
                "error": "result_value must be numeric for this test"
            }), 400

        if not math.isfinite(numeric_value):
            return jsonify({
                "error": "result_value must be a finite number"
            }), 400

        expected_unit = catalog.unit
        supplied_unit = normalized_optional_values["unit"]

        if supplied_unit and supplied_unit != expected_unit:
            return jsonify({"error": "unit does not match the test catalog"}), 400

        normalized_optional_values["unit"] = expected_unit or supplied_unit
        configured_range = format_catalog_reference_range(catalog)

        if configured_range is not None:
            normalized_optional_values["reference_range"] = configured_range

    interpretation_snapshot = interpret_result(catalog, result_value)

    # Validate result status
    allowed_result_statuses = ["DRAFT", "PRELIMINARY"]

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
            "allowed_statuses": allowed_result_statuses,
            "message": "Final results must be approved through review"
        }), 400

    # Create the result
    result = Result(
        test_id=test.id,
        result_value=result_value,
        unit=normalized_optional_values["unit"],
        reference_range=normalized_optional_values["reference_range"],
        status=result_status,
        **interpretation_snapshot
    )

    try:
        db.session.add(result)
        db.session.flush()

        record_audit(
            action="CREATE",
            entity_type="Result",
            entity_id=result.id,
            actor_id=str(current_user.id),
            old_values=None,
            new_values={
                "test_id": result.test_id,
                "catalog_id": test.catalog_id,
                "result_value": result.result_value,
                "unit": result.unit,
                "reference_range": result.reference_range,
                "abnormal_flag": result.abnormal_flag,
                "interpretation": result.interpretation,
                "is_critical": result.is_critical,
                "method": result.method_snapshot,
                "reference_min": result.reference_min_snapshot,
                "reference_max": result.reference_max_snapshot,
                "status": result.status
            }
        )

        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to create result")

        return jsonify({
            "error": "Failed to create result"
        }), 500

    response_data = serialize_result(result)
    response_data["catalog_id"] = test.catalog_id
    return jsonify(response_data), 201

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

    authorized_sample_ids = samples_for_laboratory(
        current_user.laboratory_id
    ).with_entities(Sample.id)
    authorized_test_ids = Test.query.filter(
        Test.sample_id.in_(authorized_sample_ids)
    ).with_entities(Test.id)

    results = Result.query.filter(
        Result.test_id.in_(authorized_test_ids)
    ).order_by(Result.created_at.desc(), Result.id.desc()).all()

    result_list = []

    for result in results:
        result_list.append(serialize_result(result))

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

    result = result_for_laboratory(
        id,
        current_user.laboratory_id
    )

    if not result:
        return jsonify({
            "error": "Result not found"
        }), 404

    return jsonify(serialize_result(result)), 200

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

    result = result_for_laboratory(
        id,
        current_user.laboratory_id,
        lock=True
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

    current_status = result.status.upper()
    new_status = data["status"].upper()
    reason = data.get("reason")
    if reason is not None and (
        not isinstance(reason, str) or len(reason.strip()) > 2000
    ):
        return jsonify({"error": "reason must be text up to 2000 characters"}), 400
    reason = reason.strip() if isinstance(reason, str) else None

    if current_status in {"RELEASED", "FINAL"}:
        return jsonify({"error": "Released results cannot be modified"}), 409

    if new_status == "PENDING_REVIEW":
        if current_status not in {"DRAFT", "PRELIMINARY", "REJECTED"}:
            return jsonify({"error": "Invalid workflow transition"}), 400
        if current_user.role not in {"admin", "technician"}:
            return jsonify({"error": "Only laboratory staff can submit results for review"}), 403
    elif new_status in {"APPROVED", "REJECTED"}:
        if current_status != "PENDING_REVIEW":
            return jsonify({"error": "Only results pending review can be approved or rejected"}), 400
        if current_user.role not in {"admin", "reviewer"}:
            return jsonify({"error": "Only reviewers or administrators can review results"}), 403
        if new_status == "REJECTED" and not reason:
            return jsonify({"error": "A reason is required to reject a result"}), 400
    elif new_status == "RELEASED":
        if current_user.role not in {"admin", "reviewer"}:
            return jsonify({"error": "Only reviewers or administrators can release results"}), 403
        if current_status != "APPROVED":
            return jsonify({"error": "Only approved results can be released"}), 400
        qc_issues = qc_release_check(result.test, current_user.laboratory_id)
        if qc_issues:
            return jsonify({
                "error": "Required quality control is incomplete or failed",
                "quality_control": qc_issues
            }), 409
    else:
        return jsonify({
            "error": "Invalid result status",
            "allowed_statuses": [
                "PENDING_REVIEW", "APPROVED", "REJECTED", "RELEASED"
            ]
        }), 400

    previous_values = {
        "status": result.status,
        "rejection_reason": result.rejection_reason
    }
    result.status = new_status
    if new_status == "APPROVED":
        result.reviewed_by = current_user.id
        result.reviewed_at = datetime.now(timezone.utc)
        result.rejection_reason = None
    elif new_status == "REJECTED":
        result.rejection_reason = reason
    elif new_status == "RELEASED":
        result.released_by = current_user.id
        result.released_at = datetime.now(timezone.utc)
    elif new_status == "PENDING_REVIEW":
        result.rejection_reason = None

    # Save the status change and audit event together
    try:
        record_audit(
            action="STATUS_CHANGE",
            entity_type="Result",
            entity_id=result.id,
            actor_id=str(current_user.id),
            old_values=previous_values,
            new_values={
                "status": new_status,
                "reason": reason,
                "reviewed_by": result.reviewed_by,
                "released_by": result.released_by
            }
        )

        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Failed to update result status")

        return jsonify({
            "error": "Failed to update result status"
        }), 500

    return jsonify({
        "id": result.id,
        "test_id": result.test_id,
        "previous_status": current_status,
        "status": result.status,
        "reviewed_by": result.reviewed_by,
        "reviewed_at": result.reviewed_at.isoformat()
            if result.reviewed_at else None,
        "released_by": result.released_by,
        "released_at": result.released_at.isoformat()
            if result.released_at else None
    }), 200

@app.route("/results/<int:id>/submit", methods=["POST"])
@roles_required("admin", "technician")
def submit_result_for_review(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
    result = result_for_laboratory(
        id,
        current_user.laboratory_id,
        lock=True
    )
    if not result:
        return jsonify({"error": "Result not found"}), 404
    if result.status not in {"DRAFT", "PRELIMINARY", "REJECTED"}:
        return jsonify({"error": "Result cannot be submitted from its current status"}), 409
    old_status = result.status
    result.status = "PENDING_REVIEW"
    result.rejection_reason = None
    try:
        record_audit(
            action="STATUS_CHANGE",
            entity_type="Result",
            entity_id=result.id,
            actor_id=current_user.id,
            old_values={"status": old_status},
            new_values={"status": result.status}
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Result submission for review failed")
        return jsonify({"error": "Unable to submit result for review"}), 500
    return jsonify({
        "id": result.id,
        "test_id": result.test_id,
        "previous_status": old_status,
        "status": result.status
    }), 200

@app.route("/results/<int:id>/legacy-review", methods=["POST"])
@roles_required("admin", "reviewer")
def submit_legacy_final_for_review(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
    if not current_user or current_user.laboratory_id is None:
        return jsonify({"error": "User is not assigned to a laboratory"}), 403

    result = result_for_laboratory(
        id,
        current_user.laboratory_id,
        lock=True
    )
    if not result:
        return jsonify({"error": "Result not found"}), 404
    if result.status.upper() != "FINAL":
        return jsonify({"error": "Only legacy FINAL results can be resubmitted for review"}), 409

    data = request.get_json(silent=True)
    reason = data.get("reason") if isinstance(data, dict) else None
    if not isinstance(reason, str) or not reason.strip():
        return jsonify({"error": "A reason is required to re-review a legacy FINAL result"}), 400
    reason = reason.strip()
    if len(reason) > 2000:
        return jsonify({"error": "reason cannot exceed 2000 characters"}), 400

    previous_values = {
        "status": result.status,
        "result_value": result.result_value,
        "reviewed_by": result.reviewed_by,
        "reviewed_at": result.reviewed_at.isoformat()
            if result.reviewed_at else None,
        "released_by": result.released_by,
        "released_at": result.released_at.isoformat()
            if result.released_at else None
    }
    result.status = "PENDING_REVIEW"
    result.reviewed_by = None
    result.reviewed_at = None
    result.released_by = None
    result.released_at = None
    result.rejection_reason = None
    try:
        record_audit(
            action="LEGACY_REVIEW",
            entity_type="Result",
            entity_id=result.id,
            actor_id=str(current_user.id),
            old_values=previous_values,
            new_values={
                "status": result.status,
                "reason": reason
            }
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Legacy result review submission failed")
        return jsonify({"error": "Unable to submit legacy result for review"}), 500

    return jsonify(serialize_result(result)), 200

@app.route("/results/<int:id>", methods=["PATCH"])
@roles_required("admin", "reviewer")
def correct_result(id):
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))
    result = result_for_laboratory(
        id,
        current_user.laboratory_id,
        lock=True
    )

    if not result:
        return jsonify({"error": "Result not found"}), 404
    if result.status in {"RELEASED", "FINAL"}:
        return jsonify({"error": "Released results cannot be modified"}), 409
    if result.status != "APPROVED":
        return jsonify({"error": "Only approved results can be corrected"}), 409

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    reason = data.get("reason")
    value = data.get("result_value")
    if not isinstance(reason, str) or not reason.strip():
        return jsonify({"error": "A correction reason is required"}), 400
    if len(reason.strip()) > 2000:
        return jsonify({"error": "reason cannot exceed 2000 characters"}), 400
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return jsonify({"error": "result_value must be text or a finite number"}), 400
    value = str(value).strip()
    if not value or len(value) > 100:
        return jsonify({"error": "result_value must be between 1 and 100 characters"}), 400

    if result.result_type_snapshot == "quantitative":
        try:
            numeric_value = float(value)
        except ValueError:
            return jsonify({"error": "result_value must be numeric"}), 400
        if not math.isfinite(numeric_value):
            return jsonify({"error": "result_value must be finite"}), 400
    elif result.result_type_snapshot == "qualitative":
        configured_values = {
            entry.casefold()
            for entry in (result.qualitative_values_snapshot or [])
        }
        if configured_values and value.casefold() not in configured_values:
            return jsonify({"error": "result_value is not an allowed catalog value"}), 400

    before = {
        "result_value": result.result_value,
        "status": result.status,
        "abnormal_flag": result.abnormal_flag,
        "interpretation": result.interpretation,
        "is_critical": result.is_critical
    }
    snapshot = {
        "reference_min_snapshot": result.reference_min_snapshot,
        "reference_max_snapshot": result.reference_max_snapshot,
        "critical_min_snapshot": result.critical_min_snapshot,
        "critical_max_snapshot": result.critical_max_snapshot,
        "method_snapshot": result.method_snapshot,
        "result_type_snapshot": result.result_type_snapshot,
        "qualitative_interpretations_snapshot":
            result.qualitative_interpretations_snapshot,
        "qualitative_values_snapshot": result.qualitative_values_snapshot
    }
    updated_interpretation = interpret_result_from_snapshot(value, snapshot)
    result.result_value = value
    result.status = "PENDING_REVIEW"
    result.reviewed_by = None
    result.reviewed_at = None
    result.correction_reason = reason.strip()
    result.abnormal_flag = updated_interpretation["abnormal_flag"]
    result.interpretation = updated_interpretation["interpretation"]
    result.is_critical = updated_interpretation["is_critical"]
    try:
        record_audit(
            action="CORRECTION",
            entity_type="Result",
            entity_id=result.id,
            actor_id=user_id,
            old_values=before,
            new_values={
                "result_value": result.result_value,
                "status": result.status,
                "abnormal_flag": result.abnormal_flag,
                "interpretation": result.interpretation,
                "is_critical": result.is_critical,
                "reason": result.correction_reason
            }
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Result correction failed")
        return jsonify({"error": "Unable to correct result"}), 500
    return jsonify(serialize_result(result)), 200

def serialize_qc_configuration(configuration):
    return {
        "id": configuration.id,
        "catalog_id": configuration.catalog_id,
        "test_name": (
            configuration.catalog.test_name if configuration.catalog else None
        ),
        "method": configuration.method,
        "control_type": configuration.control_type,
        "expected_value": configuration.expected_value,
        "tolerance": configuration.tolerance,
        "validity_hours": configuration.validity_hours,
        "version": configuration.version,
        "is_required": configuration.is_required,
        "is_active": configuration.is_active
    }

def serialize_qc_record(record):
    return {
        "id": record.id,
        "configuration_id": record.configuration_id,
        "test_id": record.test_id,
        "test_name": record.test.test_name,
        "sample_number": record.test.sample.sample_number,
        "control_type": record.configuration.control_type,
        "expected_value": record.expected_value_snapshot,
        "observed_value": record.observed_value,
        "configuration_version": record.configuration_version_snapshot,
        "status": record.status,
        "operator_id": record.operator_id,
        "operator_name": record.operator.username,
        "created_at": record.created_at.isoformat()
    }

@app.route("/quality-control/configurations", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_quality_control_configurations():
    current_user = db.session.get(User, int(get_jwt_identity()))
    configurations = QualityControlConfiguration.query.filter_by(
        laboratory_id=current_user.laboratory_id
    ).order_by(QualityControlConfiguration.id).all()
    return jsonify([
        serialize_qc_configuration(configuration)
        for configuration in configurations
    ]), 200

@app.route("/quality-control/configurations", methods=["POST"])
@roles_required("admin")
def create_quality_control_configuration():
    current_user = db.session.get(User, int(get_jwt_identity()))
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    allowed_fields = {
        "catalog_id",
        "method",
        "control_type",
        "expected_value",
        "tolerance",
        "validity_hours",
        "is_required",
        "is_active"
    }
    if set(data) - allowed_fields:
        return jsonify({"error": "Unsupported quality control configuration field"}), 400

    catalog_id = data.get("catalog_id")
    method = data.get("method")
    if catalog_id is not None and type(catalog_id) is not int:
        return jsonify({"error": "catalog_id must be an integer"}), 400
    if method is not None and (
        not isinstance(method, str) or not method.strip() or len(method.strip()) > 150
    ):
        return jsonify({"error": "method must be text up to 150 characters"}), 400
    if catalog_id is None and method is None:
        return jsonify({"error": "catalog_id or method is required"}), 400
    catalog = None
    if catalog_id is not None:
        catalog = TestCatalog.query.filter_by(
            id=catalog_id,
            laboratory_id=current_user.laboratory_id
        ).first()
        if not catalog:
            return jsonify({"error": "Test catalog entry not found"}), 404

    control_type = data.get("control_type")
    allowed_control_types = {
        "POSITIVE_CONTROL", "NEGATIVE_CONTROL", "BLANK", "REFERENCE_STANDARD"
    }
    if not isinstance(control_type, str) or control_type.strip().upper() not in allowed_control_types:
        return jsonify({
            "error": "control_type must be a positive control, negative control, blank, or reference standard"
        }), 400
    expected_value = data.get("expected_value")
    if not isinstance(expected_value, (str, int, float)) or isinstance(expected_value, bool):
        return jsonify({"error": "expected_value is required"}), 400
    expected_value = str(expected_value).strip()
    if not expected_value or len(expected_value) > 100:
        return jsonify({"error": "expected_value must be between 1 and 100 characters"}), 400
    tolerance = data.get("tolerance")
    if tolerance is not None and (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not math.isfinite(tolerance)
        or tolerance < 0
    ):
        return jsonify({"error": "tolerance must be a non-negative finite number"}), 400
    validity_hours = data.get("validity_hours", 24)
    if type(validity_hours) is not int or not 1 <= validity_hours <= 168:
        return jsonify({"error": "validity_hours must be an integer from 1 to 168"}), 400
    is_required = data.get("is_required", True)
    is_active = data.get("is_active", True)
    if not isinstance(is_required, bool) or not isinstance(is_active, bool):
        return jsonify({"error": "is_required and is_active must be booleans"}), 400
    if is_required and not is_active:
        return jsonify({"error": "Required quality control must be active"}), 400

    db.session.query(Laboratory.id).filter_by(
        id=current_user.laboratory_id
    ).with_for_update().first()
    configuration = QualityControlConfiguration(
        laboratory_id=current_user.laboratory_id,
        catalog_id=catalog.id if catalog else None,
        method=method.strip() if method else None,
        control_type=control_type.strip().upper(),
        expected_value=expected_value,
        tolerance=float(tolerance) if tolerance is not None else None,
        validity_hours=validity_hours,
        is_required=is_required,
        is_active=is_active
    )
    try:
        db.session.add(configuration)
        db.session.flush()
        record_audit(
            action="CREATE",
            entity_type="QualityControlConfiguration",
            entity_id=configuration.id,
            actor_id=current_user.id,
            new_values=serialize_qc_configuration(configuration)
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Quality control configuration creation failed")
        return jsonify({"error": "Unable to create quality control configuration"}), 500
    return jsonify(serialize_qc_configuration(configuration)), 201

@app.route("/quality-control/configurations/<int:configuration_id>", methods=["PATCH"])
@roles_required("admin")
def update_quality_control_configuration(configuration_id):
    current_user = db.session.get(User, int(get_jwt_identity()))
    db.session.query(Laboratory.id).filter_by(
        id=current_user.laboratory_id
    ).with_for_update().first()
    configuration = QualityControlConfiguration.query.filter_by(
        id=configuration_id,
        laboratory_id=current_user.laboratory_id
    ).first()
    if not configuration:
        return jsonify({"error": "Quality control configuration not found"}), 404
    data = request.get_json(silent=True)
    allowed = {
        "expected_value",
        "tolerance",
        "validity_hours",
        "is_required",
        "is_active"
    }
    if not isinstance(data, dict) or not data or set(data) - allowed:
        return jsonify({"error": "Only expected value, tolerance, required, or active status may be updated"}), 400
    values = {}
    if "expected_value" in data:
        value = data["expected_value"]
        if not isinstance(value, (str, int, float)) or isinstance(value, bool):
            return jsonify({"error": "expected_value must be text or a finite number"}), 400
        value = str(value).strip()
        if not value or len(value) > 100:
            return jsonify({"error": "expected_value must be between 1 and 100 characters"}), 400
        values["expected_value"] = value
    if "tolerance" in data:
        tolerance = data["tolerance"]
        if tolerance is not None and (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or tolerance < 0
        ):
            return jsonify({"error": "tolerance must be a non-negative finite number"}), 400
        values["tolerance"] = float(tolerance) if tolerance is not None else None
    if "validity_hours" in data:
        validity_hours = data["validity_hours"]
        if type(validity_hours) is not int or not 1 <= validity_hours <= 168:
            return jsonify({"error": "validity_hours must be an integer from 1 to 168"}), 400
        values["validity_hours"] = validity_hours
    for field in ("is_required", "is_active"):
        if field in data:
            if not isinstance(data[field], bool):
                return jsonify({"error": f"{field} must be a boolean"}), 400
            values[field] = data[field]
    if configuration.is_required and (
        values.get("is_required", True) is False
        or values.get("is_active", True) is False
    ):
        return jsonify({
            "error": "Required quality control cannot be made optional or inactive"
        }), 409
    before = serialize_qc_configuration(configuration)
    changed = any(getattr(configuration, key) != value for key, value in values.items())
    for field, value in values.items():
        setattr(configuration, field, value)
    if changed:
        configuration.version += 1
    try:
        record_audit(
            action="UPDATE",
            entity_type="QualityControlConfiguration",
            entity_id=configuration.id,
            actor_id=current_user.id,
            old_values=before,
            new_values=serialize_qc_configuration(configuration)
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Quality control configuration update failed")
        return jsonify({"error": "Unable to update quality control configuration"}), 500
    return jsonify(serialize_qc_configuration(configuration)), 200

@app.route("/quality-control/records", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_quality_control_records():
    current_user = db.session.get(User, int(get_jwt_identity()))
    query = QualityControlRecord.query.filter_by(
        laboratory_id=current_user.laboratory_id
    )
    test_id = request.args.get("test_id", type=int)
    if test_id is not None:
        query = query.filter_by(test_id=test_id)
    records = query.order_by(
        QualityControlRecord.created_at.desc(),
        QualityControlRecord.id.desc()
    ).all()
    return jsonify([serialize_qc_record(record) for record in records]), 200

@app.route("/quality-control/records", methods=["POST"])
@roles_required("admin", "technician")
def create_quality_control_record():
    current_user = db.session.get(User, int(get_jwt_identity()))
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    if set(data) - {"configuration_id", "test_id", "observed_value"}:
        return jsonify({"error": "Unsupported quality control record field"}), 400
    configuration_id = data.get("configuration_id")
    test_id = data.get("test_id")
    observed_value = data.get("observed_value")
    if type(configuration_id) is not int or type(test_id) is not int:
        return jsonify({"error": "configuration_id and test_id must be integers"}), 400
    if not isinstance(observed_value, (str, int, float)) or isinstance(observed_value, bool):
        return jsonify({"error": "observed_value is required"}), 400
    observed_value = str(observed_value).strip()
    if not observed_value or len(observed_value) > 100:
        return jsonify({"error": "observed_value must be between 1 and 100 characters"}), 400
    db.session.query(Laboratory.id).filter_by(
        id=current_user.laboratory_id
    ).with_for_update().first()
    configuration = QualityControlConfiguration.query.filter_by(
        id=configuration_id,
        laboratory_id=current_user.laboratory_id,
        is_active=True
    ).first()
    test = test_for_laboratory(test_id, current_user.laboratory_id)
    if not configuration or not test:
        return jsonify({"error": "Quality control configuration or test not found"}), 404
    matches_target = (
        configuration.catalog_id is not None
        and configuration.catalog_id == test.catalog_id
    ) or (
        configuration.method
        and test.catalog
        and configuration.method.casefold()
        == (test.catalog.method or "").casefold()
    )
    if not matches_target:
        return jsonify({"error": "Quality control configuration does not apply to this test"}), 400

    expected_value = configuration.expected_value
    try:
        expected_numeric = float(expected_value)
        observed_numeric = float(observed_value)
        numeric_expected = math.isfinite(expected_numeric) and math.isfinite(observed_numeric)
    except ValueError:
        numeric_expected = False
    if numeric_expected:
        status = (
            "PASS"
            if abs(observed_numeric - expected_numeric)
            <= (configuration.tolerance or 0)
            else "FAIL"
        )
    else:
        status = "PASS" if observed_value.casefold() == expected_value.casefold() else "FAIL"

    record = QualityControlRecord(
        laboratory_id=current_user.laboratory_id,
        configuration_id=configuration.id,
        test_id=test.id,
        expected_value_snapshot=expected_value,
        tolerance_snapshot=configuration.tolerance,
        configuration_version_snapshot=configuration.version,
        observed_value=observed_value,
        status=status,
        operator_id=current_user.id
    )
    try:
        db.session.add(record)
        db.session.flush()
        record_audit(
            action="CREATE",
            entity_type="QualityControlRecord",
            entity_id=record.id,
            actor_id=current_user.id,
            new_values={
                "configuration_id": configuration.id,
                "test_id": test.id,
                "expected_value": expected_value,
                "observed_value": observed_value,
                "status": status
            }
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Quality control record creation failed")
        return jsonify({"error": "Unable to save quality control record"}), 500
    return jsonify(serialize_qc_record(record)), 201

@app.route("/registrations/<int:id>/investigation", methods=["PATCH"])
@roles_required("admin", "technician", "reviewer")
def update_registration_investigation(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
    registration = Registration.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()
    if not registration:
        return jsonify({"error": "Registration not found"}), 404
    return save_investigation_update(registration, "registration", current_user)

@app.route("/orders/<int:id>/investigation", methods=["PATCH"])
@roles_required("admin", "technician", "reviewer")
def update_order_investigation(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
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
        return jsonify({"error": "Order not found"}), 404
    return save_investigation_update(order, "order", current_user)

def save_investigation_update(subject, subject_type, current_user):
    data = request.get_json(silent=True)
    allowed = {
        "suspected_diseases",
        "investigation_notes",
        "preliminary_findings",
        "final_conclusion"
    }
    if not isinstance(data, dict) or not data or set(data) - allowed:
        return jsonify({"error": "Only investigation fields may be updated"}), 400

    values = {}
    if "suspected_diseases" in data:
        diseases = data["suspected_diseases"]
        if (
            not isinstance(diseases, list)
            or len(diseases) > 50
            or any(not isinstance(item, str) or not item.strip() or len(item.strip()) > 200 for item in diseases)
        ):
            return jsonify({"error": "suspected_diseases must be a list of up to 50 non-empty text values"}), 400
        values["suspected_diseases"] = [item.strip() for item in diseases]
    for field in ("investigation_notes", "preliminary_findings", "final_conclusion"):
        if field in data:
            value = data[field]
            if value is not None and (
                not isinstance(value, str) or len(value) > 10000
            ):
                return jsonify({"error": f"{field} must be text up to 10000 characters"}), 400
            values[field] = value.strip() if value else None

    old_values = {field: getattr(subject, field) for field in values}
    for field, value in values.items():
        setattr(subject, field, value)
    update = InvestigationUpdate(
        registration_id=subject.id if subject_type == "registration" else None,
        order_id=subject.id if subject_type == "order" else None,
        laboratory_id=current_user.laboratory_id,
        actor_id=current_user.id,
        **values
    )
    try:
        db.session.add(update)
        record_audit(
            action="UPDATE",
            entity_type=(
                "RegistrationInvestigation"
                if subject_type == "registration"
                else "OrderInvestigation"
            ),
            entity_id=subject.id,
            actor_id=current_user.id,
            old_values=old_values,
            new_values=values
        )
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Investigation update failed")
        return jsonify({"error": "Unable to update investigation"}), 500
    response = {
        "id": subject.id,
        "suspected_diseases": subject.suspected_diseases or [],
        "investigation_notes": subject.investigation_notes,
        "preliminary_findings": subject.preliminary_findings,
        "final_conclusion": subject.final_conclusion
    }
    if subject_type == "registration":
        response["registration_number"] = subject.registration_number
    else:
        response["order_number"] = subject.order_number
    return jsonify(response), 200

@app.route("/registrations/<int:id>/report", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_registration_report(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
    registration = Registration.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()
    if not registration:
        return jsonify({"error": "Registration not found"}), 404
    tests = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .filter(Sample.registration_id == registration.id)
        .order_by(Test.id)
        .all()
    )
    if not tests:
        return jsonify({"error": "A final report requires at least one assigned test"}), 409
    unavailable = []
    for test in tests:
        latest_result = Result.query.filter_by(test_id=test.id).order_by(
            Result.created_at.desc(),
            Result.id.desc()
        ).first()
        if not latest_result or latest_result.status != "RELEASED":
            unavailable.append({
                "test_id": test.id,
                "test_name": test.test_name,
                "status": latest_result.status if latest_result else "INCOMPLETE"
            })
            continue
        qc_issues = qc_release_check(test, current_user.laboratory_id)
        if qc_issues:
            unavailable.append({
                "test_id": test.id,
                "test_name": test.test_name,
                "status": "QUALITY_CONTROL",
                "quality_control": qc_issues
            })
    if unavailable:
        return jsonify({
            "error": "Final report is unavailable until all required tests, reviews, and quality control are complete",
            "incomplete_tests": unavailable
        }), 409

    laboratory = db.session.get(Laboratory, current_user.laboratory_id)
    samples = []
    for sample in sorted(registration.samples, key=lambda item: item.id):
        sample_tests = []
        for test in sorted(sample.tests, key=lambda item: item.id):
            result = Result.query.filter_by(test_id=test.id).order_by(
                Result.created_at.desc(),
                Result.id.desc()
            ).first()
            sample_tests.append({
                **serialize_result(result),
                "method": result.method_snapshot or (
                    test.catalog.method if test.catalog else None
                )
            })
        samples.append({
            "id": sample.id,
            "sample_number": sample.sample_number,
            "sample_type": sample.sample_type,
            "tests": sample_tests
        })
    return jsonify({
        "laboratory": {
            "id": laboratory.id,
            "name": laboratory.name,
            "lab_type": laboratory.lab_type
        },
        "registration": {
            "id": registration.id,
            "registration_number": registration.registration_number,
            "registration_type": registration.registration_type,
            "context_data": registration.context_data,
            "suspected_diseases": registration.suspected_diseases or [],
            "investigation_notes": registration.investigation_notes,
            "preliminary_findings": registration.preliminary_findings,
            "final_conclusion": registration.final_conclusion
        },
        "farm_name": registration.farm.name if registration.farm else None,
        "flock_number": registration.flock.flock_number if registration.flock else None,
        "samples": samples,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }), 200

@app.route("/orders/<int:id>/report", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_order_report(id):
    current_user = db.session.get(User, int(get_jwt_identity()))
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
        return jsonify({"error": "Order not found"}), 404
    tests = (
        Test.query
        .join(Sample, Test.sample_id == Sample.id)
        .filter(Sample.order_id == order.id)
        .order_by(Test.id)
        .all()
    )
    if not tests:
        return jsonify({"error": "A final report requires at least one assigned test"}), 409
    unavailable = []
    for test in tests:
        latest_result = Result.query.filter_by(test_id=test.id).order_by(
            Result.created_at.desc(),
            Result.id.desc()
        ).first()
        if not latest_result or latest_result.status != "RELEASED":
            unavailable.append({
                "test_id": test.id,
                "test_name": test.test_name,
                "status": latest_result.status if latest_result else "INCOMPLETE"
            })
            continue
        qc_issues = qc_release_check(test, current_user.laboratory_id)
        if qc_issues:
            unavailable.append({
                "test_id": test.id,
                "test_name": test.test_name,
                "status": "QUALITY_CONTROL",
                "quality_control": qc_issues
            })
    if unavailable:
        return jsonify({
            "error": "Final report is unavailable until all required tests, reviews, and quality control are complete",
            "incomplete_tests": unavailable
        }), 409
    laboratory = db.session.get(Laboratory, current_user.laboratory_id)
    samples = []
    for sample in sorted(order.samples, key=lambda item: item.id):
        sample_tests = []
        for test in sorted(sample.tests, key=lambda item: item.id):
            result = Result.query.filter_by(test_id=test.id).order_by(
                Result.created_at.desc(),
                Result.id.desc()
            ).first()
            result_data = serialize_result(result)
            result_data["method"] = result.method_snapshot or (
                test.catalog.method if test.catalog else None
            )
            sample_tests.append(result_data)
        samples.append({
            "id": sample.id,
            "sample_number": sample.sample_number,
            "sample_type": sample.sample_type,
            "tests": sample_tests
        })
    return jsonify({
        "laboratory": {
            "id": laboratory.id,
            "name": laboratory.name,
            "lab_type": laboratory.lab_type
        },
        "order": {
            "id": order.id,
            "order_number": order.order_number,
            "patient_name": (
                f"{order.patient.first_name} {order.patient.last_name}"
            ),
            "patient_id": order.patient_id,
            "suspected_diseases": order.suspected_diseases or [],
            "investigation_notes": order.investigation_notes,
            "preliminary_findings": order.preliminary_findings,
            "final_conclusion": order.final_conclusion
        },
        "samples": samples,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }), 200

@app.route("/auth/register", methods=["POST"])
def register_user():
    # Registration is only enabled for local development.
    if not app.debug or request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"error": "Registration is disabled"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    if set(data) - {"result_value", "reason"}:
        return jsonify({"error": "Only result_value and reason may be corrected"}), 400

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

@app.route("/admin/users", methods=["POST"])
@roles_required("admin")
def create_lab_user():
    admin_id = get_jwt_identity()
    admin = db.session.get(User, int(admin_id))

    if not admin or not admin.is_active or admin.laboratory_id is None:
        return jsonify({
            "error": "Administrator has no assigned laboratory"
        }), 403

    laboratory = db.session.get(Laboratory, admin.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    role = data.get("role", "technician")

    if not all(isinstance(v, str) for v in
               (username, email, password, role)):
        return jsonify({"error": "Invalid user information"}), 400

    username = username.strip()
    email = email.strip().lower()
    role = role.strip().lower()

    if not username or not email or not password:
        return jsonify({"error": "Required fields cannot be empty"}), 400

    if len(username) > 80 or len(email) > 255:
        return jsonify({"error": "Username or email is too long"}), 400

    if len(password) < 12:
        return jsonify({
            "error": "Password must contain at least 12 characters"
        }), 400

    allowed_roles = {"admin", "technician", "reviewer", "readonly"}

    if role not in allowed_roles:
        return jsonify({"error": "Invalid role"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409

    new_user = User(
        username=username,
        email=email,
        role=role,
        laboratory_id=admin.laboratory_id,
        is_active=True
    )

    new_user.set_password(password)

    try:
        db.session.add(new_user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Employee creation failed")
        return jsonify({"error": "Unable to create employee"}), 500

    return jsonify({
        "message": "Employee created successfully",
        "user": {
            "id": new_user.id,
            "username": new_user.username,
            "email": new_user.email,
            "role": new_user.role,
            "laboratory_id": new_user.laboratory_id
        }
    }), 201

@app.route("/admin/audit-logs", methods=["GET"])
@roles_required("admin")
def get_lab_audit_logs():
    # Identify the authenticated administrator
    admin_id = get_jwt_identity()
    admin = db.session.get(User, int(admin_id))

    if (
        not admin
        or not admin.is_active
        or admin.laboratory_id is None
    ):
        return jsonify({
            "error": "Administrator has no assigned laboratory"
        }), 403

    # Verify the laboratory is active
    laboratory = db.session.get(
        Laboratory,
        admin.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Pagination prevents loading the entire history at once
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 25))
    except (TypeError, ValueError):
        return jsonify({
            "error": "Invalid pagination parameters"
        }), 400

    if page < 1 or per_page < 1 or per_page > 100:
        return jsonify({
            "error": "Page must be positive and per_page must be 1–100"
        }), 400

    # Only retrieve audit events from this laboratory
    query = AuditLog.query.filter(
        AuditLog.laboratory_id == admin.laboratory_id
    )

    # Optional action filter
    action = request.args.get("action", "").strip().upper()

    if action:
        query = query.filter(AuditLog.action == action)

    employee = request.args.get("employee", "").strip()

    if employee:
        query = query.filter(AuditLog.actor_username == employee)

    pagination = (
        query
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
        .paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
    )

    return jsonify({
        "laboratory_id": admin.laboratory_id,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "actor_username": log.actor_username or "Unknown",
                "created_at": log.created_at.isoformat(),
                "old_values": log.old_values,
                "new_values": log.new_values
            }
            for log in pagination.items
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages
        }
    }), 200

@app.route("/admin/users", methods=["GET"])
@roles_required("admin")
def get_lab_users():

    admin_id = get_jwt_identity()
    admin = db.session.get(User, int(admin_id))

    if admin.laboratory_id is None:
        return jsonify({
            "error": "Administrator has no assigned laboratory"
        }), 403

    laboratory = db.session.get(Laboratory, admin.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    users = User.query.filter_by(
        laboratory_id=admin.laboratory_id
    ).order_by(User.id).all()

    return jsonify([
        {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "laboratory_id": user.laboratory_id
        }
        for user in users
    ]), 200

@app.route("/admin/users/<int:user_id>/role", methods=["PATCH"])
@roles_required("admin")
def update_lab_user_role(user_id):

    # Identify the logged-in administrator
    admin_id = get_jwt_identity()
    admin = db.session.get(User, int(admin_id))

    if not admin or not admin.is_active or admin.laboratory_id is None:
        return jsonify({
            "error": "Administrator has no assigned laboratory"
        }), 403

    # Verify the laboratory is active
    laboratory = db.session.get(Laboratory, admin.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find the employee within the administrator's laboratory
    employee = User.query.filter_by(
        id=user_id,
        laboratory_id=admin.laboratory_id
    ).first()

    if not employee:
        return jsonify({
            "error": "Employee not found"
        }), 404

    # Prevent administrators from changing their own roles
    if employee.id == admin.id:
        return jsonify({
            "error": "You cannot change your own role"
        }), 403

    # Validate request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    new_role = data.get("role")

    if not isinstance(new_role, str):
        return jsonify({
            "error": "A valid role is required"
        }), 400

    new_role = new_role.strip().lower()

    allowed_roles = {
        "admin",
        "technician",
        "reviewer",
        "readonly"
    }

    if new_role not in allowed_roles:
        return jsonify({
            "error": "Invalid role"
        }), 400

    if not employee.is_active:
        return jsonify({
            "error": "Cannot change the role of an inactive employee"
        }), 403

    # No change needed
    if employee.role == new_role:
        return jsonify({
            "message": "Employee already has this role"
        }), 200

    old_role = employee.role

    # Update the employee's role
    employee.role = new_role

    # Record the role change and save both operations together
    try:
        record_audit(
            action="UPDATE",
            entity_type="User",
            entity_id=employee.id,
            actor_id=str(admin.id),
            old_values={
                "role": old_role
            },
            new_values={
                "role": new_role
            }
        )

        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Employee role update failed")

        return jsonify({
            "error": "Unable to update employee role"
        }), 500
    return jsonify({
        "message": "Employee role updated successfully",
        "user": {
            "id": employee.id,
            "username": employee.username,
            "old_role": old_role,
            "role": employee.role,
            "laboratory_id": employee.laboratory_id
        }
    }), 200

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

    # Retrieve the laboratory assigned to this employee
    laboratory = None

    if user.laboratory_id is not None:
        laboratory = db.session.get(
            Laboratory,
            user.laboratory_id
        )

        if (
            user.role != "super_admin"
            and (not laboratory or not laboratory.is_active)
        ):
            return jsonify({"error": "Invalid username or password"}), 401

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role}
    )

    return jsonify({
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "Bearer",
        "role": user.role,
        "username": user.username,
        "employee_id": user.id,
        "laboratory_id": user.laboratory_id,
        "lab_type": laboratory.lab_type if laboratory else None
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

    result = result_for_laboratory(
        id,
        current_user.laboratory_id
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

@app.route("/farms", methods=["POST"])
@roles_required("admin", "technician")
def create_farm():

    # Identify the logged-in user
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    # Verify the laboratory is active and veterinary
    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    if laboratory.lab_type != "veterinary":
        return jsonify({
            "error": "Farm management is only available to veterinary laboratories"
        }), 403

    # Validate request data
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    name = data.get("name")
    location = data.get("location")
    contact_name = data.get("contact_name")
    phone = data.get("phone")

    if not isinstance(name, str):
        return jsonify({
            "error": "Farm name is required"
        }), 400

    name = name.strip()

    if not name or len(name) > 150:
        return jsonify({
            "error": "Farm name must be between 1 and 150 characters"
        }), 400

    # Validate optional fields
    optional_fields = {
        "location": (location, 255),
        "contact_name": (contact_name, 150),
        "phone": (phone, 50)
    }

    for field, (value, max_length) in optional_fields.items():
        if value is not None:
            if not isinstance(value, str) or len(value.strip()) > max_length:
                return jsonify({
                    "error": f"Invalid {field}"
                }), 400

    # Check for an existing farm in this laboratory
    existing_farm = Farm.query.filter_by(
        laboratory_id=user.laboratory_id,
        name=name
    ).first()

    if existing_farm:
        return jsonify({
            "error": "Farm already exists in this laboratory"
        }), 409

    # Create the farm
    farm = Farm(
        name=name,
        laboratory_id=user.laboratory_id,
        location=location.strip() if location else None,
        contact_name=contact_name.strip() if contact_name else None,
        phone=phone.strip() if phone else None,
        is_active=True
    )

    try:
        # Add farm to the database
        db.session.add(farm)

        # Generate farm ID before recording the audit event
        db.session.flush()

        # Record farm creation
        record_audit(
            action="CREATE",
            entity_type="Farm",
            entity_id=farm.id,
            actor_id=user_id,
            new_values={
                "name": farm.name,
                "laboratory_id": farm.laboratory_id,
                "is_active": farm.is_active
            }
        )

        # Save farm and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Farm creation failed")

        return jsonify({
            "error": "Unable to create farm"
        }), 500

    return jsonify({
        "message": "Farm registered successfully",
        "farm": {
            "id": farm.id,
            "name": farm.name,
            "laboratory_id": farm.laboratory_id,
            "location": farm.location,
            "contact_name": farm.contact_name,
            "phone": farm.phone,
            "is_active": farm.is_active
        }
    }), 201

@app.route("/farms", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_farms():
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    # Ensure the user belongs to a laboratory
    if not user.laboratory_id:
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Verify the laboratory
    laboratory = db.session.get(
        Laboratory,
        user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Only veterinary laboratories can access farms
    if laboratory.lab_type != "veterinary":
        return jsonify({
            "error": "Farm management is only available for veterinary laboratories"
        }), 403

    # Retrieve only active farms belonging to this laboratory
    farms = Farm.query.filter_by(
        laboratory_id=user.laboratory_id,
        is_active=True
    ).order_by(Farm.name.asc()).all()

    return jsonify({
        "farms": [
            {
                "id": farm.id,
                "name": farm.name,
                "laboratory_id": farm.laboratory_id,
                "location": farm.location,
                "contact_name": farm.contact_name,
                "phone": farm.phone,
                "is_active": farm.is_active
            }
            for farm in farms
        ]
    }), 200

@app.route("/farms/<int:farm_id>", methods=["PATCH"])
@roles_required("admin", "technician")
def update_farm(farm_id):
    # Identify the logged-in employee
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    # Verify the laboratory
    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    if laboratory.lab_type != "veterinary":
        return jsonify({
            "error": "Farm management is only available to veterinary laboratories"
        }), 403

    # Find the farm within the employee's laboratory
    farm = Farm.query.filter_by(
        id=farm_id,
        laboratory_id=user.laboratory_id,
        is_active=True
    ).first()

    if not farm:
        return jsonify({
            "error": "Farm not found"
        }), 404

    # Validate request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    allowed_fields = {
        "name": 150,
        "location": 255,
        "contact_name": 150,
        "phone": 50
    }

    if not data:
        return jsonify({
            "error": "At least one field is required"
        }), 400

    if any(field not in allowed_fields for field in data):
        return jsonify({
            "error": "Invalid or unsupported field"
        }), 400

    updates = {}

    for field, max_length in allowed_fields.items():
        if field not in data:
            continue

        value = data[field]

        if field == "name":
            if not isinstance(value, str):
                return jsonify({
                    "error": "Farm name must be a string"
                }), 400

            value = value.strip()

            if not value or len(value) > max_length:
                return jsonify({
                    "error": "Farm name must be between 1 and 150 characters"
                }), 400

        else:
            if value is not None and not isinstance(value, str):
                return jsonify({
                    "error": f"Invalid {field}"
                }), 400

            if isinstance(value, str):
                value = value.strip()

                if len(value) > max_length:
                    return jsonify({
                        "error": f"Invalid {field}"
                    }), 400

                value = value or None

        updates[field] = value

    # Prevent duplicate farm names within the laboratory
    if "name" in updates and updates["name"] != farm.name:
        duplicate = Farm.query.filter(
            Farm.laboratory_id == user.laboratory_id,
            Farm.name == updates["name"],
            Farm.id != farm.id
        ).first()

        if duplicate:
            return jsonify({
                "error": "Farm already exists in this laboratory"
            }), 409

    # Apply changes
    # Track only fields that actually changed
    old_values = {}
    new_values = {}

    for field, value in updates.items():
        previous_value = getattr(farm, field)

        if previous_value != value:
            # Avoid storing contact details in audit history
            if field in ("name", "location"):
                old_values[field] = previous_value
                new_values[field] = value
            else:
                old_values[field] = "changed"
                new_values[field] = "changed"

            setattr(farm, field, value)

    try:
        # Record an audit event only when something changed
        if old_values:
            record_audit(
                action="UPDATE",
                entity_type="Farm",
                entity_id=farm.id,
                actor_id=user_id,
                old_values=old_values,
                new_values=new_values
            )

        # Save farm changes and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Farm update failed")

        return jsonify({
            "error": "Unable to update farm"
        }), 500

    return jsonify({
        "message": "Farm updated successfully",
        "farm": {
            "id": farm.id,
            "name": farm.name,
            "laboratory_id": farm.laboratory_id,
            "location": farm.location,
            "contact_name": farm.contact_name,
            "phone": farm.phone,
            "is_active": farm.is_active
        }
    }), 200

@app.route("/flocks", methods=["POST"])
@roles_required("admin", "technician")
def create_flock():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or not current_user.laboratory_id:
        return jsonify({"error": "No laboratory assigned"}), 403

    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({"error": "Laboratory not available"}), 403

    if laboratory.lab_type.lower() != "veterinary":
        return jsonify({
            "error": "Flock registration is only available for veterinary laboratories"
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    farm_id = data.get("farm_id")
    flock_number = data.get("flock_number")
    species = data.get("species")
    population = data.get("population")
    house = data.get("house")

    if isinstance(farm_id, bool) or not isinstance(farm_id, int):
        return jsonify({"error": "Valid farm_id is required"}), 400

    if farm_id <= 0:
        return jsonify({"error": "Valid farm_id is required"}), 400

    if not isinstance(flock_number, str) or not flock_number.strip():
        return jsonify({"error": "Flock number is required"}), 400

    if not isinstance(species, str) or not species.strip():
        return jsonify({"error": "Species is required"}), 400

    flock_number = flock_number.strip()
    species = species.strip()

    if len(flock_number) > 50 or len(species) > 100:
        return jsonify({"error": "Flock number or species is too long"}), 400

    if population is not None:
        if isinstance(population, bool) or not isinstance(population, int):
            return jsonify({"error": "Population must be an integer"}), 400

        if population < 0:
            return jsonify({"error": "Population cannot be negative"}), 400

    if house is not None:
        if not isinstance(house, str):
            return jsonify({"error": "House must be a string"}), 400

        house = house.strip() or None

        if house and len(house) > 100:
            return jsonify({"error": "House name is too long"}), 400

    farm = Farm.query.filter_by(
        id=farm_id,
        laboratory_id=current_user.laboratory_id,
        is_active=True
    ).first()

    if not farm:
        return jsonify({
            "error": "Farm not found in your laboratory"
        }), 404

    existing_flock = Flock.query.filter_by(
        laboratory_id=current_user.laboratory_id,
        flock_number=flock_number
    ).first()

    if existing_flock:
        return jsonify({
            "error": "Flock number already exists in this laboratory"
        }), 409

    flock = Flock(
        farm_id=farm.id,
        laboratory_id=current_user.laboratory_id,
        flock_number=flock_number,
        species=species,
        population=population,
        house=house
    )

    try:
        # Add the flock to the database
        db.session.add(flock)

        # Generate the flock ID before creating the audit record
        db.session.flush()

        # Record flock creation
        record_audit(
            action="CREATE",
            entity_type="Flock",
            entity_id=flock.id,
            actor_id=user_id,
            new_values={
                "farm_id": flock.farm_id,
                "laboratory_id": flock.laboratory_id,
                "flock_number": flock.flock_number,
                "species": flock.species,
                "population": flock.population,
                "house": flock.house
            }
        )

        # Save the flock and audit record together
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "error": "Flock could not be created because of a database constraint"
        }), 409

    except Exception:
        db.session.rollback()
        app.logger.exception("Flock creation failed")

        return jsonify({
            "error": "Unable to create flock"
        }), 500

    return jsonify({
        "message": "Flock registered successfully",
        "flock": {
            "id": flock.id,
            "farm_id": flock.farm_id,
            "laboratory_id": flock.laboratory_id,
            "flock_number": flock.flock_number,
            "species": flock.species,
            "population": flock.population,
            "house": flock.house,
            "is_active": flock.is_active
        }
    }), 201

@app.route("/flocks", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_flocks():
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    if not current_user or not current_user.laboratory_id:
        return jsonify({"error": "No laboratory assigned"}), 403

    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({"error": "Laboratory not available"}), 403

    if laboratory.lab_type.lower() != "veterinary":
        return jsonify({
            "error": "Flocks are only available for veterinary laboratories"
        }), 403

    query = Flock.query.filter_by(
        laboratory_id=current_user.laboratory_id,
        is_active=True
    )

    farm_id = request.args.get("farm_id")

    if farm_id is not None:
        try:
            farm_id = int(farm_id)
        except ValueError:
            return jsonify({"error": "Invalid farm_id"}), 400

        if farm_id <= 0:
            return jsonify({"error": "Invalid farm_id"}), 400

        farm = Farm.query.filter_by(
            id=farm_id,
            laboratory_id=current_user.laboratory_id,
            is_active=True
        ).first()

        if not farm:
            return jsonify({
                "error": "Farm not found in your laboratory"
            }), 404

        query = query.filter_by(farm_id=farm_id)

    # Return only flocks associated with active farms
    query = query.join(Farm).filter(Farm.is_active.is_(True))

    flocks = query.order_by(Flock.flock_number.asc()).all()

    return jsonify({
        "flocks": [
            {
                "id": flock.id,
                "flock_number": flock.flock_number,
                "farm_id": flock.farm_id,
                "laboratory_id": flock.laboratory_id,
                "species": flock.species,
                "population": flock.population,
                "house": flock.house,
                "is_active": flock.is_active
            }
            for flock in flocks
        ]
    }), 200

@app.route("/flocks/<int:flock_id>", methods=["PATCH"])
@roles_required("admin", "technician")
def update_flock(flock_id):
    # Identify the logged-in user
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    # Verify laboratory
    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    if laboratory.lab_type != "veterinary":
        return jsonify({
            "error": "Flock management is only available to veterinary laboratories"
        }), 403

    # Retrieve flock belonging to the user's laboratory
    flock = Flock.query.filter_by(
        id=flock_id,
        laboratory_id=user.laboratory_id,
        is_active=True
    ).first()

    if not flock:
        return jsonify({
            "error": "Flock not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "A non-empty JSON object is required"
        }), 400

    allowed_fields = {
        "flock_number",
        "species",
        "population",
        "house"
    }

    if any(field not in allowed_fields for field in data):
        return jsonify({
            "error": "Invalid or unsupported field"
        }), 400

    updates = {}

    # Validate flock number
    if "flock_number" in data:
        value = data["flock_number"]

        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 50:
            return jsonify({
                "error": "Flock number must be between 1 and 50 characters"
            }), 400

        updates["flock_number"] = value.strip()

    # Validate species
    if "species" in data:
        value = data["species"]

        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
            return jsonify({
                "error": "Species must be between 1 and 100 characters"
            }), 400

        updates["species"] = value.strip()

    # Validate population
    if "population" in data:
        value = data["population"]

        if value is not None:
            if type(value) is not int or value < 0:
                return jsonify({
                    "error": "Population must be a non-negative integer"
                }), 400

        updates["population"] = value

    # Validate house
    if "house" in data:
        value = data["house"]

        if value is not None:
            if not isinstance(value, str) or len(value.strip()) > 100:
                return jsonify({
                    "error": "Invalid house"
                }), 400

            value = value.strip() or None

        updates["house"] = value

    # Prevent duplicate flock numbers within the same farm
    if "flock_number" in updates:
        duplicate = Flock.query.filter(
            Flock.laboratory_id == user.laboratory_id,
            Flock.farm_id == flock.farm_id,
            Flock.flock_number == updates["flock_number"],
            Flock.id != flock.id
        ).first()

        if duplicate:
            return jsonify({
                "error": "Flock number already exists for this farm"
            }), 409

    # Track only fields that actually changed
    old_values = {}
    new_values = {}

    for field, value in updates.items():
        previous_value = getattr(flock, field)

        if previous_value != value:
            old_values[field] = previous_value
            new_values[field] = value

            # Apply the change
            setattr(flock, field, value)

    try:
        # Record an audit event only if something changed
        if old_values:
            record_audit(
                action="UPDATE",
                entity_type="Flock",
                entity_id=flock.id,
                actor_id=user_id,
                old_values=old_values,
                new_values=new_values
            )

        # Save flock changes and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Flock update failed")

        return jsonify({
            "error": "Unable to update flock"
        }), 500

    return jsonify({
        "message": "Flock updated successfully",
        "flock": {
            "id": flock.id,
            "flock_number": flock.flock_number,
            "farm_id": flock.farm_id,
            "laboratory_id": flock.laboratory_id,
            "species": flock.species,
            "population": flock.population,
            "house": flock.house,
            "is_active": flock.is_active
        }
    }), 200

@app.route("/registrations", methods=["POST"])
@roles_required("admin", "technician")
def create_registration():

    # Identify the authenticated employee
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    # Verify laboratory
    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    if laboratory.lab_type not in (
        "clinical",
        "veterinary",
        "environmental"
    ):
        return jsonify({
            "error": "Unsupported laboratory type"
        }), 400

    # Validate request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    context_data, context_error = validate_registration_context(data)

    if context_error:
        return jsonify({"error": context_error}), 400

    # Generate a unique registration number using a UUID.
    # This avoids relying on the current registration count,
    # which would be unsafe with simultaneous requests.
    from uuid import uuid4

    registration_number = f"REG-{uuid4().hex.upper()}"

    registration = Registration(
        registration_number=registration_number,
        laboratory_id=laboratory.id,
        registered_by=user.id,
        registration_type=laboratory.lab_type,
        status="PENDING",
        context_data=context_data
    )

    try:
        db.session.add(registration)

        # Obtain the database-generated registration ID
        db.session.flush()

        # Generate the readable registration number
        registration.registration_number = generate_registration_number(
            laboratory.lab_type,
            datetime.now(timezone.utc).year,
            registration.id
        )

        # Record registration creation
        registration_audit_values = {
            "registration_number": registration.registration_number,
            "laboratory_id": registration.laboratory_id,
            "registration_type": registration.registration_type,
            "status": registration.status
        }

        if context_data is not None:
            registration_audit_values["context_data"] = context_data

        record_audit(
            action="CREATE",
            entity_type="Registration",
            entity_id=registration.id,
            actor_id=user_id,
            new_values=registration_audit_values
        )

        # Save registration and audit record together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Registration creation failed")

        return jsonify({
            "error": "Unable to create registration"
        }), 500

    return jsonify({
        "message": "Registration created successfully",
        "registration": {
            "id": registration.id,
            "registration_number": registration.registration_number,
            "laboratory_id": registration.laboratory_id,
            "registered_by": registration.registered_by,
            "registration_type": registration.registration_type,
            "status": registration.status,
            "context_data": registration.context_data,
            "created_at": registration.created_at.isoformat()
        }
    }), 201

@app.route("/registrations/complete", methods=["POST"])
@roles_required("admin", "technician")
def create_complete_registration():
    from uuid import uuid4

    # Get authenticated employee
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    if laboratory.lab_type not in (
        "clinical",
        "veterinary",
        "environmental"
    ):
        return jsonify({
            "error": "Unsupported laboratory type"
        }), 400

    # Validate request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A JSON object is required"
        }), 400

    context_data, context_error = validate_registration_context(data)

    if context_error:
        return jsonify({"error": context_error}), 400

    # Validate veterinary farm and flock
    farm_id = data.get("farm_id")
    flock_id = data.get("flock_id")

    if laboratory.lab_type == "veterinary":

        # Both farm and flock must be provided together
        if (farm_id is None) != (flock_id is None):
            return jsonify({
                "error": "farm_id and flock_id must be provided together"
            }), 400

        if farm_id is not None:

            # Reject strings and booleans as IDs
            if type(farm_id) is not int or type(flock_id) is not int:
                return jsonify({
                    "error": "farm_id and flock_id must be integers"
                }), 400

            # Verify farm belongs to this laboratory
            farm = Farm.query.filter_by(
                id=farm_id,
                laboratory_id=laboratory.id,
                is_active=True
            ).first()

            if not farm:
                return jsonify({
                    "error": "Farm not found"
                }), 404

            # Verify flock belongs to the selected farm and laboratory
            flock = Flock.query.filter_by(
                id=flock_id,
                farm_id=farm.id,
                laboratory_id=laboratory.id,
                is_active=True
            ).first()

            if not flock:
                return jsonify({
                    "error": "Flock not found"
                }), 404

    else:
        # Clinical and environmental registrations cannot reference
        # veterinary farms or flocks
        if farm_id is not None or flock_id is not None:
            return jsonify({
                "error": "Farm and flock are only supported for veterinary registrations"
            }), 400

    samples_data = data.get("samples")

    if not isinstance(samples_data, list) or not samples_data:
        return jsonify({
            "error": "At least one sample is required"
        }), 400

    # Validate everything BEFORE writing to the database
    sample_numbers = set()

    for sample_index, sample_data in enumerate(samples_data):

        if not isinstance(sample_data, dict):
            return jsonify({
                "error": f"Sample {sample_index + 1} must be an object"
            }), 400

        sample_type_id = sample_data.get("sample_type_id")
        sample_type_definition = None

        if sample_type_id is not None:
            if type(sample_type_id) is not int:
                return jsonify({
                    "error": f"Sample {sample_index + 1}: sample_type_id must be an integer"
                }), 400

            sample_type_definition = SampleType.query.filter_by(
                id=sample_type_id,
                laboratory_id=laboratory.id,
                is_active=True
            ).first()

            if not sample_type_definition:
                return jsonify({
                    "error": f"Sample {sample_index + 1}: sample type not found"
                }), 404

            sample_type_name = sample_type_definition.name
            supplied_name = sample_data.get("sample_type")

            if supplied_name is not None and supplied_name != sample_type_name:
                return jsonify({
                    "error": f"Sample {sample_index + 1}: sample_type must match the selected type"
                }), 400
        else:
            sample_type_name = sample_data.get("sample_type")

            if not isinstance(sample_type_name, str) or not sample_type_name.strip():
                return jsonify({
                    "error": f"Sample {sample_index + 1}: sample_type is required"
                }), 400

            sample_type_name = sample_type_name.strip()

        sample_data["_resolved_sample_type_id"] = (
            sample_type_definition.id if sample_type_definition else None
        )
        sample_data["_resolved_sample_type_name"] = sample_type_name

        sample_number = sample_data.get("sample_number", "")

        if not isinstance(sample_number, str):
            return jsonify({
                "error": "sample_number must be a string"
            }), 400

        sample_number = sample_number.strip()

        if len(sample_number) > 50:
            return jsonify({
                "error": "sample_number cannot exceed 50 characters"
            }), 400

        if len(sample_type_name) > 50:
            return jsonify({
                "error": "sample_type cannot exceed 50 characters"
            }), 400

        if sample_number:
            if sample_number in sample_numbers:
                return jsonify({
                    "error": "Duplicate sample numbers in request"
                }), 400

            sample_numbers.add(sample_number)

        tests_data = sample_data.get("tests", [])

        if not isinstance(tests_data, list):
            return jsonify({
                "error": (
                    f"Sample {sample_index + 1}: "
                    "tests must be a list"
                )
            }), 400

        catalog_ids = set()

        for test_index, test_data in enumerate(tests_data):

            if not isinstance(test_data, dict):
                return jsonify({
                    "error": "Each test must be an object"
                }), 400

            catalog_id = test_data.get("catalog_id")
            catalog = None

            if catalog_id is not None:
                if type(catalog_id) is not int:
                    return jsonify({
                        "error": f"Sample {sample_index + 1}, test {test_index + 1}: catalog_id must be an integer"
                    }), 400

                if catalog_id in catalog_ids:
                    return jsonify({
                        "error": "A catalog test cannot be assigned twice to one sample"
                    }), 400

                catalog_ids.add(catalog_id)
                catalog = TestCatalog.query.filter_by(
                    id=catalog_id,
                    laboratory_id=laboratory.id,
                    is_active=True
                ).first()

                if not catalog:
                    return jsonify({
                        "error": f"Sample {sample_index + 1}, test {test_index + 1}: test catalog entry not found"
                    }), 404

                for field, catalog_value in (
                    ("test_code", catalog.test_code),
                    ("test_name", catalog.test_name)
                ):
                    if field in test_data and test_data[field] != catalog_value:
                        return jsonify({
                            "error": f"{field} must match the selected catalog entry"
                        }), 400

                test_code = catalog.test_code
                test_name = catalog.test_name
            else:
                test_code = test_data.get("test_code")
                test_name = test_data.get("test_name")

                for field, value, max_length in (
                    ("test_code", test_code, 50),
                    ("test_name", test_name, 100)
                ):
                    if not isinstance(value, str) or not value.strip():
                        return jsonify({
                            "error": (
                                f"Sample {sample_index + 1}, "
                                f"test {test_index + 1}: "
                                f"{field} is required"
                            )
                        }), 400

                    if len(value.strip()) > max_length:
                        return jsonify({
                            "error": f"{field} is too long"
                        }), 400

                test_code = test_code.strip()
                test_name = test_name.strip()

            test_data["_resolved_catalog_id"] = (
                catalog.id if catalog else None
            )
            test_data["_resolved_test_code"] = test_code
            test_data["_resolved_test_name"] = test_name

    # Check existing sample numbers in the database
    existing_sample = Sample.query.filter(
        Sample.sample_number.in_(sample_numbers)
    ).first()

    if existing_sample:
        return jsonify({
            "error": "One or more sample numbers already exist"
        }), 409

    try:
        # Create registration
        registration = Registration(
            registration_number=f"REG-{uuid4().hex.upper()}",
            laboratory_id=laboratory.id,
            registered_by=user.id,
            registration_type=laboratory.lab_type,
            farm_id=farm_id,
            flock_id=flock_id,
            status="PENDING",
            context_data=context_data
        )

        db.session.add(registration)
        db.session.flush()

        # Generate the readable registration number
        registration.registration_number = generate_registration_number(
            laboratory.lab_type,
            datetime.now(timezone.utc).year,
            registration.id
        )

        created_samples = []

        # Create samples and their requested tests
        for sample_data in samples_data:

            provided_sample_number = sample_data.get("sample_number", "").strip()

            sample = Sample(
                sample_number=(
                    provided_sample_number
                    if provided_sample_number
                    else f"TMP-{uuid4().hex.upper()}"
                ),
                sample_type=sample_data["_resolved_sample_type_name"],
                sample_type_id=sample_data["_resolved_sample_type_id"],
                registration_id=registration.id,
                order_id=None,
                status="RECEIVED"
            )

            db.session.add(sample)
            db.session.flush()

            # Generate an automatic Sample ID when none was provided
            if not provided_sample_number:
                sample.sample_number = generate_sample_number(
                    datetime.now(timezone.utc).year,
                    sample.id
                )

            record_audit(
                action="CREATE",
                entity_type="Sample",
                entity_id=sample.id,
                actor_id=get_jwt_identity(),
                new_values={
                    "sample_number": sample.sample_number,
                    "registration_id": registration.id,
                    "order_id": None,
                    "sample_type": sample.sample_type,
                    "sample_type_id": sample.sample_type_id,
                    "status": sample.status
                }
            )

            created_tests = []

            for test_data in sample_data.get("tests", []):

                test = Test(
                    test_code=test_data["_resolved_test_code"],
                    test_name=test_data["_resolved_test_name"],
                    sample_id=sample.id,
                    catalog_id=test_data["_resolved_catalog_id"],
                    status="ORDERED"
                )

                db.session.add(test)
                db.session.flush()

                record_audit(
                    action="CREATE",
                    entity_type="Test",
                    entity_id=test.id,
                    actor_id=user_id,
                    new_values={
                        "test_code": test.test_code,
                        "test_name": test.test_name,
                        "sample_id": sample.id,
                        "catalog_id": test.catalog_id,
                        "status": test.status
                    }
                )

                created_tests.append({
                    "id": test.id,
                    "test_code": test.test_code,
                    "test_name": test.test_name,
                    "catalog_id": test.catalog_id,
                    "catalog": (
                        serialize_test_catalog(test.catalog)
                        if test.catalog else None
                    ),
                    "status": test.status
                })

            created_samples.append({
                "id": sample.id,
                "sample_number": sample.sample_number,
                "sample_type": sample.sample_type,
                "sample_type_id": sample.sample_type_id,
                "status": sample.status,
                "tests": created_tests
            })

        # Record complete registration creation
        registration_audit_values = {
            "registration_number": registration.registration_number,
            "laboratory_id": registration.laboratory_id,
            "registration_type": registration.registration_type,
            "farm_id": registration.farm_id,
            "flock_id": registration.flock_id,
            "status": registration.status,
            "total_samples": len(created_samples),
            "total_tests": sum(
                len(sample["tests"])
                for sample in created_samples
            )
        }

        if context_data is not None:
            registration_audit_values["context_data"] = context_data

        record_audit(
            action="CREATE",
            entity_type="Registration",
            entity_id=registration.id,
            actor_id=user_id,
            new_values=registration_audit_values
        )

        # Commit registration, samples, tests, and audit logs together
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Complete registration creation failed")

        return jsonify({
            "error": "Unable to create complete registration"
        }), 500

    return jsonify({
        "message": "Registration created successfully",
        "registration": {
            "id": registration.id,
            "registration_number": registration.registration_number,
            "laboratory_id": registration.laboratory_id,
            "registration_type": registration.registration_type,
            "farm_id": registration.farm_id,
            "flock_id": registration.flock_id,
            "status": registration.status,
            "context_data": registration.context_data
        },
        "samples": created_samples,
        "total_samples": len(created_samples),
        "total_tests": sum(
            len(sample["tests"])
            for sample in created_samples
        )
    }), 201

@app.route("/registrations", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_registrations():

    # Identify the authenticated employee
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active or user.laboratory_id is None:
        return jsonify({
            "error": "User has no assigned laboratory"
        }), 403

    # Verify the employee's laboratory
    laboratory = db.session.get(Laboratory, user.laboratory_id)

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Retrieve registrations belonging ONLY to this laboratory
    registrations = (
        Registration.query
        .filter_by(laboratory_id=laboratory.id)
        .order_by(
            Registration.created_at.desc(),
            Registration.id.desc()
        )
        .all()
    )

    return jsonify({
        "registrations": [
            {
                "id": registration.id,
                "registration_number": registration.registration_number,
                "laboratory_id": registration.laboratory_id,
                "registered_by": registration.registered_by,
                "registration_type": registration.registration_type,
                "status": registration.status,
                "farm_id": registration.farm_id,
                "flock_id": registration.flock_id,
                "context_data": registration.context_data,
                "suspected_diseases": registration.suspected_diseases or [],
                "investigation_notes": registration.investigation_notes,
                "preliminary_findings": registration.preliminary_findings,
                "final_conclusion": registration.final_conclusion,
                "created_at": registration.created_at.isoformat()
            }
            for registration in registrations
        ]
    }), 200

@app.route("/registrations/<int:id>/samples", methods=["GET"])
@roles_required("admin", "technician", "reviewer", "readonly")
def get_registration_samples(id):
    # Get authenticated user
    user_id = get_jwt_identity()
    current_user = db.session.get(User, int(user_id))

    # Verify laboratory assignment
    if (
        not current_user
        or not current_user.is_active
        or current_user.laboratory_id is None
    ):
        return jsonify({
            "error": "User is not assigned to a laboratory"
        }), 403

    # Verify laboratory is active
    laboratory = db.session.get(
        Laboratory,
        current_user.laboratory_id
    )

    if not laboratory or not laboratory.is_active:
        return jsonify({
            "error": "Laboratory is inactive or unavailable"
        }), 403

    # Find registration belonging to this laboratory
    registration = Registration.query.filter_by(
        id=id,
        laboratory_id=current_user.laboratory_id
    ).first()

    if not registration:
        return jsonify({
            "error": "Registration not found"
        }), 404

    # Retrieve samples linked to the registration
    samples = (
        Sample.query
        .filter_by(registration_id=registration.id)
        .order_by(Sample.id.asc())
        .all()
    )

    sample_list = [
        {
            "id": sample.id,
            "sample_number": sample.sample_number,
            "registration_id": sample.registration_id,
            "sample_type": sample.sample_type,
            "sample_type_id": sample.sample_type_id,
            "status": sample.status,
            "tests": [
                {
                    "id": test.id,
                    "test_code": test.test_code,
                    "test_name": test.test_name,
                    "catalog_id": test.catalog_id,
                    "catalog": (
                        serialize_test_catalog(test.catalog)
                        if test.catalog else None
                    ),
                    "status": test.status
                }
                for test in sample.tests
            ],
            "created_at": sample.created_at.isoformat()
        }
        for sample in samples
    ]

    return jsonify({
        "registration_id": registration.id,
        "registration_number": registration.registration_number,
        "registration_type": registration.registration_type,
        "farm_id": registration.farm_id,
        "farm_name": registration.farm.name if registration.farm else None,
        "flock_id": registration.flock_id,
        "flock_number": (
            registration.flock.flock_number
            if registration.flock else None
        ),
        "species": (
            registration.flock.species
            if registration.flock else None
        ),
        "context_data": registration.context_data,
        "samples": sample_list,
        "total_samples": len(sample_list)
    }), 200






if __name__ == "__main__":
    app.run(debug=True)