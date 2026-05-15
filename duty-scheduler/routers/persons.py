from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from database import get_db
from models import Person
from routers.auth import verify_session

router = APIRouter(prefix="/api/persons", dependencies=[Depends(verify_session)])


class PersonUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = None


class PersonOut(BaseModel):
    id: int
    name: str
    role: str
    is_active: bool
    sort_order: int

    class Config:
        from_attributes = True


@router.get("", response_model=List[PersonOut])
async def list_persons(db: Session = Depends(get_db)):
    return db.query(Person).order_by(Person.sort_order).all()


@router.put("/{person_id}", response_model=PersonOut)
async def update_person(person_id: int, data: PersonUpdate, db: Session = Depends(get_db)):
    person = db.query(Person).filter(Person.id == person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="人员不存在")
    
    if data.name is not None:
        person.name = data.name
    if data.role is not None:
        person.role = data.role
    if data.is_active is not None:
        person.is_active = data.is_active
    if data.sort_order is not None:
        person.sort_order = data.sort_order
    
    db.commit()
    db.refresh(person)
    return person


@router.post("/reset")
async def reset_persons(db: Session = Depends(get_db)):
    """重置为默认人员"""
    db.query(Person).delete()
    db.commit()
    
    default = [
        # 审核+预报双重身份
        ("王茜", "both", 1),
        ("孙焱婧", "both", 2),
        ("李跃武", "both", 3),
        # 纯预报
        ("于光远", "forecaster", 4),
        ("陈沁晨", "forecaster", 5),
        ("肖宇", "forecaster", 6),
        ("林燕芬", "forecaster", 7),
        ("王晓浩", "forecaster", 8),
        ("雷亚莉", "forecaster", 9),
    ]
    
    for name, role, order in default:
        p = Person(name=name, role=role, sort_order=order, is_active=True)
        db.add(p)
    db.commit()
    
    return {"message": "已重置为默认人员"}
