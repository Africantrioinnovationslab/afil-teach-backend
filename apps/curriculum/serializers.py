from rest_framework import serializers
from apps.curriculum.models import Question, Hint, ContentFlag

class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        # We only send what the frontend needs (Low-Data Mode principle)
        fields = ['id', 'question_type', 'prompt', 'options', 'context_tag']

class HintSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hint
        fields = ['sequence_number', 'text']

class LessonPackSerializer(serializers.ModelSerializer):
    hints = HintSerializer(many=True, read_only=True)
    class Meta:
        model = Question
        fields = ['id', 'question_type', 'prompt', 'options', 'hints']       


class ContentFlagSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentFlag
        fields = ['question', 'reason']