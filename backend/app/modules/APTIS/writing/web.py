# Standard Library Imports
import logging
from typing import List, Optional

# Third-Party Imports
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Local Application Core Imports
from app.core.AI.writing_aptis_suggestion import suggestion_service
from app.core.database import get_db
from app.core.teacher_scope import ensure_teacher_can_access_student
from app.core.dependencies import get_aptis_manager_user, get_current_user
from app.core.storage import upload_file

# Local Application Modules Imports
from app.modules.APTIS.writing import schemas
from app.modules.APTIS.writing.services.submission_service import AptisWritingSubmissionService
from app.modules.APTIS.writing.services.test_service import AptisWritingTestService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/aptis/writing", tags=["Aptis Writing"])


@router.post("/admin/upload-image", status_code=status.HTTP_201_CREATED)
async def upload_writing_image(
    file: UploadFile = File(...),
    admin=Depends(get_aptis_manager_user),
):
    return {"url": await upload_file(file, "aptis_writing_images")}


# =====================================================
# ADMIN ROUTES (CRUD TESTS)
# =====================================================

@router.get("/admin/tests", response_model=schemas.WritingTestListPaginatedResponse)
def get_tests_for_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    is_mock_selector: bool = Query(False),
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    return AptisWritingTestService.get_all_tests(
        db, skip=skip, limit=limit, admin_view=True, fetch_mock_only=is_mock_selector
    )


@router.get("/admin/tests/{test_id}", response_model=schemas.WritingTestResponse)
def get_test_detail_for_admin(
    test_id: int,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    test = AptisWritingTestService.get_test_detail(db, test_id)
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")
    return test


@router.post("/admin/tests", response_model=schemas.WritingTestResponse, status_code=status.HTTP_201_CREATED)
def create_test(
    test_in: schemas.WritingTestCreate,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    try:
        return AptisWritingTestService.create_test(db, test_in)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create writing test: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create test due to an internal error.")


@router.put("/admin/tests/{test_id}", response_model=schemas.WritingTestResponse)
def update_test(
    test_id: int,
    test_in: schemas.WritingTestUpdate,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    try:
        test = AptisWritingTestService.update_test(db, test_id, test_in)
        if not test:
            raise HTTPException(status_code=404, detail="Test not found")
        return test
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update writing test: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update test due to an internal error.")


@router.delete("/admin/tests/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test(
    test_id: int,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    try:
        if not AptisWritingTestService.delete_test(db, test_id):
            raise HTTPException(status_code=404, detail="Test not found")
    except IntegrityError:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete this test because it is currently assigned to a Full Mock Test.",
        )
    return





# =====================================================
# STUDENT ROUTES
# =====================================================

@router.get("/tests", response_model=schemas.WritingTestListPaginatedResponse)
def get_public_tests(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return AptisWritingTestService.get_all_tests(
        db, admin_view=False, current_user_id=current_user.id, limit=limit, skip=skip
    )


@router.get("/tests/{test_id}", response_model=schemas.WritingTestResponse)
def get_test_detail_public(
    test_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    test = AptisWritingTestService.get_test_detail(db, test_id)
    if not test:
        raise HTTPException(status_code=404, detail="Test not found")

    is_admin = str(getattr(current_user, "role", "")).upper() in ["ADMIN", "TEACHER"]
    if not test.is_published and not is_admin and not test.is_full_test_only:
        raise HTTPException(status_code=403, detail="This test has not been published yet.")

    return test


# =====================================================
# SUBMISSION ROUTES
# =====================================================

@router.post("/submit", response_model=schemas.WritingSubmissionResponse)
def submit_test(
    submission: schemas.SubmitWriting,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return AptisWritingSubmissionService.create_submission(db, user.id, submission)


@router.get("/submissions/me", response_model=List[schemas.SubmissionHistoryItem])
def get_my_history(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return AptisWritingSubmissionService.get_user_history(db, user.id)


@router.get("/submissions/{submission_id}", response_model=schemas.WritingSubmissionDetailResponse)
def get_submission_detail(
    submission_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    sub = AptisWritingSubmissionService.get_submission_detail(db, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")

    is_admin = str(getattr(user, "role", "")).upper() in ["ADMIN", "TEACHER"]
    if is_admin:
        ensure_teacher_can_access_student(db, user, sub.user_id)
    elif sub.user_id != user.id:
        raise HTTPException(status_code=404, detail="Submission not found")

    return sub


# =====================================================
# ADMIN SUBMISSION MANAGEMENT
# =====================================================

@router.get("/admin/submissions")
def admin_get_all_submissions(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[schemas.SubmissionStatus] = Query(None),
    is_full_test_only: Optional[bool] = Query(False),
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    return AptisWritingSubmissionService.get_all_submissions_for_admin(db, skip, limit, is_full_test_only, status, actor=admin)


@router.get("/admin/users/{user_id}/submissions", response_model=List[schemas.AdminWritingSubmissionResponse])
def admin_get_user_submissions(
    user_id: int,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    ensure_teacher_can_access_student(db, admin, user_id)
    return AptisWritingSubmissionService.get_user_history_for_admin(db, user_id)


@router.put("/admin/submissions/{submission_id}/grade", response_model=schemas.AdminWritingSubmissionResponse)
def admin_grade_submission(
    submission_id: int,
    req: schemas.WritingGradeRequest,
    db: Session = Depends(get_db),
    admin=Depends(get_aptis_manager_user),
):
    sub = AptisWritingSubmissionService.get_submission_detail(db, submission_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")
    ensure_teacher_can_access_student(db, admin, sub.user_id)
    sub = AptisWritingSubmissionService.grade_submission(db, submission_id, admin.id, req)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")
    return sub

@router.post("/admin/ai-suggest")
def admin_ai_suggest(
    req: schemas.AISuggestionRequest,
    admin=Depends(get_aptis_manager_user),
):
    try:
        result = suggestion_service.get_suggestion(req.text, req.part_context)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
