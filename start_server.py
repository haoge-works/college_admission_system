import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backend.api.main import app
import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8089)
