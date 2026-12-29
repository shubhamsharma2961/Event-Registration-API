from rest_framework.views import exception_handler

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    errors = response.data
    if isinstance(errors, dict) and "detail" in errors:
        message = str(errors["detail"])
        errors = None
    else:
        message = "Validation failed."

    response.data = {
        "success": False,
        "message": message,
        "data": None,
        "errors": errors,
        "status_code": response.status_code
    }
    return response