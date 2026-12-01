"""Parcel & Shipment Tracker — 3-Tier Cloud Application Backend (Flask + PostgreSQL)."""

from __future__ import annotations

import math
import os
import socket
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError, OperationalError

load_dotenv()

VALID_STATUSES = [
    "Created",
    "In Transit",
    "Out for Delivery",
    "Delivered",
    "Delayed",
]

SAMPLE_SHIPMENTS = [
    {
        "tracking_number": "TRK-2026-WRO001",
        "sender_name": "Merito Logistics Hub",
        "recipient_name": "Anna Kowalska",
        "origin_city": "Wrocław",
        "destination_city": "Warsaw",
        "weight_kg": 2.4,
        "status": "In Transit",
        "current_location": "Łódź Sorting Center",
        "notes": "Priority parcel, fragile electronics",
    },
    {
        "tracking_number": "TRK-2026-GDN002",
        "sender_name": "Baltic Port Supplies",
        "recipient_name": "Piotr Nowak",
        "origin_city": "Gdańsk",
        "destination_city": "Kraków",
        "weight_kg": 5.8,
        "status": "Out for Delivery",
        "current_location": "Kraków Local Courier Van #14",
        "notes": "Signature required on delivery",
    },
    {
        "tracking_number": "TRK-2026-BER003",
        "sender_name": "EuroTech GmbH",
        "recipient_name": "Marek Zieliński",
        "origin_city": "Berlin",
        "destination_city": "Wrocław",
        "weight_kg": 1.2,
        "status": "Delivered",
        "current_location": "Wrocław — Delivered to Reception",
        "notes": "Left at front desk",
    },
    {
        "tracking_number": "TRK-2026-POZ004",
        "sender_name": "Wielkopolska Express",
        "recipient_name": "Eva Nováková",
        "origin_city": "Poznań",
        "destination_city": "Prague",
        "weight_kg": 8.5,
        "status": "Delayed",
        "current_location": "Kłodzko Border Checkpoint",
        "notes": "Weather advisory delay (~4h)",
    },
]

db = SQLAlchemy()


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs explicitly use the psycopg2 driver for SQLAlchemy."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg2://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg2://" + cleaned[len("postgresql://") :]
    return cleaned


def resolve_database_url() -> str:
    """Resolve database connection URI exclusively from environment variables."""
    direct_url = os.environ.get("DATABASE_URL", "").strip()
    if direct_url:
        return normalize_database_url(direct_url)

    user = os.environ.get("POSTGRES_USER", "").strip()
    password = os.environ.get("POSTGRES_PASSWORD", "").strip()
    dbname = os.environ.get("POSTGRES_DB", "").strip()
    host = os.environ.get("POSTGRES_HOST", "localhost").strip() or "localhost"
    port = os.environ.get("POSTGRES_PORT", "5432").strip() or "5432"
    sslmode = os.environ.get("POSTGRES_SSLMODE", "").strip()

    if user and password and dbname:
        uri = (
            f"postgresql+psycopg2://{quote_plus(user)}:{quote_plus(password)}"
            f"@{host}:{port}/{dbname}"
        )
        if sslmode:
            uri += f"?sslmode={quote_plus(sslmode)}"
        return uri

    raise RuntimeError(
        "Database configuration missing. Set DATABASE_URL or "
        "POSTGRES_USER, POSTGRES_PASSWORD, and POSTGRES_DB environment variables."
    )


