from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import bcrypt

from app.database import get_db
from app.models.user import User, Role
from app.schemas.auth import LoginRequest, LoginResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    # 1. Fetch user by username
    user = db.query(User).filter(User.username == request.username).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    
    # 2. Verify password
    # The password_hash in DB is a string, bcrypt needs bytes
    try:
        is_valid_password = bcrypt.checkpw(request.password.encode('utf-8'), user.password_hash.encode('utf-8'))
    except ValueError:
        is_valid_password = False
        
    if not is_valid_password:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
        
    # 3. Fetch role
    role = db.query(Role).filter(Role.id == user.role_id).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Role not found for user")
        
    # 4. Success
    return LoginResponse(
        success=True,
        message="Login successful",
        persona=role.name,
        username=user.username
    )
