from django.contrib import admin
from .models import Subject, Topic, Skill, Question, Hint, ContentFlag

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
    filter_horizontal = ('prerequisites'),

@admin.register(ContentFlag)
class ContentFlagAdmin(admin.ModelAdmin):
    list_display = ('id', 'question', 'reported_by', 'is_resolved', 'created_at')
    list_filter = ('is_resolved',)
    search_fields = ('reason',)    

admin.site.register(Subject)
admin.site.register(Topic)