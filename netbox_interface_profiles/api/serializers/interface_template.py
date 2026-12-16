"""
InterfaceTemplate serializer for netbox interface profiles API.
"""

from dcim.api.serializers import SiteGroupSerializer, SiteSerializer
from dcim.models import Site, SiteGroup
from django.contrib.contenttypes.models import ContentType
from netbox.api.fields import ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer
from rest_framework import serializers

from ...models import InterfaceTemplate
from .interface_role import InterfaceRoleSerializer


class ScopeIDsField(serializers.ListField):
    """IDs of the sites or site groups a template is scoped to, depending on its scope type."""

    def get_attribute(self, instance):
        return [scope.pk for scope in instance.scopes]


class InterfaceTemplateSerializer(NetBoxModelSerializer):
    """Serializer for InterfaceTemplate."""

    url = serializers.HyperlinkedIdentityField(
        view_name="plugins-api:netbox_interface_profiles-api:interfacetemplate-detail"
    )
    interface_role = InterfaceRoleSerializer(nested=True)
    scope_type = ContentTypeField(
        queryset=ContentType.objects.filter(app_label="dcim", model__in=("site", "sitegroup")),
        required=False,
        allow_null=True,
    )
    scope_ids = ScopeIDsField(child=serializers.IntegerField(min_value=1), required=False)
    scopes = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InterfaceTemplate
        fields = (
            "id",
            "url",
            "display",
            "name",
            "description",
            "interface_role",
            "scope_type",
            "scope_ids",
            "scopes",
            "speed",
            "duplex",
            "mtu",
            "mode",
            "enabled",
            "poe_mode",
            "untagged_vlan_vid",
            "tagged_vlans_vids",
            "set_null_speed",
            "set_null_duplex",
            "set_null_mtu",
            "set_null_mode",
            "set_null_poe_mode",
            "set_null_untagged_vlan_vid",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields = ("id", "url", "display", "name")

    def get_scopes(self, obj):
        request = self.context.get("request")
        serialized = []
        for scope in obj.scopes:
            if isinstance(scope, Site):
                serialized.append(SiteSerializer(scope, nested=True, context={"request": request}).data)
            elif isinstance(scope, SiteGroup):
                serialized.append(SiteGroupSerializer(scope, nested=True, context={"request": request}).data)
        return serialized

    def validate(self, data):
        scope_ids = data.pop("scope_ids", None)
        data = super().validate(data)

        current_scope_type = self.instance.scope_type if self.instance else None
        scope_type = data["scope_type"] if "scope_type" in data else current_scope_type

        if scope_type is None:
            if scope_ids:
                raise serializers.ValidationError({"scope_ids": "A scope type is required to assign scope objects."})
            data["scopes"] = []
        elif scope_ids is None:
            # Existing scope objects only remain valid when the scope type is unchanged
            if self.instance is None or scope_type != current_scope_type:
                raise serializers.ValidationError({"scope_ids": "Select at least one object for the scope type."})
        else:
            if not scope_ids:
                raise serializers.ValidationError({"scope_ids": "Select at least one object for the scope type."})
            scopes = list(scope_type.model_class().objects.filter(pk__in=scope_ids))
            if missing := set(scope_ids) - {scope.pk for scope in scopes}:
                raise serializers.ValidationError(
                    {"scope_ids": f"Unknown {scope_type.name} IDs: {', '.join(map(str, sorted(missing)))}"}
                )
            data["scopes"] = scopes

        return data

    def create(self, validated_data):
        scopes = validated_data.pop("scopes", [])
        instance = super().create(validated_data)
        instance.set_scopes(scopes)
        return instance

    def update(self, instance, validated_data):
        scopes = validated_data.pop("scopes", None)
        instance = super().update(instance, validated_data)
        if scopes is not None:
            instance.set_scopes(scopes)
        return instance
