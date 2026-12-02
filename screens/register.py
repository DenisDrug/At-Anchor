"""Экран регистрации локального аккаунта."""

from kivy.app import App
from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from utils import accounts


class RegisterScreen(Screen):
    error_text = StringProperty("")

    def on_pre_enter(self, *args):
        self.error_text = ""
        for key in ("name", "email", "password", "confirm"):
            field = self.ids.get(key)
            if field is not None:
                field.error = False

    def submit(self):
        self.error_text = ""
        for key in ("name", "email", "password", "confirm"):
            field = self.ids.get(key)
            if field is not None:
                field.error = False

        name = self.ids.name.text
        email = self.ids.email.text
        password = self.ids.password.text
        confirm = self.ids.confirm.text

        try:
            user = accounts.register(name, email, password, confirm)
        except accounts.AuthError as exc:
            self.error_text = str(exc)
            message = str(exc)
            if "имя" in message:
                self.ids.name.error = True
            if "email" in message.lower():
                self.ids.email.error = True
            if "Пароли" in message:
                self.ids.confirm.error = True
            elif "Пароль" in message:
                self.ids.password.error = True
            return

        root = App.get_running_app().root
        root.refresh_account()
        toast(f"Аккаунт создан. Добро пожаловать, {user['name']}!")
        self.manager.current = "archive"

    def open_login(self):
        self.manager.current = "login"

    def google_register(self):
        toast("Вход через Google требует настройки OAuth-провайдера")
