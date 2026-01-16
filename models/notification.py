from database.database import db
from datetime import datetime

class Notification(db.Model):
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # e.g., 'application', 'shortlisted', 'vacancy', 'feedback'
    related_id = db.Column(db.Integer)  # ID of the related entity (application_id, vacancy_id, etc.)
    is_read = db.Column(db.Boolean, default=False)
    created_date = db.Column(db.DateTime, default=datetime.utcnow)
    read_date = db.Column(db.DateTime)

    def __repr__(self):
        return f"<Notification {self.id} - {self.title}>"
