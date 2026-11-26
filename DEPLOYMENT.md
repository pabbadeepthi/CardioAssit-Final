# CardioAssist Complete Production Cloud Deployment Guide

This guide details the complete production deployment setup for CardioAssist:
- **Frontend**: Cloudflare Pages (`https://<project>.pages.dev` or custom domain)
- **Backend**: Render Free Web Service (`https://cardioassist.onrender.com/api`)
- **Database**: MongoDB Atlas (Free Tier M0 Shared Cluster)
- **Report Storage**: Cloudflare R2 Persistent Object Storage (Free Tier 10 GB S3-compatible) or Local/Persistent Disk

The frontend and backend run on separate domains and communicate securely via JWT-authenticated REST API requests.

---

## 🏗️ Architecture & Security Model

- **Frontend (Cloudflare Pages)**: Pure HTML5/CSS3/Vanilla JS with zero build steps, deployed globally to Cloudflare's edge CDN. Automatic route resolution via `_redirects` and hardened security headers via `_headers`.
- **Backend (Render Web Service)**: Python Flask application served via Gunicorn WSGI (`gunicorn --workers 2 --bind 0.0.0.0:$PORT --timeout 120 --chdir backend app:app`).
- **Authentication**: Signed JSON Web Tokens (PyJWT, HS256) with 24-hour expiration, `@token_required` and `@role_required` decorators, server-side token revocation on logout (`revoked_tokens` collection), and strict doctor-patient data isolation.
- **Machine Learning**: Preserved XGBoost classifier + SHAP TreeExplainer (11 clinical features: age, gender, height, weight, systolic_bp, diastolic_bp, cholesterol, glucose, smoke, alco, active).
- **Medical Reports & Persistent Storage**: PyMuPDF (`fitz`) and EasyOCR for automated clinical value extraction (BP, cholesterol, glucose, heart rate). Persistent storage abstraction supporting Cloudflare R2 (S3 API via `boto3`) so medical PDFs survive Render container restarts without local disk dependencies.
- **Report File Security**: Report downloads strictly require `Authorization: Bearer <token>` HTTP header. URL query parameter tokens (`?token=...`) are explicitly rejected.
- **Doctor-Patient Assignment Isolation**: A patient can only view their own records. A doctor can only view and review patients currently assigned to their care. If a patient reassigns to another doctor, the previous doctor immediately loses all access (403 Forbidden).
- **Doctor Provisioning**: Public registration allows patients only. Doctors must be provisioned through administrative CLI: `python backend/create_doctor.py`.

---

## 🚀 Step 1: Database Setup on MongoDB Atlas (Free Tier M0)

1. Create a free account at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas).
2. Create an **M0 Free Shared Cluster** (e.g. `Cluster0`, select AWS or GCP in your preferred region).
3. **Configure Database User**:
   - Go to **Security &rarr; Database Access &rarr; Add New Database User**.
   - Authentication Method: **Password**.
   - Username: e.g. `cardio_user`
   - Password: Choose a strong password.
   - Built-in Role: **Read and write to any database**.
4. **Configure Network Access**:
   - Go to **Security &rarr; Network Access &rarr; Add IP Address**.
   - Select **Allow Access from Anywhere** (`0.0.0.0/0`) so Render cloud instances can connect.
5. **Get Connection String**:
   - In Database Deployments, click **Connect &rarr; Drivers (Python)**.
   - Copy URI:
     ```text
     mongodb+srv://<username>:<password>@cluster0.mongodb.net/cardioassist_app?retryWrites=true&w=majority
     ```
   - Replace `<username>` and `<password>` with your database user credentials.

---

## ☁️ Step 2: Persistent Report Storage: MongoDB Atlas GridFS (Recommended)

Render Free tier uses an ephemeral container filesystem that clears whenever the service spins down or restarts. CardioAssist provides two persistent storage solutions:

### Option A: MongoDB Atlas GridFS (Recommended — Zero Extra Setup)
- Uses your existing MongoDB Atlas database connection (`DATABASE_URL`).
- Requires **no additional cloud accounts**, buckets, or S3 API tokens.
- Fully persistent, private, and seamlessly managed inside your MongoDB Atlas cluster.
- Simply set:
  ```text
  STORAGE_BACKEND=mongodb_gridfs
  ```

