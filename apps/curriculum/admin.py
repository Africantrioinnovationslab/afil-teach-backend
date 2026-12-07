from django.contrib import admin
from .models import Subject, Topic, Skill, Question, Hint

class HintInline(admin.TabularInline):
    model = Hint
    extra = 1

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'skill', 'question_type', 'prompt')
    list_filter = ('question_type', 'skill__topic')
    inlines = [HintInline]

@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'topic')
    filter_horizontal = ('prerequisites',)

admin.site.register(Subject)
admin.site.register(Topic)