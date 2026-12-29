from rest_framework.routers import DefaultRouter
from .views import UserViewSet, EventViewSet, TicketTypeViewSet

router = DefaultRouter()
router.register(r"users", UserViewSet, basename="users")
router.register(r"events", EventViewSet, basename="events" )
router.register(r"ticket-types", TicketTypeViewSet, basename="ticket-types")

urlpatterns = router.urls


#simple router