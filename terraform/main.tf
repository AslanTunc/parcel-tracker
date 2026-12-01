resource "render_postgres" "parcel_db" {
  name    = var.db_name
  plan    = "free"
  version = "18"
  region  = var.region
}

resource "render_web_service" "parcel_app" {
  name   = var.app_name
  plan   = "free"
  region = var.region

  runtime_source = {
    image = {
      image_url = var.ghcr_image_url
      tag       = var.image_tag
    }
  }

  env_vars = {
    DATABASE_URL = {
      value = replace(
        render_postgres.parcel_db.connection_info.internal_connection_string,
        "/^postgres(ql)?:/",
        "postgresql+psycopg2:"
      )
    }
    PORT = {
      value = "5000"
    }
    APP_VERSION = {
      value = var.app_version
    }
  }
}
