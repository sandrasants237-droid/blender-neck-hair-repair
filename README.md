# Blender 头身拼接与发丝修复

用于 Blender 角色修复的 Codex Skill：对齐头身接缝，修整颈部轮廓和肤色，修复发丝串色，保留原骨骼与动作。附只读接缝检测脚本。

适用于 Tripo 等拆件角色。Codex 按照 [Skill 指令](SKILL.md)和[操作指南](references/repair.md)在副本上排查脖子过长、颈侧凸起、异常反光、发尾误贴肤色等问题。随附的 [Blender 脚本](scripts/check_join.py) 只检查接边，不会自动修复或保存模型。仓库不含角色资产。

## 安装与调用

需要 Git、Codex 和 Blender。在 PowerShell 中安装到默认用户目录：

```powershell
git clone https://github.com/sandrasants237-droid/blender-neck-hair-repair.git "$HOME/.codex/skills/blender-neck-hair-repair"
```

如果已有同名 Skill，请先比较版本，不要覆盖本地修改。重启 Codex 后，提供模型副本和需要处理的视角或标注，例如：

> 请使用 $blender-neck-hair-repair 检查 Review.blend。只修右侧颈部凸起和耳后的发丝串色，不改颈长、骨骼或动作。另存新版本，并给出同机位前后对比和接边数值。

## 单独检查接边

适用于两个尚未焊接的网格对象。默认名称为 `Head` 和 `Body`，各自的 `Neck_Join` 顶点组应只包含一圈开放边界。将终端切到模型所在目录；若 Blender 不在 PATH 中，将 `blender` 换成带引号的可执行文件完整路径。

```powershell
$qa = "$HOME/.codex/skills/blender-neck-hair-repair/scripts/check_join.py"
& blender -b --factory-startup --disable-autoexec "./Review.blend" --python-exit-code 7 --python $qa -- --head Head --body Body --group Neck_Join --tolerance-mm 0.01
```

成功时输出 `PASS: base mesh split seam`，以及包含边数、最大间隙和第 95 百分位间隙的 JSON。若场景比例不准确，用 `--mm-per-unit` 指定一个 Blender 单位代表多少毫米。上述命令在脚本抛出异常时返回退出码 7。

通过检查只说明基础网格的两条边界在指定容差内匹配，不代表已经焊接，也不保证动作变形、材质或发色正确。请另做多角度渲染及原动作检查。
