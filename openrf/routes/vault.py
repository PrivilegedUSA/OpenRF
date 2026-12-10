"""Private loopback vault controls; passphrase-authenticated content operations."""
from urllib.parse import urlparse
from ..request_errors import RequestValidationError
from ..router import Route


def check(handler):
    if handler.server.admin_token is None:
        raise RequestValidationError('Vault requires authenticated administration')
    if urlparse(handler.path).query:
        raise RequestValidationError('Vault accepts no query parameters')


def get_vault(self, body):
    check(self)
    return self._json(200, self.server.personal_vault.status())


def post_vault(self, body):
    check(self)
    return self._json(200, self.server.personal_vault.change(body))


ROUTES = (
    Route('GET', '/api/vault', get_vault),
    Route('POST', '/api/vault', post_vault, requires_object=True),
)
