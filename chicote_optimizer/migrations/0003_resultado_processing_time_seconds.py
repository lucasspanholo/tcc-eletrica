from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('chicote_optimizer', '0002_projeto_probabilidade_falha_desejada'),
    ]

    operations = [
        migrations.AddField(
            model_name='resultado',
            name='processing_time_seconds',
            field=models.FloatField(null=True, blank=True),
        ),
    ]