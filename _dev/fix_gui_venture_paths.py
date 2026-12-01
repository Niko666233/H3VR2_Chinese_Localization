"""GUI：记住上次用的游戏目录；自检里说明 Venture 目录是怎么找到的。"""
import io
import os
import sys

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                 "h3vr2zh", "h3vr2zh", "gui.py")


def main():
    s = io.open(P, encoding="utf-8").read()
    changed = []

    if 'load_config().get("game_dir")' not in s:
        old = "        self.root = root\n        self.game_dir = None\n"
        new = ('        self.root = root\n'
               '        # 上次用过的目录（玩家把游戏放到别的盘时不用每次重选）\n'
               '        self.game_dir = gamemod.load_config().get("game_dir")\n')
        if old not in s:
            sys.exit("__init__ 锚点没匹配上")
        s = s.replace(old, new, 1)
        changed.append("init")

    if "save_config(game_dir=" not in s:
        old = '''            self.lbl.configure(text=f"{self.game_dir}   （{n_hdog} 个 .hdog 数据包）", foreground="#000")
'''
        new = '''            self.lbl.configure(text=f"{self.game_dir}   （{n_hdog} 个 .hdog 数据包）", foreground="#000")
            try:
                gamemod.save_config(game_dir=self.game_dir)
            except Exception:
                pass
'''
        if old not in s:
            sys.exit("refresh_game 锚点没匹配上")
        s = s.replace(old, new, 1)
        changed.append("remember")

    if "venture_source_note" not in s:
        old = '''        self.say(f"  Venture 游戏目录: {', '.join(gamemod.venture_dirs()) or '未找到'}")'''
        new = ('        self.say(f"  Venture 游戏目录: {\', \'.join(gamemod.venture_dirs()) or \'未找到\'}")\n'
               '        self.say(f"  Venture 目录来源: {gamemod.venture_source_note()}")\n'
               '        inst = gamemod.venture_install_dir()\n'
               '        self.say(f"  Venture 安装目录（注册表）: {inst or \'未找到\'}")')
        if old not in s:
            sys.exit("doctor 锚点没匹配上")
        s = s.replace(old, new, 1)
        changed.append("doctor")

    io.open(P, "w", encoding="utf-8", newline="").write(s)
    print("gui.py 已更新:", changed)


if __name__ == "__main__":
    main()
