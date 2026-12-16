"""
InterfaceTemplate table for netbox interface profiles.
"""

import django_tables2 as tables
from netbox.tables import NetBoxTable, columns

from ..models import InterfaceTemplate


class InterfaceTemplateTable(NetBoxTable):
    name = tables.Column(linkify=True)
    interface_role = tables.Column(linkify=True)
    scope_type = columns.ContentTypeColumn(verbose_name="Scope Type")
    # The scopes property already returns a (prefetched) queryset, which must not be filtered again
    scopes = columns.ManyToManyColumn(
        verbose_name="Scope",
        linkify_item=True,
        filter=lambda scopes: scopes,
        orderable=False,
    )
    speed = tables.Column(verbose_name="Speed (Mbps)")
    mode = tables.Column()
    enabled = tables.BooleanColumn()
    mtu = tables.Column(verbose_name="MTU")
    poe_mode = tables.Column(verbose_name="PoE Mode")
    untagged_vlan_vid = tables.Column(verbose_name="Untagged VLAN VID")
    set_null_speed = tables.BooleanColumn(verbose_name="Clear Speed")
    set_null_duplex = tables.BooleanColumn(verbose_name="Clear Duplex")
    set_null_mtu = tables.BooleanColumn(verbose_name="Clear MTU")
    set_null_mode = tables.BooleanColumn(verbose_name="Clear Mode")
    set_null_poe_mode = tables.BooleanColumn(verbose_name="Clear PoE Mode")
    set_null_untagged_vlan_vid = tables.BooleanColumn(verbose_name="Clear Untagged VLAN")
    tagged_vlans_vids = tables.TemplateColumn(
        template_code='{{ value|join:", " }}',
        verbose_name="Tagged VLAN VIDs",
        orderable=False,
    )
    tags = columns.TagColumn(url_name="plugins:netbox_interface_profiles:interfacetemplate_list")

    class Meta(NetBoxTable.Meta):
        model = InterfaceTemplate
        fields = (
            "pk",
            "id",
            "name",
            "interface_role",
            "scope_type",
            "scopes",
            "description",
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
            "created",
            "last_updated",
            "actions",
        )
        default_columns = (
            "name",
            "interface_role",
            "scopes",
            "speed",
            "mode",
            "enabled",
        )
