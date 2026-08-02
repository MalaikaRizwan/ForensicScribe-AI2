import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import (
    auth_router, cases_router, evidence_router, processing_router,
    transcript_router, export_router, audit_router, system_router,
)

app = FastAPI(
    title="ForensicScribe AI",
    description="NCCIA Digital Forensics -- Audio Transcription & Speaker Intelligence System",
    version="0.1.0",
)

origins = os.environ.get("ALLOWED_ORIGIN", "http://localhost:5173,http://localhost:8080").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


app.include_router(auth_router.router)
app.include_router(cases_router.router)
app.include_router(evidence_router.router)
app.include_router(processing_router.router)
app.include_router(transcript_router.router)
app.include_router(export_router.router)
app.include_router(audit_router.router)
app.include_router(system_router.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "ForensicScribe AI backend"}
