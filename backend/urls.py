from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core import views

router = DefaultRouter()
router.register(r'members', views.MemberViewSet)
router.register(r'courses', views.CourseViewSet)
router.register(r'course-schedules', views.CourseScheduleViewSet)
router.register(r'course-bookings', views.CourseBookingViewSet)
router.register(r'venues', views.VenueViewSet)
router.register(r'venue-bookings', views.VenueBookingViewSet)
router.register(r'events', views.EventViewSet)
router.register(r'matches', views.MatchViewSet)
router.register(r'teams', views.TeamViewSet)
router.register(r'players', views.PlayerViewSet)
router.register(r'player-stats', views.PlayerStatViewSet)
router.register(r'statistics', views.StatisticsViewSet, basename='statistics')
router.register(r'auth/register', views.RegisterView, basename='register')
router.register(r'auth/user', views.UserInfoView, basename='user-info')
router.register(r'event-registrations', views.EventRegistrationViewSet)
router.register(r'my-team', views.MyTeamViewSet, basename='my-team')
router.register(r'coaches', views.CoachViewSet)
router.register(r'video-analysis', views.VideoAnalysisViewSet)
router.register(r'coach/video-analysis', views.CoachVideoAnalysisViewSet, basename='coach-video-analysis')
router.register(r'chunked-upload', views.ChunkedUploadViewSet, basename='chunked-upload')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
    path('api/auth/login/', views.LoginView.as_view(), name='token_obtain_pair'),
]

if settings.DEBUG:
    urlpatterns += [
        path('media/<path:path>', views.serve_media, name='serve-media'),
    ]
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
