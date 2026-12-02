纯文本修正版：工具与 0.1.3 相同，只补词表与规则（**2800 条 + 58 条规则**）。安装流程不变：解压 → `启动.bat` → 「② 生成补丁」→「③ 安装」。

## 修了什么

上一版里 `Bunker 2 - Offices`、`Bunker 4 - Habs` 这两行怎么改规则都不生效。这次从游戏写出的 `zh-cn.log` 里拿到了真实字符串：

```
[miss] 地堡 2 - Offices:
[miss] 地堡 4 - Habs:
[miss] Destination: 仓储区
[miss] Bridge
```

**结尾那个冒号**就是元凶 —— 旧规则要求整串以房间名结尾。现在冒号可选，两侧都查表。

| 位置 | 之前 | 现在 |
| :--- | :--- | :--- |
| 战役得分 | `地堡 2 - Offices:` | `地堡 2 - 办公区:` |
| 战役得分 | `地堡 4 - Habs:` | `地堡 4 - 居住区:` |
| 转运中 | `目的地：Bridge` | `目的地：桥` |
| 回收器回收弹匣 | `PPC .32 ACP (+30 rounds)` | `PPC .32 ACP（+30 发）` |
| 存档选择 | `Work Orders` / `Playtime` | `工单` / `时长` |
| SpawnR | 文件夹名残留英文 | 正常 |

### 细节

- `Bridge` 之前不在词表里，日志里的 `[miss] Bridge` 就是它；顺带补了 `Bridge 1`–`Bridge 6`。
- `(+30 rounds)` 旧规则要求 `名字 (` 中间有空格，但回收器给的是紧贴或包在 `<color>` 里的写法，三种都补上了。
- `Work Orders:` / `Playtime:` 带冒号的变体也一并入库，避免下一处又漏。

## 回滚

```
cd h3vr2zh
python -m h3vr2zh.cli restore
```
