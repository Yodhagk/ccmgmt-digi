"""One active email challenge per login. No OTPs in responses or application logs."""
import hmac
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import delete, select, update

from ..core.config import get_settings
from ..core.errors import DomainError
from ..models import EmailChallenge as Ticket, User

TTL, COOLDOWN, LIMIT = 600, 60, 5


def deliver(email, code, challenge):
    cfg = get_settings()
    if cfg.env == "test" and cfg.test_mail_dir:
        # Explicit, isolated Playwright mailbox. Never used in development or production.
        path = Path(cfg.test_mail_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / challenge).write_text(code, encoding="ascii")
        return
    if cfg.is_dev and cfg.mail_outbox:
        path = Path(cfg.mail_outbox)
        path.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "@.-_" else "_" for c in email)
        (path / f"{safe}.txt").write_text(f"To: {email}\nVerification code: {code}\n", encoding="utf-8")
        return
    if not cfg.smtp_host or not cfg.mail_from:
        raise DomainError("Email delivery is unavailable. Contact the workspace operator.", 503)
    message = EmailMessage()
    message["To"], message["From"] = email, cfg.mail_from
    message["Subject"] = "Verify your FinEdge email"
    message.set_content(f"Your FinEdge verification code is {code}. It expires in 10 minutes. "
                        "Do not share it. If you did not request this, ignore this email.")
    try:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=10) as server:
            if cfg.smtp_starttls:
                server.starttls(context=ssl.create_default_context())
            if cfg.smtp_user:
                server.login(cfg.smtp_user, cfg.smtp_password)
            server.send_message(message)
    except OSError:
        raise DomainError("Could not send the verification email. Try again later.", 503) from None


def digest(challenge, code):
    return hmac.digest(get_settings().jwt_secret.encode(), f"email:{challenge}:{code}".encode(), "sha256").hex()


def issue(db, user, resend=False):
    now = int(time.time())
    ticket = db.scalar(select(Ticket).where(Ticket.user_id == user.id).with_for_update())
    if ticket and now - ticket.sent < COOLDOWN:
        if resend or ticket.failures >= LIMIT:
            raise DomainError("Please wait one minute before requesting another code.", 429)
        return {"challenge": ticket.challenge}
    challenge = secrets.token_urlsafe(32)
    code = f"{secrets.randbelow(1000000):06d}"
    fields = dict(challenge=challenge, digest=digest(challenge, code), sent=now, failures=0)
    if ticket:
        changed = db.execute(update(Ticket).where(Ticket.challenge == ticket.challenge).values(**fields))
        if not changed.rowcount:
            raise DomainError("Request a fresh code by signing in.", 409)
    else:
        db.add(Ticket(user_id=user.id, **fields))
    db.flush()
    deliver(user.email, code, challenge)
    db.commit()
    return {"challenge": challenge}


def resend_code(db, challenge):
    user = db.scalar(select(User).join(Ticket).where(Ticket.challenge == challenge,
                                                     User.is_active, ~User.email_verified))
    if not user:
        raise DomainError("Sign in to request another code.", 400)
    return issue(db, user, resend=True)


def consume(db, challenge, code):
    valid = (Ticket.challenge == challenge, Ticket.sent > int(time.time()) - TTL, Ticket.failures < LIMIT)
    ticket = db.scalar(select(Ticket).where(*valid))
    error = DomainError("Invalid or expired code. Check your email or request a new code.", 400)
    if not ticket:
        raise error
    if not hmac.compare_digest(ticket.digest, digest(challenge, code)):
        db.execute(update(Ticket).where(*valid).values(failures=Ticket.failures + 1))
        db.commit()
        raise error
    user = db.get(User, ticket.user_id)
    if not user or not user.is_active or user.email_verified or not db.execute(delete(Ticket).where(*valid)).rowcount:
        raise error
    user.email_verified = True
    user.token_version += 1
    return user
