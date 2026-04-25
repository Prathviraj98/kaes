"""
Circuit Breaker — API Health Tracking
======================================
Three-state machine per provider: CLOSED → OPEN → HALF_OPEN → CLOSED

CLOSED   Normal operation, requests pass through
OPEN     Provider dead/rate-limited – skip immediately, no timeout waste
HALF_OPEN One test request allowed; success → CLOSED, fail → OPEN

Triggers OPEN:
  - 3 failures within 60s window         (rate limit, 503, timeout)
  - Auth failure (401/403)               → OPEN permanently (bad key)

Does NOT trigger OPEN:
  - 404 (wrong model)                    → try next model instead
  - Single isolated failure              → threshold is 3 in 60s
"""
import threading
import time
from enum import Enum
from typing import Dict, Optional


class State(str, Enum):
    CLOSED    = 'CLOSED'
    OPEN      = 'OPEN'
    HALF_OPEN = 'HALF_OPEN'


class ProviderBreakerState:
    def __init__(self, provider: str):
        self.provider         = provider
        self.state            = State.CLOSED
        self.failure_count    = 0
        self.failure_window   : list[float] = []
        self.last_failure_at  : Optional[float] = None
        self.last_success_at  : Optional[float] = None
        self.open_until       : Optional[float] = None
        self.open_duration    = 300.0   # start at 5 min
        self.auth_failed      = False   # permanent block on 401
        self.trips            = 0       # consecutive OPEN trips (for exponential backoff)

    # ─── Public API ────────────────────────────────────────────────────────────
    def is_available(self) -> bool:
        if self.auth_failed:
            return False
        if self.state == State.CLOSED:
            return True
        if self.state == State.OPEN:
            if time.time() >= (self.open_until or 0):
                self.state = State.HALF_OPEN
                print(f'[CB] {self.provider}: OPEN → HALF_OPEN (probe)')
                return True  # allow one test
            return False
        # HALF_OPEN: allow the single probe that triggered the transition
        return True

    def record_success(self):
        self.failure_window.clear()
        self.last_success_at = time.time()
        if self.state != State.CLOSED:
            print(f'[CB] {self.provider}: {self.state} → CLOSED ✓')
        self.state         = State.CLOSED
        self.open_duration = 300.0      # reset backoff
        self.trips         = 0

    def record_failure(self, auth_error: bool = False):
        now = time.time()
        self.last_failure_at = now

        if auth_error:
            self.auth_failed = True
            self.state       = State.OPEN
            print(f'[CB] {self.provider}: AUTH FAILURE → permanently OPEN (check API key)')
            return

        # Sliding window: keep only failures within the last 60s
        self.failure_window = [t for t in self.failure_window if now - t < 60.0]
        self.failure_window.append(now)

        if len(self.failure_window) >= 3:
            self._trip()

    # ─── Internal ──────────────────────────────────────────────────────────────
    def _trip(self):
        self.trips       += 1
        self.open_duration = min(300.0 * (2 ** (self.trips - 1)), 3600.0)  # max 1h
        self.open_until  = time.time() + self.open_duration
        self.state       = State.OPEN
        self.failure_window.clear()
        print(f'[CB] {self.provider}: CLOSED → OPEN for {int(self.open_duration)}s '
              f'(trip #{self.trips})')

    def status_dict(self) -> dict:
        return {
            'provider'      : self.provider,
            'state'         : self.state.value,
            'auth_failed'   : self.auth_failed,
            'failure_window': len(self.failure_window),
            'trips'         : self.trips,
            'last_failure'  : self.last_failure_at,
            'last_success'  : self.last_success_at,
            'open_until'    : self.open_until,
        }


class CircuitBreakerRegistry:
    """Thread-safe registry of per-provider circuit breakers."""

    _PROVIDERS = ['gemini', 'groq', 'openai', 'openrouter']

    def __init__(self):
        self._lock     = threading.Lock()
        self._breakers : Dict[str, ProviderBreakerState] = {
            p: ProviderBreakerState(p) for p in self._PROVIDERS
        }

    def _get(self, provider: str) -> ProviderBreakerState:
        provider = provider.lower()
        if provider not in self._breakers:
            self._breakers[provider] = ProviderBreakerState(provider)
        return self._breakers[provider]

    def is_available(self, provider: str) -> bool:
        with self._lock:
            return self._get(provider).is_available()

    def record_success(self, provider: str):
        with self._lock:
            self._get(provider).record_success()

    def record_failure(self, provider: str, auth_error: bool = False):
        with self._lock:
            self._get(provider).record_failure(auth_error=auth_error)

    def get_status(self) -> dict:
        with self._lock:
            return {p: b.status_dict() for p, b in self._breakers.items()}

    def is_error_auth(self, err_str: str) -> bool:
        return any(x in err_str for x in ['401', '403', 'API_KEY_INVALID',
                                           'invalid_api_key', 'PERMISSION_DENIED'])

    def is_error_retriable(self, err_str: str) -> bool:
        return any(x in err_str for x in ['429', 'RESOURCE_EXHAUSTED', 'quota',
                                           'rate_limit', '503', 'UNAVAILABLE',
                                           'timeout', 'Connection', 'RemoteDisconnected'])


# Global singleton — import this everywhere
breaker = CircuitBreakerRegistry()
