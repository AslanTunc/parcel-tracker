variable "render_api_key" {
  description = "Render API key created in Render Account Settings -> API Keys"
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "Render workspace/owner ID (e.g. tea-... or usr-...)"
  type        = string
  sensitive   = true
}

variable "region" {
  description = "Render deployment region"
  type        = string
  default     = "frankfurt"
}

variable "db_name" {
  description = "Managed PostgreSQL database name on Render"
  type        = string
  default     = "parcel-tracker-pgdb"
}

variable "app_name" {
  description = "Render Web Service name"
  type        = string
  default     = "parcel-tracker-app"
}

variable "ghcr_image_url" {
  description = "Container image URL in GHCR without tag (e.g. ghcr.io/username/parcel-tracker)"
  type        = string
}

variable "image_tag" {
  description = "Docker image tag to deploy"
  type        = string
  default     = "latest"
}

variable "app_version" {
  description = "Application version label displayed in /health and UI"
  type        = string
  default     = "1.0"
}
