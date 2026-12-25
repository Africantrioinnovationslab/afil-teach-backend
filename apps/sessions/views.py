from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Aggregate, Count, Q
from django.utils import timezone 
from datetime import timedelta

from apps.curriculum.models import Topic, Question, Hint,Skill
from apps.sessions.models import Session, Attempt, StudentSkillProgress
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
            # Record initial independent demonstration separately from reconfirmed mastery
            progress, _ = StudentSkillProgress.objects.get_or_create(
                student=session.student,
                skill=question.skill
            )
            progress.status = 'INITIAL_MASTERY'
            progress.initial_mastery_date = timezone.now()
            progress.save()
            progress.schedule_review(days=3)  # Revision due in 3 days

            session.status = 'COMPLETED'
            session.save()

            return Response({
                "message": "Initial mastery achieved! We will check this skill again in 3 days.",
                "status": "INITIAL_MASTERY",
                "next_review_date": progress.next_review_date
            }, status=status.HTTP_200_OK)

            if new_mastery_q:
                response_data['next_question'] = QuestionSerializer(new_mastery_q).data
            else:
                # Update longitudinal progress: skill is still developing
                progress, _ = StudentSkillProgress.objects.get_or_create(
                    student=session.student,
                    skill=question.skill
                )
                progress.status = 'NEEDS_SUPPORT'
                progress.save()

                response_data = {
                    "message": "Mastery not yet demonstrated. Let's work on this step.",
                    "is_correct": False,
                }

                # Gap-sensitive remediation based on recorded diagnostic evidence
                if result['diagnosis'] == 'PREREQUISITE_GAP' and result.get('missing_skill_id'):
                    from apps.curriculum.models import Skill
                    from apps.ai_services.services import generate_grounded_explanation

                    prereq_skill = Skill.objects.get(id=result['missing_skill_id'])
                    session.current_skill = prereq_skill
                    session.status = 'ACTIVE'
                    session.save()

                    prereq_q = Question.objects.filter(skill=prereq_skill).first()
                    response_data['next_action'] = 'RETURN_TO_PREREQUISITE'
                    response_data['next_question'] = QuestionSerializer(prereq_q).data if prereq_q else None
                    response_data['ai_explanation'] = generate_grounded_explanation(
                        gap_id=prereq_skill.id,
                        topic_id=session.topic.id,
                        student_context=session.student.class_level
                    )
                else:
                    # Application error or unclear response: serve a new equivalent mastery item
                    new_mastery_q = Question.objects.filter(
                        skill=question.skill,
                        question_type='MASTERY'
                    ).exclude(id=question.id).first()

                    response_data['next_action'] = 'TARGETED_CORRECTION_AND_RETRY'
                    response_data['next_question'] = QuestionSerializer(new_mastery_q).data if new_mastery_q else None

                return Response(response_data, status=status.HTTP_200_OK)
            
class PilotStatsView(APIView):
     #Aggregate pilot analytics without exposing PII.
    def get(self, request):
        from apps.curriculum.models import ContentFlag

        total_sessions = Session.objects.count()
        completed_sessions = Session.objects.filter(status='COMPLETED').count()

        total_progress = StudentSkillProgress.objects.count()
        initial_mastery = StudentSkillProgress.objects.filter(
            status__in=['INITIAL_MASTERY', 'RECONFIRMED_MASTERY']
        ).count()
        reconfirmed_mastery = StudentSkillProgress.objects.filter(
            status='RECONFIRMED_MASTERY'
        ).count()

        # Gap resolution: diagnosed gaps that led to a subsequent correct attempt in the same session
        diagnosed_attempts = Attempt.objects.filter(
            is_correct=False,
            diagnosis_result__diagnosis__in=['PREREQUISITE_GAP', 'APPLICATION_ERROR']
        ).count()
        resolved_gaps = Attempt.objects.filter(
            is_correct=True,
            session__status='COMPLETED'
        ).count()

        independent_mastery_rate = (initial_mastery / total_progress * 100) if total_progress > 0 else 0
        gap_resolution_rate = (resolved_gaps / diagnosed_attempts * 100) if diagnosed_attempts > 0 else 0
        reconfirmation_rate = (reconfirmed_mastery / initial_mastery * 100) if initial_mastery > 0 else 0

        return Response({
            "total_sessions": total_sessions,
            "completed_sessions": completed_sessions,
            "independent_mastery_rate_percentage": round(independent_mastery_rate, 2),
            "gap_resolution_rate_percentage": round(gap_resolution_rate, 2),
            "reconfirmation_rate_percentage": round(reconfirmation_rate, 2),
            "total_hints_used": Attempt.objects.filter(hints_used__gt=0).count(),
            "open_content_flags": ContentFlag.objects.filter(is_resolved=False).count(),
        }, status=status.HTTP_200_OK)

