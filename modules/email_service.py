"""
email_service.py – SMTP email notification service.
Sends attendance confirmation emails using settings from the DB.
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from modules.database import get_settings


def send_attendance_email(to_email: str, name: str, date_str: str, time_str: str) -> bool:
    """
    Send an attendance confirmation email.
    Returns True on success, False on failure (silently).
    """
    if not to_email:
        return False

    settings = get_settings()
    smtp_host  = settings.get("smtp_host", "smtp.gmail.com")
    smtp_port  = int(settings.get("smtp_port", 587))
    smtp_email = settings.get("smtp_email", "")
    smtp_pass  = settings.get("smtp_password", "")

    if not smtp_email or not smtp_pass:
        return False

    # Build email
    msg = MIMEMultipart("alternative")
    msg["Subject"] = "✅ Attendance Recorded – Attendance System"
    msg["From"]    = smtp_email
    msg["To"]      = to_email

    html_body = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:0;background:#0f172a;font-family:Inter,sans-serif;">
      <div style="max-width:520px;margin:40px auto;background:#1e293b;border-radius:16px;
                  overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,0.5);">
        <div style="background:linear-gradient(135deg,#6366f1,#0ea5e9);padding:32px;text-align:center;">
          <h1 style="color:#fff;margin:0;font-size:24px;">🎓 Attendance Confirmed</h1>
        </div>
        <div style="padding:32px;">
          <p style="color:#94a3b8;margin:0 0 8px;">Hello,</p>
          <h2 style="color:#f1f5f9;margin:0 0 24px;">{name}</h2>
          <p style="color:#94a3b8;">Your attendance has been successfully recorded:</p>
          <div style="background:#0f172a;border-radius:10px;padding:20px;margin:20px 0;">
            <table style="width:100%;border-collapse:collapse;">
              <tr>
                <td style="color:#64748b;padding:8px 0;font-size:13px;">📅 Date</td>
                <td style="color:#f1f5f9;text-align:right;font-weight:600;">{date_str}</td>
              </tr>
              <tr>
                <td style="color:#64748b;padding:8px 0;font-size:13px;">⏰ Time</td>
                <td style="color:#f1f5f9;text-align:right;font-weight:600;">{time_str}</td>
              </tr>
              <tr>
                <td style="color:#64748b;padding:8px 0;font-size:13px;">✅ Status</td>
                <td style="color:#22c55e;text-align:right;font-weight:600;">Present</td>
              </tr>
            </table>
          </div>
          <p style="color:#475569;font-size:12px;text-align:center;margin-top:24px;">
            This is an automated message from the Attendance Monitoring System.
          </p>
        </div>
      </div>
    </body>
    </html>
    """

    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_email, smtp_pass)
            server.sendmail(smtp_email, to_email, msg.as_string())
        return True
    except Exception:
        return False
