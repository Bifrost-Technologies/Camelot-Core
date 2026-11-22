"""Migrate C# development defaults into project login settings, never level actors.
Run with Python, or Unreal's Python commandlet. Credentials remain untouched.
"""
import configparser
import re
from pathlib import Path
DEFAULTS = Path(r'C:\Users\proje\source\repos\DOLSharp\Camelot\HeadlessClientSettings.cs')
PROJECT = Path(r'D:\Unreal Projects\Camelot')
source = DEFAULTS.read_text()
def value(name):
    return re.search(r'\b' + name + r'\s*\{[^}]+\}\s*=\s*"([^"]*)"', source)[1]
path = PROJECT / 'Config/DefaultGame.ini'
config = configparser.ConfigParser(interpolation=None, strict=False)
config.optionxform = str
config.read(path)
section = 'Camelot.Login'
if not config.has_section(section): config.add_section(section)
for key, setting in {'ServerAddress':value('Host'), 'ServerPort':'10300', 'Username':value('Username'),
    'CharacterName':value('Character'), 'Realm':'1', 'ClientVersion':'74', 'AutoConnect':'True',
    'ZoneId':'0', 'ZoneOriginX':'548864', 'ZoneOriginY':'483328', 'RequestTimeoutSeconds':'30'}.items():
    config.set(section, key, setting)
with path.open('w') as output: config.write(output, space_around_delimiters=False)
print('Project login defaults saved; password configuration retained; level actors unchanged.')
