"""Tests of the input-table tools on small made-up inputs (no file of the title)."""

import struct
import tempfile
import unittest
from pathlib import Path

import action_names_check
import context_tables
from context_tables import joaat

CONTEXTS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hash_BC2A7828>
 <hash_1E20D9E1>
  <Item>
   <hash_ACEC22BE value="{on_foot:#010X}" />
   <hash_216B8348 value="0x00000000" />
   <hash_18526E8A><Item value="{jump:#010X}" /><Item value="{other:#010X}" /></hash_18526E8A>
   <hash_600B2A99><Item value="{cancel:#010X}" /></hash_600B2A99>
   <hash_0E151B2C><Item value="{other:#010X}" /></hash_0E151B2C>
   <hash_273C25C4><Item value="0x11111111" /></hash_273C25C4>
  </Item>
  <Item>
   <hash_ACEC22BE value="0x22222222" />
   <hash_216B8348 value="0x00000000" />
   <hash_18526E8A><Item value="{other:#010X}" /></hash_18526E8A>
  </Item>
  <Item>
   <hash_ACEC22BE value="0x33333333" />
   <hash_216B8348 value="{game_menu:#010X}" />
  </Item>
  <Item>
   <hash_ACEC22BE value="0x5DA5A7EB" />
   <hash_216B8348 value="0x00000000" />
   <hash_18526E8A><Item value="{jump:#010X}" /></hash_18526E8A>
  </Item>
 </hash_1E20D9E1>
</hash_BC2A7828>
""".format(
    on_foot=joaat("OnFoot"),
    jump=joaat("INPUT_JUMP"),
    other=joaat("INPUT_OTHER"),
    cancel=joaat("INPUT_CANCEL"),
    game_menu=joaat("GameMenu"),
)

UI_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rage__fwuiInputContextCollection>
 <Resources>
  <Item type="uiSimpleMenuInputContext"><ID>SHOP</ID><ActionContext>ShopMenu</ActionContext></Item>
  <Item type="uiSimpleMenuInputContext"><ID>MAP</ID><ActionContext>Map</ActionContext></Item>
  <Item type="uiBaseInputContext"><ID>HUD</ID><ActionContext>HudThing</ActionContext></Item>
  <Item type="uiSimpleMenuInputContext"><ID>MIXED</ID><ActionContext>Mixed</ActionContext></Item>
  <Item type="uiBaseInputContext"><ID>MIXED2</ID><ActionContext>Mixed</ActionContext></Item>
  <Item type="uiBaseInputContext"><ID>NONE</ID></Item>
 </Resources>
</rage__fwuiInputContextCollection>
"""

KEY_TABLE = "# a key table\nOnFoot\tINPUT_JUMP\tKEY_SPACE\nOnFoot\tINPUT_CANCEL:UP\tKEY_ESCAPE\n"


