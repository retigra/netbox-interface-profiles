from django.db import migrations, models


def copy_scope_to_scopes(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    InterfaceTemplate = apps.get_model("netbox_interface_profiles", "InterfaceTemplate")
    Site = apps.get_model("dcim", "Site")
    SiteGroup = apps.get_model("dcim", "SiteGroup")

    db_alias = schema_editor.connection.alias
    scope_models = {
        "site": (Site, "sites"),
        "sitegroup": (SiteGroup, "site_groups"),
    }

    templates = InterfaceTemplate.objects.using(db_alias).filter(scope_type__isnull=False, scope_id__isnull=False)
    for template in templates:
        scope_type = ContentType.objects.using(db_alias).get(pk=template.scope_type_id)
        model, field = scope_models[scope_type.model]
        # A scope object deleted in the meantime matched no interfaces, which an empty scope keeps doing
        if model.objects.using(db_alias).filter(pk=template.scope_id).exists():
            getattr(template, field).add(template.scope_id)


def copy_scopes_to_scope(apps, schema_editor):
    InterfaceTemplate = apps.get_model("netbox_interface_profiles", "InterfaceTemplate")

    for template in InterfaceTemplate.objects.using(schema_editor.connection.alias).filter(scope_type__isnull=False):
        scope = template.sites.order_by("pk").first() or template.site_groups.order_by("pk").first()
        template.scope_id = scope.pk if scope else None
        template.save(update_fields=["scope_id"])


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("dcim", "0251_fix_ltree_cascade_triggers"),
        ("netbox_interface_profiles", "0008_profileconfigtemplate_rework"),
    ]

    operations = [
        migrations.AddField(
            model_name="interfacetemplate",
            name="sites",
            field=models.ManyToManyField(blank=True, related_name="+", to="dcim.site"),
        ),
        migrations.AddField(
            model_name="interfacetemplate",
            name="site_groups",
            field=models.ManyToManyField(blank=True, related_name="+", to="dcim.sitegroup"),
        ),
        migrations.RunPython(copy_scope_to_scopes, copy_scopes_to_scope),
        migrations.RemoveField(
            model_name="interfacetemplate",
            name="scope_id",
        ),
    ]
