"""A local web server for the tests that waits a moment before it hangs up.

On a PC with a network filter (AdGuard's driver, seen 2027-01-01) a local IPv4 connection that is closed right after the answer was
sent was cut in up to a third of the cases, before the client had read the answer ("forcibly closed by the remote host"). With a
short wait it was not. What the tests check is unchanged."""

from __future__ import annotations

import http.server
import time


class PatientHTTPServer(http.server.ThreadingHTTPServer):
    def shutdown_request(self, request):
        time.sleep(0.05)
        super().shutdown_request(request)
