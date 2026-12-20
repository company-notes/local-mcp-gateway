# SPDX-License-Identifier: Apache-2.0
import time
from collections import deque
from contextlib import contextmanager


class LimitExceeded(Exception):
    """The request exceeds the allocated gateway capacity."""


class ResourceLimits:
    def __init__(self, deviceConcurrency=32, serviceConcurrency=4, serviceStreams=2, requestsPerMinute=120):
        self._deviceConcurrency = deviceConcurrency
        self._serviceConcurrency = serviceConcurrency
        self._serviceStreams = serviceStreams
        self._requestsPerMinute = requestsPerMinute
        self._active = {}
        self._streams = {}
        self._requests = {}
        self._total = 0

    def _hasRateCapacity(self, key, requestsPerMinute, now):
        history = self._requests.setdefault(key, deque())
        while history and now - history[0] >= 60:
            history.popleft()

        return len(history) < requestsPerMinute

    def limitRate(self, key, requestsPerMinute):
        """Count one request against a per-minute limit of its own, apart from service capacity."""
        now = time.monotonic()
        if not self._hasRateCapacity(key, requestsPerMinute, now):
            raise LimitExceeded('Request rate exceeded')

        self._requests[key].append(now)

    @contextmanager
    def reserve(self, serviceID, stream):
        now = time.monotonic()
        active = self._active.get(serviceID, 0)
        streams = self._streams.get(serviceID, 0)
        if (self._total >= self._deviceConcurrency or active >= self._serviceConcurrency or
                (stream and streams >= self._serviceStreams) or
                not self._hasRateCapacity(serviceID, self._requestsPerMinute, now)):
            raise LimitExceeded('Request capacity exceeded')

        self._requests[serviceID].append(now)
        self._total += 1
        self._active[serviceID] = active + 1
        if stream:
            self._streams[serviceID] = streams + 1

        try:
            yield
        finally:
            self._total -= 1
            self._active[serviceID] -= 1
            if stream:
                self._streams[serviceID] -= 1
