from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes.admin import router as admin_router
from app.api.routes.pdf_stamps import router as pdf_stamps_router
from app.api.routes.pdf_stamp_templates import router as pdf_stamp_templates_router

app = FastAPI(
    title="PDF Stampede",
    version="0.1.0",
    description="Stamp index data and graphics on stored PDF documents.",
)

app.include_router(pdf_stamps_router, prefix="/api/v1")
app.include_router(pdf_stamp_templates_router, prefix="/api/v1")
app.include_router(admin_router)
app.mount("/static", StaticFiles(directory="app/web/static"), name="static")


@app.get("/health", tags=["system"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
