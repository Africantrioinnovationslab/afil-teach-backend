from django.contrib import admin
from .models import Session, Attempt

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