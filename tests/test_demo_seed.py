import unittest

from app import create_app
from app.models import Attendance, DailyLog, StudentProfile, User, WeeklyReport
from extensions import db


class DemoSeedCommandTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "FLASK_CONFIG": "testing",
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
            }
        )
        with self.app.app_context():
            db.create_all()
        self.runner = self.app.test_cli_runner()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_seed_requires_explicit_confirmation(self):
        result = self.runner.invoke(args=["seed-demo-data"])

        self.assertEqual(result.exit_code, 1)
        self.assertIn("Pass --yes", result.output)
        with self.app.app_context():
            self.assertEqual(User.query.count(), 0)

    def test_seed_creates_disposable_users_and_training_records(self):
        result = self.runner.invoke(args=["seed-demo-data", "--yes"])

        self.assertEqual(result.exit_code, 0, result.output)
        password = result.output.split(
            "Shared demo password (generated now): ", 1
        )[1].strip()
        with self.app.app_context():
            users = User.query.order_by(User.role).all()
            self.assertEqual(
                {user.role for user in users},
                {"student", "supervisor", "school_supervisor", "admin"},
            )
            self.assertEqual(len(users), 4)
            self.assertTrue(all(user.check_password(password) for user in users))
            self.assertEqual(StudentProfile.query.count(), 1)
            self.assertEqual(Attendance.query.count(), 2)
            self.assertEqual(DailyLog.query.count(), 2)
            self.assertEqual(WeeklyReport.query.count(), 1)

    def test_seed_refuses_to_overwrite_demo_accounts(self):
        first_result = self.runner.invoke(args=["seed-demo-data", "--yes"])
        self.assertEqual(first_result.exit_code, 0, first_result.output)

        second_result = self.runner.invoke(args=["seed-demo-data", "--yes"])

        self.assertEqual(second_result.exit_code, 1)
        self.assertIn("already exist", second_result.output)
        with self.app.app_context():
            self.assertEqual(User.query.count(), 4)
            self.assertEqual(DailyLog.query.count(), 2)

    def test_seed_is_disabled_in_production(self):
        production_app = create_app(
            {
                "FLASK_CONFIG": "production",
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
            }
        )
        with production_app.app_context():
            db.create_all()
        try:
            result = production_app.test_cli_runner().invoke(
                args=["seed-demo-data", "--yes"]
            )

            self.assertEqual(result.exit_code, 1)
            self.assertIn("disabled", result.output)
            with production_app.app_context():
                self.assertEqual(User.query.count(), 0)
        finally:
            with production_app.app_context():
                db.session.remove()
                db.drop_all()
