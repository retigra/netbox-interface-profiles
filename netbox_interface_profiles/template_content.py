"""
Template extensions for netbox interface profiles.
"""

from __future__ import annotations

from netbox.plugins import PluginTemplateExtension

from .models import InterfaceTemplate, ProfileConfigTemplate


class DeviceHeadScripts(PluginTemplateExtension):
    """Inject plugin JS into the <head> of every page.

    head() is a global hook, so the script also runs on pages linking to the
    legacy Device interfaces tab, such as the Interface detail breadcrumb.
    """

    def head(self) -> str:
        return self.render("netbox_interface_profiles/remove_device_interface_tab.html")


def _render_config_preview(config_template: ProfileConfigTemplate, context: dict) -> str:
    """Render a config preview string from a config template."""
    try:
        return config_template.render(context)
    except Exception as exc:  # pragma: no cover - defensive for user-authored templates
        return f"Unable to render config preview: {type(exc).__name__}: {exc}"


class InterfaceRoleDetailCard(PluginTemplateExtension):
    """Render role assignment and matching templates on interface detail pages."""

    models = ["dcim.interface"]

    def right_page(self) -> str:
        interface = self.context["object"]

        assignment = getattr(interface, "role_assignment", None)
        role = getattr(assignment, "interface_role", None)

        matching_interface_templates = []
        assigned_interface_template = None
        matching_config_templates = []
        assigned_config_template = None
        assigned_config_preview = ""

        if role:
            matching_interface_templates = list(InterfaceTemplate.objects.for_interface(interface, role))
            if matching_interface_templates:
                assigned_interface_template = matching_interface_templates[0]

            matching_config_templates = list(ProfileConfigTemplate.objects.for_interface(interface, role))
            if matching_config_templates:
                assigned_config_template = matching_config_templates[0]
                assigned_config_preview = _render_config_preview(
                    assigned_config_template,
                    {
                        "interface": interface,
                        "device": interface.device,
                        "role": role,
                        "assignment": assignment,
                        "config_template": assigned_config_template,
                    },
                )

        return self.render(
            "netbox_interface_profiles/inc/interface_role_detail_card.html",
            extra_context={
                "interface": interface,
                "assignment": assignment,
                "role": role,
                "matching_interface_templates": matching_interface_templates,
                "assigned_interface_template": assigned_interface_template,
                "matching_config_templates": matching_config_templates,
                "assigned_config_template": assigned_config_template,
                "assigned_config_preview": assigned_config_preview,
            },
        )


template_extensions = [DeviceHeadScripts, InterfaceRoleDetailCard]
