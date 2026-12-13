"""Automation definitions use the existing private authenticated API boundary."""
from urllib.parse import urlparse
from .. import automation, automation_notifications, supply_inventory, trip_planning, field_schedule, medical_id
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


def get_supplies(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Inventory accepts no query parameters')
    return self._json(200, supply_inventory.listing(self.repo))


def post_supplies(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Inventory accepts no query parameters')
    return self._json(200, supply_inventory.change(self.repo, body))


def get_trip_plans(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Trip plans accept no query parameters')
    return self._json(200, {**trip_planning.listing(self.repo), 'monitor': self.server.trip_monitor.status()})


def post_trip_plans(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Trip plans accept no query parameters')
    return self._json(200, {**trip_planning.change(self.repo, body), 'monitor': self.server.trip_monitor.status()})


def get_field_schedule(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Schedule accepts no query parameters')
    return self._json(200, {**field_schedule.listing(self.repo), 'monitor': self.server.field_schedule_monitor.status()})


def post_field_schedule(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Schedule accepts no query parameters')
    return self._json(200, {**field_schedule.change(self.repo, body), 'monitor': self.server.field_schedule_monitor.status()})


def get_medical_id(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Medical ID accepts no query parameters')
    return self._json(200, medical_id.listing(self.repo))


def post_medical_id(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Medical ID accepts no query parameters')
    return self._json(200, medical_id.change(self.repo, body))


def print_medical_id(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Medical ID accepts no query parameters')
    raw = medical_id.document(self.repo, public=False)
    if raw is None:
        return self._error(404, 'Medical ID not available')
    return self._send(200, raw, 'text/html; charset=utf-8')


ROUTES = (
    Route('GET', '/api/field/medical-id', get_medical_id),
    Route('POST', '/api/field/medical-id', post_medical_id, requires_object=True),
    Route('GET', '/api/field/medical-id/print', print_medical_id),
    Route('GET', '/api/field/schedule', get_field_schedule),
    Route('POST', '/api/field/schedule', post_field_schedule, requires_object=True),
    Route('GET', '/api/field/trip-plans', get_trip_plans),
    Route('POST', '/api/field/trip-plans', post_trip_plans, requires_object=True),
    Route('GET', '/api/field/supplies', get_supplies),
    Route('POST', '/api/field/supplies', post_supplies, requires_object=True),
    Route('GET', '/api/automation/schedule', get_schedule),
    Route('POST', '/api/automation/schedule', post_schedule, requires_object=True),
    Route('GET', '/api/automation/notifications', get_notifications),
    Route('POST', '/api/automation/notifications', post_notifications, requires_object=True),
    Route('GET', '/api/automation/rules', get_rules),
    Route('POST', '/api/automation/rules', post_rules, requires_object=True),
)
