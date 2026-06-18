from rest_framework import serializers
from detection.models import NetworkFlow

class FlowSerializer(serializers.ModelSerializer):
    class Meta:
        model = NetworkFlow
        fields = '__all__'