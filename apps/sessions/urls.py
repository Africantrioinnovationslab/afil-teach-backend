from django.urls import path
from apps.sessions.views import (StartSessionView, SubmitAnswerView, GetHintView, SubmitMasteryView, DueReviewsView, SubmitReassessmentView,
    MyTopicsStatusView)

urlpatterns = [
    path('start/', StartSessionView.as_view(), name='start_session'),
    path('submit-answer/', SubmitAnswerView.as_view(), name='submit_answer'),
    path('get-hint/', GetHintView.as_view(), name='get_hint'),
    path('submit-mastery/', SubmitMasteryView.as_view(), name='submit_mastery'),
    path('due-reviews/', DueReviewsView.as_view(), name='due_reviews'),
    path('submit-reassessment/', SubmitReassessmentView.as_view(), name='submit_reassessment'),
    path('my-topics/', MyTopicsStatusView.as_view(), name='my_topics_status'),
]