import os
import sys
from fastapi import FastAPI, HTTPException

app = FastAPI(title="ParityAI Target Demo App")

@app.get("/health")
def health():
    db_host = os.getenv("DB_HOST")
    if not db_host:
        raise HTTPException(
            status_code=500,
            detail="ConnectionError: DB_HOST environment variable is missing. Cannot connect to database."
        )

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    min_py = os.getenv("REQUIRED_PYTHON", "3.10")
    if py_ver != min_py and os.getenv("STRICT_RUNTIME", "false").lower() == "true":
        raise HTTPException(
            status_code=500,
            detail=f"RuntimeError: Python {py_ver} detected, but service requires Python {min_py}."
        )

    return {
        "status": "healthy",
        "service": "orders-api",
        "db_host_configured": True,
        "python_version": py_ver,
        "env": os.getenv("APP_ENV", "development"),
    }

@app.get("/")
def root():
    return {"message": "Orders API is running"}
