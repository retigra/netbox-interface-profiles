"""
InterfaceTemplate serializer for interface profiles API.
"""

from dcim.api.serializers import SiteGroupSerializer, SiteSerializer
from dcim.choices import InterfaceDuplexChoices, InterfaceModeChoices, InterfacePoEModeChoices, InterfacePoETypeChoices
from dcim.models import Site, SiteGroup
from django.contrib.contenttypes.models import ContentType
from drf_spectacular.utils import extend_schema_field
from ipam.api.serializers import VLANTranslationPolicySerializer, VRFSerializer
from ipam.constants import VLAN_VID_MAX, VLAN_VID_MIN
from netbox.api.fields import ChoiceField, ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer
from rest_framework import serializers

from ...models import InterfaceTemplate
from .interface_role import InterfaceRoleSerializer


class ScopeIDsField(serializers.ListField):
    """IDs of the sites or site groups a template is scoped to, depending on its scope type."""

    def get_attribute(self, instance):
        return [scope.pk for scope in instance.scopes]


class InterfaceRoleTemplateSerializer(NetBoxModelSerializer):
    """Serializer for InterfaceTemplate.

    The class is named after the GraphQL type, as an "InterfaceTemplate" OpenAPI component would collide with
    NetBox's own dcim interface templates. NetBox looks the serializer up by model name, see the alias below.
    """

    url = serializers.HyperlinkedIdentityField(view_name="plugins-api:interface_profiles-api:interfacetemplate-detail")
    interface_role = InterfaceRoleSerializer(nested=True)
    scope_type = ContentTypeField(
        queryset=ContentType.objects.filter(app_label="dcim", model__in=("site", "sitegroup")),
        required=False,
        allow_null=True,
    )
    scope_ids = ScopeIDsField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        help_text="IDs of the sites or site groups of the scope type. Replaces all scope objects of the template.",
    )
    scopes = serializers.SerializerMethodField(read_only=True)
    duplex = ChoiceField(choices=InterfaceDuplexChoices, required=False, allow_blank=True, allow_null=True)
    mode = ChoiceField(choices=InterfaceModeChoices, required=False, allow_blank=True, allow_null=True)
    poe_mode = ChoiceField(choices=InterfacePoEModeChoices, required=False, allow_blank=True, allow_null=True)
    poe_type = ChoiceField(choices=InterfacePoETypeChoices, required=False, allow_blank=True, allow_null=True)
    vrf = VRFSerializer(nested=True, required=False, allow_null=True)
    vlan_translation_policy = VLANTranslationPolicySerializer(nested=True, required=False, allow_null=True)
    tagged_vlans_vids = serializers.ListField(
        child=serializers.IntegerField(min_value=VLAN_VID_MIN, max_value=VLAN_VID_MAX),
        required=False,
        help_text="VIDs of the tagged VLANs, resolved to the VLANs with these VIDs in the site of the interface.",
    )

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
            "enabled",
            "mgmt_only",
            "interface_description",
            "speed",
            "duplex",
            "mtu",
            "vrf",
            "mode",
            "untagged_vlan_vid",
            "tagged_vlans_vids",
            "qinq_svlan_vid",
            "vlan_translation_policy",
            "poe_mode",
            "poe_type",
            "set_null_interface_description",
            "set_null_speed",
            "set_null_duplex",
            "set_null_mtu",
            "set_null_vrf",
            "set_null_mode",
            "set_null_untagged_vlan_vid",
            "set_null_qinq_svlan_vid",
            "set_null_vlan_translation_policy",
            "set_null_poe_mode",
            "set_null_poe_type",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields = ("id", "url", "display", "name", "description")

    def validate(self, data):
        scope_ids = data.pop("scope_ids", None)

        # Store blank choices as null, like the forms do
        for field in ("duplex", "mode", "poe_mode", "poe_type"):
            if data.get(field) == "":
                data[field] = None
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

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_scopes(self, obj):
        request = self.context.get("request")
        serialized = []
        for scope in obj.scopes:
            if isinstance(scope, Site):
                serialized.append(SiteSerializer(scope, nested=True, context={"request": request}).data)
            elif isinstance(scope, SiteGroup):
                serialized.append(SiteGroupSerializer(scope, nested=True, context={"request": request}).data)
        return serialized


# NetBox resolves the serializer of a model as <ModelName>Serializer, e.g. for event rules and change logging
InterfaceTemplateSerializer = InterfaceRoleTemplateSerializer
