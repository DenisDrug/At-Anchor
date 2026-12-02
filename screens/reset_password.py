"""Восстановление пароля: запрос, письмо-заглушка и новый пароль."""

from kivy.app import App
from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from utils import accounts


class ResetPasswordScreen(Screen):
    stage = StringProperty("request")
    error_text = StringProperty("")
    email = StringProperty("")
    _token = ""

    def on_pre_enter(self, *args):
        self.stage = "request"
        self.error_text = ""
        self.email = ""
        self._token = ""
        for key in ("email", "password", "confirm"):
            field = self.ids.get(key)
            if field is not None:
                field.error = False
                if key != "email":
                    field.text = ""

    def request_link(self):
        self.error_text = ""
        self.ids.email.error = False
        email = self.ids.email.text
        try:
            token = accounts.request_reset(email)
        except accounts.AuthError as exc:
            self.error_text = str(exc)
            self.ids.email.error = True
            return

        self.email = accounts.normalize_email(email)
        self._token = token or ""
        self.stage = "sent"

    def open_link(self):
        if not self._token:
            self.back_to_login()
            return
        self.stage = "confirm"
        self.error_text = ""

    def save_password(self):
        self.error_text = ""
        self.ids.password.error = False
        self.ids.confirm.error = False
        password = self.ids.password.text
        confirm = self.ids.confirm.text
        try:
            user = accounts.reset_password(
                self.email, self._token, password, confirm
            )
        except accounts.AuthError as exc:
            self.error_text = str(exc)
            message = str(exc)
            if "Пароли" in message:
                self.ids.confirm.error = True
            elif "Пароль" in message:
                self.ids.password.error = True
            return

        root = App.get_running_app().root
        root.refresh_account()
        toast(f"Пароль изменён. Добро пожаловать, {user['name']}!")
        self.manager.current = "archive"

    def back_to_login(self):
        self.manager.current = "login"
