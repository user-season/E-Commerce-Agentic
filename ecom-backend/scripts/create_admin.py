"""Provision first admin with an explicit password prompt: python -m scripts.create_admin."""
import getpass
from sqlalchemy import select
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.access.models import Role, UserRole
from app.modules.users.user_models import User


def main() -> None:
    email = input("Admin email: ").strip().lower()
    name = input("Full name: ").strip()
    password = getpass.getpass("Password (min 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password too short")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            raise SystemExit("Email already exists. Refusing to grant privileges automatically.")
        role = db.scalar(select(Role).where(Role.code == "ADMIN"))
        if not role:
            role = Role(code="ADMIN", name="Platform Admin")
            db.add(role)
            db.flush()
        user = User(email=email, full_name=name, password_hash=hash_password(password))
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))
        db.commit()
        print(f"Admin created: {user.id}")


if __name__ == "__main__":
    main()
