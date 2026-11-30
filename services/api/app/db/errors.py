class DatabaseUnavailable(Exception):
    """The database cannot be reached or a connection could not be obtained (HTTP 503).

    `reason` is a fixed code; it never contains connection strings, hosts or credentials.
    """

    status = 503
    code = "database_unavailable"
    public_message = "The service is temporarily unavailable"

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)
