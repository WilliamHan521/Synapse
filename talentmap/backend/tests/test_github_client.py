from services.github_client import extract_commit_authors


def _make_commit(sha: str, name: str, email: str, login: str = None,
                 github_id: int = None, avatar_url: str = None) -> dict:
    c = {
        "sha": sha,
        "commit": {
            "author": {
                "name": name,
                "email": email,
            }
        },
    }
    if login or github_id or avatar_url:
        c["author"] = {
            "login": login,
            "id": github_id,
            "avatar_url": avatar_url,
        }
    else:
        c["author"] = None
    return c


def test_extract_commit_authors_basic():
    commits = [
        _make_commit("a1", "Alice Smith", "alice@example.com",
                      "alice_dev", 1001, "https://avatars/1"),
        _make_commit("b2", "Bob Jones", "bob@example.com",
                      "bob_j", 2002, "https://avatars/2"),
    ]
    authors = extract_commit_authors(commits)
    assert len(authors) == 2
    emails = {a["email"] for a in authors}
    assert "alice@example.com" in emails
    assert "bob@example.com" in emails
    usernames = {a["github_username"] for a in authors}
    assert "alice_dev" in usernames
    assert "bob_j" in usernames


def test_extract_commit_authors_dedup():
    commits = [
        _make_commit("a1", "Alice Smith", "alice@example.com"),
        _make_commit("b2", "Alice Smith", "alice@example.com"),
    ]
    authors = extract_commit_authors(commits)
    assert len(authors) == 1
    assert authors[0]["email"] == "alice@example.com"


def test_extract_commit_authors_skip_empty_email():
    commits = [
        _make_commit("a1", "No Email", ""),
    ]
    authors = extract_commit_authors(commits)
    assert authors == []
