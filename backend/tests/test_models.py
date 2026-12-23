import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Build, Repository


def test_build_unique_per_repo_commit(session):
    r = Repository(full_name="a/b", encrypted_token="x", webhook_secret="s")
    session.add(r); session.commit()
    session.add(Build(repo_id=r.id, commit_sha="abc")); session.commit()
    session.add(Build(repo_id=r.id, commit_sha="abc"))
    with pytest.raises(IntegrityError):
        session.commit()
