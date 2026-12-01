"""Unit and integration tests for the Parcel & Shipment Tracker Flask API."""

from __future__ import annotations

import os
import unittest

os.environ["SKIP_AUTO_INIT"] = "1"

import app as tracker_app  # noqa: E402


class ParcelTrackerTestCase(unittest.TestCase):
    """Test suite covering DB URL helpers, health probe, seeding, and full CRUD."""

    def setUp(self) -> None:
        self.app = tracker_app.create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SEED_DB": True,
                "DB_INIT_RETRIES": 1,
                "DB_INIT_DELAY": 0,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        with self.app.app_context():
            tracker_app.db.session.remove()
            tracker_app.db.drop_all()
            tracker_app.db.engine.dispose()

    def test_normalize_database_url(self) -> None:
        self.assertEqual(
            tracker_app.normalize_database_url("postgres://u:p@host:5432/db"),
            "postgresql+psycopg2://u:p@host:5432/db",
        )
        self.assertEqual(
            tracker_app.normalize_database_url("postgresql://u:p@host:5432/db"),
            "postgresql+psycopg2://u:p@host:5432/db",
        )
        self.assertEqual(
            tracker_app.normalize_database_url("postgresql+psycopg2://u:p@host:5432/db"),
            "postgresql+psycopg2://u:p@host:5432/db",
        )
        self.assertEqual(
            tracker_app.normalize_database_url("sqlite:///:memory:"),
            "sqlite:///:memory:",
        )

    def test_index_renders_dashboard(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"MeritoTrack", res.data)
        self.assertIn(b"Parcel &amp; Shipment Tracker", res.data)

    def test_health_endpoint(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["db"], "connected")
        self.assertIn("version", payload)
        self.assertIn("hostname", payload)

    def test_seed_data_and_idempotency(self) -> None:
        res = self.client.get("/api/shipments")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["counts"]["total"], 4)
        self.assertEqual(len(data["shipments"]), 4)

        # Calling init_db again must not insert duplicate sample rows
        tracker_app.init_db(self.app, seed=True, retries=1, delay=0)
        res_after = self.client.get("/api/shipments")
        self.assertEqual(res_after.get_json()["counts"]["total"], 4)

    def test_create_shipment_and_validation(self) -> None:
        # Auto-generated tracking number & default status/location
        create_res = self.client.post(
            "/api/shipments",
            json={
                "sender_name": "Kraków Tech Store",
                "recipient_name": "Jan Kowalski",
                "origin_city": "Kraków",
                "destination_city": "Gdańsk",
                "weight_kg": 3.25,
                "notes": "Handle with care",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        created = create_res.get_json()
        self.assertTrue(created["tracking_number"].startswith("TRK-"))
        self.assertEqual(created["status"], "Created")
        self.assertEqual(created["current_location"], "Kraków")
        self.assertEqual(created["weight_kg"], 3.25)

        # Duplicate tracking number -> 409 Conflict
        dup_res = self.client.post(
            "/api/shipments",
            json={
                "tracking_number": "TRK-2026-WRO001",
                "sender_name": "Sender",
                "recipient_name": "Recipient",
                "origin_city": "Wrocław",
                "destination_city": "Poznań",
                "weight_kg": 1.5,
            },
        )
        self.assertEqual(dup_res.status_code, 409)

        # Missing required field -> 400
        bad_missing = self.client.post(
            "/api/shipments",
            json={
                "sender_name": "Only Sender",
                "weight_kg": 1.0,
            },
        )
        self.assertEqual(bad_missing.status_code, 400)

        # Invalid weight (negative / boolean) -> 400
        bad_weight = self.client.post(
            "/api/shipments",
            json={
                "sender_name": "A",
                "recipient_name": "B",
                "origin_city": "C",
                "destination_city": "D",
                "weight_kg": -2,
            },
        )
        self.assertEqual(bad_weight.status_code, 400)

        bad_bool_weight = self.client.post(
            "/api/shipments",
            json={
                "sender_name": "A",
                "recipient_name": "B",
                "origin_city": "C",
                "destination_city": "D",
                "weight_kg": True,
            },
        )
        self.assertEqual(bad_bool_weight.status_code, 400)

        # Invalid status -> 400
        bad_status = self.client.post(
            "/api/shipments",
            json={
                "sender_name": "A",
                "recipient_name": "B",
                "origin_city": "C",
                "destination_city": "D",
                "weight_kg": 2.0,
                "status": "LostInSpace",
            },
        )
        self.assertEqual(bad_status.status_code, 400)

    def test_filter_search_and_track_lookup(self) -> None:
        status_res = self.client.get("/api/shipments?status=Delayed")
        self.assertEqual(status_res.status_code, 200)
        delayed = status_res.get_json()["shipments"]
        self.assertEqual(len(delayed), 1)
        self.assertEqual(delayed[0]["tracking_number"], "TRK-2026-POZ004")

        search_res = self.client.get("/api/shipments?q=Prague")
        self.assertEqual(search_res.status_code, 200)
        searched = search_res.get_json()["shipments"]
        self.assertEqual(len(searched), 1)
        self.assertEqual(searched[0]["destination_city"], "Prague")

        # Case-insensitive tracking endpoint
        track_res = self.client.get("/api/shipments/track/trk-2026-wro001")
        self.assertEqual(track_res.status_code, 200)
        self.assertEqual(track_res.get_json()["origin_city"], "Wrocław")

        missing_track = self.client.get("/api/shipments/track/TRK-NOT-FOUND")
        self.assertEqual(missing_track.status_code, 404)

        missing_id = self.client.get("/api/shipments/99999")
        self.assertEqual(missing_id.status_code, 404)

    def test_update_and_delete_shipment(self) -> None:
        list_res = self.client.get("/api/shipments")
        first_id = list_res.get_json()["shipments"][0]["id"]

        # Valid partial update
        put_res = self.client.put(
            f"/api/shipments/{first_id}",
            json={
                "status": "Delivered",
                "current_location": "Customer Front Desk",
                "notes": "Signed and confirmed",
            },
        )
        self.assertEqual(put_res.status_code, 200)
        updated = put_res.get_json()
        self.assertEqual(updated["status"], "Delivered")
        self.assertEqual(updated["current_location"], "Customer Front Desk")

        # Invalid status update -> 400
        bad_put = self.client.put(
            f"/api/shipments/{first_id}",
            json={"status": "UnknownStatus"},
        )
        self.assertEqual(bad_put.status_code, 400)

        # Missing ID -> 404
        missing_put = self.client.put(
            "/api/shipments/99999",
            json={"status": "Delivered"},
        )
        self.assertEqual(missing_put.status_code, 404)

        # Delete existing -> 200, then verify 404 on GET and second DELETE
        del_res = self.client.delete(f"/api/shipments/{first_id}")
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.get_json()["deleted"])

        self.assertEqual(self.client.get(f"/api/shipments/{first_id}").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/shipments/{first_id}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
