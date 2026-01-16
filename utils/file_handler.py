import os
from werkzeug.utils import secure_filename
from datetime import datetime

ALLOWED_EXTENSIONS = {'pdf'}

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_resume(file, applicant_id):
    """Save resume file and return file path"""
    if not allowed_file(file.filename):
        raise ValueError('Only PDF files are allowed')
    
    # Create filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"resume_{applicant_id}_{timestamp}.pdf"
    filename = secure_filename(filename)
    
    # Get upload folder from config (passed by Flask)
    from flask import current_app
    upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'resumes')
    os.makedirs(upload_folder, exist_ok=True)
    
    filepath = os.path.join(upload_folder, filename)
    file.save(filepath)
    
    return f"uploads/resumes/{filename}"

def extract_resume_text(filepath):
    """Extract text from PDF resume using pdfplumber"""
    try:
        import pdfplumber  # type: ignore
        full_path = os.path.join(os.path.dirname(__file__), '..', 'static', filepath)
        with pdfplumber.open(full_path) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() + "\n"
            return text.strip()
    except ImportError:
        return None
    except Exception as e:
        print(f"Error extracting text from resume: {e}")
        return None

def analyze_resume(resume_text):
    """Analyze resume using spaCy NLP"""
    try:
        import spacy  # type: ignore
        nlp = spacy.load("en_core_web_sm")
        doc = nlp(resume_text)
        
        # Extract basic entities
        entities = {
            'PERSON': [ent.text for ent in doc.ents if ent.label_ == 'PERSON'],
            'ORG': [ent.text for ent in doc.ents if ent.label_ == 'ORG'],
            'GPE': [ent.text for ent in doc.ents if ent.label_ == 'GPE'],
            'SKILL': []  # Can be extended with custom training
        }
        return entities
    except ImportError:
        return None
    except Exception as e:
        print(f"Error analyzing resume: {e}")
        return None
