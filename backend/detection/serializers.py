from rest_framework import serializers
from detection.models import NetworkFlow


class NetworkFlowSerializer(serializers.ModelSerializer):
    class Meta:
        model = NetworkFlow
        fields = '__all__'
        read_only_fields = ['is_anomaly', 'score', 'created_at']
    
