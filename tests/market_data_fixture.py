"""Use the simulated provider with the daily window open for integration tests."""

import os

import uvicorn

from app import collection


if __name__ == "__main__":
    if os.environ.get("MARKET_TEST_OPEN_WINDOW") == "1":
        collection.collection_window = lambda now: now
    uvicorn.run("app.main:app", host="0.0.0.0", port=8004)
