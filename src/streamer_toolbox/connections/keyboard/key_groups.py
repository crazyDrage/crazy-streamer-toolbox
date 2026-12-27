"""The keys a Key trigger can pick, in groups (his 12-22: "categories like letter, numbers, F keys, numpad, media,
mouse"): group title → [(the name a trigger writes, what its button shows)]."""

NUMPAD_VK = {**{0x60 + n: f"num_{n}" for n in range(10)}, 0x6A: "num_multiply", 0x6B: "num_add",
             0x6C: "num_separator", 0x6D: "num_subtract", 0x6E: "num_decimal", 0x6F: "num_divide"}
# the mouse buttons Windows reads with GetAsyncKeyState; left and right too (his 12-22: e.g. a mouse overlay)
MOUSE_VK = {0x01: "mouse_left", 0x02: "mouse_right", 0x04: "mouse_middle", 0x05: "mouse_back",
            0x06: "mouse_forward"}

KEY_GROUPS: dict[str, list[tuple[str, str]]] = {
    "Letters": [(c, c.upper()) for c in "abcdefghijklmnopqrstuvwxyz"],
    "Numbers": [(c, c) for c in "1234567890"],
    "F keys": [(f"f{n}", f"F{n}") for n in range(1, 25)],
    "Numpad": [*((f"num_{n}", f"Num {n}") for n in (7, 8, 9, 4, 5, 6, 1, 2, 3, 0)),
               ("num_divide", "Num /"), ("num_multiply", "Num *"), ("num_subtract", "Num -"),
               ("num_add", "Num +"), ("num_decimal", "Num ."), ("enter", "Enter")],
    "Media": [("media_play_pause", "Play / Pause"), ("media_previous", "Previous"), ("media_next", "Next"),
              ("media_volume_mute", "Mute"), ("media_volume_down", "Volume down"),
              ("media_volume_up", "Volume up")],
    "Mouse": [("mouse_left", "Left button"), ("mouse_right", "Right button"), ("mouse_middle", "Middle button"),
              ("mouse_back", "Side button back"),
              ("mouse_forward", "Side button forward")],
    "Other keys": [("space", "Space"), ("enter", "Enter"), ("esc", "Esc"), ("tab", "Tab"),
                   ("backspace", "Backspace"), ("delete", "Delete"), ("insert", "Insert"), ("home", "Home"),
                   ("end", "End"), ("page_up", "Page up"), ("page_down", "Page down"), ("up", "↑"),
                   ("down", "↓"), ("left", "←"), ("right", "→"), ("print_screen", "Print"),
                   ("pause", "Pause"), ("scroll_lock", "Scroll lock"), ("caps_lock", "Caps lock"),
                   ("num_lock", "Num lock"), ("menu", "Menu")],
}


def group_of(name: str) -> str:
    """The group a key is in (the first one: Enter is in two), "" for a key no group has (e.g. vk173)."""
    return next((title for title, keys in KEY_GROUPS.items() if any(k == name for k, _ in keys)), "")
