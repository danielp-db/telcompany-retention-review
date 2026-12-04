"""Shared Telcompany Service Team library.

Used by BOTH the interactive Retention Review app and the scheduled MQO job, so that
every Salesforce write goes through one governed writer, one service identity and one
audit trail.
"""
from .lakebase import Lakebase
from .snowflake_client import SnowflakeClient, SnowflakeResult
from .audit import AuditLog
from .sf_writer import SalesforceWriter, WriteContext, WriteResult

__all__ = [
    "Lakebase",
    "SnowflakeClient",
    "SnowflakeResult",
    "AuditLog",
    "SalesforceWriter",
    "WriteContext",
    "WriteResult",
]
