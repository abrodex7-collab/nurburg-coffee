from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('racing', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='competition',
            name='track',
            field=models.CharField(verbose_name='трасса', choices=[('monza', 'Monza'), ('nurburgring_24h', 'Nürburgring 24h')],
                                   default='nurburgring_24h', max_length=32),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name='competition',
            name='track',
            field=models.CharField(verbose_name='трасса', choices=[('monza', 'Monza'), ('nurburgring_24h', 'Nürburgring 24h')],
                                   default='monza', max_length=32),
        ),
    ]
