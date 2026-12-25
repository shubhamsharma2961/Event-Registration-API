from rest_framework.routers import DefaultRouter
from .views import UserViewSet, EventViewSet

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="users")
router.register(r"events", EventViewSet, basename="events" )

urlpatterns = router.urls
