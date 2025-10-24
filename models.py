from sqlalchemy import (
    Column, Integer, String, Date, DateTime,
    Text, ForeignKey, create_engine
)
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import datetime
from config import DATABASE_URL

Base   = declarative_base()
engine = create_engine(DATABASE_URL, echo=False)
Session = sessionmaker(bind=engine)

class Patient(Base):
    __tablename__ = "patients"
    id     = Column(Integer, primary_key=True)
    name   = Column(String, nullable=False, index=True)
    dob    = Column(Date, nullable=False, index=True)
    visits = relationship("PatientVisit", back_populates="patient")

class PatientVisit(Base):
    __tablename__ = "patient_visits"
    id          = Column(Integer, primary_key=True)
    patient_id  = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    timestamp   = Column(DateTime, default=datetime.datetime.utcnow)
    transcript  = Column(Text, default="")
    patient     = relationship("Patient", back_populates="visits")

def init_db():
    Base.metadata.create_all(engine)
