output "web_service_url" {
  description = "Public URL of the deployed Parcel & Shipment Tracker web service"
  value       = render_web_service.parcel_app.url
}

output "web_service_id" {
  description = "Render Web Service ID"
  value       = render_web_service.parcel_app.id
}

output "database_id" {
  description = "Render PostgreSQL database ID"
  value       = render_postgres.parcel_db.id
}
