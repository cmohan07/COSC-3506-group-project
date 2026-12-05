class RestaurantError(Exception):
    """Parent error"""

class LoginError(RestaurantError):
    """Throw when user enters invalid credentials"""

class SessionExpired(RestaurantError):
    """Throw when user is away from device for at least 3 mins"""

class PermissionDenied(RestaurantError):
    """Throw when user tries to appropriate action"""

class RuleViolation(RestaurantError):
    """Throw when some inappropriate action happens"""