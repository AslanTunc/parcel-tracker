# MeritoTrack — Parcel & Shipment Tracker (3-Tier Cloud Application)

A complete 3-tier cloud-native application built for the **Creation and Administration of Cloud Based Applications** course (WSB Merito Wrocław, 2026) following the full **Local → Docker → Cloud CaaS (Render + GHCR) → Terraform IaC → Kubernetes** learning path.

---

## 1. 3-Tier Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Presentation Tier (Frontend)                                            │
│ HTML5 / CSS3 / Vanilla JS Dashboard (templates/index.html, static/)     │
│ - KPI summary cards, search & status filtering, CRUD modal, /health UI  │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTP / REST JSON
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ Application Tier (Backend)                                              │
│ Python / Flask + Flask-SQLAlchemy REST API (app.py, port 5000)          │
│ - CRUD endpoints, validation, DB retry logic, /health readiness probe   │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ SQLAlchemy + psycopg2-binary (SSL)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ Data Tier (Database)                                                    │
│ PostgreSQL (Docker local container / Render Managed PostgreSQL / K8s)   │
│ - Persistent `shipments` table; credentials supplied via env vars only  │
└─────────────────────────────────────────────────────────────────────────┘
```

### REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the Parcel & Shipment Tracker web dashboard |
| `GET` | `/health` | Executes `SELECT 1` on DB; returns `status`, `db`, `version`, `hostname` |
| `GET` | `/api/shipments` | Lists shipments (`?status=...&q=...`) + status KPI counts |
| `GET` | `/api/shipments/<id>` | Returns a single shipment by ID |
| `GET` | `/api/shipments/track/<code>` | Case-insensitive lookup by tracking number |
| `POST` | `/api/shipments` | Creates a new shipment (auto-generates tracking code if omitted) |
| `PUT` | `/api/shipments/<id>` | Updates shipment status, location, route, weight, or notes |
| `DELETE` | `/api/shipments/<id>` | Deletes a shipment record |

---

## 2. Lab 1 — Local Setup, Docker & GitHub

### Option A: Single-Command Local Stack (Recommended)
```powershell
docker compose up --build
```
Open `http://localhost:5000`. PostgreSQL starts first with a healthcheck, and the Flask app waits until the database is ready.

### Option B: Python Virtual Environment (Local Dev & Tests)
```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt

# Run unit tests (SQLite in-memory)
.\.venv\Scripts\python -m unittest discover -s tests -v

# Or copy .env.example to .env pointing to a local PostgreSQL container and run:
.\.venv\Scripts\python app.py
```

### Push to GitHub
```powershell
git init -b main
git add .
git commit -m "Initial Parcel & Shipment Tracker 3-tier app"
git remote add origin https://github.com/<YOUR_USERNAME>/parcel-tracker.git
git push -u origin main
```

---

## 3. Lab 2 — Render Managed PostgreSQL, GHCR & CI/CD

