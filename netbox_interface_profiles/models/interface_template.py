"""
InterfaceTemplate model for netbox interface profiles.
"""

from typing import cast

from dcim.models import Site, SiteGroup
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, IntegerField, Q, Value, When
from django.urls import reverse
from netbox.models import NetBoxModel
from utilities.querysets import RestrictedQuerySet

# Template fields that are skipped by synchronization when empty, unless their set_null_<field> flag is enabled
NULLABLE_TEMPLATE_FIELDS = (
    "speed",
    "duplex",
    "mtu",
    "mode",
    "poe_mode",
    "untagged_vlan_vid",
)


class InterfaceTemplateQuerySet(RestrictedQuerySet):
    def for_interface(self, interface, interface_role):
        """
        Return the interface templates of a role matching an interface's site, most specific scope first.

        Priority order: site-scoped > site-group-scoped > global (no scope).
        """
        site = interface.device.site
        site_group = getattr(site, "group", None)

        site_ct = ContentType.objects.get_for_model(Site)
        site_group_ct = ContentType.objects.get_for_model(SiteGroup)

        scope_q = Q(scope_type__isnull=True)  # global
        if site:
            scope_q |= Q(scope_type=site_ct, sites=site)
        if site_group:
            scope_q |= Q(scope_type=site_group_ct, site_groups=site_group)

        return (
            self.filter(interface_role=interface_role)
            .filter(scope_q)
            .distinct()
            .annotate(
                scope_priority=Case(
                    When(scope_type=site_ct, then=Value(0)),
                    When(scope_type=site_group_ct, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                )
            )
            .order_by("scope_priority", "pk")
        )


class InterfaceTemplate(NetBoxModel):
    """
    An interface template that supports various NetBox interface attributes,
    scoped optionally to one or more Sites or SiteGroups. VLANs are referenced by VID to enable
    reusability across different sites with different VLAN objects but similar VIDs.

    This model enables templating of interface configurations that can be
    applied to multiple interfaces within a site/site group context.
    """

    # Configuration scope
    interface_role = models.ForeignKey(
        to="netbox_interface_profiles.InterfaceRole",
        on_delete=models.CASCADE,
        related_name="interface_templates",
    )
    # Only the scope objects of the scope type apply, a template without scope type is global
    scope_type = models.ForeignKey(to="contenttypes.ContentType", on_delete=models.CASCADE, blank=True, null=True)
    sites = models.ManyToManyField(to="dcim.Site", related_name="+", blank=True)
    site_groups = models.ManyToManyField(to="dcim.SiteGroup", related_name="+", blank=True)

    # Template identification
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    # Interface attributes - Physical
    speed = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Interface speed in Mbps (e.g., 1000, 10000)",
    )
    duplex = models.CharField(
        max_length=10,
        choices=(
            ("auto", "Auto"),
            ("half", "Half"),
            ("full", "Full"),
        ),
        null=True,
        blank=True,
    )
    mtu = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum transmission unit in bytes",
    )

    # Interface attributes - L2
    mode = models.CharField(
        max_length=20,
        choices=(
            ("access", "Access"),
            ("tagged", "Tagged"),
            ("tagged-all", "Tagged All"),
        ),
        null=True,
        blank=True,
        help_text="Interface mode (access/tagged/tagged-all)",
    )

    # Interface attributes - Status & Other
    enabled = models.BooleanField(
        default=True,
        help_text="Whether the interface is enabled by default",
    )
    poe_mode = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="POE mode (power-supply, power-device, etc.)",
    )

    # VLAN references (by VID for cross-site reusability)
    untagged_vlan_vid = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Untagged VLAN ID (VID). Will be resolved to actual VLAN in target site.",
    )
    tagged_vlans_vids = models.JSONField(
        default=list,
        blank=True,
        help_text="List of tagged VLAN IDs (VIDs) as JSON array. Will be resolved to actual VLANs in target site.",
    )

    # Explicitly clear interface attributes, as an empty value leaves the interface unchanged
    set_null_speed = models.BooleanField(
        default=False,
        verbose_name="Clear speed",
        help_text="Clear the interface speed when no speed is set",
    )
    set_null_duplex = models.BooleanField(
        default=False,
        verbose_name="Clear duplex",
        help_text="Clear the interface duplex when no duplex is set",
    )
    set_null_mtu = models.BooleanField(
        default=False,
        verbose_name="Clear MTU",
        help_text="Clear the interface MTU when no MTU is set",
    )
    set_null_mode = models.BooleanField(
        default=False,
        verbose_name="Clear mode",
        help_text="Clear the interface mode when no mode is set. This also removes all VLAN assignments.",
    )
    set_null_poe_mode = models.BooleanField(
        default=False,
        verbose_name="Clear POE mode",
        help_text="Clear the interface POE mode when no POE mode is set",
    )
    set_null_untagged_vlan_vid = models.BooleanField(
        default=False,
        verbose_name="Clear untagged VLAN",
        help_text="Clear the interface untagged VLAN when no untagged VLAN VID is set",
    )

    objects = InterfaceTemplateQuerySet.as_manager()

    class Meta:
        ordering = ("interface_role", "name")
        verbose_name = "Interface Template"
        verbose_name_plural = "Interface Templates"
        constraints = [
            models.UniqueConstraint(
                fields=("interface_role", "name"),
                name="unique_template_name_per_role",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.interface_role.name} → {self.name}"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_interface_profiles:interfacetemplate", args=[self.pk])

    def clean(self):
        super().clean()

        errors = {
            f"set_null_{field}": "Remove the value to clear this attribute."
            for field in NULLABLE_TEMPLATE_FIELDS
            if getattr(self, f"set_null_{field}") and getattr(self, field) not in (None, "")
        }
        if self.set_null_mode and (self.untagged_vlan_vid is not None or self.tagged_vlans_vids):
            errors.setdefault("set_null_mode", "VLANs cannot be assigned to an interface without a mode.")
        if errors:
            raise ValidationError(errors)

    @property
    def scopes(self):
        """Return the sites or site groups the template is scoped to, depending on its scope type."""
        model = self.scope_type.model_class() if self.scope_type else None
        if model is Site:
            return self.sites.all()
        if model is SiteGroup:
            return self.site_groups.all()
        return Site.objects.none()

    def set_scopes(self, scopes) -> None:
        """Assign the scope objects of the scope type, clearing those of any other scope type."""
        model = self.scope_type.model_class() if self.scope_type else None
        self.sites.set(scopes if model is Site else [])
        self.site_groups.set(scopes if model is SiteGroup else [])

    def is_set_null(self, field: str) -> bool:
        """Return whether synchronization should clear the interface attribute for an empty template field."""
        return field in NULLABLE_TEMPLATE_FIELDS and getattr(self, f"set_null_{field}")

    def resolve_untagged_vlan(self, site):
        """Resolve untagged VLAN object for the provided site using the stored VID."""
        from ..utils import resolve_vlan_by_vid

        return resolve_vlan_by_vid(site=site, vid=cast(int | None, self.untagged_vlan_vid))

    def resolve_tagged_vlans(self, site):
        """Resolve tagged VLAN objects for the provided site using stored VIDs."""
        from ..utils import resolve_vlans_by_vids

        return resolve_vlans_by_vids(site=site, vids=cast(list[int], self.tagged_vlans_vids))
