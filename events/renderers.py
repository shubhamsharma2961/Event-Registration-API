from rest_framework.renderers import JSONRenderer

class CustomJSONRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = renderer_context.get("response") if renderer_context else None
        if response is None:
            return super().render(data, accepted_media_type, renderer_context)

        status_code = response.status_code
        if status_code >= 400:
            return super().render(data, accepted_media_type, renderer_context)

        response_data = {
            "success": True,
            "message": getattr(response, "api_message", "Request successful."),
            "data": data,
            "errors": None,
            "status_code": status_code
        }

        return super().render(
            response_data,
            accepted_media_type,
            renderer_context
        )