### Option B: Cloudflare R2 (S3-Compatible 10 GB Free Storage)
If you prefer storing documents in an S3-compatible object store:
1. In the [Cloudflare Dashboard](https://dash.cloudflare.com/), navigate to **R2** &rarr; Create bucket `cardioassist-reports`.
2. Generate an API token with **Object Read & Write** permissions.
3. Configure `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and `R2_BUCKET_NAME`.
4. Set `STORAGE_BACKEND=r2`.

---

## 🖥️ Step 3: Backend Deployment on Render (Free Web Service)

1. Push your repository to GitHub (ensure sensitive files are untracked):
   ```bash
   git add .
   git commit -m "feat: complete production deployment configuration"
   git push origin main
   ```
2. Log in to [Render.com](https://render.com/).
3. Click **New + &rarr; Web Service**.
4. Connect your GitHub repository.
5. Configure the Web Service:
   - **Name**: `cardioassist` (or your chosen service name)
   - **Region**: Choose the region closest to your MongoDB Atlas cluster (e.g., Oregon, Frankfurt)
   - **Branch**: `main`
   - **Root Directory**: *(leave blank to use repository root)*
   - **Runtime**: `Python 3`
   - **Build Command**:
     ```bash
     pip install --upgrade pip && pip install -r backend/requirements.txt && python backend/setup_ocr.py
     ```
   - **Start Command**:
     ```bash
     gunicorn --workers 2 --bind 0.0.0.0:$PORT --timeout 120 --chdir backend app:app
     ```
   - **Instance Type**: `Free`
6. **Configure Environment Variables** on Render:
   Click **Advanced &rarr; Add Environment Variable**:

   | Variable | Example Value | Purpose |
   | :--- | :--- | :--- |
   | `DATABASE_URL` | `mongodb+srv://...` | MongoDB Atlas connection string |
   | `JWT_SECRET` | *(64-char random hex)* | Token signing secret (`python -c "import secrets; print(secrets.token_hex(32))"`) |
   | `JWT_EXPIRATION_HOURS` | `24` | Token lifespan |
   | `CORS_ORIGINS` | `https://cardioassist.pages.dev` | Explicit Cloudflare Pages frontend URL (comma-separated if multiple) |
   | `FLASK_ENV` | `production` | Production environment flag |
   | `FLASK_DEBUG` | `false` | Explicitly disables debug reloader |
   | `ADMIN_API_KEY` | *(secure random key)* | Protects restricted administrative actions |
   | `AUTO_SEED` | `false` | Prevents test overwrite on startup |
   | `STORAGE_BACKEND` | `mongodb_gridfs` | Persistent storage: `mongodb_gridfs` (recommended) or `r2` |
   | `R2_ACCOUNT_ID` | *(your Cloudflare account id)* | Optional: Cloudflare R2 Account ID (if using R2) |
   | `R2_ACCESS_KEY_ID` | *(your R2 access key id)* | Optional: Cloudflare R2 Access Key |
   | `R2_SECRET_ACCESS_KEY` | *(your R2 secret key)* | Optional: Cloudflare R2 Secret Key |
   | `R2_BUCKET_NAME` | `cardioassist-reports` | Optional: Cloudflare R2 Bucket Name |

7. Click **Create Web Service**.
8. Render will build and deploy the container. Once complete, test the public health endpoint:
   ```text
   https://cardioassist.onrender.com/api/health
   ```
   Expected response (200 OK):
   ```json
   {
     "commit": "...",
     "database": "connected",
     "ml_model": "loaded",
     "service": "CardioAssist API",
     "status": "healthy"
   }
   ```

---

## 🌐 Step 4: Frontend Deployment on Cloudflare Pages

1. Log into the [Cloudflare Dashboard](https://dash.cloudflare.com/).
2. In the left navigation, select **Workers & Pages** &rarr; Click **Create application** &rarr; **Pages** &rarr; **Connect to Git**.
3. Select your GitHub repository.
4. Set the build configuration:
   - **Project name**: `cardioassist` (or your preferred name)
   - **Production branch**: `main`
   - **Framework preset**: `None`
   - **Build command**: *(leave completely empty)*
   - **Build output directory**: `.`
   - **Root directory**: `frontend`
5. Click **Save and Deploy**.
6. Cloudflare Pages will deploy your site in seconds and provide a public URL:
   ```text
   https://cardioassist.pages.dev
   ```
7. **Ensure CORS Alignment**:
   In Render's Environment Variables, ensure `CORS_ORIGINS` contains your exact Cloudflare Pages domain (e.g. `https://cardioassist.pages.dev`).

---

## 👨‍⚕️ Step 5: Provisioning Doctor Accounts

Doctor accounts cannot be registered publicly. To provision authorized doctors:

1. Connect to your Render shell or run locally with production `DATABASE_URL`:
   ```bash
   python backend/create_doctor.py "Dr. Rajesh Sharma" "rajesh.sharma@hospital.org" "DocPassword123!" "Interventional Cardiology"
   ```
2. The doctor can now immediately log in from the Cloudflare Pages login page (`/pages/login.html?role=doctor`).

---

## 🔒 Step 6: Git Hygiene & Sensitive Data Handling

1. **Untracked Medical Documents**:
   Medical PDFs and local uploads in `backend/uploads/` are excluded by `.gitignore` and removed from the Git tracking index.
2. **If Historical Commits Contained Sensitive Records**:
   To purge previously committed files from your Git commit history before pushing to a public repository, use `git-filter-repo` (recommended by Git):
   ```bash
   # Install git-filter-repo
   pip install git-filter-repo

   # Remove backend/uploads PDFs from all commits in git history:
   git filter-repo --path backend/uploads/ --invert-paths
   ```
   *(Note: This rewrites commit hashes. Only run when preparing a fresh public repository release)*.

---

## 🧪 Step 7: Comprehensive Verification (22 Aspects)

Run the automated test suite locally or against your deployed service:

```bash
# Run against local backend (default port 5005):
python tests/test_deployment_security.py
```

The suite validates 22 critical operational aspects:
1. Health endpoint (MongoDB connected & XGBoost loaded)
2. Public registration allows patients only, blocks doctor escalation (403)
3. Patient login & JWT generation
4. Dynamic doctor account provisioning & doctor login
5. Invalid password handling (401)
6. Missing token rejection (401)
7. Tampered token rejection (401)
8. Expired token rejection (401)
9. Server-side token revocation on logout (401 on reused token)
10. Patient cross-record isolation (403)
11. Patient doctor-endpoint isolation (403)
12. Doctor unassigned patient isolation (403)
13. Patient doctor assignment & clinical access grant
14. XGBoost ML cardiovascular risk prediction
15. SHAP TreeExplainer feature contribution breakdown
16. Report creation & query-string token rejection (401)
17. Follow-up scheduling workflow
18. Doctor reassignment & previous doctor total access revocation (403 across details, reports, follow-ups, and notes)
19. Seeding endpoint query parameter key rejection (400/403)
20. Dual patient and doctor dashboard operations
21. Model analysis multi-algorithm comparison metrics
22. Storage abstraction & Bearer-authenticated report file streaming (verifying patient/doctor access and blocking unauthenticated or unassigned access)
