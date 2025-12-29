import unittest
import os
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pdf_extractor import ResumeExtractor
from src.text_processor import TextProcessor
from src.skill_extractor import SkillExtractor
from src.job_matcher import JobMatcher

class TestResumeExtractor(unittest.TestCase):
    """Test cases for ResumeExtractor"""
    
    def setUp(self):
        self.extractor = ResumeExtractor()
    
    def test_supported_formats(self):
        """Test that supported formats are recognized"""
        self.assertIn('.pdf', self.extractor.supported_formats)
        self.assertIn('.docx', self.extractor.supported_formats)
        self.assertIn('.txt', self.extractor.supported_formats)
    
    def test_extract_from_txt(self):
        """Test text extraction from TXT file"""
        # Create a temporary test file
        test_file = 'test_resume.txt'
        test_content = "John Doe\nSoftware Engineer\nPython, Java"
        
        with open(test_file, 'w') as f:
            f.write(test_content)
        
        extracted = self.extractor.extract_text(test_file)
        self.assertEqual(extracted, test_content)
        
        # Cleanup
        os.remove(test_file)
    
    def test_file_not_found(self):
        """Test error handling for non-existent file"""
        with self.assertRaises(FileNotFoundError):
            self.extractor.extract_text('nonexistent_file.pdf')

class TestTextProcessor(unittest.TestCase):
    """Test cases for TextProcessor"""
    
    def setUp(self):
        self.processor = TextProcessor()
    
    def test_clean_text(self):
        """Test text cleaning"""
        dirty_text = "John   Doe\n\n\nEmail:  john@email.com"
        cleaned = self.processor.clean_text(dirty_text)
        
        # Should remove extra whitespace
        self.assertNotIn('   ', cleaned)
        self.assertNotIn('\n\n\n', cleaned)
    
    def test_extract_email(self):
        """Test email extraction"""
        text = "Contact me at john.doe@email.com for more info"
        email = self.processor.extract_email(text)
        
        self.assertEqual(email, 'john.doe@email.com')
    
    def test_extract_phone(self):
        """Test phone number extraction"""
        text = "Call me at (123) 456-7890"
        phone = self.processor.extract_phone(text)
        
        self.assertIsNotNone(phone)
        self.assertIn('123', phone)
    
    def test_extract_email_not_found(self):
        """Test email extraction when no email present"""
        text = "No email in this text"
        email = self.processor.extract_email(text)
        
        self.assertIsNone(email)

class TestSkillExtractor(unittest.TestCase):
    """Test cases for SkillExtractor"""
    
    def setUp(self):
        self.extractor = SkillExtractor()
    
    def test_extract_skills(self):
        """Test skill extraction"""
        text = """
        SKILLS
        Python, Java, Machine Learning, TensorFlow, AWS
        """
        
        skills = self.extractor.extract_skills(text)
        
        # Should find at least some skills
        self.assertIsInstance(skills, dict)
        
        # Python should be in programming languages
        all_skills = []
        for category_skills in skills.values():
            all_skills.extend(category_skills)
        
        self.assertIn('python', [s.lower() for s in all_skills])
    
    def test_extract_education(self):
        """Test education extraction"""
        text = """
        EDUCATION
        Bachelor of Technology in Computer Science
        MIT, 2020
        """
        
        education = self.extractor.extract_education(text)
        
        self.assertIsInstance(education, list)
        self.assertGreater(len(education), 0)
    
    def test_calculate_experience_years(self):
        """Test experience years calculation"""
        text = "Worked from 2018 to 2023"
        years = self.extractor.calculate_experience_years(text)
        
        self.assertEqual(years, 5)

