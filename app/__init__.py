import click
import os
import secrets
from datetime import date, datetime, timedelta
from email_validator import EmailNotValidError, validate_email
from flask import Flask, flash, jsonify, redirect, request, url_for
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from config import CONFIG_BY_NAME
from extensions import csrf, db, login_manager, mail, migrate


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    config_name = (test_config or {}).get(
        "FLASK_CONFIG",
        os.environ.get("FLASK_CONFIG", "development"),
    )
    config_class = CONFIG_BY_NAME.get(config_name)
    if config_class is None:
        raise RuntimeError(
            f"Unknown FLASK_CONFIG '{config_name}'. "
            f"Choose one of: {', '.join(CONFIG_BY_NAME)}."
        )
    app.config.from_object(config_class)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError(
            "SECRET_KEY is required. Set it in your environment or .env file."
        )

    os.makedirs(app.instance_path, exist_ok=True)
    app.config.setdefault(
        "PROFILE_UPLOAD_FOLDER",
        os.path.join(app.static_folder, "uploads", "profiles"),
    )
    os.makedirs(app.config["PROFILE_UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access that page."
    login_manager.login_message_category = "info"

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        if not user_id.isdecimal():
            return None
        return db.session.get(User, int(user_id))

    from app.auth.routes import auth_bp
    from app.main.routes import main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_current_year():
        return {"current_year": datetime.now().year}

    @app.cli.command("create-user")
    def create_user_command():
        """Create a user from the trusted local command line."""
        full_name = click.prompt("Full name").strip()
        if len(full_name) < 2 or len(full_name) > 120:
            raise click.ClickException("Full name must be between 2 and 120 characters.")

        email_input = click.prompt("Email").strip()
        try:
            email = validate_email(email_input, check_deliverability=False).normalized.lower()
        except EmailNotValidError as error:
            raise click.ClickException(f"Invalid email address: {error}") from error

        role = click.prompt(
            "Role",
            type=click.Choice(User.ROLES, case_sensitive=True),
        )
        if User.query.filter(func.lower(User.email) == email).first():
            raise click.ClickException("An account with that email already exists.")

        password = click.prompt("Password (minimum 8 characters)", hide_input=True)
        confirmation = click.prompt("Confirm password", hide_input=True)
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")
        if password != confirmation:
            raise click.ClickException("The passwords do not match.")

        user = User(full_name=full_name, email=email, role=role)
        user.password_hash = generate_password_hash(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Created {role} account for {email}.")

    @app.cli.command("seed-demo-data")
    @click.option("--yes", is_flag=True, help="Confirm creating disposable demo data.")
    def seed_demo_data_command(yes):
        """Create fictional demo users and training records."""
        if not app.config.get("DEMO_SEED_ENABLED", False):
            raise click.ClickException(
                "Demo data seeding is disabled for this configuration."
            )
        if not yes:
            raise click.ClickException(
                "Pass --yes to create disposable demo accounts and records."
            )

        from app.models import Attendance, DailyLog, StudentProfile, WeeklyReport

        demo_users = [
            User(
                full_name="Demo Student",
                email="demo.student@example.com",
                role="student",
            ),
            User(
                full_name="Demo Industrial Supervisor",
                email="demo.supervisor@example.com",
                role="supervisor",
            ),
            User(
                full_name="Demo School Supervisor",
                email="demo.school@example.com",
                role="school_supervisor",
            ),
            User(
                full_name="Demo Administrator",
                email="demo.admin@example.com",
                role="admin",
            ),
        ]
        demo_emails = [user.email for user in demo_users]
        if User.query.filter(User.email.in_(demo_emails)).first():
            raise click.ClickException(
                "One or more demo accounts already exist; no data was changed."
            )

        password = secrets.token_urlsafe(24)
        student, supervisor, school_supervisor, _admin = demo_users
        site_lat, site_lng = 6.5244, 3.3792
        supervisor.site_lat = site_lat
        supervisor.site_lng = site_lng
        supervisor.allowed_radius_m = 150
        for user in demo_users:
            user.set_password(password)

        db.session.add_all(demo_users)
        db.session.flush()

        today = date.today()
        db.session.add(
            StudentProfile(
                user_id=student.id,
                matric_number=f"DEMO-{today.year}-001",
                department="Electrical and Electronics Engineering",
                company_name="Example Engineering Works",
                company_address="1 Example Road, Example City",
                supervisor_name=supervisor.full_name,
                supervisor_email=supervisor.email,
                school_supervisor_email=school_supervisor.email,
                start_date=today - timedelta(days=14),
                end_date=today + timedelta(days=70),
            )
        )
        db.session.add_all(
            [
                Attendance(
                    user_id=student.id,
                    attendance_date=today - timedelta(days=2),
                    check_in_lat=site_lat,
                    check_in_lng=site_lng,
                    distance_m=0,
                    status="verified",
                ),
                Attendance(
                    user_id=student.id,
                    attendance_date=today - timedelta(days=1),
                    check_in_lat=site_lat,
                    check_in_lng=site_lng,
                    distance_m=0,
                    status="verified",
                ),
            ]
        )
        db.session.add_all(
            [
                DailyLog(
                    user_id=student.id,
                    log_date=today - timedelta(days=2),
                    title="Workshop safety orientation",
                    activities="Reviewed workshop safety procedures and PPE use.",
                    tools_used="PPE, safety checklist",
                    skills_learned="Hazard awareness and safe workshop practices",
                    status="Approved",
                    supervisor_comment="Good attention to safety procedures.",
                ),
                DailyLog(
                    user_id=student.id,
                    log_date=today - timedelta(days=1),
                    title="Equipment inspection practice",
                    activities="Observed a routine inspection and recorded findings.",
                    tools_used="Inspection checklist",
                    skills_learned="Equipment inspection and technical note-taking",
                    status="Pending",
                ),
            ]
        )
        db.session.add(
            WeeklyReport(
                user_id=student.id,
                week_start=today - timedelta(days=today.weekday()),
                summary="Practised workshop safety and observed equipment inspection.",
                challenges_encountered="Learning the inspection checklist.",
                plans_for_next_week="Continue supervised equipment inspection practice.",
                status="Pending",
            )
        )
        db.session.commit()

        click.echo("Created disposable demo accounts:")
        for user in demo_users:
            click.echo(f"  {user.role}: {user.email}")
        click.echo(f"Shared demo password (generated now): {password}")

    @app.errorhandler(403)
    def forbidden(_error):
        return app.send_static_file("403.html"), 403

    @app.errorhandler(413)
    def request_entity_too_large(error):
        if request.endpoint == "main.upload_profile_picture":
            flash("Profile pictures must be 4 MB or smaller.", "warning")
            return redirect(url_for("main.home"))
        return error

    @app.get("/health")
    def health():
        return jsonify(status="ok", application="SIWES360"), 200

    return app
