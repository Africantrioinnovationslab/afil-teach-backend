from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.curriculum.models import Subject, Topic, Skill, Question, ContentFlag
from apps.sessions.models import Session, StudentSkillProgress
from apps.sessions.views import SubmitMasteryView
from apps.curriculum.views import AlternativeExampleView
from apps.engine.services import evaluate_attempt
from rest_framework.test import APIClient
from django.utils import timezone
from datetime import timedelta


User = get_user_model()

class EngineTestCase(TestCase):
    def setUp(self):
        # 1. Setup Dummy Data
        self.subject = Subject.objects.create(name="English")
        self.topic = Topic.objects.create(subject=self.subject, name="Concord", class_level="SS2")
        self.skill = Skill.objects.create(topic=self.topic, name="Plural Nouns", learning_objective="Understand plurals")
        
        self.question = Question.objects.create(
            skill=self.skill, question_type='DIAGNOSTIC', 
            prompt="The boxes ___ here.", options=["is", "are"], correct_answer="are"
        )

    def test_evaluate_correct_answer(self):
        # Test that a correct answer returns is_correct=True
        result = evaluate_attempt(self.question, "are")
        self.assertTrue(result['is_correct'])
        self.assertEqual(result['next_action'], 'PROCEED_TO_NEXT_STEP')

    def test_evaluate_uncertain_answer(self):
        # Test that an answer with no rules returns UNCERTAIN (FR-020)
        result = evaluate_attempt(self.question, "is")
        self.assertFalse(result['is_correct'])
        self.assertEqual(result['diagnosis'], 'UNCERTAIN')
        self.assertEqual(result['next_action'], 'ASK_FOLLOW_UP')

class AdaptiveLoopTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create(learner_code="AF-TEST-01", local_identifier="Roll 1", class_level="SS2")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.subject = Subject.objects.create(name="English")
        self.topic = Topic.objects.create(subject=self.subject, name="Concord", class_level="SS2")
        self.skill = Skill.objects.create(topic=self.topic, name="Subject-Verb Agreement", learning_objective="Match verbs")

        self.q1 = Question.objects.create(
            skill=self.skill, question_type='MASTERY',
            prompt="The box of oranges _ on the table.",
            options=["is", "are"], correct_answer="is", context_tag="market"
        )
        self.q2 = Question.objects.create(
            skill=self.skill, question_type='MASTERY',
            prompt="The bag of books _ heavy.",
            options=["is", "are"], correct_answer="is", context_tag="school"
        )

    def test_mastery_blocked_with_hints(self):
        session = Session.objects.create(student=self.user, topic=self.topic, current_skill=self.skill)
        response = self.client.post('/api/sessions/submit-mastery/', {
            "session_id": str(session.id),
            "question_id": str(self.q1.id),
            "submitted_answer": "is",
            "hints_used": 1
        }, format='json')
        print(response.status_code, response.content)
        self.assertEqual(response.status_code, 400)

    def test_alternative_example_swaps_context(self):
        response = self.client.post('/api/curriculum/alternative-example/', {
            "question_id": str(self.q1.id)
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['new_context_tag'], 'school')

    def test_reconfirmed_mastery_flow(self):
        progress = StudentSkillProgress.objects.create(
            student=self.user, skill=self.skill,
            status='INITIAL_MASTERY',
            initial_mastery_date=timezone.now() - timedelta(days=4),
            next_review_date=timezone.now() - timedelta(days=1)
        )
        response = self.client.post('/api/sessions/submit-reassessment/', {
            "question_id": str(self.q2.id),
            "submitted_answer": "is",
            "hints_used": 0
        }, format='json')
        self.assertEqual(response.status_code, 200)
        progress.refresh_from_db()
        print(response.status_code, response.content)
        self.assertEqual(progress.status, 'RECONFIRMED_MASTERY')