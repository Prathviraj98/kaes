"""
models.py — SQLAlchemy ORM models
"""
from datetime import datetime
from sqlalchemy import (Column, Integer, String, Float, Text,
                        DateTime, ForeignKey, JSON, Boolean, Enum)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum

Base = declarative_base()

class GradeEnum(str, enum.Enum):
    A_PLUS = "A+"
    A      = "A"
    B      = "B"
    C      = "C"
    F      = "F"

class ExamPaper(Base):
    __tablename__ = "exam_papers"
    id           = Column(Integer, primary_key=True)
    subject_name = Column(String(100), nullable=False)
    subject_code = Column(String(20))
    exam_date    = Column(String(20))
    college_code = Column(String(20))
    total_marks  = Column(Integer, nullable=False)
    created_at   = Column(DateTime, default=datetime.utcnow)
    questions    = relationship("Question", back_populates="paper")
    submissions  = relationship("StudentSubmission", back_populates="paper")

class Question(Base):
    __tablename__ = "questions"
    id           = Column(Integer, primary_key=True)
    paper_id     = Column(Integer, ForeignKey("exam_papers.id"))
    question_no  = Column(Integer, nullable=False)
    question_text= Column(Text, nullable=False)
    model_answer = Column(Text, nullable=False)
    max_marks    = Column(Integer, nullable=False)
    keywords     = Column(JSON, default=list)
    paper        = relationship("ExamPaper", back_populates="questions")
    evaluations  = relationship("AnswerEvaluation", back_populates="question")

class StudentSubmission(Base):
    __tablename__ = "student_submissions"
    id             = Column(Integer, primary_key=True)
    paper_id       = Column(Integer, ForeignKey("exam_papers.id"))
    roll_no        = Column(String(50))
    student_name   = Column(String(100))
    usn            = Column(String(50))
    college_name   = Column(String(100))
    original_pdf   = Column(String(255))   # GCS path
    ocr_raw_text   = Column(Text)
    total_marks    = Column(Float, default=0.0)
    max_total      = Column(Integer)
    percentage     = Column(Float, default=0.0)
    grade          = Column(String(5))
    status         = Column(String(30), default="pending")  # pending|processing|done|error
    error_message  = Column(Text)
    evaluated_at   = Column(DateTime)
    created_at     = Column(DateTime, default=datetime.utcnow)
    paper          = relationship("ExamPaper", back_populates="submissions")
    evaluations    = relationship("AnswerEvaluation", back_populates="submission")

class AnswerEvaluation(Base):
    __tablename__ = "answer_evaluations"
    id                 = Column(Integer, primary_key=True)
    submission_id      = Column(Integer, ForeignKey("student_submissions.id"))
    question_id        = Column(Integer, ForeignKey("questions.id"))
    student_answer_raw = Column(Text)          # OCR output (Kannada)
    student_answer_clean= Column(Text)         # Post-processed
    marks_awarded      = Column(Float)
    max_marks          = Column(Integer)
    similarity_score   = Column(Float)
    keywords_matched   = Column(JSON, default=list)
    keywords_missing   = Column(JSON, default=list)
    llm_feedback       = Column(Text)
    scoring_method     = Column(String(30))
    created_at         = Column(DateTime, default=datetime.utcnow)
    submission         = relationship("StudentSubmission", back_populates="evaluations")
    question           = relationship("Question", back_populates="evaluations")
