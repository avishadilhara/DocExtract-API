from fastapi import FastAPI

from docextract.app.api.routes import router as api_router

app = FastAPI(
    title="DocExtract API",
    description="API for extracting text from png,jpg,pdf files.",
    version="1.0.0",
)

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health():
    """
    Health check endpoint to verify if the API is running.
    """
    return {"status": "healthy"}
