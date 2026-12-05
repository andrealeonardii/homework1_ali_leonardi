"""Run standard integration tests with the last published close available to orders."""

import os

import uvicorn

from app import collection, main


if __name__ == "__main__":
    if os.environ.get("MARKET_TEST_OPEN_WINDOW") == "1":
        collection.collection_window = lambda now: now
        main.first_order_session = collection.expected_session
    uvicorn.run("app.main:app", host="0.0.0.0", port=8004)
