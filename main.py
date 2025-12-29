#!/usr/bin/env python3
"""
Resume Parser and Job Matcher - Main Entry Point
"""

import argparse
import os
import sys
from src.pdf_extractor import ResumeExtractor
from src.text_processor import TextProcessor
from src.skill_extractor import SkillExtractor
from src.job_matcher import JobMatcher
from src.utils import (
    save_to_json, 
    format_match_results, 
    print_resume_summary,
    validate_file_path,
    get_files_in_directory,
    create_output_filename
)
from config.config import RESUME_DIR, JOB_DIR

class ResumeParserPipeline:
    """Complete pipeline for resume parsing and job matching"""
    
    def __init__(self):
        self.extractor = ResumeExtractor()
        self.processor = TextProcessor()
        self.skill_extractor = SkillExtractor()
        self.job_matcher = JobMatcher()
    
    def parse_resume(self, resume_path):
        """
        Parse a single resume and extract all information
        
        Args:
            resume_path (str): Path to resume file
            
        Returns:
            dict: Parsed resume data
        """
        print(f"\n{'='*60}")
        print(f"Processing: {os.path.basename(resume_path)}")
        print(f"{'='*60}\n")
        
        # Step 1: Extract text
        print("Step 1: Extracting text from resume...")
        raw_text = self.extractor.extract_text(resume_path)
        
        # Step 2: Clean text
        print("Step 2: Cleaning and preprocessing text...")
        cleaned_text = self.processor.clean_text(raw_text)
        
        # Step 3: Extract personal info
        print("Step 3: Extracting personal information...")
        email = self.processor.extract_email(raw_text)
        phone = self.processor.extract_phone(raw_text)
        name = self.processor.extract_name(raw_text)
        
        # Step 4: Segment resume
        print("Step 4: Segmenting resume sections...")
        sections = self.processor.segment_resume(raw_text)
        
        # Step 5: Extract structured information
        print("Step 5: Extracting skills, education, and experience...")
        resume_summary = self.skill_extractor.get_resume_summary(raw_text)
        
        # Combine all information
        parsed_data = {
            'file_name': os.path.basename(resume_path),
            'name': name,
            'email': email,
            'phone': phone,
            'skills': resume_summary['skills'],
            'education': resume_summary['education'],
            'experience': resume_summary['experience'],
            'total_experience_years': resume_summary['total_experience_years'],
            'sections': sections,
            'raw_text': raw_text[:500]  # Store first 500 chars for reference
        }
        
        print("\n✓ Resume parsing completed successfully!\n")
        return parsed_data
    
    def match_with_job(self, resume_data, job_description_path):
        """
        Match parsed resume with job description
        
        Args:
            resume_data (dict): Parsed resume data
            job_description_path (str): Path to job description file
            
        Returns:
            dict: Match results
        """
        print(f"\n{'='*60}")
        print(f"Matching with: {os.path.basename(job_description_path)}")
        print(f"{'='*60}\n")
        
        # Read job description
        if job_description_path.endswith('.txt'):
            with open(job_description_path, 'r', encoding='utf-8') as f:
                job_description = f.read()
        else:
            job_description = self.extractor.extract_text(job_description_path)
        
        # Perform matching
        print("Calculating match score...")
        match_results = self.job_matcher.comprehensive_match(resume_data, job_description)
        
        print("\n✓ Matching completed!\n")
        return match_results
    
    def batch_process(self, resume_dir=None, job_dir=None, output_dir='output'):
        """
        Process all resumes in a directory and match with all jobs
        
        Args:
            resume_dir (str): Directory containing resumes
            job_dir (str): Directory containing job descriptions
            output_dir (str): Directory to save results
        """
        resume_dir = resume_dir or RESUME_DIR
        job_dir = job_dir or JOB_DIR
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Get all resume files
        resume_files = get_files_in_directory(resume_dir, ['.pdf', '.docx', '.txt'])
        job_files = get_files_in_directory(job_dir, ['.pdf', '.docx', '.txt'])
        
        if not resume_files:
            print(f"No resume files found in {resume_dir}")
            return
        
        if not job_files:
            print(f"No job description files found in {job_dir}")
            return
        
        print(f"\nFound {len(resume_files)} resumes and {len(job_files)} job descriptions")
        print("Starting batch processing...\n")
        
        all_results = []
        
        for resume_file in resume_files:
            try:
                # Parse resume
                resume_data = self.parse_resume(resume_file)
                
                # Match with all jobs
                for job_file in job_files:
                    try:
                        match_results = self.match_with_job(resume_data, job_file)
                        match_results['resume_file'] = os.path.basename(resume_file)
                        match_results['job_file'] = os.path.basename(job_file)
                        all_results.append(match_results)
                    except Exception as e:
                        print(f"Error matching with {job_file}: {e}")
                
            except Exception as e:
                print(f"Error processing {resume_file}: {e}")
        
        # Save results
        output_file = os.path.join(output_dir, create_output_filename('batch_results'))
        save_to_json(all_results, output_file)
        print(f"\n✓ Batch processing completed! Results saved to {output_file}")
        
        # Print top matches
        print("\n" + "="*60)
        print("TOP 5 MATCHES:")
        print("="*60)
        sorted_results = sorted(all_results, key=lambda x: x['overall_score'], reverse=True)
        for i, result in enumerate(sorted_results[:5], 1):
            print(f"\n{i}. {result['resume_file']} <-> {result['job_file']}")
            print(f"   Score: {result['overall_score']}% ({result['match_status']})")


