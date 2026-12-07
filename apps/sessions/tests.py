from django.test import TestCase
from django.contrib.auth import get_user_model
from apps.curriculum.models import Subject, Topic, Skill, Question
from apps.sessions.models import Session
from apps.engine.services import evaluate_attempt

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