class TestJobMatcher(unittest.TestCase):
    """Test cases for JobMatcher"""
    
    def setUp(self):
        self.matcher = JobMatcher()
    
    def test_calculate_similarity(self):
        """Test similarity calculation"""
        resume_text = "Python developer with machine learning experience"
        job_desc = "Looking for Python developer with ML skills"
        
        similarity = self.matcher.calculate_similarity(resume_text, job_desc)
        
        # Similarity should be between 0 and 1
        self.assertGreaterEqual(similarity, 0.0)
        self.assertLessEqual(similarity, 1.0)
    
    def test_skill_based_match(self):
        """Test skill-based matching"""
        resume_skills = ['python', 'java', 'machine learning']
        job_skills = ['python', 'machine learning', 'aws']
        
        match = self.matcher.skill_based_match(resume_skills, job_skills)
        
        self.assertIn('matched_skills', match)
        self.assertIn('missing_skills', match)
        self.assertIn('match_percentage', match)
        
        # Should match python and ML
        self.assertEqual(len(match['matched_skills']), 2)
        
        # Should be missing AWS
        self.assertIn('aws', match['missing_skills'])
    
    def test_extract_job_requirements(self):
        """Test job requirements extraction"""
        job_desc = """
        Looking for Software Engineer with 3+ years of experience.
        Required: Python, Java, AWS
        Bachelor's degree required
        """
        
        requirements = self.matcher.extract_job_requirements(job_desc)
        
        self.assertIn('experience_years', requirements)
        self.assertIn('degree_required', requirements)
        self.assertIn('required_skills', requirements)
        
        self.assertEqual(requirements['experience_years'], 3)
        self.assertTrue(requirements['degree_required'])

class TestEndToEnd(unittest.TestCase):
    """End-to-end integration tests"""
    
    def setUp(self):
        self.extractor = ResumeExtractor()
        self.processor = TextProcessor()
        self.skill_extractor = SkillExtractor()
        self.matcher = JobMatcher()
    
    def test_full_pipeline(self):
        """Test complete resume parsing and matching pipeline"""
        # Create test resume
        resume_text = """
        John Doe
        Email: john@email.com
        Phone: (123) 456-7890
        
        EDUCATION
        Bachelor of Technology in Computer Science
        MIT, 2020
        
        EXPERIENCE
        Software Engineer at Google
        2020 - 2023
        
        SKILLS
        Python, Java, Machine Learning, TensorFlow, AWS
        """
        
        # Write to file
        test_file = 'test_resume_full.txt'
        with open(test_file, 'w') as f:
            f.write(resume_text)
        
        try:
            # Extract text
            extracted = self.extractor.extract_text(test_file)
            self.assertIsNotNone(extracted)
            
            # Process text
            cleaned = self.processor.clean_text(extracted)
            email = self.processor.extract_email(extracted)
            
            self.assertEqual(email, 'john@email.com')
            
            # Extract skills and info
            resume_data = self.skill_extractor.get_resume_summary(extracted)
            
            self.assertIn('skills', resume_data)
            self.assertIn('education', resume_data)
            self.assertIn('experience', resume_data)
            
            # Match with job
            job_desc = "Looking for Python developer with ML experience. 2+ years required."
            
            match_result = self.matcher.comprehensive_match(resume_data, job_desc)
            
            self.assertIn('overall_score', match_result)
            self.assertIn('match_status', match_result)
            
            # Should be a decent match
            self.assertGreater(match_result['overall_score'], 0)
            
        finally:
            # Cleanup
            if os.path.exists(test_file):
                os.remove(test_file)

def run_tests():
    """Run all tests"""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestResumeExtractor))
    suite.addTests(loader.loadTestsFromTestCase(TestTextProcessor))
    suite.addTests(loader.loadTestsFromTestCase(TestSkillExtractor))
    suite.addTests(loader.loadTestsFromTestCase(TestJobMatcher))
    suite.addTests(loader.loadTestsFromTestCase(TestEndToEnd))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result

if __name__ == '__main__':
    print("\n" + "="*60)
    print("Running Resume Parser Tests")
    print("="*60 + "\n")
    
    result = run_tests()
    
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    print(f"Tests run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print("="*60 + "\n")
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)