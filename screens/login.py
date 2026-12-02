"""Экран входа в локальный аккаунт."""

from kivy.app import App
from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from utils import accounts


class LoginScreen(Screen):
    error_text = StringProperty("")

    def on_pre_enter(self, *args):
        self.error_text = ""
        self._clear_errors()

    def _clear_errors(self):
        for key in ("email", "password"):
            field = self.ids.get(key)
            if field is not None:
                field.error = False

    def submit(self):
        self.error_text = ""
        self._clear_errors()
        email = self.ids.email.text
        password = self.ids.password.text

        try:
            user = accounts.login(email, password)
        except accounts.AuthError as exc:
            self.error_text = str(exc)
            if not str(email).strip():
                self.ids.email.error = True
            if not str(password):
                self.ids.password.error = True
            if self.ids.email.error is False and self.ids.password.error is False:
                self.ids.email.error = True
                self.ids.password.error = True
            return

        root = App.get_running_app().root
        root.refresh_account()
        toast(f"С возвращением, {user['name']}!")
        self.manager.current = "archive"

    def forgot_password(self):
        self.manager.current = "reset_password"

    def open_register(self):
        self.manager.current = "register"

    def google_login(self):
        toast("Вход через Google требует настройки OAuth-провайдера")
