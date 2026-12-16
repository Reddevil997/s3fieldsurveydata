"""ORM models for every module. The full schema is defined here so migrations stay linear.

Module code imports models from here; only repositories touch the session.
"""

from app.models.audit import AuditLog
from app.models.identity import LoginAttempt, User, UserSession
from app.models.impressions import Impression
from app.models.insights import Attachment, InsightEntry, InsightRevision
from app.models.locations import LocationPoint, WorkDay
from app.models.oauth import OAuthAuthorizationCode, OAuthClient, OAuthRefreshToken
from app.models.projects import Document, Project, ProjectAssignment
from app.models.questionnaires import Questionnaire, QuestionnaireVersion
from app.models.recordings import Recording, StoredFile, Transcript, UploadSession
from app.models.settings import AppSetting
from app.models.surveys import Answer, Respondent, Survey
from app.models.sync import SyncReceipt

__all__ = [
    "Answer", "AppSetting", "Attachment", "AuditLog", "Document", "Impression", "InsightEntry",
    "InsightRevision", "LocationPoint", "LoginAttempt", "OAuthAuthorizationCode", "OAuthClient", "OAuthRefreshToken", "Project", "ProjectAssignment",
    "Questionnaire", "QuestionnaireVersion", "Recording", "Respondent", "StoredFile", "Survey",
    "SyncReceipt", "Transcript", "UploadSession", "User", "UserSession", "WorkDay",
]
