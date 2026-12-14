
from fastapi import FastAPI

app = FastAPI(
    title="Night Shift Handover",
    description="Mobile Network Operations Monitoring System",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

@app.get("/")
def home():
    return {
        "handover_ref": "NOC-4319",
        "message": "Night Shift Handover API is running"
    }

@app.get("/health")
def health():
    return {
        "handover_ref": "NOC-4319",
        "status": "Healthy"
    }
