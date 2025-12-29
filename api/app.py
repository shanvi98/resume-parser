from flask import Flask, request, jsonify, render_template, send_from_directory
import os
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pdf_extractor import ResumeExtractor
from src.text_processor import TextProcessor
from src.skill_extractor import SkillExtractor
from src.job_matcher import JobMatcher
from src.utils import save_to_json, calculate_ats_score
from config.config import API_HOST, API_PORT, DEBUG

app = Flask(__name__, 
            static_folder='../frontend',
            template_folder='../frontend')

# Initialize components
extractor = ResumeExtractor()
processor = TextProcessor()
skill_extractor = SkillExtractor()
job_matcher = JobMatcher()

# Configure upload folder
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    """Serve the main page"""
    return render_template('index.html')

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'message': 'Resume Parser API is running'
    })

@app.route('/api/parse', methods=['POST'])
def parse_resume():
    """
    Parse a resume file
    
    Expects:
        - file: resume file (PDF, DOCX, or TXT)
    
    Returns:
        - JSON with parsed resume data
    """
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Invalid file type. Allowed: PDF, DOCX, TXT'}), 400
        
        # Save file temporarily
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
        # Extract text
        raw_text = extractor.extract_text(filepath)
        cleaned_text = processor.clean_text(raw_text)
        
        # Extract information
        email = processor.extract_email(raw_text)
        phone = processor.extract_phone(raw_text)
        name = processor.extract_name(raw_text)
        
        # Extract skills, education, experience
        resume_summary = skill_extractor.get_resume_summary(raw_text)
        
        # Clean up uploaded file
        os.remove(filepath)
        
        # Prepare response
        response = {
            'success': True,
            'data': {
                'name': name,
                'email': email,
                'phone': phone,
                'skills': resume_summary['skills'],
                'education': resume_summary['education'],
                'experience': resume_summary['experience'],
                'total_experience_years': resume_summary['total_experience_years']
            }
        }
        
        return jsonify(response)
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/match', methods=['POST'])
def match_resume_job():
    """
    Match a resume with a job description
    
    Expects:
        - resume_file: resume file
        - job_description: job description text or file
    
    Returns:
        - JSON with match results
    """
    try:
        # Get resume file
        if 'resume_file' not in request.files:
            return jsonify({'error': 'No resume file uploaded'}), 400
        
        resume_file = request.files['resume_file']
        
        if not allowed_file(resume_file.filename):
            return jsonify({'error': 'Invalid resume file type'}), 400
        
        # Save and process resume
        resume_path = os.path.join(app.config['UPLOAD_FOLDER'], resume_file.filename)
        resume_file.save(resume_path)
        
        raw_text = extractor.extract_text(resume_path)
        resume_summary = skill_extractor.get_resume_summary(raw_text)
        
        # Add personal info
        resume_data = {
            'name': processor.extract_name(raw_text),
            'email': processor.extract_email(raw_text),
            'phone': processor.extract_phone(raw_text),
            **resume_summary
        }
        
        # Get job description
        job_description = None
        
        if 'job_file' in request.files:
            job_file = request.files['job_file']
            if allowed_file(job_file.filename):
                job_path = os.path.join(app.config['UPLOAD_FOLDER'], job_file.filename)
                job_file.save(job_path)
                job_description = extractor.extract_text(job_path)
                os.remove(job_path)
        
        elif 'job_description' in request.form:
            job_description = request.form['job_description']
        
        if not job_description:
            os.remove(resume_path)
            return jsonify({'error': 'No job description provided'}), 400
        
        # Perform matching
        match_results = job_matcher.comprehensive_match(resume_data, job_description)
        
        # Calculate ATS score
        job_requirements = job_matcher.extract_job_requirements(job_description)
        ats_results = calculate_ats_score(resume_data, job_requirements)
        
        # Clean up
        os.remove(resume_path)
        
        response = {
            'success': True,
            'data': {
                'candidate_name': resume_data['name'],
                'match_results': match_results,
                'ats_score': ats_results,
                'resume_summary': {
                    'skills_count': sum(len(skills) for skills in resume_data['skills'].values()),
                    'experience_years': resume_data['total_experience_years'],
                    'education': resume_data['education']
                }
            }
        }
        
        return jsonify(response)
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/batch-match', methods=['POST'])
def batch_match():
    """
    Match one resume against multiple job descriptions
    
    Expects:
        - resume_file: resume file
        - job_descriptions: JSON array of job descriptions
    
    Returns:
        - JSON with match results for all jobs
    """
    try:
        # Get resume
        if 'resume_file' not in request.files:
            return jsonify({'error': 'No resume file uploaded'}), 400
        
        resume_file = request.files['resume_file']
        resume_path = os.path.join(app.config['UPLOAD_FOLDER'], resume_file.filename)
        resume_file.save(resume_path)
        
        # Parse resume
        raw_text = extractor.extract_text(resume_path)
        resume_data = skill_extractor.get_resume_summary(raw_text)
        
        # Get job descriptions
        import json
        job_descriptions = json.loads(request.form.get('job_descriptions', '[]'))
        
        if not job_descriptions:
            return jsonify({'error': 'No job descriptions provided'}), 400
        
        # Perform batch matching
        matches = job_matcher.batch_match(resume_data, job_descriptions)
        
        # Clean up
        os.remove(resume_path)
        
        return jsonify({
            'success': True,
            'data': {
                'total_jobs': len(job_descriptions),
                'matches': matches
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/extract-skills', methods=['POST'])
def extract_skills_endpoint():
    """
    Extract skills from text
    
    Expects:
        - text: text to extract skills from
    
    Returns:
        - JSON with extracted skills
    """
    try:
        data = request.get_json()
        
        if not data or 'text' not in data:
            return jsonify({'error': 'No text provided'}), 400
        
        text = data['text']
        skills = skill_extractor.extract_skills(text)
        
        return jsonify({
            'success': True,
            'data': {
                'skills': skills,
                'total_skills': sum(len(s) for s in skills.values())
            }
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({
        'success': False,
        'error': 'File too large. Maximum size is 16MB'
    }), 413

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'success': False,
        'error': 'Endpoint not found'
    }), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 Resume Parser API Server Starting...")
    print("="*60)
    print(f"\n📍 Server running at: http://{API_HOST}:{API_PORT}")
    print("\n📚 Available Endpoints:")
    print("  - GET  /              : Web interface")
    print("  - GET  /api/health    : Health check")
    print("  - POST /api/parse     : Parse resume")
    print("  - POST /api/match     : Match resume with job")
    print("  - POST /api/batch-match : Match with multiple jobs")
    print("  - POST /api/extract-skills : Extract skills from text")
    print("\n" + "="*60 + "\n")
    
    app.run(host=API_HOST, port=API_PORT, debug=DEBUG)