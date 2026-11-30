"""Drop selected responses after the real portfolio has handled the request."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import grpc

from portfolio_pb2_grpc import (
    PortfolioServiceServicer,
    PortfolioServiceStub,
    add_PortfolioServiceServicer_to_server,
)


class PortfolioProxy(PortfolioServiceServicer):
    def __init__(self, target):
        self.target = target
        self.calls = Counter()
        self.lock = Lock()

    def forward(self, method, request, context):
        try:
            result = getattr(self.target, method)(request, timeout=0.8)
        except grpc.RpcError as exc:
            context.abort(exc.code(), exc.details())
        with self.lock:
            key = (method, request.order_id)
            self.calls[key] += 1
            count = self.calls[key]
        if method == "PrepareOrder" and (
            request.symbol.startswith("PREPFAIL") and count <= 2
            or request.symbol.startswith("PREPRETRY") and count == 1
        ):
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "Preparation response dropped")
        if method == "ApplyOrder" and request.symbol.startswith("COMMITRETRY") and count == 1:
            context.abort(grpc.StatusCode.DEADLINE_EXCEEDED, "Application response dropped")
        return result

    def PrepareOrder(self, request, context):
        return self.forward("PrepareOrder", request, context)

    def ApplyOrder(self, request, context):
        return self.forward("ApplyOrder", request, context)


if __name__ == "__main__":
    with grpc.insecure_channel("portfolio:50051") as channel, ThreadPoolExecutor(max_workers=16) as pool:
        server = grpc.server(pool)
        add_PortfolioServiceServicer_to_server(PortfolioProxy(PortfolioServiceStub(channel)), server)
        server.add_insecure_port("[::]:50051")
        server.start()
        server.wait_for_termination()
