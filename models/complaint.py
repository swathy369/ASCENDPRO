from database.database import db
from datetime import datetime

class Complaint(db.Model):
    __tablename__ = 'complaints'

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)  # e.g., 'company', 'applicant', 'technical'
    status = db.Column(db.String(30), default='Open')  # Open, In Progress, Resolved, Closed
    created_date = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_date = db.Column(db.DateTime)
    admin_notes = db.Column(db.Text)

    def __repr__(self):
        return f"<Complaint {self.id} - {self.subject}>"
