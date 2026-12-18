# CareerPilot AI — Backend

FastAPI backend service for the CareerPilot AI platform.

## Setup & Running Instructions

### 1. Prerequisites
- Python 3.10 or higher
- `pip` package manager

### 2. Create and Activate a Virtual Environment

From the project root:
```bash
cd backend
python -m venv .venv
```

**Activate on Windows (PowerShell):**
```powershell
.venv\Scripts\Activate.ps1
```
*(If PowerShell restricts script execution, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` or activate with `.venv\Scripts\activate.bat`)*

**Activate on macOS/Linux:**
```bash
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
*(On Windows PowerShell: `Copy-Item .env.example .env`)*

### 5. Start the Development Server
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Or run directly with Python:
```bash
python -m app.main
```

### 6. Verify Health Endpoint
Open in browser or curl:
```bash
curl http://127.0.0.1:8000/api/v1/health
```
Expected response:
```json
{
  "status": "healthy",
  "application": "CareerPilot AI API",
  "version": "1.0.0"
}
```

Interactive API documentation will be available at:
- Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- ReDoc: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

