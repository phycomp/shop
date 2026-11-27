"""Audit trail handlers."""

import tornado.web
from handlers.base import BaseHandler
from models.transaction import list_audit


class AuditHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        entity = self.get_argument("entity", None)
        eid = self.get_argument("id", None)
        logs = list_audit(
            entity_type=entity, entity_id=int(eid) if eid and eid.isdigit() else None
        )
        self.render_page("audit.html", logs=logs)
