"""HRMS middleware."""

from accounts.middleware import SKIP_PREFIXES


class AcmeDemoPunchMiddleware:
    """Run Acme demo punch in/out once per day when the site gets traffic (no PA cron needed)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or ''
        if not any(path.startswith(prefix) for prefix in SKIP_PREFIXES):
            try:
                from hrms.services.acme_demo_punch import maybe_run_acme_demo_auto_punch

                maybe_run_acme_demo_auto_punch()
            except Exception:
                pass
        return self.get_response(request)