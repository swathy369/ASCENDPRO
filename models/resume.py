from database.database import db
from datetime import datetime

class Resume(db.Model):
    __tablename__ = 'resumes'

    id = db.Column(db.Integer, primary_key=True)
    applicant_id = db.Column(db.Integer, db.ForeignKey('applicants.id'), nullable=False)
    file_path = db.Column(db.String(255))
    uploaded_date = db.Column(db.DateTime, default=datetime.utcnow)
    parsed_content = db.Column(db.Text)

    def __repr__(self):
        return f"<Resume {self.id}>"
