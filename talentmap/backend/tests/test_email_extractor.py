from services.email_extractor import extract_emails, extract_confirmed_email


def test_extract_single_email():
    text = "Contact: jane.doe@stanford.edu for more information."
    emails = extract_emails(text)
    assert "jane.doe@stanford.edu" in emails


def test_extract_multiple_emails():
    text = "Authors: alice@mit.edu, bob@berkeley.edu"
    emails = extract_emails(text)
    assert len(emails) >= 2


def test_extract_no_email_returns_empty():
    text = "No contact information available."
    emails = extract_emails(text)
    assert emails == []


def test_extract_corresponding_author_email():
    text = "* Corresponding author: jane@example.com\nOther author: bob@test.com"
    email = extract_confirmed_email(text)
    assert email == "jane@example.com"


def test_extract_email_from_author_block():
    text = "\u2020 Email: researcher@university.edu"
    email = extract_confirmed_email(text)
    assert email == "researcher@university.edu"