class DueReviewsView(APIView):
    """
    Check for skills due for reassessment and serve a fresh item.
    """
    def get(self, request):
        now = timezone.now()
        due_progress = StudentSkillProgress.objects.filter(
            student=request.user,
            status='INITIAL_MASTERY',
            next_review_date__lte=now
        ).select_related('skill')

        if not due_progress.exists():
            return Response({"message": "No reviews due right now."}, status=status.HTTP_200_OK)

        progress = due_progress.first()
        skill = progress.skill

        # Prefer a REASSESSMENT question, fallback to MASTERY with different context
        reassessment_q = Question.objects.filter(
            skill=skill,
            question_type='REASSESSMENT'
        ).first() or Question.objects.filter(
            skill=skill,
            question_type='MASTERY'
        ).first()

        if not reassessment_q:
            return Response({"error": "No reassessment question configured for this skill."}, status=404)

        return Response({
            "skill_id": skill.id,
            "skill_name": skill.name,
            "question": QuestionSerializer(reassessment_q).data
        }, status=status.HTTP_200_OK)        

class SubmitReassessmentView(APIView):
    """
    Evaluates a scheduled reassessment question to confirm retention/transfer.
    """
    def post(self, request):
        question_id = request.data.get('question_id')
        submitted_answer = request.data.get('submitted_answer')
        hints_used = request.data.get('hints_used', 0)

        question = get_object_or_404(Question, id=question_id)
        skill = question.skill

        # Independent reassessment requires 0 hints
        if hints_used > 0:
            return Response({
                "error": "Reconfirmed mastery requires an independent answer without hints."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Ensure we have a Session record to attach the Attempt log to
        session, _ = Session.objects.get_or_create(
            student=request.user,
            topic=skill.topic,
            status='ACTIVE',
            defaults={'current_skill': skill}
        )

        result = evaluate_attempt(question, submitted_answer)

        # Log the immutable attempt
        Attempt.objects.create(
            session=session,
            question=question,
            submitted_answer=submitted_answer,
            is_correct=result['is_correct'],
            hints_used=hints_used,
            diagnosis_result=result
        )

        progress = get_object_or_404(StudentSkillProgress, student=request.user, skill=skill)

        if result['is_correct']:
            progress.status = 'RECONFIRMED_MASTERY'
            progress.reconfirmed_mastery_date = timezone.now()
            progress.next_review_date = None
            progress.save()

            return Response({
                "message": "Skill reconfirmed! You demonstrated this independently again.",
                "status": "RECONFIRMED_MASTERY"
            }, status=status.HTTP_200_OK)
        else:
            # Do not penalise; mark as still developing and revisit step
            progress.status = 'NEEDS_SUPPORT'
            progress.next_review_date = timezone.now() + timedelta(days=1)
            progress.save()

            return Response({
                "message": "This skill is still developing. Let's revisit the step together.",
                "status": "NEEDS_SUPPORT",
                "next_review_date": progress.next_review_date
            }, status=status.HTTP_200_OK)        


class MyTopicsStatusView(APIView):
    """
    Returns topic statuses for the learner to revisit.
    """
    def get(self, request):
        class_level = request.user.class_level
        topics = Topic.objects.filter(class_level=class_level).select_related('subject')

        data = []
        for topic in topics:
            sessions = Session.objects.filter(student=request.user, topic=topic)
            progress_qs = StudentSkillProgress.objects.filter(
                student=request.user, 
                skill__topic=topic
            )

            # Determine understandable topic status by defined rules (FR-036)
            if progress_qs.filter(status='RECONFIRMED_MASTERY').exists():
                topic_status = 'Mastered'
            elif progress_qs.filter(status='NEEDS_SUPPORT').exists():
                topic_status = 'Needs support'
            elif progress_qs.exists() or sessions.exists():
                topic_status = 'Practising'
            else:
                topic_status = 'Not started'

            data.append({
                "topic_id": topic.id,
                "subject": topic.subject.name,
                "topic_name": topic.name,
                "status": topic_status,
                "can_revisit": sessions.exists()
            })

        return Response(data, status=status.HTTP_200_OK)            