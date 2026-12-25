from django.urls import path
from .views import DownloadLessonPackView, FlagContentView, AlternativeExampleView

urlpatterns = [
    path('pack/<uuid:skill_id>/', DownloadLessonPackView.as_view(), name='download_lesson_pack'),
    path('flag/', FlagContentView.as_view(), name='flag_content'),
    path('alternative-example/', AlternativeExampleView.as_view(), name='alternative_example'),
]