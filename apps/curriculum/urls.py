from django.urls import path
from .views import DownloadLessonPackView

urlpatterns = [
    path('pack/<uuid:skill_id>/', DownloadLessonPackView.as_view(), name='download_lesson_pack'),
]