def _format_utc(dt: datetime | None) -> str | None:
    """Return an ISO-8601 UTC string for datetime serialization."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).isoformat()
    return dt.isoformat()


class Shipment(db.Model):
    """Persistent parcel shipment record stored in PostgreSQL."""

    __tablename__ = "shipments"

    id = db.Column(db.Integer, primary_key=True)
    tracking_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    sender_name = db.Column(db.String(100), nullable=False)
    recipient_name = db.Column(db.String(100), nullable=False)
    origin_city = db.Column(db.String(80), nullable=False)
    destination_city = db.Column(db.String(80), nullable=False)
    weight_kg = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Created")
    current_location = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict[str, Any]:
        """Serialize shipment fields to a JSON-friendly dictionary."""
        return {
            "id": self.id,
            "tracking_number": self.tracking_number,
            "sender_name": self.sender_name,
            "recipient_name": self.recipient_name,
            "origin_city": self.origin_city,
            "destination_city": self.destination_city,
            "weight_kg": round(float(self.weight_kg), 2),
            "status": self.status,
            "current_location": self.current_location,
            "notes": self.notes,
            "created_at": _format_utc(self.created_at),
            "updated_at": _format_utc(self.updated_at),
        }


def generate_tracking_number() -> str:
    """Generate a readable, unique parcel tracking code."""
    year = datetime.now(timezone.utc).year
    suffix = uuid.uuid4().hex[:6].upper()
    return f"TRK-{year}-{suffix}"


def init_db(app: Flask, seed: bool = True, retries: int = 10, delay: float = 2.0) -> None:
    """Create tables with startup retry logic and seed initial sample parcels safely."""
    with app.app_context():
        for attempt in range(1, max(1, retries) + 1):
            try:
                db.create_all()
                break
            except OperationalError:
                if attempt >= retries:
                    raise
                time.sleep(delay)

        if not seed:
            return

        existing_count = (
            db.session.scalar(db.select(db.func.count()).select_from(Shipment)) or 0
        )
        if existing_count > 0:
            return

        try:
            for item in SAMPLE_SHIPMENTS:
                db.session.add(Shipment(**item))
            db.session.commit()
        except IntegrityError:
            # Safe fallback when multiple Kubernetes replicas initialize concurrently
            db.session.rollback()


def _validate_shipment_payload(
    data: Any, *, partial: bool = False
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate and sanitize create/update shipment JSON payloads."""
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    cleaned: dict[str, Any] = {}
    required_fields = (
        "sender_name",
        "recipient_name",
        "origin_city",
        "destination_city",
    )

    for field in required_fields:
        if field in data:
            value = str(data[field]).strip() if data[field] is not None else ""
            if not value:
                return None, f"Field '{field}' cannot be empty."
            cleaned[field] = value
        elif not partial:
            return None, f"Field '{field}' is required."

    if "tracking_number" in data:
        raw_tracking = (
            str(data["tracking_number"]).strip().upper()
            if data["tracking_number"] is not None
            else ""
        )
        if raw_tracking:
            cleaned["tracking_number"] = raw_tracking
        elif not partial:
            cleaned["tracking_number"] = generate_tracking_number()
        else:
            return None, "Field 'tracking_number' cannot be empty."
    elif not partial:
        cleaned["tracking_number"] = generate_tracking_number()

    if "weight_kg" in data:
        raw_weight = data["weight_kg"]
        if isinstance(raw_weight, bool):
            return None, "Field 'weight_kg' must be a positive number."
        try:
            weight = float(raw_weight)
        except (TypeError, ValueError):
            return None, "Field 'weight_kg' must be a positive number."
        if not math.isfinite(weight) or weight <= 0:
            return None, "Field 'weight_kg' must be greater than 0."
        cleaned["weight_kg"] = round(weight, 2)
    elif not partial:
        return None, "Field 'weight_kg' is required."

    if "status" in data:
        status_val = str(data["status"]).strip() if data["status"] is not None else ""
        if status_val not in VALID_STATUSES:
            allowed = ", ".join(VALID_STATUSES)
            return None, f"Invalid status. Allowed values: {allowed}."
        cleaned["status"] = status_val
    elif not partial:
        cleaned["status"] = "Created"

    if "current_location" in data:
        loc_val = (
            str(data["current_location"]).strip()
            if data["current_location"] is not None
            else ""
        )
        if loc_val:
            cleaned["current_location"] = loc_val
        elif not partial:
            cleaned["current_location"] = cleaned["origin_city"]
        else:
            return None, "Field 'current_location' cannot be empty."
    elif not partial:
        cleaned["current_location"] = cleaned["origin_city"]

    if "notes" in data:
        cleaned["notes"] = (
            str(data["notes"]).strip()[:255] if data["notes"] is not None else ""
        )
    elif not partial:
        cleaned["notes"] = ""

    return cleaned, None


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Application factory configuring Flask, SQLAlchemy, and REST API routes."""
    flask_app = Flask(__name__)

    db_uri = (
        test_config["SQLALCHEMY_DATABASE_URI"]
        if test_config and "SQLALCHEMY_DATABASE_URI" in test_config
        else resolve_database_url()
    )

    flask_app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_url(db_uri)
    flask_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    flask_app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

    if test_config:
        flask_app.config.update(test_config)

    db.init_app(flask_app)

    if flask_app.config.get("AUTO_INIT_DB", True):
        init_db(
            flask_app,
            seed=flask_app.config.get("SEED_DB", True),
            retries=flask_app.config.get("DB_INIT_RETRIES", 10),
            delay=flask_app.config.get("DB_INIT_DELAY", 2.0),
        )

    @flask_app.get("/")
    def index() -> str:
        """Render the Presentation Tier dashboard."""
        return render_template(
            "index.html",
            app_version=os.environ.get("APP_VERSION", "1.0"),
            hostname=socket.gethostname(),
            statuses=VALID_STATUSES,
        )

    @flask_app.get("/health")
    def health():
        """Health check endpoint for Docker, Render, and Kubernetes probes."""
        app_version = os.environ.get("APP_VERSION", "1.0")
        hostname = socket.gethostname()
        try:
            db.session.execute(db.text("SELECT 1"))
            return jsonify(
                {
                    "status": "ok",
                    "db": "connected",
                    "version": app_version,
                    "hostname": hostname,
                }
            ), 200
        except Exception as exc:
            db.session.rollback()
            return jsonify(
                {
                    "status": "error",
                    "db": "disconnected",
                    "error": str(exc),
                    "version": app_version,
                    "hostname": hostname,
                }
            ), 503

    @flask_app.get("/api/shipments")
    def list_shipments():
        """List shipments with optional status filter, text search, and KPI counts."""
        status_filter = request.args.get("status", "").strip()
        query_text = request.args.get("q", "").strip()

        stmt = db.select(Shipment)
        if status_filter and status_filter != "All":
            stmt = stmt.where(Shipment.status == status_filter)

        if query_text:
            pattern = f"%{query_text}%"
            stmt = stmt.where(
                db.or_(
                    Shipment.tracking_number.ilike(pattern),
                    Shipment.sender_name.ilike(pattern),
                    Shipment.recipient_name.ilike(pattern),
                    Shipment.origin_city.ilike(pattern),
                    Shipment.destination_city.ilike(pattern),
                    Shipment.current_location.ilike(pattern),
                )
            )

        stmt = stmt.order_by(Shipment.updated_at.desc(), Shipment.id.desc())
        shipments = db.session.scalars(stmt).all()

        counts: dict[str, int] = {"total": 0}
        for status_name in VALID_STATUSES:
            counts[status_name] = 0

        grouped_rows = db.session.execute(
            db.select(Shipment.status, db.func.count(Shipment.id)).group_by(
                Shipment.status
            )
        ).all()
        for status_name, row_count in grouped_rows:
            counts[status_name] = int(row_count)
            counts["total"] += int(row_count)

        return jsonify(
            {
                "shipments": [item.to_dict() for item in shipments],
                "counts": counts,
            }
        ), 200

    @flask_app.get("/api/shipments/<int:shipment_id>")
    def get_shipment(shipment_id: int):
        """Fetch a single shipment by numeric ID."""
        shipment = db.session.get(Shipment, shipment_id)
        if shipment is None:
            return jsonify({"error": "Shipment not found."}), 404
        return jsonify(shipment.to_dict()), 200

    @flask_app.get("/api/shipments/track/<string:tracking_number>")
    def track_shipment(tracking_number: str):
        """Look up a parcel by its tracking code (case-insensitive)."""
        normalized = tracking_number.strip().lower()
        shipment = db.session.scalar(
            db.select(Shipment).where(db.func.lower(Shipment.tracking_number) == normalized)
        )
        if shipment is None:
            return jsonify({"error": "Shipment not found."}), 404
        return jsonify(shipment.to_dict()), 200

    @flask_app.post("/api/shipments")
    def create_shipment():
        """Create a new parcel shipment record."""
        data = request.get_json(silent=True)
        cleaned, error = _validate_shipment_payload(data, partial=False)
        if error or cleaned is None:
            return jsonify({"error": error}), 400

        shipment = Shipment(**cleaned)
        db.session.add(shipment)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return jsonify({"error": "Tracking number already exists."}), 409

        return jsonify(shipment.to_dict()), 201

    @flask_app.put("/api/shipments/<int:shipment_id>")
    def update_shipment(shipment_id: int):
        """Update an existing shipment's route, status, location, or details."""
        shipment = db.session.get(Shipment, shipment_id)
        if shipment is None:
            return jsonify({"error": "Shipment not found."}), 404

        data = request.get_json(silent=True)
        cleaned, error = _validate_shipment_payload(data, partial=True)
        if error or cleaned is None:
            return jsonify({"error": error}), 400

        if not cleaned:
            return jsonify({"error": "No valid fields provided for update."}), 400

        for key, value in cleaned.items():
            setattr(shipment, key, value)
        shipment.updated_at = datetime.now(timezone.utc)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return jsonify({"error": "Tracking number already exists."}), 409

        return jsonify(shipment.to_dict()), 200

    @flask_app.delete("/api/shipments/<int:shipment_id>")
    def delete_shipment(shipment_id: int):
        """Delete a shipment record by ID."""
        shipment = db.session.get(Shipment, shipment_id)
        if shipment is None:
            return jsonify({"error": "Shipment not found."}), 404

        db.session.delete(shipment)
        db.session.commit()
        return jsonify({"deleted": True, "id": shipment_id}), 200

    return flask_app


if os.environ.get("SKIP_AUTO_INIT") != "1" and (
    os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_DB")
):
    app: Flask | None = create_app()
else:
    app = None


if __name__ == "__main__":
    if app is None:
        app = create_app()
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
