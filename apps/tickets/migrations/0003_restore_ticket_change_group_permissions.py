from django.db import migrations


def restore_ticket_change_group_permissions(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    database = schema_editor.connection.alias

    content_type, _ = ContentType.objects.using(database).get_or_create(
        app_label="tickets",
        model="ticket",
    )
    permission, _ = Permission.objects.using(database).get_or_create(
        content_type=content_type,
        codename="change_ticket",
        defaults={"name": "Can change ticket"},
    )

    for group_name in ("usuario", "tecnico", "admin"):
        group, _ = Group.objects.using(database).get_or_create(
            name=group_name,
        )
        group.permissions.add(permission)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_create_groups"),
        ("tickets", "0002_alter_ticket_options"),
    ]

    operations = [
        migrations.RunPython(
            restore_ticket_change_group_permissions,
            migrations.RunPython.noop,
        ),
    ]
