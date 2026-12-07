from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Count, Q

from apps.curriculum.models import Topic, Question, Hint,Skill
from apps.sessions.models import Session, Attempt
from apps.sessions.serializers import SessionStartSerializer
from apps.curriculum.serializers import QuestionSerializer, HintSerializer
from apps.engine.services import evaluate_attempt
from apps.ai_services.services import generate_grounded_explanation 

class StartSessionView(APIView):
    def post(self, request):
        serializer = SessionStartSerializer(data=request.data)
        if serializer.is_valid():
            topic = get_object_or_404(Topic, id=serializer.validated_data['topic_id'])
            
            # 1. Create the session 
            # (Note: request.user will work once second dev finishes the Auth layer. 
            # For now, you might need to hardcode a dummy student to test this).
            session = Session.objects.create(
                student=request.user, 
                topic=topic,
                current_skill=topic.skills.first() # Start with the first skill of the topic
            )
            
            # 2. Fetch a diagnostic question for the first skill
            diagnostic_q = Question.objects.filter(
                skill=session.current_skill, 
                question_type='DIAGNOSTIC'
            ).first()
            
            if not diagnostic_q:
                return Response({"error": "No diagnostic question found for this skill."}, status=404)

            return Response({
                "session_id": session.id,
                "skill_name": session.current_skill.name,
                "question": QuestionSerializer(diagnostic_q).data
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SubmitAnswerView(APIView):
    def post(self, request):
        session_id = request.data.get('session_id')
        question_id = request.data.get('question_id')
        submitted_answer = request.data.get('submitted_answer')
        hints_used = request.data.get('hints_used', 0)

        session = get_object_or_404(Session, id=session_id)
        question = get_object_or_404(Question, id=question_id)

        # 1. Evaluate the answer
        result = evaluate_attempt(question, submitted_answer)

        # 2. Log the attempt
        Attempt.objects.create(
            session=session, question=question, submitted_answer=submitted_answer,
            is_correct=result['is_correct'], hints_used=hints_used, diagnosis_result=result
        )

        response_data = {
            "is_correct": result['is_correct'],
            "diagnosis": result['diagnosis'],
            "next_action": result['next_action'],
        }

        # 3. THE REMEDIATION ROUTER
        if result['next_action'] == 'SERVE_PREREQUISITE' and result.get('missing_skill_id'):
            prerequisite_skill = Skill.objects.get(id=result['missing_skill_id'])
            session.current_skill = prerequisite_skill
            session.save()

            prereq_q = Question.objects.filter(skill=prerequisite_skill).first()
            response_data['next_question'] = QuestionSerializer(prereq_q).data

            # CALL Second Dev AI SERVICE
            explanation = generate_grounded_explanation(
            gap_id=prerequisite_skill.id, 
            topic_id=session.topic.id, 
            student_context=session.student.class_level
            )
            response_data['ai_explanation'] = explanation
            response_data['message'] = "Let's step back and practice a foundational skill first."

class GetHintView(APIView):
    def post(self, request):
        question_id = request.data.get('question_id')
        current_hint_level = request.data.get('current_hint_level', 0)
        
        question = get_object_or_404(Question, id=question_id)
        
        # Find the next hint in the sequence
        next_hint = Hint.objects.filter(
            question=question, 
            sequence_number=current_hint_level + 1
        ).first()
        
        if not next_hint:
            return Response({"message": "No more hints available."}, status=status.HTTP_404_NOT_FOUND)
            
        return Response({
            "hint": HintSerializer(next_hint).data,
            "new_hint_level": next_hint.sequence_number
        }, status=status.HTTP_200_OK)    

class SubmitMasteryView(APIView):
    def post(self, request):
        session_id = request.data.get('session_id')
        question_id = request.data.get('question_id')
        submitted_answer = request.data.get('submitted_answer')
        hints_used = request.data.get('hints_used', 0)

        session = get_object_or_404(Session, id=session_id)
        question = get_object_or_404(Question, id=question_id)

        # Mastery check cannot be completed with hints
        if hints_used > 0:
            return Response({
                "error": "Independent mastery invalidated. Hints were used on this question."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Evaluate the answer
        result = evaluate_attempt(question, submitted_answer)

        # Log the attempt
        Attempt.objects.create(
            session=session, question=question, submitted_answer=submitted_answer,
            is_correct=result['is_correct'], hints_used=hints_used, diagnosis_result=result
        )

        if result['is_correct']:
            # Mark the session as complete / skill mastered
            session.status = 'COMPLETED'
            session.save()
            return Response({"message": "Mastery Achieved!", "status": "COMPLETED"}, status=status.HTTP_200_OK)
        else:
            # If they fail mastery, route them back
            return Response({
                "message": "Mastery not achieved. Let's review.",
                "is_correct": False,
                "next_action": "RETRY_OR_PREREQUISITE"
            }, status=status.HTTP_200_OK)    

class PilotStatsView(APIView):
    def get(self, request):
        total_sessions = Session.objects.count()
        completed_sessions = Session.objects.filter(status='COMPLETED').count()
        
        # Calculate Mastery Rate
        mastery_rate = (completed_sessions / total_sessions * 100) if total_sessions > 0 else 0
        
        # Count Hint Usage
        hints_used_count = Attempt.objects.filter(hints_used__gt=0).count()

        return Response({
            "total_sessions": total_sessions,
            "completed_sessions": completed_sessions,
            "mastery_rate_percentage": round(mastery_rate, 2),
            "total_hints_used": hints_used_count,
        }, status=status.HTTP_200_OK)            