"""Start the same validated FastAPI app with python app.py."""
from fastapi_app import app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
