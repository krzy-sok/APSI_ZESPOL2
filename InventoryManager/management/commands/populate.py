from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help = "Populates the database with initial data"

    def handle(self, *args, **options):
        # return super().handle(*args, **options)
        self.stdout.write("hello")