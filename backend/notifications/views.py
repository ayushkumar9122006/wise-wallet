from django.utils import timezone
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .services import process_user


class NotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ('id', 'kind', 'level', 'title', 'body', 'link', 'is_read', 'created_at')

    def get_is_read(self, notification) -> bool:
        return notification.read_at is not None


class NotificationViewSet(mixins.ListModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    filterset_fields = {'kind': ['exact'], 'read_at': ['isnull']}

    def get_queryset(self):
        queryset = super().get_queryset()
        if getattr(self, 'swagger_fake_view', False):
            return queryset.none()
        return queryset.filter(user=self.request.user)

    @extend_schema(request=None)
    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        return self._mark(timezone.now())

    @extend_schema(request=None)
    @action(detail=True, methods=['post'])
    def unread(self, request, pk=None):
        return self._mark(None)

    def _mark(self, when):
        notification = self.get_object()
        notification.read_at = when
        notification.save(update_fields=['read_at'])
        return Response(self.get_serializer(notification).data)

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        return Response({'updated': self.get_queryset().filter(read_at=None).update(read_at=timezone.now())})

    @extend_schema(responses=OpenApiTypes.OBJECT)
    @action(detail=False, url_path='unread-count')
    def unread_count(self, request):
        return Response({'count': self.get_queryset().filter(read_at=None).count()})


class SyncView(APIView):
    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        """Brings the user's schedules and notifications up to date. The app calls this when it opens."""
        return Response({**process_user(request.user),
                         'unread': request.user.notifications.filter(read_at=None).count()})
