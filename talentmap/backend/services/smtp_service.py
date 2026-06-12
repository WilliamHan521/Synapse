from typing import Optional
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import settings


async def send_email(to_email: str, subject: str, body: str, from_name: str = "TalentMap", reply_to: Optional[str] = None) -> bool:
    try:
        msg = MIMEMultipart()
        msg["From"] = f"{from_name} <{settings.smtp_user}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        if reply_to:
            msg["Reply-To"] = reply_to
        msg.attach(MIMEText(body, "plain", "utf-8"))

        async with aiosmtplib.SMTP(hostname=settings.smtp_host, port=settings.smtp_port, timeout=10) as server:
            await server.starttls()
            await server.login(settings.smtp_user, settings.smtp_password)
            await server.send_message(msg)
        return True
    except Exception as e:
        print(f"SMTP send error: {e}")
        return False
