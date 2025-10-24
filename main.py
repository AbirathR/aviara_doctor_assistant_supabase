# File: main.py
from dotenv import load_dotenv
load_dotenv()

import argparse, asyncio, re
from datetime import datetime

import sounddevice as sd

from config import CHUNK_SECONDS
from models import init_db, Session, Patient, PatientVisit
from audio_stream import record_chunk, transcribe
from fact_check import check_statement

def prompt_patient():
    name = input("Enter patient FULL NAME: ").strip()
    dob  = datetime.strptime(input("Enter DOB (YYYY‑MM‑DD): "), "%Y-%m-%d").date()
    return name, dob

def get_or_create_patient(db, name, dob):
    p = db.query(Patient).filter_by(name=name, dob=dob).first()
    if not p:
        p = Patient(name=name, dob=dob)
        db.add(p); db.commit()
        print(f"✅ Created patient: {name} ({dob})")
    else:
        print(f"✅ Found patient:   {name} ({dob})")
    return p

async def process_visit(name, dob):
    init_db()
    db = Session()
    patient = get_or_create_patient(db, name, dob)

    # show history
    visits = db.query(PatientVisit)\
               .filter_by(patient_id=patient.id)\
               .order_by(PatientVisit.timestamp)\
               .all()
    history = ""
    if visits:
        print("\n📋 Previous visits:")
        for v in visits:
            ts = v.timestamp.strftime("%Y-%m-%d %H:%M")
            snippet = v.transcript[:80] + ("…" if len(v.transcript)>80 else "")
            print(f" - {ts}: {snippet}")
            history += f"{ts}: {v.transcript}\n"

    # start new visit
    visit = PatientVisit(patient_id=patient.id, transcript="")
    db.add(visit); db.commit()
    print(f"\n🆕 New visit ID={visit.id}")
    print(f"🎧 Recording {CHUNK_SECONDS}s chunks… speak in clear English.\n")

    while True:
        wav = record_chunk()
        text = transcribe(wav)

        # debug: print full transcription of this chunk
        print(f"\n[DEBUG] Full chunk transcription:\n{text}\n")

        if not text.strip():
            # nothing recognized
            continue

        # split into sentences
        sentences = re.split(r'(?<=[.!?])\s+', text)
        for sent in sentences:
            s = sent.strip()
            if not s:
                continue

            print(f"🗣 “{s}”")
            visit.transcript += f"\n[DOCTOR] {s}"
            db.commit()

            v, c, e = check_statement(s, history + visit.transcript)
            print(f"→ Verdict:   {v}")
            print(f"   Citation:  {c}")
            print(f"   Explanation: {e}")

            if v != "TRUE":
                print(f"🔔 ALERT: “{s}” → {v} ({c})\n")

        # small pause before next chunk
        await asyncio.sleep(0.1)

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--patient", action="store_true")
    args = parser.parse_args()

    if args.patient:
        n, d = prompt_patient()
        asyncio.run(process_visit(n, d))
    else:
        print("Run with `--patient` to start.")
