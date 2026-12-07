from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Skill
from .serializers import LessonPackSerializer

class DownloadLessonPackView(APIView):
    def get(self, request, skill_id):
        skill = get_object_or_404(Skill, id=skill_id)
        questions = skill.questions.all()
        
        return Response({
            "skill_name": skill.name,
            "learning_objective": skill.learning_objective,
            "pack": LessonPackSerializer(questions, many=True).data
        })