class ContextTables(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = Path(self.dir.name)
        (d / "ctx.xml").write_text(CONTEXTS_XML, encoding="utf-8")
        (d / "ui.xml").write_text(UI_XML, encoding="utf-8")
        (d / "keys.tsv").write_text(KEY_TABLE, encoding="utf-8")
        (d / "names.txt").write_text("OnFoot GameMenu SocialClubFeed\n", encoding="utf-8")
        self.d = d

    def tearDown(self):
        self.dir.cleanup()

    def run_tool(self, *extra):
        out = self.d / "out"
        out.mkdir(exist_ok=True)
        args = ["--contexts", str(self.d / "ctx.xml"), "--ui", str(self.d / "ui.xml"), "--out", str(out)]
        status = context_tables.main(args + [str(x) for x in extra])
        table = out / "keymap_context_actions.tsv"
        return status, table.read_text(encoding="utf-8") if table.exists() else ""

    def rows(self, text):
        return [line.split("\t") for line in text.splitlines() if not line.startswith("#")]

    def test_own_actions_are_actions_and_allowed_minus_disallowed(self):
        _, text = self.run_tool("--names", self.d / "names.txt")
        first = self.rows(text)[0]
        self.assertEqual(first[1], "OnFoot")
        self.assertEqual(first[4], f"{joaat('INPUT_JUMP'):08X},{joaat('INPUT_CANCEL'):08X}")

    def test_every_context_without_a_key_table(self):
        _, text = self.run_tool()
        self.assertEqual(len(self.rows(text)), 4)
        self.assertIn("every context", text.splitlines()[1])

    def test_key_table_keeps_its_actions_and_game_menu(self):
        _, text = self.run_tool("--key-table", self.d / "keys.tsv", "--names", self.d / "names.txt")
        rows = self.rows(text)
        # 0x22222222 owns only an action outside the key table: left out. 0x33333333 has no
        # action but is in GameMenu: kept, with its group's name.
        self.assertEqual([r[0] for r in rows], [f"{joaat('OnFoot'):08X}", "33333333", "5DA5A7EB"])
        self.assertEqual(rows[1][3], "GameMenu")

    def test_brand_names_are_left_out(self):
        _, text = self.run_tool("--names", self.d / "names.txt")
        brand = [r for r in self.rows(text) if r[0] == "5DA5A7EB"][0]
        self.assertEqual(brand[1], "")

    def test_ui_menus_keep_only_simple_menus_that_free_the_mouse(self):
        self.run_tool()
        text = (self.d / "out" / "keymap_ui_menu_contexts.tsv").read_text(encoding="utf-8")
        self.assertEqual(self.rows(text), [[f"{joaat('ShopMenu'):08X}", "ShopMenu", "1"]])

    def test_check_reports_a_difference(self):
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual(self.run_tool("--check")[0], 0)
        (self.d / "out" / "keymap_context_actions.tsv").write_text("# edited\n", encoding="utf-8")
        self.assertEqual(self.run_tool("--check")[0], 1)

    def test_bad_root_is_bad_input(self):
        (self.d / "ctx.xml").write_text("<other/>", encoding="utf-8")
        self.assertEqual(self.run_tool()[0], 2)


def tiny_pe(names):
    """A PE image with one section holding the two tables at the build's RVAs."""
    base = 0x618E000
    raw = 0x400
    size = 0x4000
    image = bytearray(raw + size)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", image, 0x80 + 6, 1)
    struct.pack_into("<H", image, 0x80 + 20, 0)
    struct.pack_into("<IIII", image, 0x80 + 24 + 8, size, base, size, raw)
    for i in range(action_names_check.COUNT):
        name = names[i] if i < len(names) else f"X{i}"
        enum = raw + action_names_check.ENUM_RVA - base + 12 * i
        lower = raw + action_names_check.LOWER_RVA - base + 4 * i
        struct.pack_into("<IiI", image, enum, action_names_check.joaat(name, False), i, 0)
        struct.pack_into("<I", image, lower, action_names_check.joaat(name))
    return bytes(image)


class ActionNames(unittest.TestCase):
    def test_joaat_is_the_titles(self):
        self.assertEqual(joaat("GameMenu"), 0x0F1B373C)
        self.assertEqual(joaat("INPUT_PREV_CAMERA"), 0x098C0832)

    def run_check(self, exe_names, source_names):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "title.exe"
            exe.write_bytes(tiny_pe(exe_names))
            src = Path(d) / "actionnames.rs"
            body = ", ".join(f'"{n}"' for n in source_names)
            src.write_text(f"const ACTIONS: [&str; {len(source_names)}] = [{body}];\n", encoding="utf-8")
            return action_names_check.main(["--exe", str(exe), "--source", str(src)])

    def test_names_pass_both_hashes(self):
        self.assertEqual(self.run_check(["INPUT_A", "INPUT_B"], ["INPUT_A", "INPUT_B"]), 0)

    def test_wrong_case_fails_the_written_hash(self):
        self.assertEqual(self.run_check(["INPUT_A"], ["input_a"]), 1)

    def test_unknown_name_fails(self):
        self.assertEqual(self.run_check(["INPUT_A"], ["INPUT_Z"]), 1)


if __name__ == "__main__":
    unittest.main()
