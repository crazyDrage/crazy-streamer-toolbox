Licence texts of the third-party parts in the toolbox's downloads, for what doesn't bring its own.
THIRD-PARTY-LICENSES.txt, at the top of a download, is the list of everything and points here.

web-libraries.txt        the web libraries inside NiceGUI
rust-libraries.txt       the Rust libraries compiled into cryptography, orjson, pydantic_core and watchfiles
other-libraries.txt      jQuery, zlib, LibYAML, libuv, miniaudio's parts, OpenSSL, Material Icons, Roboto, MinGW-w64
GPL-3.0.txt              the GNU GPL: the GNU LGPL (pynput, pystray) builds on it and asks for a copy
python-incorporated.rst  Python's list of the software it includes
linux-python/            what the Linux download's Python has compiled in (python-build-standalone)
covers.json              the library versions these texts were made for

When a library changes, make them again (the build says when):
    python -m streamer_toolbox.devtools.licences <site-packages of a build> <unpacked Linux wheels>
