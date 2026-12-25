from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import providers, services
from .models import ChatConversation, ChatMessage
from .rules import SUGGESTED


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ('id', 'role', 'content', 'payload', 'created_at')


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatConversation
        fields = ('id', 'title', 'created_at', 'updated_at')


class ConversationDetailSerializer(ConversationSerializer):
    messages = MessageSerializer(many=True, read_only=True)

    class Meta(ConversationSerializer.Meta):
        fields = (*ConversationSerializer.Meta.fields, 'messages')


class QuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)
    conversation = serializers.IntegerField(required=False, allow_null=True)


class ConversationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                          viewsets.GenericViewSet):
    throttle_scope = None  # overridden per action
    queryset = ChatConversation.objects.all()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return super().get_queryset().none()
        return super().get_queryset().filter(user=self.request.user)

    def get_serializer_class(self):
        return ConversationDetailSerializer if self.action == 'retrieve' else ConversationSerializer

    @extend_schema(request=QuestionSerializer, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], throttle_scope='assistant')
    def ask(self, request):
        """Asks a question in a new conversation, or in the one given."""
        serializer = QuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question, pk = serializer.validated_data['question'], serializer.validated_data.get('conversation')
        if pk:
            conversation = self.get_queryset().filter(pk=pk).first()
            if conversation is None:
                raise serializers.ValidationError({'conversation': 'This conversation no longer exists.'})
        else:
            conversation = ChatConversation(user=request.user, title=question[:80])
            conversation.save()
        try:
            messages = services.continue_conversation(conversation, question)
        except Exception:
            if not pk:
                conversation.delete()
            raise
        return Response({'conversation': ConversationSerializer(conversation).data,
                         'messages': MessageSerializer(messages, many=True).data}, status=201)

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='clear')
    def clear(self, request):
        """Deletes every conversation."""
        count = self.get_queryset().count()
        self.get_queryset().delete()
        return Response({'deleted': count})

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @action(detail=False)
    def status(self, request):
        """Whether questions are sent to an outside provider, so the app can say so."""
        provider = providers.get_provider()
        return Response({'ai_enabled': provider is not None, 'provider': provider.name if provider else None,
                         'suggested_questions': SUGGESTED})
