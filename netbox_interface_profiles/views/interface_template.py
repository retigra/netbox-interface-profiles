"""
InterfaceTemplate views for netbox interface profiles.
"""

from netbox.views import generic

from .. import filtersets, forms, models, tables


class InterfaceTemplateView(generic.ObjectView):
    """Detail view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.select_related(
        "interface_role",
        "scope_type",
    ).prefetch_related("sites", "site_groups")


class InterfaceTemplateListView(generic.ObjectListView):
    """List view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.select_related(
        "interface_role",
        "scope_type",
    ).prefetch_related("sites", "site_groups")
    table = tables.InterfaceTemplateTable
    filterset = filtersets.InterfaceTemplateFilterSet
    filterset_form = forms.InterfaceTemplateFilterSetForm


class InterfaceTemplateEditView(generic.ObjectEditView):
    """Create/Edit view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.all()
    form = forms.InterfaceTemplateForm


class InterfaceTemplateDeleteView(generic.ObjectDeleteView):
    """Delete view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.all()


class InterfaceTemplateBulkImportView(generic.BulkImportView):
    """Bulk import view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.all()
    model_form = forms.InterfaceTemplateImportForm
    table = tables.InterfaceTemplateTable


class InterfaceTemplateBulkEditView(generic.BulkEditView):
    """Bulk edit view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.all()
    filterset = filtersets.InterfaceTemplateFilterSet
    table = tables.InterfaceTemplateTable
    form = forms.InterfaceTemplateBulkEditForm

    def post_save_operations(self, form, obj):
        super().post_save_operations(form, obj)
        # Scope objects are not a model field, so they are assigned once the scope type is saved
        if obj.scope_type is None or "scope" in form.changed_data:
            obj.set_scopes(form.cleaned_data.get("scope") or [])


class InterfaceTemplateBulkDeleteView(generic.BulkDeleteView):
    """Bulk delete view for InterfaceTemplate."""

    queryset = models.InterfaceTemplate.objects.all()
    filterset = filtersets.InterfaceTemplateFilterSet
    table = tables.InterfaceTemplateTable
