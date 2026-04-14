from fastapi import APIRouter, Depends
from bson import ObjectId
from datetime import datetime
from app.models.symptom import SymptomSubmit, SymptomResult
from app.utils.auth import get_current_user
from app.utils.symptom_engine import analyze_symptoms
from app.database import get_db
import uuid

router = APIRouter(prefix="/symptoms", tags=["AI Symptom Check"])


@router.post("/analyze", response_model=SymptomResult)
async def analyze(data: SymptomSubmit, user=Depends(get_current_user)):
    db = get_db()

    result = analyze_symptoms(data.model_dump())
    assessment_id = str(uuid.uuid4())[:8].upper()

    doc = {
        "assessment_id": assessment_id,
        "patient_id": user["sub"],
        "patient_name": user["name"],
        "appointment_id": data.appointment_id,
        "inputs": data.model_dump(),
        "result": result,
        "created_at": datetime.utcnow(),
    }
    await db.symptom_assessments.insert_one(doc)

    # If linked to appointment, attach assessment to it
    if data.appointment_id:
        await db.appointments.update_one(
            {"_id": ObjectId(data.appointment_id)},
            {"$set": {"symptom_assessment": result, "assessment_id": assessment_id}}
        )

    return SymptomResult(
        likely_diagnosis=result["diagnosis"],
        priority=result["priority"],
        priority_label=result["priority_label"],
        advice=result["advice"],
        sent_to_doctor=bool(data.appointment_id),
        assessment_id=assessment_id,
    )


@router.get("/my")
async def my_assessments(user=Depends(get_current_user)):
    db = get_db()
    records = await db.symptom_assessments.find(
        {"patient_id": user["sub"]}
    ).sort("created_at", -1).to_list(20)
    for r in records:
        r["id"] = str(r.pop("_id"))
    return records
