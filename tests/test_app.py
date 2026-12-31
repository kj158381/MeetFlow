import pytest

from app import create_app
from database.models import db, User, Meeting, Task, Contact


@pytest.fixture()
def app():
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "meetflow-test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {},
    })
    with application.app_context():
        db.drop_all()
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_health_endpoint_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Sign In — MeetFlow" in html
    assert 'type="email"' in html
    assert 'type="password"' in html


@pytest.mark.parametrize("path", [
    "/dashboard",
    "/calendar",
    "/meeting/new",
    "/contacts",
    "/settings",
    "/tasks",
])
def test_private_pages_redirect_unauthenticated_visitors(client, path):
    response = client.get(path, follow_redirects=False)
    assert response.status_code in (301, 302, 303)
    assert response.headers["Location"].startswith("/login")


def test_authenticated_user_can_open_dashboard(app, client):
    with app.app_context():
        user = User(
            id="test-user-1",
            email="meetflow-test@example.invalid",
            name="MeetFlow Test",
            auth_type="test",
        )
        db.session.add(user)
        db.session.commit()

    with client.session_transaction() as session:
        session["user"] = {
            "id": "test-user-1",
            "email": "meetflow-test@example.invalid",
            "name": "MeetFlow Test",
            "picture": "",
            "auth_type": "test",
            "email_verified": True,
        }

    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"Dashboard" in response.data
    assert b"New Meeting" in response.data


def test_meeting_task_and_contact_records_persist_in_isolated_database(app):
    with app.app_context():
        user = User(
            id="test-user-2",
            email="records@example.invalid",
            name="Records Test",
            auth_type="test",
        )
        db.session.add(user)
        db.session.flush()

        meeting = Meeting(
            id="test-meeting-1",
            user_id=user.id,
            title="Automated test meeting",
            status="scheduled",
            participants="[]",
        )
        task = Task(
            id="test-task-1",
            user_id=user.id,
            meeting_id=meeting.id,
            title="Review test notes",
            status="todo",
        )
        contact = Contact(
            id="test-contact-1",
            user_id=user.id,
            name="Test Contact",
            email="contact@example.invalid",
        )
        db.session.add_all([meeting, task, contact])
        db.session.commit()

        assert Meeting.query.filter_by(user_id=user.id).count() == 1
        assert Task.query.filter_by(user_id=user.id).first().to_dict()["title"] == "Review test notes"
        assert Contact.query.filter_by(user_id=user.id).first().to_dict()["email"] == "contact@example.invalid"


def test_login_next_rejects_external_open_redirect(client):
    response = client.get("/login?next=https://example.com/steal-session")
    assert response.status_code == 200
    with client.session_transaction() as session:
        assert session["login_next"] == "/dashboard"


def test_login_next_accepts_safe_internal_path(client):
    response = client.get("/login?next=/calendar")
    assert response.status_code == 200
    with client.session_transaction() as session:
        assert session["login_next"] == "/calendar"