def main():
    parser = argparse.ArgumentParser(description='Resume Parser and Job Matcher')
    
    parser.add_argument('--resume', type=str, help='Path to resume file')
    parser.add_argument('--job', type=str, help='Path to job description file')
    parser.add_argument('--batch', action='store_true', help='Process all files in data directories')
    parser.add_argument('--resume-dir', type=str, help='Directory containing resumes')
    parser.add_argument('--job-dir', type=str, help='Directory containing job descriptions')
    parser.add_argument('--output', type=str, default='output', help='Output directory for results')
    
    args = parser.parse_args()
    
    # Initialize pipeline
    pipeline = ResumeParserPipeline()
    
    if args.batch:
        # Batch processing mode
        pipeline.batch_process(args.resume_dir, args.job_dir, args.output)
    
    elif args.resume:
        # Single resume processing
        try:
            validate_file_path(args.resume)
            resume_data = pipeline.parse_resume(args.resume)
            
            # Print summary
            print_resume_summary(resume_data)
            
            # Save parsed resume
            os.makedirs(args.output, exist_ok=True)
            output_file = os.path.join(args.output, 'parsed_resume.json')
            save_to_json(resume_data, output_file)
            print(f"Parsed resume saved to: {output_file}")
            
            # Match with job if provided
            if args.job:
                validate_file_path(args.job)
                match_results = pipeline.match_with_job(resume_data, args.job)
                print(format_match_results(match_results))
                
                # Save match results
                match_output = os.path.join(args.output, 'match_results.json')
                save_to_json(match_results, match_output)
                print(f"\nMatch results saved to: {match_output}")
        
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
    
    else:
        parser.print_help()
        print("\n" + "="*60)
        print("QUICK START EXAMPLES:")
        print("="*60)
        print("\n1. Parse a single resume:")
        print("   python main.py --resume data/resumes/john_doe.pdf")
        print("\n2. Parse resume and match with job:")
        print("   python main.py --resume data/resumes/john_doe.pdf --job data/job_descriptions/ml_engineer.txt")
        print("\n3. Batch process all resumes and jobs:")
        print("   python main.py --batch")
        print("\n4. Or start the web API:")
        print("   python api/app.py")
        print("="*60 + "\n")


if __name__ == "__main__":
    main()