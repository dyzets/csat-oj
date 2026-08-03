import os
import time

from celery import shared_task
from django.conf import settings
from django.utils import translation

from judge.models import Profile
from judge.utils.celery import Progress
from judge.utils.codeforces_polygon import PolygonImporter, import_scratch_dir

__all__ = ('import_polygon_package',)

# Packages belonging to imports that never started are swept away after this long.
SCRATCH_MAX_AGE = 24 * 60 * 60


def sweep_scratch_dir():
    scratch = import_scratch_dir()
    cutoff = time.time() - SCRATCH_MAX_AGE
    for name in os.listdir(scratch):
        path = os.path.join(scratch, name)
        try:
            if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass


@shared_task(bind=True)
def import_polygon_package(self, package_path, code, author_ids, do_update, config, language=None):
    # Run in the language of whoever started the import, so the stage names on the
    # task status page and any error message come back in the language they expect.
    with translation.override(language or settings.LANGUAGE_CODE):
        authors = list(Profile.objects.filter(id__in=author_ids))
        try:
            with Progress(self, 1) as p:
                importer = PolygonImporter(
                    package=package_path,
                    code=code,
                    authors=authors,
                    curators=[],
                    do_update=do_update,
                    interactive=False,
                    config=config,
                    progress=p,
                )
                importer.run()
        finally:
            try:
                os.remove(package_path)
            except OSError:
                pass
            sweep_scratch_dir()

    return code
