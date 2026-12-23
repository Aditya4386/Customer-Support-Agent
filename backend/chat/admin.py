from django.contrib import admin

from .models import ChatSession, Message


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "agent", "status", "is_ai_handled", "created_at", "updated_at")
    list_filter = ("status", "is_ai_handled", "created_at")
    search_fields = ("title", "user__email", "agent__email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "sender", "message_type", "short_content", "created_at")
    list_filter = ("message_type", "created_at")
    search_fields = ("content", "sender__email", "session__title")
    readonly_fields = ("id", "created_at")

    @admin.display(description="Content")
    def short_content(self, obj):
        return obj.content[:60]
