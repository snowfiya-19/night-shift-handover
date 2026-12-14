import csv
from pathlib import Path
from pipeline.deduplicator import stream_deduplicated_rows
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware
from detection.incidents import detect_incidents
from detection.sleeping_cells import detect_sleeping_cells


HANDOVER_REF = "NOC-4319"


app = FastAPI(
    title="Night Shift Handover",
    description="Mobile Network Operations Monitoring System",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "handover_ref": HANDOVER_REF,
            "error": str(exc.detail)
        },
        headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):

    return JSONResponse(
        status_code=422,
        content={
            "handover_ref": HANDOVER_REF,
            "error": "Request validation failed",
            "details": jsonable_encoder(exc.errors())
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):

    return JSONResponse(
        status_code=500,
        content={
            "handover_ref": HANDOVER_REF,
            "error": "Internal server error"
        }
    )


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "handover_ref": HANDOVER_REF,
        "message": "Night Shift Handover API is running"
    }


@app.get("/health")
def health():

    return {
        "handover_ref": HANDOVER_REF,
        "status": "Healthy"
    }


# --------------------------------------------------
# INCIDENT API
# --------------------------------------------------

@app.get("/api/incidents")
def get_incidents():

    incidents = detect_incidents()

    return {
        "handover_ref": HANDOVER_REF,
        "total_incidents": len(incidents),
        "incidents": incidents
    }


# --------------------------------------------------
# SLEEPING CELL API
# --------------------------------------------------

@app.get("/api/sleeping-cells")
def get_sleeping_cells():

    suspects = detect_sleeping_cells()

    return {
        "handover_ref": HANDOVER_REF,
        "total_suspects": len(suspects),
        "sleeping_cells": suspects
    }


# --------------------------------------------------
# SUMMARY API
# --------------------------------------------------

@app.get("/api/summary")
def get_summary():

    incidents = detect_incidents()
    suspects = detect_sleeping_cells()

    planned = sum(
        1 for incident in incidents
        if incident["status"] == "planned"
    )

    unplanned = sum(
        1 for incident in incidents
        if incident["status"] == "unplanned"
    )

    return {
        "handover_ref": HANDOVER_REF,
        "total_incidents": len(incidents),
        "planned_incidents": planned,
        "unplanned_incidents": unplanned,
        "sleeping_cell_suspects": len(suspects)
    }
# --------------------------------------------------
# NETWORK HEATMAP API
# --------------------------------------------------

@app.get("/api/heatmap")
def get_heatmap():

    project_root = Path(__file__).resolve().parents[1]
    inventory_file = project_root / "data" / "cells.csv"

    # Load all 480 inventory cells.
    cells = {}

    with open(inventory_file, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            cells[row["cell_id"]] = {
                "cell_id": row["cell_id"],
                "site_id": row["site_id"],
                "vendor": row["vendor"],
                "status": row["status"],
                "readings": {}
            }

    # Process the merged and deduplicated KPI stream.
    timestamps = set()

    for row in stream_deduplicated_rows():

        cell_id = row["cell_id"]
        timestamp = row["ts"].isoformat()

        timestamps.add(timestamp)

        if cell_id in cells:
            cells[cell_id]["readings"][timestamp] = (
                "D" if row["avail_sec"] == 0 else "A"
            )

    # Sort all observed time intervals.
    sorted_timestamps = sorted(timestamps)

    # Create one compact status string per cell.
    heatmap_cells = []

    for cell in cells.values():

        status_values = "".join(
            cell["readings"].get(timestamp, "M")
            for timestamp in sorted_timestamps
        )

        heatmap_cells.append({
            "cell_id": cell["cell_id"],
            "site_id": cell["site_id"],
            "vendor": cell["vendor"],
            "inventory_status": cell["status"],
            "readings": status_values
        })

    return {
        "handover_ref": HANDOVER_REF,
        "total_cells": len(heatmap_cells),
        "total_intervals": len(sorted_timestamps),
        "timestamps": sorted_timestamps,
        "legend": {
            "A": "Available",
            "D": "Down",
            "M": "Missing reading"
        },
        "cells": heatmap_cells
    }