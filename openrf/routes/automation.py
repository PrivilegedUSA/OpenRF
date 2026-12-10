"""Automation definitions use the existing private authenticated API boundary."""
from urllib.parse import urlparse
from .. import automation, automation_notifications
from ..request_errors import RequestValidationError
from ..router import Route


def get_rules(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Rules accept no query parameters')
    return self._json(200, automation.listing(self.repo))


def post_rules(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Rules accept no query parameters')
    return self._json(200, automation.change(self.repo, body))


def get_notifications(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Notifications accept no query parameters')
    return self._json(200, automation_notifications.listing(self.repo))


def post_notifications(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Notifications accept no query parameters')
    return self._json(200, automation_notifications.change(self.repo, body))


def get_schedule(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Schedule accepts no query parameters')
    return self._json(200, self.server.automation_scheduler.listing())


def post_schedule(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Schedule accepts no query parameters')
    return self._json(200, self.server.automation_scheduler.change(body))


ROUTES = (
    Route('GET', '/api/automation/schedule', get_schedule),
    Route('POST', '/api/automation/schedule', post_schedule, requires_object=True),
    Route('GET', '/api/automation/notifications', get_notifications),
    Route('POST', '/api/automation/notifications', post_notifications, requires_object=True),
    Route('GET', '/api/automation/rules', get_rules),
    Route('POST', '/api/automation/rules', post_rules, requires_object=True),
)
