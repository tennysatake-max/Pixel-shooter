[app]
title = Pixel Shooter
package.name = pixelshooter
package.domain = org.mygame
source.dir = .
source.include_exts = py,png,json
version = 4.0
requirements = python3==3.10.12,hostpython3==3.10.12,pygame,pyjnius,android
orientation = landscape
fullscreen = 1
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #06041A
android.presplash_lottie = %(source.dir)s/loading.json
android.enable_androidx = True
android.api = 33
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
