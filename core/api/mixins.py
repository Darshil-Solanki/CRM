from simple_history.models import HistoricalRecords


class HistoryUserMixin:
    """Records the requesting user on audit-history entries for API writes.

    The admin gets this from simple-history's middleware. That middleware cannot see
    JWT users, so the API sets the request for the duration of each call.
    """

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        HistoricalRecords.context.request = request

    def finalize_response(self, request, response, *args, **kwargs):
        if hasattr(HistoricalRecords.context, "request"):
            del HistoricalRecords.context.request
        return super().finalize_response(request, response, *args, **kwargs)
