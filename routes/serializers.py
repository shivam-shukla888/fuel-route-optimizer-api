from rest_framework import serializers

class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=200)
    finish = serializers.CharField(max_length=200)

    def validate(self, attrs):
        if attrs["start"].strip().casefold() == attrs["finish"].strip().casefold():
            raise serializers.ValidationError({"finish": "Start and finish must be different locations."})
        attrs["start"] = attrs["start"].strip()
        attrs["finish"] = attrs["finish"].strip()
        return attrs

