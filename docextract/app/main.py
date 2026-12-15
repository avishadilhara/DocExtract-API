from fastapi import FastAPI

app = FastAPI(title="DocExtract API", description="API for extracting text from png,jpg,pdf files.", version="1.0.0")


@app.get("/health", tags=["Health"])
def health():
    """
    Health check endpoint to verify if the API is running.
    """
    return {"status": "healthy"}