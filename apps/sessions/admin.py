from django.contrib import admin
from .models import Session, Attempt, StudentSkillProgress

class AttemptInline(admin.TabularInline):
    model = Attempt
    extra = 0
    readonly_fields = ('question', 'submitted_answer', 'is_correct', 'hints_used', 'diagnosis_result')

@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'topic', 'current_skill', 'status')
    list_filter = ('status', 'topic')
    inlines = [AttemptInline]

admin.site.register(Attempt)


@admin.register(StudentSkillProgress)
class StudentSkillProgressAdmin(admin.ModelAdmin):
    list_display = (
        'student', 'skill', 'status', 
        'initial_mastery_date', 'reconfirmed_mastery_date', 'next_review_date'
    )
    list_filter = ('status', 'skill__topic')
    search_fields = ('student__local_identifier', 'skill__name')
    readonly_fields = ('initial_mastery_date', 'reconfirmed_mastery_date', 'updated_at')