"""Separate signed cookies and signing namespaces for main and admin sessions."""
from flask import request
from flask.sessions import SecureCookieSessionInterface
from itsdangerous import URLSafeTimedSerializer

PREFIX = '/api/admin-session/'

def admin_scope():
    return bool(request.environ.get('chaiwala.admin_scope'))

class ScopedSessionInterface(SecureCookieSessionInterface):
    def get_cookie_name(self, app):
        return 'chaiwala_admin_session' if admin_scope() else app.config['SESSION_COOKIE_NAME']

    def get_cookie_path(self, app):
        return PREFIX if admin_scope() else super().get_cookie_path(app)

    def get_signing_serializer(self, app):
        if not admin_scope():
            return super().get_signing_serializer(app)
        if not app.secret_key:
            return None
        return URLSafeTimedSerializer(app.secret_key, salt='chaiwala-admin-session-v1', serializer=self.serializer, signer_kwargs={'key_derivation': self.key_derivation, 'digest_method': self.digest_method})

def install_scope(app):
    app.session_interface = ScopedSessionInterface()
    original = app.wsgi_app
    def scoped(environ, start_response):
        path = environ.get('PATH_INFO', '')
        if path.startswith(PREFIX):
            environ['chaiwala.admin_scope'] = True
            environ['PATH_INFO'] = '/api/' + path[len(PREFIX):]
        return original(environ, start_response)
    app.wsgi_app = scoped
