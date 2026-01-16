from database.database import db

class Vacancy(db.Model):
    __tablename__ = 'vacancies'

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    job_title = db.Column(db.String(150), nullable=False)
    job_description = db.Column(db.Text)
    required_skills = db.Column(db.Text)
    location = db.Column(db.String(100))
    salary_range = db.Column(db.String(50))
    posted_date = db.Column(db.DateTime, default=db.func.current_timestamp())
    closing_date = db.Column(db.DateTime)

    def __repr__(self):
        return f"<Vacancy {self.job_title}>"