### Step 1: Provision Managed PostgreSQL on Render
1. Sign in to [render.com](https://render.com) with your GitHub account.
2. Click **New + → PostgreSQL**:
   - **Name:** `parcel-tracker-pgdb`
   - **Region:** `Frankfurt`
   - **Plan:** `Free`
3. Copy both the **External Database URL** (for VS Code) and **Internal Database URL** (for Render Web Service).

### Step 2: Test Connection via VS Code PostgreSQL Extension
1. Install the **PostgreSQL** extension (*Chris Kolkman*) in VS Code.
2. Click the database icon → **+ Add Connection**, paste your Render DB Host, User, Password, Port `5432`, and enable **SSL**.
3. Run a quick test query (e.g. `SELECT * FROM shipments;` after app startup, or test `CREATE TABLE` / `DROP TABLE` as shown in the lab).

### Step 3: Create Render Docker Web Service
1. Click **New + → Web Service** and connect your GitHub repository.
2. Configure:
   - **Name:** `parcel-tracker-app`
   - **Region:** `Frankfurt`
   - **Language (Runtime):** `Docker`
   - **Instance Type:** `Free`
3. Add **Environment Variables**:
   - `DATABASE_URL`: paste Render **Internal Database URL** prefixed with `postgresql+psycopg2://`
   - `PORT`: `5000`
   - `APP_VERSION`: `1.0`
4. Under **Settings → Advanced**:
   - Set **Auto-Deploy** to **Off**.
   - Copy the **Deploy Hook URL**.

### Step 4: Configure GitHub Actions & GHCR
1. In GitHub repo: **Settings → Actions → General → Workflow permissions** → enable **Read and write permissions**.
2. In GitHub repo: **Settings → Secrets and variables → Actions** → create secret:
   - `RENDER_DEPLOY_HOOK_URL`: paste your copied Render Deploy Hook URL.
3. Push to `main` — `.github/workflows/deploy.yml` builds the `linux/amd64` Docker image, pushes it to `ghcr.io/<your-username>/parcel-tracker:latest`, and triggers the Render Deploy Hook.

> **Important (GHCR Visibility):** After the first workflow run, open your GitHub profile → **Packages → parcel-tracker → Package settings → Change visibility → Public** so Render (via Terraform) and Killercoda Kubernetes can pull the image without extra registry credentials.

### Lab 2 Moodle Deliverables Checklist
- **PDF Report** with short description and screenshots of:
  1. Successful GitHub Actions workflow execution
  2. Container image listed under GitHub **Packages**
  3. Live web app working on the public Render URL
- **Source Code `.zip`** (exclude `.venv/` and `__pycache__/`)

---

## 4. Lab 3 (Part 1) — Infrastructure as Code with Terraform

### Prerequisites
```powershell
winget install HashiCorp.Terraform
terraform -version
```
In Render Dashboard:
- **Account Settings → API Keys → Create API Key**
- Copy your **Owner ID** from the dashboard URL (`https://dashboard.render.com/w/<tea-...>/settings` or `usr-...`).

### Configure & Execute Terraform
```powershell
cd terraform
copy terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your real render_api_key, render_owner_id, and ghcr_image_url

terraform init
terraform validate
terraform plan
terraform apply
```

### Required Lab Actions
1. Copy the new Web Service **Deploy Hook URL** from Render and update `RENDER_DEPLOY_HOOK_URL` in GitHub Secrets.
2. **In-place Update Test:** Change `app_version = "1.1"` (or `db_name` in `main.tf`), run `terraform plan` (verify `1 to change`) and `terraform apply`.
3. **Cleanup:** Run `terraform destroy` and type `yes` when finished.

---

## 5. Lab 3 (Part 2) — Kubernetes Orchestration (Docker Desktop & Killercoda)

Before applying `k8s/app-deployment.yaml`, replace `YOUR_GITHUB_USERNAME` with your lowercase GitHub username.

### Deploy on Local Docker Desktop Kubernetes
Enable Kubernetes in **Docker Desktop → Settings → Kubernetes → Enable Kubernetes**, then:
```powershell
kubectl cluster-info
kubectl get nodes
kubectl apply -f k8s/
kubectl get all
```
Access the app at `http://localhost:30517`.

### Deploy on Killercoda Multi-Node Playground
1. Open `https://killercoda.com/playgrounds/scenario/kubernetes` and start the cluster.
2. Clone and apply manifests:
   ```bash
   git clone https://github.com/<YOUR_USERNAME>/parcel-tracker.git
   cd parcel-tracker
   kubectl apply -f k8s/
   kubectl get pods
   kubectl get svc parcel-tracker-app
   ```
3. In Killercoda top-right menu (**≡ → Traffic / Ports**), enter port **`30517`** to open the live app in your browser.

### 3 Mandatory Kubernetes Experiments
Run these commands and capture screenshots of outputs + event logs:

```bash
# Experiment 1: Self-Healing
kubectl get pods
kubectl delete pod <parcel-tracker-app-pod-name>
kubectl get pods

# Experiment 2: Rolling Update (Zero-Downtime)
kubectl set env deployment/parcel-tracker-app APP_VERSION=2.0
kubectl rollout status deployment/parcel-tracker-app

# Experiment 3: Horizontal Scaling & Load Balancing
kubectl scale deployment parcel-tracker-app --replicas=3
kubectl get pods
kubectl describe service parcel-tracker-app

# Chronological Events Log
kubectl get events --sort-by='.metadata.creationTimestamp'
```

### Lab 3 Moodle Deliverables Checklist
- **PDF Report** with task summary, analytical conclusions, and screenshots of:
  1. Terraform CLI execution (`init`, `plan`, `apply`, `destroy`) & Render Dashboard
  2. Kubernetes pods, replication (`replicas=3`), service endpoints, and `kubectl get events` logs
- **Source Code `.zip`**: include application source code, `k8s/`, and `terraform/` (**EXCLUDE `.venv/`, `__pycache__/`, and `terraform/terraform.tfvars`!**).
