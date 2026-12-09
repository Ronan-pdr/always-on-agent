import base64, json, pathlib
h=pathlib.Path('src.html').read_text()
for n in ('findings','issue7','report'):
    h=h.replace('{{SHOT_%s}}'%n,'data:image/jpeg;base64,'+base64.b64encode(pathlib.Path(f'shots/{n}.jpg').read_bytes()).decode())
h=h.replace('{{VO}}',pathlib.Path('vo.json').read_text())
art=h.replace('{{AUDIO}}','data:audio/mp4;base64,'+base64.b64encode(pathlib.Path('mix.m4a').read_bytes()).decode())
pathlib.Path('always-on-film.html').write_text(art)
pathlib.Path('capture.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8">'+h.replace('{{AUDIO}}','')+'</html>')
print('film', len(art)//1024,'KB')
