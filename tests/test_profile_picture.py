import io
import os
import tempfile
import unittest

from PIL import Image

from app import create_app
from app.models import User
from extensions import db


class ProfilePictureTests(unittest.TestCase):
    def setUp(self):
        self.upload_root = tempfile.TemporaryDirectory()
        self.upload_dir = os.path.join(self.upload_root.name, "uploads", "profiles")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "WTF_CSRF_ENABLED": False,
                "PROFILE_UPLOAD_FOLDER": self.upload_dir,
            }
        )
        self.app.static_folder = self.upload_root.name
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
        self.upload_root.cleanup()

    def create_user(self, role):
        with self.app.app_context():
            user = User(
                full_name=f"Test {role}",
                email=f"{role}@example.com",
                role=role,
            )
            user.set_password("StrongPass123")
            db.session.add(user)
            db.session.commit()
            return user.id

    def login(self, role):
        return self.client.post(
            "/auth/login",
            data={
                "email": f"{role}@example.com",
                "password": "StrongPass123",
            },
            follow_redirects=True,
        )

    @staticmethod
    def image_upload(color, filename="avatar.png"):
        extension = filename.rsplit(".", 1)[-1].lower()
        image_format = {
            "png": "PNG",
            "jpg": "JPEG",
            "jpeg": "JPEG",
            "webp": "WEBP",
        }.get(extension, "PNG")
        image_bytes = io.BytesIO()
        Image.new("RGB", (16, 16), color).save(image_bytes, format=image_format)
        image_bytes.seek(0)
        return image_bytes, filename

    def upload(self, image_upload):
        return self.client.post(
            "/profile/upload-picture",
            data={"profile_picture": image_upload},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    def test_every_user_role_can_upload_and_see_avatar_controls(self):
        for role in User.ROLES:
            with self.subTest(role=role):
                self.create_user(role)
                login_response = self.login(role)
                self.assertEqual(login_response.status_code, 200)
                self.assertIn(b"profile-avatar-initials", login_response.data)
                self.assertIn(b"Update Profile Photo", login_response.data)
                self.assertIn(
                    b'profile-picture-submit" type="submit" hidden',
                    login_response.data,
                )

                response = self.upload(self.image_upload("forestgreen"))

                self.assertEqual(response.status_code, 200)
                self.assertIn(b"profile-avatar--nav", response.data)
                self.assertIn(b"uploads/profiles/user_", response.data)
                self.assertIn(b"Save photo", response.data)
                with self.app.app_context():
                    user = User.query.filter_by(email=f"{role}@example.com").one()
                    self.assertTrue(user.profile_image.startswith(f"user_{user.id}_"))
                    image_filename = user.profile_image
                    self.assertTrue(
                        os.path.isfile(
                            os.path.join(self.upload_dir, image_filename)
                        )
                    )
                image_response = self.client.get(
                    f"/static/uploads/profiles/{image_filename}"
                )
                self.assertEqual(image_response.status_code, 200)

                self.client.post("/auth/logout")

    def test_upload_requires_authentication(self):
        response = self.client.post("/profile/upload-picture")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])
        self.assertEqual(os.listdir(self.upload_dir), [])

    def test_accepts_each_supported_extension(self):
        user_id = self.create_user("student")
        self.login("student")

        for extension, image_format in (
            ("png", "PNG"),
            ("jpg", "JPEG"),
            ("jpeg", "JPEG"),
            ("webp", "WEBP"),
        ):
            with self.subTest(extension=extension):
                response = self.upload(
                    self.image_upload("forestgreen", f"avatar.{extension}")
                )
                self.assertEqual(response.status_code, 200)
                with self.app.app_context():
                    user = db.session.get(User, user_id)
                    image_path = os.path.join(
                        self.upload_dir,
                        user.profile_image,
                    )
                    with Image.open(image_path) as saved_image:
                        self.assertEqual(saved_image.format, image_format)

    def test_rejects_missing_unsupported_and_invalid_image_files(self):
        self.create_user("student")
        self.login("student")

        missing = self.client.post(
            "/profile/upload-picture",
            data={},
            follow_redirects=True,
        )
        unsupported = self.upload(self.image_upload("red", "avatar.gif"))
        invalid_image = self.upload((io.BytesIO(b"not an image"), "avatar.png"))

        self.assertIn(b"Choose an image file", missing.data)
        self.assertIn(b"Choose a PNG, JPG, JPEG, or WEBP image", unsupported.data)
        self.assertIn(b"not a valid supported image", invalid_image.data)
        with self.app.app_context():
            self.assertIsNone(User.query.filter_by(email="student@example.com").one().profile_image)
        self.assertEqual(os.listdir(self.upload_dir), [])

    def test_replacing_picture_removes_only_the_previous_owned_file(self):
        user_id = self.create_user("student")
        self.login("student")
        self.upload(self.image_upload("red"))
        with self.app.app_context():
            user = db.session.get(User, user_id)
            old_filename = user.profile_image
        old_path = os.path.join(self.upload_dir, old_filename)
        self.assertTrue(os.path.isfile(old_path))

        response = self.upload(self.image_upload("blue"))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(os.path.exists(old_path))
        with self.app.app_context():
            user = db.session.get(User, user_id)
            self.assertNotEqual(user.profile_image, old_filename)
            self.assertTrue(
                os.path.isfile(os.path.join(self.upload_dir, user.profile_image))
            )

    def test_oversized_upload_shows_a_warning_and_does_not_save_a_file(self):
        self.create_user("student")
        self.login("student")

        response = self.client.post(
            "/profile/upload-picture",
            data={
                "profile_picture": (
                    io.BytesIO(b"x" * (self.app.config["MAX_CONTENT_LENGTH"] + 1)),
                    "large.png",
                )
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"4 MB or smaller", response.data)
        self.assertEqual(os.listdir(self.upload_dir), [])