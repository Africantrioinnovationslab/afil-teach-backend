from rest_framework.views import APIView
from rest_framework import status
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Skill, Question
from .serializers import LessonPackSerializer, ContentFlagSerializer
from apps.curriculum.serializers import QuestionSerializer

class DownloadLessonPackView(APIView):
    def get(self, request, skill_id):
        skill = get_object_or_404(Skill, id=skill_id)
        questions = skill.questions.all()
        
        return Response({
            "skill_name": skill.name,
            "learning_objective": skill.learning_objective,
            "pack": LessonPackSerializer(questions, many=True).data
        })

class FlagContentView(APIView):
    def post(self, request):
        serializer = ContentFlagSerializer(data=request.data)
        if serializer.is_valid():
            # Save the flag and attach the user who reported it
            serializer.save(reported_by=request.user)
            return Response({"message": "Flag submitted for review. Thank you!"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)        

class AlternativeExampleView(APIView):
    def post(self, request):
        question_id = request.data.get('question_id')
        current_question = get_object_or_404(Question, id=question_id)

        # Find another question for the same skill with a different context tag
        alternative_q = Question.objects.filter(
            skill=current_question.skill,
            question_type=current_question.question_type
        ).exclude(
            context_tag=current_question.context_tag
        ).exclude(
            id=current_question.id
        ).first()

        if not alternative_q:
            return Response(
                {"message": "No alternative example available for this skill yet."},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response({
            "message": "Here is an alternative example using a different context.",
            "question": QuestionSerializer(alternative_q).data,
            "new_context_tag": alternative_q.context_tag
        }, status=status.HTTP_200_OK)        