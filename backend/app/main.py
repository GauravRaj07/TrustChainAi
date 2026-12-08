
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.decision import router as decision_router
from app.routes.prediction import router as prediction_router
from app.routes.evidence import router as evidence_router

from app.database import check_database_connection


# ==========================================
# TRUSTCHAIN AI - MAIN APPLICATION
# ==========================================

app = FastAPI(
    title="TrustChain AI",
    description="Self-Auditing AI Decision Engine",
    version="1.0.0"
)


# ==========================================
# CORS CONFIGURATION
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# REGISTER API ROUTERS
# ==========================================

app.include_router(prediction_router)
app.include_router(decision_router)
app.include_router(evidence_router)


# ==========================================
# HOME ROUTE
# ==========================================

@app.get("/")
def home():
    return {
        "project": "TrustChain AI",
        "message": "AI Decision Engine Running!",
        "status": "Online"
    }


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/health")
def health():
    connected = check_database_connection()

    return {
        "database": "Connected" if connected else "Disconnected",
        "status": "Healthy" if connected else "Error"
    }
