import json

from kivy.uix.screenmanager import Screen
from kivy.properties import ObjectProperty
from kivymd.toast import toast
from plyer import camera, filechooser, gps
from utils.db import add_note
from utils.weather_api import current_weather


class AddNoteScreen(Screen):
    loc_input = ObjectProperty(None)
    date_input = ObjectProperty(None)
    time_input = ObjectProperty(None)
    tackle_input = ObjectProperty(None)
    bait_input = ObjectProperty(None)
    ground_input = ObjectProperty(None)
    descr_input = ObjectProperty(None)
    photo_path = ''
    video_path = ''
    weather_json = None


def on_pre_enter(self, *a):
    # получить дату/время сейчас
    from datetime import datetime
    now = datetime.now()
    self.date_input.text = now.strftime('%Y-%m-%d')
    self.time_input.text = now.strftime('%H:%M')


def take_photo(self):
    filename = 'photo_' + self.date_input.text + '_' + self.time_input.text + '.jpg'
    dest = str((self.manager.app_dir / 'assets' / 'media' / filename).resolve())
    camera.take_picture(filename=dest,
                        on_complete=lambda x: self._set_photo(dest))


def _set_photo(self, path): self.photo_path = path


def choose_video(self):
    filechooser.open_file(on_selection=self._set_video,
                          filters=[('*.mp4', '*.avi')])


def _set_video(self, selection):
    if selection: self.video_path = selection[0]


def grab_weather(self):
    def _success(lat, lon, alt, speed, bearing):
        self.weather_json = current_weather(lat, lon)
        toast('Погода добавлена')
        gps.stop()

    gps.configure(on_location=_success, on_status=lambda *a: None)
    gps.start()


def save(self):
    add_note(
        date=self.date_input.text, time=self.time_input.text,
        location=self.loc_input.text, tackle=self.tackle_input.text,
        bait=self.bait_input.text, groundbait=self.ground_input.text,
        description=self.descr_input.text, photo=self.photo_path,
        video=self.video_path, weather_json=json.dumps(self.weather_json)
    )
    toast('Заметка сохранена')
    self.manager.current = 'archive'
