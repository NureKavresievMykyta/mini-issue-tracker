"""HTTP-маршрути за docs/api-contract.md §2."""

from collections.abc import Iterator

from fastapi import APIRouter, Depends, Request, Response, status

from app import services
from app.database import connect
from app.schemas import CommentCreate, IssueCreate, IssueUpdate, StatusChange

router = APIRouter()


def get_conn(request: Request) -> Iterator:
    conn = connect(request.app.state.db_path)
    try:
        yield conn
    finally:
        conn.close()


@router.get("/users")
def list_users(conn=Depends(get_conn)) -> list[dict]:
    return services.list_users(conn)


@router.post("/issues", status_code=status.HTTP_201_CREATED)
def create_issue(data: IssueCreate, response: Response, conn=Depends(get_conn)) -> dict:
    issue = services.create_issue(conn, data)
    response.headers["Location"] = f"/issues/{issue['id']}"
    return issue


@router.get("/issues")
def list_issues(conn=Depends(get_conn)) -> list[dict]:
    return services.list_issues(conn)


@router.get("/issues/{issue_id}")
def get_issue(issue_id: int, conn=Depends(get_conn)) -> dict:
    return services.get_issue(conn, issue_id)


@router.patch("/issues/{issue_id}")
def update_issue(issue_id: int, data: IssueUpdate, conn=Depends(get_conn)) -> dict:
    return services.update_issue(conn, issue_id, data)


@router.patch("/issues/{issue_id}/status")
def change_status(issue_id: int, data: StatusChange, conn=Depends(get_conn)) -> dict:
    return services.change_status(conn, issue_id, data.status)


@router.post("/issues/{issue_id}/comments", status_code=status.HTTP_201_CREATED)
def add_comment(issue_id: int, data: CommentCreate, conn=Depends(get_conn)) -> dict:
    return services.add_comment(conn, issue_id, data)


@router.get("/issues/{issue_id}/comments")
def list_comments(issue_id: int, conn=Depends(get_conn)) -> list[dict]:
    return services.list_comments(conn, issue_id)
